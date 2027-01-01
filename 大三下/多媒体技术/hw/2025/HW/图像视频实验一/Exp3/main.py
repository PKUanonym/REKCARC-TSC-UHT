import cv2
from tqdm import tqdm
import numpy as np
from scipy.fftpack import dct
import matplotlib.pyplot as plt

root_dir = 'Exp3/'
block_size = 16
max_frames = 100  # Limit the number of frames to process

def get_block(img, x, y, block_size=16):
    """
    Extracts a square block of pixels from the given image starting at (x, y) coordinates.

    Parameters:
        img (numpy.ndarray): The input image array.
        x (int): The x-coordinate (column index) of the top-left corner of the block.
        y (int): The y-coordinate (row index) of the top-left corner of the block.
        block_size (int, optional): The size of the square block to extract. Defaults to 16.

    Returns:
        numpy.ndarray: The extracted block of the image as a subarray.
    """
    return img[y:y+block_size, x:x+block_size]


def block_matching_pixel(ref_block, search_img, search_range=16):
    """
    Performs block matching to find the best matching block in a search image for a given reference block using MSE.

    Args:
        ref_block (np.ndarray): The reference block (2D array) to match.
        search_img (np.ndarray): The image in which to search for the best matching block.
        search_range (int, optional): The range of pixels to search around the reference position. Defaults to 8.

    Returns:
        tuple: A tuple containing:
            - mv (tuple): The motion vector (dx, dy) indicating the offset from the reference position to the best match.
            - min_mse (float): The minimum MSE value found.
            - best_pos (tuple): The (x, y) position of the top-left corner of the best matching block in the search image.

    Note:
        This function assumes that the variables `ref_x` and `ref_y` (the top-left coordinates of the reference block in the search image)
        and the function `get_block` are defined elsewhere in the code.
    """
    h, w = search_img.shape
    block_size = ref_block.shape[0]
    min_mse = float('inf')
    mv = (0, 0)
    best_pos = (0, 0)
    for dy in range(-search_range, search_range+1):
        for dx in range(-search_range, search_range+1):
            y = ref_y + dy
            x = ref_x + dx
            if y < 0 or x < 0 or y+block_size > h or x+block_size > w:
                continue
            block = get_block(search_img, x, y, block_size)
            mse = np.mean((ref_block - block) ** 2)
            if mse < min_mse:
                min_mse = mse
                mv = (dx, dy)
                best_pos = (x, y)
    return mv, min_mse, best_pos


def block_matching_dct(ref_block, search_img, search_range=16):
    """
    Performs block matching using DCT coefficients as the similarity metric.

    This function searches for the best matching block within a specified search range in the search image,
    comparing the DCT coefficients of the reference block and candidate blocks. The match is determined by
    minimizing the mean squared error (MSE) between the DCT coefficients.

    Args:
        ref_block (np.ndarray): The reference block (2D array) to be matched.
        search_img (np.ndarray): The image (2D array) in which to search for the matching block.
        search_range (int, optional): The range (in pixels) to search around the reference block position. Default is 8.

    Returns:
        mv (tuple): The motion vector (dx, dy) indicating the displacement from the reference position to the best match.
        min_mse (float): The minimum mean squared error between the DCT coefficients of the reference and matched blocks.
        best_pos (tuple): The (x, y) coordinates of the top-left corner of the best matching block in the search image.

    Note:
        This function assumes the existence of `ref_x` and `ref_y` variables indicating the top-left corner of the reference block,
        and a `get_block` function to extract blocks from the image.
    """
    h, w = search_img.shape
    block_size = ref_block.shape[0]
    ref_dct = dct(dct(ref_block.T, norm='ortho').T, norm='ortho')
    min_mse = float('inf')
    mv = (0, 0)
    best_pos = (0, 0)
    for dy in range(-search_range, search_range+1):
        for dx in range(-search_range, search_range+1):
            y = ref_y + dy
            x = ref_x + dx
            if y < 0 or x < 0 or y+block_size > h or x+block_size > w:
                continue
            block = get_block(search_img, x, y, block_size)
            block_dct = dct(dct(block.T, norm='ortho').T, norm='ortho')
            mse = np.mean((ref_dct - block_dct) ** 2)
            if mse < min_mse:
                min_mse = mse
                mv = (dx, dy)
                best_pos = (x, y)
    return mv, min_mse, best_pos


if __name__ == '__main__':
    # Read the video file
    cap = cv2.VideoCapture('cars.avi')
    if not cap.isOpened():
        print("Error: Could not open video.")
        exit()

    # Get video properties
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"FPS: {fps}, Total Frames: {total_frames}, Resolution: {int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}")

    # Let user choose the starting frame number
    start_frame = int(input(f"Enter the starting frame number (0 ~ {total_frames-1}): "))
    if start_frame < 0 or start_frame >= total_frames:
        print("Invalid frame number.")
        exit()
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    # Read the selected starting frame and convert to grayscale
    ret, first_frame = cap.read()
    if not ret:
        print("Error: Could not read the selected starting frame.")
        exit()
    gray0 = cv2.cvtColor(first_frame, cv2.COLOR_BGR2GRAY)

    # Locate the reference block in the first frame
    roi = cv2.selectROI("Select Reference Block", first_frame, fromCenter=False, showCrosshair=True)
    cv2.destroyWindow("Select Reference Block")
    ref_x, ref_y, block_size_w, block_size_h = map(int, roi)
    ref_block = get_block(gray0, ref_x, ref_y, block_size)

    # Save the selected region as an image
    selected_region = first_frame[ref_y:ref_y+block_size, ref_x:ref_x+block_size]
    cv2.imwrite("selected_region.png", selected_region)

    frame_idx = 0
    pixel_mvs, dct_mvs = [], []
    pixel_mses, dct_mses = [], []

    # Process frames
    with tqdm(total=min(total_frames-1, max_frames), desc="Processing frames") as pbar:
        while frame_idx < max_frames:
            ret, frame = cap.read()
            if not ret:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            # Pixel domain block matching
            mv_p, mse_p, _ = block_matching_pixel(ref_block, gray)
            pixel_mvs.append(mv_p)
            pixel_mses.append(mse_p)
            # Compression domain block matching using DCT
            mv_d, mse_d, _ = block_matching_dct(ref_block, gray)
            dct_mvs.append(mv_d)
            dct_mses.append(mse_d)
            frame_idx += 1
            pbar.update(1)

    cap.release()

    # Plot motion vectors and MSEs
    frames = np.arange(1, frame_idx+1)
    pixel_mv_norm = [np.linalg.norm(mv) for mv in pixel_mvs]
    dct_mv_norm = [np.linalg.norm(mv) for mv in dct_mvs]

    plt.figure()
    plt.plot(frames, pixel_mv_norm, label='Pixel Domain MV')
    plt.plot(frames, dct_mv_norm, label='DCT Domain MV')
    plt.xlabel('Frame')
    plt.ylabel('Motion Vector Magnitude')
    plt.legend()
    plt.title('Motion Vector vs Frame')
    plt.show()

    plt.figure()
    plt.plot(frames, pixel_mses, label='Pixel Domain MSE')
    plt.plot(frames, dct_mses, label='DCT Domain MSE')
    plt.xlabel('Frame')
    plt.ylabel('Prediction Error (MSE)')
    plt.legend()
    plt.title('Prediction Error vs Frame')
    plt.show()
