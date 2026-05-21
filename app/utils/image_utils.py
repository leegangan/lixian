import cv2
import numpy as np
from PIL import Image


def preprocess(image_path: str) -> str:
    """Preprocess image for OCR: grayscale, denoise, binarize. Returns path to processed image."""
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Cannot read image: {image_path}")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=10)
    _, binary = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    out_path = image_path.rsplit(".", 1)[0] + "_processed.png"
    cv2.imwrite(out_path, binary)
    return out_path


def deskew(image_path: str) -> str:
    """Correct skew angle of the image."""
    img = cv2.imread(image_path, 0)
    if img is None:
        return image_path

    coords = np.column_stack(np.where(img < 128))
    if len(coords) < 100:
        return image_path

    angle = cv2.minAreaRect(coords)[-1]
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle
    if abs(angle) < 0.5:
        return image_path

    h, w = img.shape[:2]
    center = (w // 2, h // 2)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(img, matrix, (w, h), borderMode=cv2.BORDER_REPLICATE)

    out_path = image_path.rsplit(".", 1)[0] + "_deskewed.png"
    cv2.imwrite(out_path, rotated)
    return out_path
