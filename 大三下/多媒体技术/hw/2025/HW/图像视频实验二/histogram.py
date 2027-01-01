import cv2
import numpy as np
import os

def calculate_and_store_histogram(image_path: str, output_path: str, bins: int=16):
    """
    Calculates the color histogram of a given image in RGB space and stores it as a .npy file.

    Args:
        image_path (str): Path to the input image.
        output_path (str): Path to save the histogram (.npy file).
        bins (int): 16 bins for R:G:B=2:4:2, 128 bins for R:G:B=4:8:4.
    """
    # Read the image in RGB
    image = cv2.imread(image_path)
    if image is None:
        raise FileNotFoundError(f"Image not found: {image_path}")

    if bins == 16:
        bin_sizes = [2, 4, 2]  # R, G, B
    elif bins == 128:
        bin_sizes = [4, 8, 4]  # R, G, B
    else:
        raise ValueError("bins must equal to 16 or 128")

    # Compute the histogram
    hist, _ = np.histogramdd(
        image.reshape(-1, 3),
        bins=bin_sizes,
        range=[(0, 256), (0, 256), (0, 256)]
    )
    hist = hist.flatten()

    # Normalize histogram (optional, comment out if not needed)
    hist = hist / hist.sum()

    # Save histogram as a numpy array
    np.save(output_path, hist)


def histogram_distance(hist1_path: str, hist2_path: str, method='euclidean') -> float:
    """
    Calculates the distance between two histograms stored as .npy files.

    Args:
        hist1_path (str): Path to the first histogram (.npy file).
        hist2_path (str): Path to the second histogram (.npy file).
        method (str): Distance metric ('euclidean', 'intersection', 'bhattacharyya', 'manhattan', 'cosine').

    Returns:
        float: The calculated distance/similarity score.
    """
    hist1 = np.load(hist1_path)
    hist2 = np.load(hist2_path)

    if method == 'euclidean':
        return np.linalg.norm(hist1 - hist2)
    elif method == 'intersection':
        return 1.0 / np.sum(np.minimum(hist1, hist2))
    elif method == 'bhattacharyya':
        sum = np.sum(np.sqrt(hist1 * hist2))
        return np.sqrt(1 - sum)
    elif method == 'manhattan':
        return np.sum(np.abs(hist1 - hist2))
    elif method == 'cosine':
        dot_product = np.dot(hist1, hist2)
        norm1 = np.linalg.norm(hist1)
        norm2 = np.linalg.norm(hist2)
        if norm1 == 0 or norm2 == 0:
            return float('inf')
        return 1 - (dot_product / (norm1 * norm2))
    else:
        raise ValueError(f"Unknown method: {method}")


def sift_distance(img1_path: str, img2_path: str) -> float:
    """
    Calculate the SIFT feature distance between two images.

    Args:
        img1_path (str): Path to the first image.
        img2_path (str): Path to the second image.

    Returns:
        float: Average best match distance. Returns 1e6 if no matches are found.
    """
    img1 = cv2.imread(img1_path)
    img2 = cv2.imread(img2_path)
    if img1 is None or img2 is None:
        raise FileNotFoundError("Image not found.")

    sift = cv2.SIFT_create()
    kp1, des1 = sift.detectAndCompute(img1, None)
    kp2, des2 = sift.detectAndCompute(img2, None)

    if des1 is None or des2 is None:
        return 1e6  # No keypoints found, return a large distance

    # Use brute-force matcher and KNN matching
    bf = cv2.BFMatcher()
    matches = bf.knnMatch(des1, des2, k=2)

    # Lowe's ratio test
    good = []
    for m, n in matches:
        if m.distance < 0.95 * n.distance:
            good.append(m)

    if not good:
        return 1e6  # No good matches, return a large distance

    # Use the average distance of all good matches as the image distance
    avg_distance = np.mean([m.distance for m in good])
    return avg_distance
