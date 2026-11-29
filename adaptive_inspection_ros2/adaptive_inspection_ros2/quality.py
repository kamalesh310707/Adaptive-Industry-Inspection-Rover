import cv2
import numpy as np
from . import config


class ImageQuality:
    def __init__(self):
        self._prev_score = None

    def measure(self, image):
        if image is None:
            return self._empty_result()
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        contrast = float(gray.std())
        brightness = float(gray.mean())

        if blur >= config.BLUR_THRESHOLD * 1.8:
            blur_pts = 40.0
        elif blur <= config.BLUR_THRESHOLD * 0.4:
            blur_pts = 0.0
        else:
            blur_pts = 40.0 * (blur - config.BLUR_THRESHOLD * 0.4) / (config.BLUR_THRESHOLD * 1.4)

        if contrast >= config.CONTRAST_THRESHOLD * 1.6:
            contrast_pts = 30.0
        elif contrast <= config.CONTRAST_THRESHOLD * 0.5:
            contrast_pts = 0.0
        else:
            contrast_pts = 30.0 * (contrast - config.CONTRAST_THRESHOLD * 0.5) / (config.CONTRAST_THRESHOLD * 1.1)

        if brightness < config.BRIGHTNESS_LOW or brightness > config.BRIGHTNESS_HIGH:
            brightness_pts = 0.0
        else:
            brightness_pts = max(0.0, 30.0 * (1.0 - abs(brightness - 128.0) / 100.0))

        raw = float(np.clip(blur_pts + contrast_pts + brightness_pts, 0, 100))
        if self._prev_score is None:
            score = raw
        else:
            a = config.QUALITY_SMOOTH_ALPHA
            score = a * raw + (1.0 - a) * self._prev_score
        self._prev_score = score
        return {
            "blur": round(blur, 1),
            "contrast": round(contrast, 1),
            "brightness": round(brightness, 1),
            "score": int(round(score)),
            "raw_score": round(raw, 1),
            "is_good": int(round(score)) >= config.QUALITY_GOOD_SCORE,
        }

    @staticmethod
    def _empty_result():
        return {"blur": 0.0, "contrast": 0.0, "brightness": 0.0, "score": 0, "raw_score": 0.0, "is_good": False}
