import os
import numpy as np
from histogram import calculate_and_store_histogram, histogram_distance, sift_distance

def get_hist_path(image_path: str, hist_dir: str, bins: int=16) -> str:
    """
    Generates the file path for the histogram data of a given image.

    Args:
        image_path (str): The file path to the original image.
        hist_dir (str): The directory where histogram files are stored.
        bins (int): The number of bins used in the histogram, 16 or 128.

    Returns:
        str: The full file path to the corresponding histogram .npy file.
    """
    base = os.path.splitext(image_path.split(os.sep)[-1])[0]
    return os.path.join(hist_dir, f"{base}_hist_{bins}.npy")


def retrieve_images(
        query_image_path: str,
        dataset_image_paths: list[str],
        bins: int=16,
        method='euclidean'
    ) -> list[tuple[str, float]]:
    """
    Retrieves and ranks images from a dataset based on histogram similarity to a query image.

    Args:
        query_image_path (str): Path to the query image file.
        dataset_image_paths (list of str): List of paths to dataset image files.
        hist_dir (str): Directory where image histograms are stored or will be saved.
        bins (int): Number of bins to use for histogram calculation, 16 or 128.
        method (str): Distance metric to use for histogram comparison.

    Returns:
        list of tuple: A list of tuples, each containing (image_path: str, distance: float), sorted by distance in ascending order.
    """
    # Generate histogram path for the query image
    query_label = os.path.basename(os.path.dirname(query_image_path))
    query_hist_dir = os.path.join('DataAnalysis', query_label)
    os.makedirs(query_hist_dir, exist_ok=True)  # Ensure the histogram directory exists

    query_hist_path = get_hist_path(query_image_path, query_hist_dir, bins)
    if not os.path.exists(query_hist_path):
        calculate_and_store_histogram(query_image_path, query_hist_path, bins=bins)

    # Calculate histogram for each dataset image and compute distances
    results = []
    if method == 'sift':
        # SIFT feature matching
        for img_path in dataset_image_paths:
            dist = sift_distance(query_image_path, img_path)
            results.append((img_path, dist))
    else:
        # Histogram-based distance calculation
        for img_path in dataset_image_paths:
            img_label = os.path.basename(os.path.dirname(img_path))
            hist_dir = os.path.join('DataAnalysis', img_label)
            os.makedirs(hist_dir, exist_ok=True)  # Ensure the histogram directory exists

            hist_path = get_hist_path(img_path, hist_dir, bins)
            if not os.path.exists(hist_path):
                calculate_and_store_histogram(img_path, hist_path, bins=bins)

            dist = histogram_distance(query_hist_path, hist_path, method=method)
            results.append((img_path, dist))

    # Sort results by distance in ascending order
    results.sort(key=lambda x: x[1])
    return results


def calculate_precision(results: list[tuple[str, float]], query_label: str, top_k: int=30) -> float:
    """
    Calculates the precision of the top-k retrieved images based on the query label.

    Args:
        results (list of tuple): List of tuples containing (image_path: str, distance: float).
        query_label (str): The label of the query image to check against.
        top_k (int): The number of top results to consider for precision calculation.

    Returns:
        float: The precision of the top-k results, defined as the ratio of relevant images to total images in top-k.
    """
    correct = 0
    if not results:
        print("No results found.")
        return 0.0
    for img_path, _ in results[:top_k]:
        if query_label in img_path.split(os.sep):
            correct += 1
    precision = correct / min(top_k, len(results))
    return precision


def save_results(results: list[tuple[str, float]], output_path: str, top_k: int=30):
    """
    Saves the top results to a text file in the specified output directory.

    Args:
        results (list of tuple): List of tuples containing (image_path: str, distance: float).
        output_path (str): Path to save the results text file.
    """

    with open(output_path, 'w') as f:
        for img_path, dist in results[:top_k]:
            img_label = os.path.basename(os.path.dirname(img_path))
            img_name = os.path.join(img_label, os.path.basename(img_path))
            f.write(f"{img_name} {dist:.6f}\n")
