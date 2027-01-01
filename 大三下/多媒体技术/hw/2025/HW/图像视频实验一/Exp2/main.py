import numpy as np
import cv2
import os
from scipy.fftpack import dct, idct
import matplotlib.pyplot as plt

root_dir = 'Exp2/'

def psnr(img1, img2):
    """
    Calculates the Peak Signal-to-Noise Ratio (PSNR) between two images.

    PSNR is a common metric used to measure the quality of reconstruction of lossy compression codecs.
    The higher the PSNR, the better the quality of the reconstructed image.

    Args:
        img1 (np.ndarray): The reference image.
        img2 (np.ndarray): The reconstructed image to compare.

    Returns:
        float: The PSNR value in decibels (dB). Returns float('inf') if the images are identical.

    Raises:
        ValueError: If the input images do not have the same shape.
    """
    if img1.shape != img2.shape:
        raise ValueError("Input images must have the same shape.")
    mse = np.mean((img1.astype(np.float64) - img2.astype(np.float64)) ** 2)
    if mse == 0:
        return float('inf')
    PIXEL_MAX = 255.0
    return 20 * np.log10(PIXEL_MAX / np.sqrt(mse))


def block_process(img, func, block_size=8):
    """
    Applies a given function to non-overlapping blocks of an image.

    Parameters:
        img (np.ndarray): Input 2D image array.
        func (callable): Function to apply to each block. Should accept a 2D array and return a 2D array of the same shape.
        block_size (int, optional): Size of the square blocks. Default is 8.

    Returns:
        np.ndarray: Output image array with the same shape as the input, where each block has been processed by the given function.
    """
    h, w = img.shape
    out = np.zeros_like(img, dtype=np.float64)
    for i in range(0, h, block_size):
        for j in range(0, w, block_size):
            block = img[i:i+block_size, j:j+block_size]
            out[i:i+block_size, j:j+block_size] = func(block)
    return out


def exp_quantization(GR, Q, name):
    """
    Applies block-wise DCT-based quantization to a grayscale image and computes PSNR metrics.

    Args:
        GR (np.ndarray): Input grayscale image as a 2D NumPy array.
        Q (np.ndarray): Quantization matrix (typically 8x8) used for quantizing DCT coefficients.
        name (str): Output filename (without extension) for saving the reconstructed image as a BMP file.

    Returns:
        tuple:
            avg_psnr (float): Average PSNR computed over all 8x8 blocks between original and reconstructed blocks.
            all_psnr (float): PSNR computed over the entire image between the original and reconstructed images.

    Notes:
        - The function processes the image in non-overlapping 8x8 blocks.
        - Each block is transformed using DCT, quantized, inverse DCT is applied, and then blocks are reassembled.
        - The reconstructed image is clipped to [0, 255] and saved as a BMP file.
        - Requires `numpy`, `cv2`, and `scipy.fftpack.dct`/`idct` functions, as well as a `psnr` function.
    """
    h, w = GR.shape
    block_size = 8
    blocks_v = h // block_size
    blocks_h = w // block_size
    rec_img = np.zeros_like(GR, dtype=np.float64)
    avg_psnr = 0
    count = 0
    for i in range(blocks_v):
        for j in range(blocks_h):
            block = GR[i*block_size:(i+1)*block_size, j*block_size:(j+1)*block_size]
            dct_block = dct(dct(block.T, norm='ortho').T, norm='ortho')
            quant_block = np.round(dct_block / Q) * Q
            idct_block = idct(idct(quant_block.T, norm='ortho').T, norm='ortho')
            rec_img[i*block_size:(i+1)*block_size, j*block_size:(j+1)*block_size] = idct_block
            avg_psnr += psnr(block, idct_block)
            count += 1
    avg_psnr /= count
    rec_img = np.clip(rec_img, 0, 255)

    cv2.imwrite(f'{name}.bmp', rec_img.astype(np.uint8))
    all_psnr = psnr(GR, rec_img)
    return avg_psnr, all_psnr


def interp_and_plot(x, y1, y2, label1, label2, fig_num=1, title=''):
    """
    Plots two sets of data (with interpolation) on the same figure.

    Parameters:
        x (array-like): 1D array of x-coordinates of the data points (must be sorted in ascending order).
        y1 (array-like): 1D array of y-coordinates for the first data set.
        y2 (array-like): 1D array of y-coordinates for the second data set.
        label1 (str): Label for the first data set.
        label2 (str): Label for the second data set.
        fig_num (int): Figure number for the plot.
        title (str): Title for the plot.
    """
    xi = np.arange(x[0], x[-1]+0.01, 0.01)
    yi1 = np.interp(xi, x, y1)
    yi2 = np.interp(xi, x, y2)
    plt.figure(fig_num)
    plt.plot(xi, yi1, ':', label=label1)
    plt.plot(x, y1, 'o', markersize=4)
    plt.plot(xi, yi2, '--', label=label2)
    plt.plot(x, y2, 's', markersize=4)
    plt.xlabel('Scale Factor')
    plt.ylabel('PSNR')
    plt.title(title if title else f'{label1} & {label2}')
    plt.grid(True)
    plt.legend()
    plt.gcf().set_facecolor('w')


