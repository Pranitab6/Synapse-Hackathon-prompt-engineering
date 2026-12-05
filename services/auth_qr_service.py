"""QR code generation and robust multi-scale decoding for account login."""

from __future__ import annotations

import io
import numpy as np
import qrcode
from PIL import Image


def generate_qr_png(qr_payload: str) -> bytes:
    """Generate a high-contrast PNG QR code with high error correction for reliable scanning."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def decode_qr_from_image_bytes(image_bytes: bytes) -> str | None:
    """Decode a QR token string from PNG/JPG bytes with quiet-zone padding and multi-scale fallback."""
    if not image_bytes:
        return None
    import cv2

    pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    arr = np.array(pil_img)
    bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 128, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)

    detector = cv2.QRCodeDetector()
    candidates = [
        bgr,
        gray,
        thresh,
        cv2.copyMakeBorder(gray, 32, 32, 32, 32, cv2.BORDER_CONSTANT, value=255),
        cv2.resize(gray, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_NEAREST),
        cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_NEAREST),
    ]
    for img_cand in candidates:
        data, _, _ = detector.detectAndDecode(img_cand)
        if data:
            return data.strip()
        if hasattr(detector, "detectAndDecodeCurved"):
            try:
                data_c, _, _ = detector.detectAndDecodeCurved(img_cand)
                if data_c:
                    return data_c.strip()
            except Exception:
                pass
    return None
