import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))

from adaptive_inspection_ros2 import config


def test_required_nano_pin_mapping():
    assert config.LEFT_PWM_PIN == 32
    assert config.RIGHT_PWM_PIN == 33
    assert config.LEFT_IN1_PIN == 11
    assert config.LEFT_IN2_PIN == 13
    assert config.RIGHT_IN1_PIN == 15
    assert config.RIGHT_IN2_PIN == 29
