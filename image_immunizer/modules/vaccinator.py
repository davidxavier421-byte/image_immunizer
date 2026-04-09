"""
Cyber Vaccinator Module
=======================
Embeds an invisible vaccine (perturbation + signature) into an image
using LSB (Least Significant Bit) steganography and noise injection.

Forward Pass:
  original image → add perturbation → embed signature → vaccinated image
"""

import cv2
import numpy as np
from PIL import Image
import os


# ── Secret vaccine key (used for embedding & verifying) ──────────
VACCINE_KEY = np.array([1, 0, 1, 1, 0, 1, 0, 1,
                         1, 1, 0, 0, 1, 0, 1, 1], dtype=np.uint8)

SIGNATURE_REGION_SIZE = 16   # top-left 16x16 pixel region used for signature
PERTURBATION_STRENGTH = 8    # strength of invisible noise (1–15 recommended)


def apply_vaccine(original_path: str, save_path: str) -> str:
    """
    Vaccinates an image by:
      1. Adding imperceptible Gaussian noise perturbation
      2. Embedding a secret vaccine signature in the LSB of pixel values

    Args:
        original_path : path to the original image file
        save_path     : path where vaccinated image will be saved

    Returns:
        save_path on success
    """
    # ── Load image ────────────────────────────────────────────────
    img = cv2.imread(original_path)
    if img is None:
        raise ValueError(f"Cannot read image: {original_path}")

    img = img.astype(np.int32)   # use int32 to avoid overflow

    # ── Step 1: Add imperceptible Gaussian noise perturbation ─────
    np.random.seed(42)           # fixed seed = reproducible vaccine
    noise = np.random.normal(0, PERTURBATION_STRENGTH, img.shape).astype(np.int32)
    vaccinated = np.clip(img + noise, 0, 255).astype(np.uint8)

    # ── Step 2: Embed vaccine signature in LSB ────────────────────
    # We write the VACCINE_KEY bits into the LSB of the top-left region
    h, w = vaccinated.shape[:2]
    sig_h = min(SIGNATURE_REGION_SIZE, h)
    sig_w = min(SIGNATURE_REGION_SIZE, w)

    for i in range(sig_h):
        for j in range(sig_w):
            bit_index = (i * sig_w + j) % len(VACCINE_KEY)
            bit = VACCINE_KEY[bit_index]
            # Embed bit into the LSB of the Blue channel
            vaccinated[i, j, 0] = (vaccinated[i, j, 0] & 0xFE) | bit

    # ── Step 3: Save vaccinated image ─────────────────────────────
    os.makedirs(os.path.dirname(save_path), exist_ok=True) \
        if os.path.dirname(save_path) else None
    cv2.imwrite(save_path, vaccinated)

    print(f"✅ Vaccine applied → {save_path}")
    return save_path


def get_edge_map(image_path: str, save_path: str) -> str:
    """
    Generates an edge map of the image using Canny edge detection.
    This edge map is used later in the INN forward pass.

    Args:
        image_path : path to the image
        save_path  : path to save the edge map

    Returns:
        save_path
    """
    img  = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"Cannot read image: {image_path}")

    # Apply Gaussian blur first to reduce noise
    blurred = cv2.GaussianBlur(img, (5, 5), 0)

    # Canny edge detection
    edges = cv2.Canny(blurred, threshold1=50, threshold2=150)

    cv2.imwrite(save_path, edges)
    print(f"✅ Edge map saved → {save_path}")
    return save_path


def compute_psnr(original_path: str, vaccinated_path: str) -> float:
    """
    Computes Peak Signal-to-Noise Ratio between original and vaccinated image.
    Higher PSNR = vaccine is more invisible (less distortion).
    Good PSNR for vaccination: above 35 dB.

    Args:
        original_path   : path to original image
        vaccinated_path : path to vaccinated image

    Returns:
        PSNR value in dB (float)
    """
    orig = cv2.imread(original_path).astype(np.float64)
    vacc = cv2.imread(vaccinated_path).astype(np.float64)

    if orig is None or vacc is None:
        return 0.0

    # Resize if shapes differ
    if orig.shape != vacc.shape:
        vacc = cv2.resize(vacc, (orig.shape[1], orig.shape[0]))
        vacc = vacc.astype(np.float64)

    mse = np.mean((orig - vacc) ** 2)
    if mse == 0:
        return 100.0   # identical images

    psnr = 10 * np.log10((255.0 ** 2) / mse)
    return round(float(psnr), 2)