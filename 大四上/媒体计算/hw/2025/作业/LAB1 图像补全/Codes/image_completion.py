import jittor as jt
from jittor import nn
from PIL import Image
from tqdm import tqdm
import cv2
import numpy as np
import pickle
import os
import argparse
import concurrent.futures

from utilities import extract_object_bounds
from network_flow import FlowNetwork
from poisson_blend import construct_sparse_system, build_rhs_vector, solve_jacobi_iterative


class ImageCompletionConfig:
    """Configuration for image completion parameters."""
    def __init__(self, task_id='1', threshold=128, erosion_radius=80,
                 dilation_size=5, infinite_capacity=100000.0):
        self.task_id = task_id
        self.threshold = threshold
        self.erosion_radius = erosion_radius
        self.dilation_size = dilation_size
        self.infinite_capacity = infinite_capacity
        self.pickle_dir = f'Data/pickles/{task_id}'
        self.results_dir = 'Data/results'


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Image completion using graph cuts and Poisson blending')
    parser.add_argument('-t', '--task', help='Task ID to process', default='1')
    args = parser.parse_args()
    return args


def setup_directories(config):
    """Create necessary directories if they don't exist."""
    os.makedirs(config.pickle_dir, exist_ok=True)
    os.makedirs(config.results_dir, exist_ok=True)


def load_image_file(base_path):
    """
    Load an image file with automatic extension detection.

    Args:
        base_path: Base path without extension

    Returns:
        Full path to the found image file

    Raises:
        FileNotFoundError: If no image file is found
    """
    for ext in ['.png', '.jpg']:
        full_path = base_path + ext
        if os.path.exists(full_path):
            return full_path
    raise FileNotFoundError(f"Image file not found: {base_path}.png or {base_path}.jpg")


def load_input_images(config):
    """
    Load all required input images for the task.

    Returns:
        Tuple of (input_image, mask_image, patch_image)
    """
    input_path = load_image_file(f'Data/completion/input{config.task_id}')
    mask_path = load_image_file(f'Data/completion/input{config.task_id}_mask')
    patch_path = load_image_file(f'Data/completion/input{config.task_id}_patch')

    input_image = np.array(Image.open(input_path))
    mask_image = Image.open(mask_path)
    patch_image = np.array(Image.open(patch_path)).astype(np.int64)

    return input_image, mask_image, patch_image


def process_mask(mask_image, config):
    """
    Process the mask image: binarize and erode.

    Returns:
        Tuple of (binarized_mask, eroded_region)
    """
    # Binarize mask
    binarized_mask = mask_image.point(lambda pixel: pixel > config.threshold and 255)

    # Erode mask with elliptical kernel
    ellipse_kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (config.erosion_radius, config.erosion_radius)
    )
    eroded_region = cv2.erode(np.array(binarized_mask), ellipse_kernel, iterations=1)

    return binarized_mask, eroded_region


def compute_working_window(binarized_mask, eroded_region, input_image):
    """
    Compute the working window for patch matching.

    Returns:
        Tuple of (working_window, windowed_image)
    """
    mask_difference = np.array(binarized_mask) - eroded_region
    working_window = np.array(Image.fromarray(mask_difference).convert('1'))
    windowed_image = input_image * working_window[:,:,None]

    return working_window, windowed_image


def extract_crop_region(eroded_region, working_window, windowed_image):
    """
    Extract the cropped region based on bounding box.

    Returns:
        Tuple of (top, bottom, left, right, cropped_window, cropped_input)
    """
    inverted_eroded = 255 - eroded_region
    top_y, bottom_y, left_x, right_x = extract_object_bounds(inverted_eroded)

    cropped_window = working_window[top_y:bottom_y, left_x:right_x]
    cropped_input = windowed_image[top_y:bottom_y, left_x:right_x, :]

    return top_y, bottom_y, left_x, right_x, cropped_window, cropped_input


