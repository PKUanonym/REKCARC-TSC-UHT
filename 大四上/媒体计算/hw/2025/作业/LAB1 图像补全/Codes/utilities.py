import numpy as np

def extract_object_bounds(binary_img):
    """
    Calculate the bounding box of the target region in a binary image.

    Args:
        binary_img: Binary image where target is white (255) and background is black (0)

    Returns:
        Tuple of (top, bottom, left, right) boundary coordinates
    """
    # Ensure 2D image; if multi-channel, extract first channel
    if len(binary_img.shape) > 2:
        binary_img = binary_img[:, :, 0]

    height, width = binary_img.shape

    # Find top boundary
    upper_limit = 0
    for row_idx in range(height):
        if np.any(binary_img[row_idx] > 0):
            upper_limit = row_idx
            break

    # Find bottom boundary
    lower_limit = height - 1
    for row_idx in range(height - 1, -1, -1):
        if np.any(binary_img[row_idx] > 0):
            lower_limit = row_idx
            break

    # Find left boundary
    left_limit = 0
    for col_idx in range(width):
        if np.any(binary_img[:, col_idx] > 0):
            left_limit = col_idx
            break

    # Find right boundary
    right_limit = width - 1
    for col_idx in range(width - 1, -1, -1):
        if np.any(binary_img[:, col_idx] > 0):
            right_limit = col_idx
            break

    return upper_limit, lower_limit, left_limit, right_limit
