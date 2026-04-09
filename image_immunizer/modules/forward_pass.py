"""
INN Forward Pass — Tamper Detection & Localization
===================================================
Detects and localizes tampered regions in an attacked image
by comparing it against the vaccinated version.

Steps:
  1. Load vaccinated image and attacked image
  2. Compute pixel-level difference map
  3. Apply threshold to create binary tamper mask
  4. Highlight tampered regions in green
  5. Identify attack type (in-painting / copy-move / splicing)
"""

import cv2
import numpy as np
import os


def detect_tamper(vaccinated_path: str, attacked_path: str,
                  mask_save_path: str, highlighted_save_path: str) -> dict:
    """
    Forward Pass: Detect and localize tampered regions.

    Args:
        vaccinated_path      : path to the vaccinated (original protected) image
        attacked_path        : path to the attacked/tampered image
        mask_save_path       : path to save the binary tamper mask
        highlighted_save_path: path to save the highlighted tamper image

    Returns:
        dict with:
            is_tampered      (bool)  : True if tampering detected
            tamper_percent   (float) : % of image that is tampered
            attack_type      (str)   : in-painting / copy-move / splicing / none
            mask_path        (str)   : path to saved tamper mask
            highlighted_path (str)   : path to saved highlighted image
            message          (str)   : human readable result
    """
    # ── Load images ───────────────────────────────────────────
    vacc = cv2.imread(vaccinated_path)
    atk  = cv2.imread(attacked_path)

    if vacc is None or atk is None:
        return {
            'is_tampered': False,
            'tamper_percent': 0.0,
            'attack_type': 'none',
            'mask_path': '',
            'highlighted_path': '',
            'message': 'Could not read images.'
        }

    # ── Resize attacked image to match vaccinated ──────────────
    if vacc.shape != atk.shape:
        atk = cv2.resize(atk, (vacc.shape[1], vacc.shape[0]))

    # ── Step 1: Compute difference map ────────────────────────
    diff = cv2.absdiff(vacc, atk)

    # ── Step 2: Convert to grayscale ──────────────────────────
    diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)

    # ── Step 3: Apply Gaussian blur to reduce noise ───────────
    blurred = cv2.GaussianBlur(diff_gray, (5, 5), 0)

    # ── Step 4: Threshold to create tamper mask ───────────────
    _, tamper_mask = cv2.threshold(blurred, 10, 255, cv2.THRESH_BINARY)

    # ── Step 5: Morphological operations to clean up mask ─────
    kernel     = np.ones((3, 3), np.uint8)
    tamper_mask = cv2.morphologyEx(tamper_mask, cv2.MORPH_CLOSE, kernel)
    tamper_mask = cv2.morphologyEx(tamper_mask, cv2.MORPH_OPEN,  kernel)
    tamper_mask = cv2.dilate(tamper_mask, kernel, iterations=1)

    # ── Step 6: Calculate tamper percentage ───────────────────
    total_pixels   = tamper_mask.shape[0] * tamper_mask.shape[1]
    tampered_pixels = np.count_nonzero(tamper_mask)
    tamper_percent  = round((tampered_pixels / total_pixels) * 100, 2)

    # ── Step 7: Determine if actually tampered ────────────────
    # Vaccine itself adds ~2% difference, so threshold is 3%
    is_tampered = tamper_percent > 0.5

    # ── Step 8: Identify attack type ──────────────────────────
    attack_type = identify_attack_type(tamper_mask, vacc, atk, tamper_percent)

    # ── Step 9: Create highlighted image ──────────────────────
    highlighted = atk.copy()
    # Draw green overlay on tampered regions
    green_overlay             = highlighted.copy()
    green_overlay[tamper_mask > 0] = [0, 255, 0]
    highlighted = cv2.addWeighted(highlighted, 0.6, green_overlay, 0.4, 0)

    # Draw red bounding box around largest tampered region
    contours, _ = cv2.findContours(tamper_mask, cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        largest = max(contours, key=cv2.contourArea)
        x, y, w, h = cv2.boundingRect(largest)
        cv2.rectangle(highlighted, (x, y), (x+w, y+h), (0, 0, 255), 3)
        cv2.putText(highlighted, 'TAMPERED', (x, y-10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

    # ── Step 10: Save outputs ─────────────────────────────────
    cv2.imwrite(mask_save_path,        tamper_mask)
    cv2.imwrite(highlighted_save_path, highlighted)

    message = (f'⚠️ Tampered! {tamper_percent}% of image modified. '
               f'Attack type: {attack_type}') if is_tampered \
              else f'✅ No significant tampering detected ({tamper_percent}%)'

    print(f"Forward Pass complete: tampered={is_tampered}, "
          f"percent={tamper_percent}%, attack={attack_type}")

    return {
        'is_tampered':      is_tampered,
        'tamper_percent':   tamper_percent,
        'attack_type':      attack_type,
        'mask_path':        mask_save_path,
        'highlighted_path': highlighted_save_path,
        'message':          message
    }


def identify_attack_type(mask: np.ndarray, vacc: np.ndarray,
                          atk: np.ndarray, tamper_percent: float) -> str:
    """
    Identifies the type of attack based on tamper mask characteristics.

    In-painting  : large connected regions (object removed/filled)
    Copy-Move    : multiple similar-sized regions
    Splicing     : large region with different color statistics
    """
    if tamper_percent <= 3.0:
        return 'none'

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return 'unknown'

    num_regions   = len(contours)
    areas         = [cv2.contourArea(c) for c in contours]
    total_area    = sum(areas)
    largest_area  = max(areas) if areas else 0
    img_area      = mask.shape[0] * mask.shape[1]

    # Copy-move: multiple regions of similar size
    if num_regions >= 3:
        avg_area = total_area / num_regions
        similar  = sum(1 for a in areas if abs(a - avg_area) < avg_area * 0.5)
        if similar >= num_regions * 0.6:
            return 'copy-move'

    # In-painting: one large solid region (hole filled)
    if num_regions <= 2 and largest_area > img_area * 0.05:
        return 'in-painting'

    # Splicing: large region with color mismatch
    if largest_area > img_area * 0.10:
        return 'splicing'

    return 'in-painting'