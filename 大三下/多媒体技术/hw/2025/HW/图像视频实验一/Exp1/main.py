import numpy as np
import time
import os
import cv2
from scipy.fftpack import dct, idct

root_dir = 'Exp1/'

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


def coefficients(ratio, dct_coeff, mode):
    """
    Applies a mask to DCT coefficients to retain a specified ratio of coefficients, either globally or in 8x8 blocks.

    Parameters:
        ratio (float): The proportion of DCT coefficients to keep (between 0 and 1).
        dct_coeff (np.ndarray): 2D array of DCT coefficients.
        mode (int): Mode of operation.
            - 1: Apply mask to the entire image (global).
            - 2: Apply mask to each 8x8 block (block-wise).

    Returns:
        np.ndarray: DCT coefficients after masking, with only the specified ratio retained.

    Notes:
        - For mode 1, the top-left corner of the DCT coefficient matrix is kept.
        - For mode 2, the top-left corner of each 8x8 block is kept.
        - The mask is square, determined by sqrt(ratio) of the height and width (or block size).
    """
    if mode == 1:
        # Global
        h, w = dct_coeff.shape
        mask = np.zeros_like(dct_coeff)
        keep_h = int(h * np.sqrt(ratio))
        keep_w = int(w * np.sqrt(ratio))
        mask[:keep_h, :keep_w] = 1
        return dct_coeff * mask
    elif mode == 2:
        # Blockwise 8x8
        out = np.zeros_like(dct_coeff)
        h, w = dct_coeff.shape
        for i in range(0, h, 8):
            for j in range(0, w, 8):
                block = dct_coeff[i:i+8, j:j+8]
                mask = np.zeros((8,8))
                keep = int(8 * np.sqrt(ratio))
                mask[:keep, :keep] = 1
                out[i:i+8, j:j+8] = block * mask
        return out


def dct2d(img):
    """
    Applies a 2-dimensional Discrete Cosine Transform (DCT) to an input image.

    Parameters:
        img (ndarray): 2D input array representing the image.

    Returns:
        ndarray: 2D array of the same shape as `img`, containing the DCT coefficients.

    Notes:
        This function uses the orthonormal DCT (type-II) along both axes.
    """
    return dct(dct(img.T, norm='ortho').T, norm='ortho')


def idct2d(img):
    """
    Applies a 2-dimensional Inverse Discrete Cosine Transform (IDCT) to the input image.

    Parameters:
        img (ndarray): A 2D NumPy array representing the input image or matrix to be transformed.

    Returns:
        ndarray: The 2D array after applying the inverse DCT along both axes.

    Notes:
        This function assumes that the input is a 2D array and uses orthonormal normalization ('ortho').
        Requires `idct` from `scipy.fftpack` or `scipy.fft`.
    """
    return idct(idct(img.T, norm='ortho').T, norm='ortho')


if __name__ == "__main__":
    # Read the image and convert to grayscale
    img = cv2.imread('lena.bmp')
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    cv2.imwrite(f'{root_dir}lena_GR.bmp', gray)
    h, w = gray.shape

    # 1D-DCT on the whole image
    start_time = time.time()
    for _ in range(100):
        D1_dct = dct(gray.T, norm='ortho')
        D1_dct = dct(D1_dct.T, norm='ortho')
    elapsed_time = time.time() - start_time
    print(f'1D-DCT time: {elapsed_time:.6f} seconds')

    # 2D-DCT on the whole image
    start_time = time.time()
    for _ in range(100):
        D2_dct = dct2d(gray)
    elapsed_time = time.time() - start_time
    print(f'2D-DCT time: {elapsed_time:.6f} seconds')

    # 2D-DCT on 8x8 blocks
    D2_dct_8_8 = np.zeros_like(gray, dtype=float)
    start_time = time.time()
    for _ in range(100):
        for i in range(0, h, 8):
            for j in range(0, w, 8):
                block = gray[i:i+8, j:j+8]
                D2_dct_8_8[i:i+8, j:j+8] = dct2d(block)
    elapsed_time = time.time() - start_time
    print(f'2D-DCT on 8x8 blocks time: {elapsed_time:.6f} seconds')

    # using 1/4,1/16, 1/64 DCT coefficients
    co = [1, 1/4, 1/16, 1/64]
    for ratio in co:
        # 1D
        D1_dct_c = coefficients(ratio, D1_dct, 1)
        start_time = time.time()
        for _ in range(100):
            ID1_dct_c = idct(D1_dct_c, norm='ortho')
            ID1_dct_c = idct(ID1_dct_c.T, norm='ortho').T
        elapsed_time = time.time() - start_time
        print(f'1D-IDCT with ratio {ratio} time: {elapsed_time:.6f} seconds')

        os.makedirs(f'{root_dir}1D', exist_ok=True)
        cv2.imwrite(f'{root_dir}1D/{ratio}.bmp', np.uint8(np.clip(ID1_dct_c, 0, 255)))
        print(f'1D PSNR with ratio {ratio}:', psnr(gray, ID1_dct_c))

    for ratio in co:
        # 2D
        D2_dct_c = coefficients(ratio, D2_dct, 1)
        start_time = time.time()
        for _ in range(100):
            ID2_dct_c = idct2d(D2_dct_c)
        elapsed_time = time.time() - start_time
        print(f'2D-IDCT with ratio {ratio} time: {elapsed_time:.6f} seconds')

        os.makedirs(f'{root_dir}2D', exist_ok=True)
        cv2.imwrite(f'{root_dir}2D/{ratio}.bmp', np.uint8(np.clip(ID2_dct_c, 0, 255)))
        print(f'2D PSNR with ratio {ratio}:', psnr(gray, ID2_dct_c))

    for ratio in co:
        # 2D 8x8 block
        D2_dct_8_8_c = coefficients(ratio, D2_dct_8_8, 2)
        start_time = time.time()
        for _ in range(100):
            D2_idct_8_8_c = np.zeros_like(gray, dtype=float)
            for i in range(0, h, 8):
                for j in range(0, w, 8):
                    block = D2_dct_8_8_c[i:i+8, j:j+8]
                    D2_idct_8_8_c[i:i+8, j:j+8] = idct2d(block)
        elapsed_time = time.time() - start_time
        print(f'2D 8x8 block IDCT with ratio {ratio} time: {elapsed_time:.6f} seconds')

        os.makedirs(f'{root_dir}2D_Blockwise', exist_ok=True)
        cv2.imwrite(f'{root_dir}2D_Blockwise/{ratio}.bmp', np.uint8(np.clip(D2_idct_8_8_c, 0, 255)))
        print(f'2D 8x8 block PSNR with ratio {ratio}:', psnr(gray, D2_idct_8_8_c))
