import numpy as np
import cv2
import scipy.sparse as sparse_matrix

def compute_laplacian_filter(image):
    """Apply Laplacian filter to image."""
    laplacian_kernel = np.array([[0, -1, 0],
                                  [-1, 4, -1],
                                  [0, -1, 0]])
    filtered_result = cv2.filter2D(image, -1, laplacian_kernel)
    return filtered_result

def construct_sparse_system(shape_tuple, region_mask):
    """Construct sparse linear system for Poisson blending."""
    rows, cols = shape_tuple

    # Assign indices to pixels in masked region
    pixel_indices = np.zeros_like(region_mask, dtype=np.int64)
    masked_pixels = np.sum(region_mask)
    pixel_indices[region_mask > 0] = np.arange(0, masked_pixels)

    # Pad mask to handle boundaries
    padded_mask = np.zeros((rows + 2, cols + 2), dtype=np.bool_)
    padded_mask[1:-1, 1:-1] = region_mask

    total_pixels = masked_pixels
    system_matrix = sparse_matrix.lil_matrix((total_pixels, total_pixels))

    def check_boundary_pixel(row, col):
        """Check if pixel is on the boundary of the mask."""
        if not region_mask[row, col]:
            return False
        neighbors_inside = (padded_mask[row, col+1] and
                           padded_mask[row+2, col+1] and
                           padded_mask[row+1, col] and
                           padded_mask[row+1, col+2])
        return not neighbors_inside

    pixel_counter = 0
    for row in range(rows):
        for col in range(cols):
            if region_mask[row, col]:
                current_idx = pixel_indices[row, col]
                assert current_idx == pixel_counter

                if check_boundary_pixel(row, col):
                    system_matrix[current_idx, current_idx] = -1
                else:
                    system_matrix[current_idx, current_idx] = 4
                    system_matrix[current_idx, pixel_indices[row-1, col]] = -1
                    system_matrix[current_idx, pixel_indices[row+1, col]] = -1
                    system_matrix[current_idx, pixel_indices[row, col-1]] = -1
                    system_matrix[current_idx, pixel_indices[row, col+1]] = -1

                pixel_counter += 1

    return system_matrix, pixel_indices

def build_rhs_vector(foreground, background, region_mask, pixel_indices):
    """Build right-hand side vector for linear system."""
    rows, cols = foreground.shape[:2]

    padded_mask = np.zeros((rows + 2, cols + 2))
    padded_mask[1:-1, 1:-1] = region_mask

    total_pixels = np.sum(region_mask).astype(np.int64)

    # Compute gradient of foreground
    gradient_channels = []
    for channel_idx in range(3):
        laplacian_ch = compute_laplacian_filter(foreground[:,:,channel_idx])
        gradient_channels.append(laplacian_ch)
    gradient_fg = np.dstack(gradient_channels)

    def check_boundary_pixel(row, col):
        """Check if pixel is on the boundary of the mask."""
        if not region_mask[row, col]:
            return False
        neighbors_inside = (padded_mask[row, col+1] and
                           padded_mask[row+2, col+1] and
                           padded_mask[row+1, col] and
                           padded_mask[row+1, col+2])
        return not neighbors_inside

    rhs_vector = np.zeros((total_pixels, 3))

    for row in range(rows):
        for col in range(cols):
            if region_mask[row, col]:
                current_idx = pixel_indices[row, col]

                if check_boundary_pixel(row, col):
                    rhs_vector[current_idx] = -background[row, col]
                else:
                    rhs_vector[current_idx] = gradient_fg[row, col]

    return rhs_vector

def solve_jacobi_iterative(coeff_matrix, rhs_vector, max_iterations=1000000, tolerance=1e-6):
    """Solve linear system using Jacobi iterative method."""
    diagonal_elements = coeff_matrix.diagonal()
    off_diagonal = coeff_matrix - sparse_matrix.diags(diagonal_elements, 0)

    solution = np.zeros_like(rhs_vector)

    for iter_num in range(max_iterations):
        solution_new = (rhs_vector - off_diagonal.dot(solution)) / diagonal_elements

        difference = np.linalg.norm(solution_new - solution)
        if difference < tolerance:
            break

        solution = solution_new

    return solution