def compute_correlation_terms(patch_image, cropped_input, cropped_window, config):
    """
    Compute cross-correlation and squared terms using Jittor convolution.

    Returns:
        Tuple of (correlation_result, squared_conv_result)
    """
    # Compute cross-correlation term
    patch_tensor = jt.array([patch_image]).transpose(0,3,1,2).astype(np.int64)
    cropped_tensor = jt.array([cropped_input]).transpose(0,3,1,2).astype(np.int64)
    correlation_result = nn.conv2d(patch_tensor, cropped_tensor, padding=0, stride=1)
    correlation_result = correlation_result[0].data
    correlation_result = correlation_result.reshape(
        correlation_result.shape[1],
        correlation_result.shape[2]
    )

    print('Cross-correlation computed, shape:', correlation_result.shape)

    # Save correlation result
    with open(f'{config.pickle_dir}/cross_items.pkl', 'wb') as pkl_file:
        pickle.dump(correlation_result, pkl_file)

    # Compute squared term
    window_tensor = jt.array([[cropped_window.astype(np.int64)]])\
        .repeat((3,1,1,1))\
        .transpose(1,0,2,3)\
        .astype(np.int64)
    patch_squared = patch_tensor * patch_tensor
    squared_conv_result = nn.conv2d(patch_squared, window_tensor, padding=0, stride=1)
    squared_conv_result = squared_conv_result[0].data
    squared_conv_result = squared_conv_result.reshape(
        squared_conv_result.shape[1],
        squared_conv_result.shape[2]
    )

    print('Squared term computed, shape:', squared_conv_result.shape)

    # Save squared result
    with open(f'{config.pickle_dir}/square_items.pkl', 'wb') as pkl_file:
        pickle.dump(squared_conv_result, pkl_file)

    return correlation_result, squared_conv_result


def find_optimal_patch(patch_image, cropped_input, cropped_window,
                       correlation_result, squared_conv_result):
    """
    Find the optimal patch that minimizes L2 error.

    Returns:
        Tuple of (optimal_patch, optimal_position, min_error)
    """
    cropped_squared_sum = np.sum(cropped_input.astype(np.int64) ** 2)

    min_error = float('inf')
    optimal_position = None

    for x_pos in tqdm(range(patch_image.shape[0] - cropped_window.shape[0])):
        for y_pos in range(patch_image.shape[1] - cropped_window.shape[1]):
            # Calculate L2 error
            error_value = (cropped_squared_sum +
                          squared_conv_result[x_pos, y_pos] -
                          2 * correlation_result[x_pos, y_pos])

            if error_value < min_error:
                min_error = error_value
                optimal_position = (x_pos, y_pos)

    print(f'Minimum error: {min_error}')

    optimal_patch = patch_image[
        optimal_position[0]:optimal_position[0]+cropped_window.shape[0],
        optimal_position[1]:optimal_position[1]+cropped_window.shape[1], :
    ].astype(np.uint8)

    return optimal_patch, optimal_position, min_error


def prepare_graph_cut_data(input_image, binarized_mask, cropped_window,
                           top_y, bottom_y, left_x, right_x, config):
    """
    Prepare data structures for graph cut algorithm.

    Returns:
        Tuple of (cropped_original, cropped_binary_mask, dilated_window,
                 node_index_map, boundary_region, total_nodes)
    """
    cropped_original = input_image[top_y:bottom_y, left_x:right_x, :]
    cropped_binary_mask = True ^ np.array(binarized_mask.convert('1'))[
        top_y:bottom_y, left_x:right_x
    ]

    # Dilate window to get more nodes
    dilation_kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (config.dilation_size, config.dilation_size)
    )
    print(dilation_kernel)

    dilated_window = cv2.dilate(
        np.array(cropped_window).astype(np.uint8),
        dilation_kernel,
        iterations=1
    )
    total_nodes = np.sum(dilated_window > 0) + 2

    # Build node index mapping
    node_index_map = [
        [-1] * cropped_window.shape[1]
        for _ in range(cropped_window.shape[0])
    ]

    next_node_id = 2
    for i in range(cropped_window.shape[0]):
        for j in range(cropped_window.shape[1]):
            if dilated_window[i, j]:
                node_index_map[i][j] = next_node_id
                next_node_id += 1

    assert next_node_id == total_nodes

    boundary_region = dilated_window - cropped_window

    return (cropped_original, cropped_binary_mask, dilated_window,
            node_index_map, boundary_region, total_nodes)


def compute_gradients(optimal_patch, cropped_original):
    """
    Compute image gradients for graph cut cost.

    Returns:
        Tuple of (patch_gradient, original_gradient)
    """
    patch_gradient = np.gradient(optimal_patch.astype(np.float64), axis=(0, 1))
    patch_gradient = np.array(patch_gradient).transpose(1, 2, 3, 0)

    original_gradient = np.gradient(cropped_original.astype(np.float64), axis=(0, 1))
    original_gradient = np.array(original_gradient).transpose(1, 2, 3, 0)

    return patch_gradient, original_gradient


