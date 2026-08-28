import os
import time

import cv2

import config

# Cropped faces are upscaled to at least this many pixels on the short side, so the
# saved photo is comfortably viewable rather than a tiny pixelated thumbnail (this
# matters especially when the camera is running at its low, backgrounded resolution).
MIN_DISPLAY_SIZE = 480


def save_face(frame, bbox, margin=60):
    """Crops the face (with a margin) out of the frame, upscales it to a clear,
    viewable size if needed, and saves it as a high-quality JPEG. Returns the file path."""
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = bbox
    x1 = max(0, int(x1) - margin)
    y1 = max(0, int(y1) - margin)
    x2 = min(w, int(x2) + margin)
    y2 = min(h, int(y2) + margin)
    crop = frame[y1:y2, x1:x2]

    crop_h, crop_w = crop.shape[:2]
    if crop_h > 0 and crop_w > 0:
        scale = MIN_DISPLAY_SIZE / min(crop_h, crop_w)
        if scale > 1:
            crop = cv2.resize(crop, (int(crop_w * scale), int(crop_h * scale)),
                               interpolation=cv2.INTER_CUBIC)

    filename = f"{time.strftime('%Y%m%d_%H%M%S')}.jpg"
    path = os.path.join(config.UNKNOWN_PHOTOS_DIR, filename)
    cv2.imwrite(path, crop, [cv2.IMWRITE_JPEG_QUALITY, 100])
    return path