if __name__ == '__main__':
    # Quantization tables
    Cannon = np.array([
        [1, 1, 1, 2, 3, 6, 8, 10],
        [1, 1, 2, 3, 4, 8, 9, 8],
        [2, 2, 2, 3, 6, 8, 10, 8],
        [2, 2, 3, 4, 7, 12, 11, 9],
        [3, 3, 8, 11, 10, 16, 15, 11],
        [3, 5, 8, 10, 12, 15, 16, 13],
        [7, 10, 11, 12, 15, 17, 17, 14],
        [14, 13, 13, 15, 15, 14, 14, 14]
    ])
    Nikon = np.array([
        [2, 1, 1, 2, 3, 5, 6, 7],
        [1, 1, 2, 2, 3, 7, 7, 7],
        [2, 2, 2, 3, 5, 7, 8, 7],
        [2, 2, 3, 3, 6, 10, 10, 7],
        [2, 3, 4, 7, 8, 13, 12, 9],
        [3, 4, 7, 8, 10, 12, 14, 11],
        [6, 8, 9, 10, 12, 15, 14, 12],
        [9, 11, 11, 12, 13, 12, 12, 12]
    ])
    Q = np.array([
        [16, 11, 10, 16, 24, 40, 51, 61],
        [12, 12, 14, 19, 26, 58, 60, 55],
        [14, 13, 16, 24, 40, 57, 69, 56],
        [14, 17, 22, 29, 51, 87, 80, 62],
        [18, 22, 37, 56, 68, 109, 103, 77],
        [24, 35, 55, 64, 81, 104, 113, 92],
        [49, 64, 78, 87, 103, 121, 120, 101],
        [72, 92, 95, 98, 112, 100, 103, 99]
    ])
    testing = np.array([[1.5 ** (i + j) for j in range(8)] for i in range(8)])

    # Read the image and convert to grayscale
    img = cv2.imread('lena.bmp')
    GR = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Quantization experiment
    a_coefficients = np.arange(0.1, 2.01, 0.1)

    # test
    avgs = []
    ps = []
    os.makedirs(f'{root_dir}testing', exist_ok=True)
    for a in a_coefficients:
        avg, p = exp_quantization(GR, a * testing, f'{root_dir}testing/{a:.1f}')
        print(f'avg_psnr {avg:.6f}  all psnr {p:.6f}')
        avgs.append(avg)
        ps.append(p)
    interp_and_plot(a_coefficients, avgs, ps, 'Avg PSNR', 'PSNR', 4, 'testing')

    # Q
    avgs = []
    ps = []
    os.makedirs(f'{root_dir}Q', exist_ok=True)
    for a in a_coefficients:
        avg, p = exp_quantization(GR, a * Q, f'{root_dir}Q/{a:.1f}')
        print(f'avg_psnr {avg:.6f}  all psnr {p:.6f}')
        avgs.append(avg)
        ps.append(p)
    interp_and_plot(a_coefficients, avgs, ps, 'Avg PSNR', 'PSNR', 1, 'Q')

    # Nikon
    avgs = []
    ps = []
    os.makedirs(f'{root_dir}Nikon', exist_ok=True)
    for a in a_coefficients:
        avg, p = exp_quantization(GR, a * Nikon, f'{root_dir}Nikon/{a:.1f}')
        print(f'avg_psnr {avg:.6f}  all psnr {p:.6f}')
        avgs.append(avg)
        ps.append(p)
    interp_and_plot(a_coefficients, avgs, ps, 'Avg PSNR', 'PSNR', 2, 'Nikon')

    # Cannon
    avgs = []
    ps = []
    os.makedirs(f'{root_dir}Cannon', exist_ok=True)
    for a in a_coefficients:
        avg, p = exp_quantization(GR, a * Cannon, f'{root_dir}Cannon/{a:.1f}')
        print(f'avg_psnr {avg:.6f}  all psnr {p:.6f}')
        avgs.append(avg)
        ps.append(p)
    interp_and_plot(a_coefficients, avgs, ps, 'Avg PSNR', 'PSNR', 3, 'Cannon')

    plt.show()
