"""
Vaccine Validator Module
========================
Checks whether a shared image contains the vaccine signature.
If signature is missing or broken → image is tampered / unvaccinated.

Returns:
    True  → Image is VACCINATED (safe) ✅
    False → Image is NOT vaccinated or has been tampered ❌
"""

import cv2
import numpy as np


# Must match the key used in vaccinator.py
VACCINE_KEY = np.array([1, 0, 1, 1, 0, 1, 0, 1,
                         1, 1, 0, 0, 1, 0, 1, 1], dtype=np.uint8)

SIGNATURE_REGION_SIZE = 16
MATCH_THRESHOLD       = 0.75   # 75% of bits must match → vaccinated


def validate_vaccine(image_path: str) -> dict:
    """
    Validates whether an image carries the vaccine signature.

    Args:
        image_path : path to the image to check

    Returns:
        dict with keys:
            is_vaccinated (bool)   : True if signature found
            confidence    (float)  : 0.0 to 1.0 match score
            status        (str)    : 'vaccinated' | 'tampered' | 'unvaccinated'
            message       (str)    : human-readable explanation
    """
    img = cv2.imread(image_path)
    if img is None:
        return {
            'is_vaccinated': False,
            'confidence':    0.0,
            'status':        'error',
            'message':       'Cannot read image file.'
        }

    h, w = img.shape[:2]
    sig_h = min(SIGNATURE_REGION_SIZE, h)
    sig_w = min(SIGNATURE_REGION_SIZE, w)

    # ── Extract LSBs from top-left region ────────────────────────
    extracted_bits = []
    for i in range(sig_h):
        for j in range(sig_w):
            lsb = int(img[i, j, 0]) & 1   # LSB of Blue channel
            extracted_bits.append(lsb)

    # ── Compare extracted bits with VACCINE_KEY ───────────────────
    matches = 0
    total   = len(extracted_bits)

    for idx, bit in enumerate(extracted_bits):
        key_bit = int(VACCINE_KEY[idx % len(VACCINE_KEY)])
        if bit == key_bit:
            matches += 1

    confidence = matches / total if total > 0 else 0.0

    # ── Decision ──────────────────────────────────────────────────
    if confidence >= MATCH_THRESHOLD:
        return {
            'is_vaccinated': True,
            'confidence':    round(confidence, 3),
            'status':        'vaccinated',
            'message':       f'✅ Image is vaccinated. Signature match: {confidence*100:.1f}%'
        }
    elif confidence >= 0.50:
        return {
            'is_vaccinated': False,
            'confidence':    round(confidence, 3),
            'status':        'tampered',
            'message':       f'⚠️ Image appears tampered. Partial match: {confidence*100:.1f}%'
        }
    else:
        return {
            'is_vaccinated': False,
            'confidence':    round(confidence, 3),
            'status':        'unvaccinated',
            'message':       f'❌ Image is not vaccinated. Match: {confidence*100:.1f}%'
        }


def compare_images(image1_path: str, image2_path: str) -> dict:
    """
    Compares two images to check if they are visually similar.
    Used to verify that the vaccinated image looks identical to the original.

    Returns:
        dict with similarity score and verdict
    """
    img1 = cv2.imread(image1_path)
    img2 = cv2.imread(image2_path)

    if img1 is None or img2 is None:
        return {'similar': False, 'score': 0.0}

    # Resize img2 to match img1 if needed
    if img1.shape != img2.shape:
        img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))

    # Compute Mean Squared Error
    mse = np.mean((img1.astype(np.float64) - img2.astype(np.float64)) ** 2)

    # Normalize to a 0–1 similarity score
    max_mse   = 255.0 ** 2
    similarity = 1.0 - (mse / max_mse)

    return {
        'similar': similarity > 0.95,
        'score':   round(float(similarity), 4),
        'mse':     round(float(mse), 4)
    }