def build_flow_graph(cropped_window, dilated_window, boundary_region,
                     cropped_binary_mask, node_index_map, patch_gradient,
                     original_gradient, total_nodes, config):
    """
    Build the flow network graph for graph cut.

    Returns:
        FlowNetwork object
    """
    flow_graph = FlowNetwork(total_nodes)
    source_node = 0
    sink_node = 1

    # Add edges to graph
    for i in range(cropped_window.shape[0]):
        for j in range(cropped_window.shape[1]):
            if dilated_window[i, j]:
                # Handle boundary nodes
                if boundary_region[i, j]:
                    if cropped_binary_mask[i, j]:
                        flow_graph.insert_edge(
                            source_node,
                            node_index_map[i][j],
                            config.infinite_capacity,
                            0
                        )
                    elif not cropped_window[i, j]:
                        flow_graph.insert_edge(
                            node_index_map[i][j],
                            sink_node,
                            config.infinite_capacity,
                            0
                        )
                    else:
                        assert False

                # Add vertical edges
                if i + 1 < cropped_window.shape[0]:
                    if cropped_window[i, j] and cropped_window[i+1, j]:
                        gradient_diff_cost = (
                            np.linalg.norm(
                                (patch_gradient[i, j] - original_gradient[i, j]).astype(np.float64)
                            ) +
                            np.linalg.norm(
                                (patch_gradient[i+1, j] - original_gradient[i+1, j]).astype(np.float64)
                            )
                        )
                        flow_graph.insert_edge(
                            node_index_map[i][j],
                            node_index_map[i+1][j],
                            gradient_diff_cost,
                            gradient_diff_cost
                        )
                    elif dilated_window[i+1, j]:
                        flow_graph.insert_edge(
                            node_index_map[i][j],
                            node_index_map[i+1][j],
                            config.infinite_capacity,
                            config.infinite_capacity
                        )

                # Add horizontal edges
                if j + 1 < cropped_window.shape[1]:
                    if cropped_window[i, j] and cropped_window[i, j+1]:
                        gradient_diff_cost = (
                            np.linalg.norm(
                                (patch_gradient[i, j] - original_gradient[i, j]).astype(np.float64)
                            ) +
                            np.linalg.norm(
                                (patch_gradient[i, j+1] - original_gradient[i, j+1]).astype(np.float64)
                            )
                        )
                        flow_graph.insert_edge(
                            node_index_map[i][j],
                            node_index_map[i][j+1],
                            gradient_diff_cost,
                            gradient_diff_cost
                        )
                    elif dilated_window[i, j+1]:
                        flow_graph.insert_edge(
                            node_index_map[i][j],
                            node_index_map[i][j+1],
                            config.infinite_capacity,
                            config.infinite_capacity
                        )

    return flow_graph


def perform_graph_cut(flow_graph, config):
    """
    Compute maximum flow and save graph.

    Returns:
        FlowNetwork with computed flow
    """
    source_node = 0
    sink_node = 1

    max_flow_value = flow_graph.compute_maximum_flow(source_node, sink_node)
    print(f'Maximum flow: {max_flow_value}')

    # Save graph structure
    with open(f'{config.pickle_dir}/graph.pkl', 'wb') as pkl_file:
        pickle.dump(flow_graph, pkl_file)

    # Reload graph from file
    with open(f'{config.pickle_dir}/graph.pkl', 'rb') as pkl_file:
        flow_graph = pickle.load(pkl_file)

    # Label reachable nodes
    flow_graph.label_reachable_nodes(source_node)

    return flow_graph


def generate_completion_result(cropped_original, cropped_window,
                               cropped_binary_mask, optimal_patch,
                               flow_graph, node_index_map):
    """
    Generate completion result based on graph cut.

    Returns:
        Tuple of (patched_result, pasted_result, seam_indicator)
    """
    source_node = 0
    sink_node = 1

    patched_result = np.zeros_like(cropped_original).astype(np.uint8)
    pasted_result = cropped_original.copy()
    seam_indicator = np.zeros_like(cropped_original).astype(np.uint8)

    for i in range(cropped_window.shape[0]):
        for j in range(cropped_window.shape[1]):
            if not cropped_window[i, j] and not cropped_binary_mask[i, j]:
                patched_result[i, j] = cropped_original[i, j]
            elif cropped_binary_mask[i, j]:
                patched_result[i, j] = optimal_patch[i, j]
                pasted_result[i, j] = optimal_patch[i, j]
                seam_indicator[i, j] = 255
            else:
                if flow_graph.node_labels[node_index_map[i][j]] == sink_node:
                    patched_result[i, j] = cropped_original[i, j]
                elif flow_graph.node_labels[node_index_map[i][j]] == source_node:
                    patched_result[i, j] = optimal_patch[i, j]
                    seam_indicator[i, j] = 255
                else:
                    assert False

    return patched_result, pasted_result, seam_indicator


