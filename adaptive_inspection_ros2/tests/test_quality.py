import sys
from pathlib import Path
import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

sys.path.insert(0, str(Path(__file__).parents[1]))

from adaptive_inspection_ros2.quality import ImageQuality


def test_empty_frame_returns_zero_quality():
    res = ImageQuality().measure(None)
    assert res["score"] == 0
    assert res["is_good"] is False


def test_sharp_high_contrast_frame_passes_quality_gate():
    # Checkerboard pattern has high Laplacian variance, contrast, and mid brightness
    img = np.zeros((120, 120, 3), dtype=np.uint8)
    img[::2, ::2] = 220
    img[1::2, 1::2] = 220
    res = ImageQuality().measure(img)
    assert res["score"] >= 50
    assert res["is_good"] is True


def test_flat_dark_frame_fails_quality_gate():
    img = np.full((120, 120, 3), 10, dtype=np.uint8)
    res = ImageQuality().measure(img)
    assert res["score"] < 50
    assert res["is_good"] is False
