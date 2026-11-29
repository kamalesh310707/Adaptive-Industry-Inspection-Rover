import cv2
import numpy as np
from . import config


class ImagePreprocessor:
    def __init__(self):
        self.enabled = config.ENABLE_PREPROCESS
        self.denoise_strength = config.DENOISE_STRENGTH
        self.clahe_clip = config.CLAHE_CLIP_LIMIT
        self.sharpen_amount = config.SHARPEN_AMOUNT
        self.clahe = cv2.createCLAHE(
            clipLimit=self.clahe_clip,
            tileGridSize=(config.CLAHE_TILE_SIZE, config.CLAHE_TILE_SIZE),
        )

    def process(self, image):
        if image is None or not self.enabled:
            return image
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        self.clahe.setClipLimit(self.clahe_clip)
        l = self.clahe.apply(l)
        img = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)
        if config.ENABLE_SHARPEN and self.sharpen_amount > 0:
            blurred = cv2.GaussianBlur(img, (0, 0), 1.0)
            img = cv2.addWeighted(img, 1.0 + self.sharpen_amount, blurred, -self.sharpen_amount, 0)
        if config.ENABLE_DENOISE and self.denoise_strength > 0:
            img = cv2.bilateralFilter(img, 5, self.denoise_strength * 10, self.denoise_strength * 5)
        return img