def perform_poisson_blending(optimal_patch, pasted_result, seam_indicator, config):
    """
    Perform Poisson blending to seamlessly merge the patch.

    Returns:
        Blended result as normalized array
    """
    foreground_normalized = optimal_patch.astype(np.float64) / 255
    background_normalized = pasted_result.astype(np.float64) / 255
    blend_mask = (seam_indicator[:,:,0] > 0)

    # Construct linear system
    coeff_matrix, pixel_indices = construct_sparse_system(
        foreground_normalized[:,:,0].shape,
        blend_mask
    )
    coeff_matrix_csr = coeff_matrix.tocsr()
    rhs_vector = build_rhs_vector(
        foreground_normalized,
        background_normalized,
        blend_mask,
        pixel_indices
    )

    # Solve for three color channels in parallel
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as thread_executor:
        solve_tasks = [
            thread_executor.submit(
                solve_jacobi_iterative,
                coeff_matrix,
                rhs_vector[:, ch],
                100000,
                1e-6
            )
            for ch in range(3)
        ]
        solutions = [task.result() for task in solve_tasks]

    blended_result = np.clip(np.stack(solutions, axis=0).transpose(1, 0), 0, 1)

    # Save blending result
    with open(f'{config.pickle_dir}/x.pkl', 'wb') as pkl_file:
        pickle.dump(blended_result, pkl_file)

    # Reload blending result
    with open(f'{config.pickle_dir}/x.pkl', 'rb') as pkl_file:
        blended_result = pickle.load(pkl_file)

    # Apply blended result to background
    for i in range(background_normalized.shape[0]):
        for j in range(background_normalized.shape[1]):
            if blend_mask[i, j]:
                background_normalized[i, j] = blended_result[pixel_indices[i, j]]

    return background_normalized


def save_final_result(input_image, background_normalized, top_y, bottom_y,
                      left_x, right_x, config):
    """Save the final completed image."""
    final_result = input_image.copy()
    final_result[top_y:bottom_y, left_x:right_x, :] = background_normalized * 255

    output_path = f'{config.results_dir}/{config.task_id}.jpg'
    Image.fromarray(final_result.astype(np.uint8)).save(output_path)
    print(f'Result saved to: {output_path}')


def main():
    """Main execution function for image completion pipeline."""
    # Parse arguments and setup
    args = parse_arguments()
    config = ImageCompletionConfig(task_id=args.task)
    setup_directories(config)

    # Load input images
    input_image, mask_image, patch_image = load_input_images(config)

    # Process mask
    binarized_mask, eroded_region = process_mask(mask_image, config)

    # Compute working window
    working_window, windowed_image = compute_working_window(
        binarized_mask, eroded_region, input_image
    )

    # Extract crop region
    top_y, bottom_y, left_x, right_x, cropped_window, cropped_input = \
        extract_crop_region(eroded_region, working_window, windowed_image)

    # Compute correlation terms
    correlation_result, squared_conv_result = compute_correlation_terms(
        patch_image, cropped_input, cropped_window, config
    )

    # Find optimal patch
    optimal_patch, optimal_position, min_error = find_optimal_patch(
        patch_image, cropped_input, cropped_window,
        correlation_result, squared_conv_result
    )

    # Prepare graph cut data
    (cropped_original, cropped_binary_mask, dilated_window,
     node_index_map, boundary_region, total_nodes) = prepare_graph_cut_data(
        input_image, binarized_mask, cropped_window,
        top_y, bottom_y, left_x, right_x, config
    )

    # Compute gradients
    patch_gradient, original_gradient = compute_gradients(optimal_patch, cropped_original)

    # Build and execute graph cut
    flow_graph = build_flow_graph(
        cropped_window, dilated_window, boundary_region,
        cropped_binary_mask, node_index_map, patch_gradient,
        original_gradient, total_nodes, config
    )
    flow_graph = perform_graph_cut(flow_graph, config)

    # Generate completion result
    patched_result, pasted_result, seam_indicator = generate_completion_result(
        cropped_original, cropped_window, cropped_binary_mask,
        optimal_patch, flow_graph, node_index_map
    )

    # Perform Poisson blending
    background_normalized = perform_poisson_blending(
        optimal_patch, pasted_result, seam_indicator, config
    )

    # Save final result
    save_final_result(
        input_image, background_normalized,
        top_y, bottom_y, left_x, right_x, config
    )


if __name__ == '__main__':
    main()
