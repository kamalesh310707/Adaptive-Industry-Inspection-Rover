import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))

from adaptive_inspection_ros2.controller import AdaptiveController


def q(good):
    return {"is_good": good}


def d(conf):
    return {"max_confidence": conf}


def test_bad_quality_slows():
    assert AdaptiveController().decide(q(False), d(0.9)) == "SLOW DOWN"


def test_high_confidence_alternates_turn_and_holds():
    ctrl = AdaptiveController()
    assert ctrl.decide(q(True), d(0.9)) == "TURN LEFT"
    # Holds turn for 4 cycles
    for _ in range(4):
        assert ctrl.decide(q(True), d(0.9)) == "TURN LEFT"
    # Next high-confidence trigger alternates to TURN RIGHT
    assert ctrl.decide(q(True), d(0.9)) == "TURN RIGHT"


def test_medium_confidence_slows_down():
    assert AdaptiveController().decide(q(True), d(0.55)) == "SLOW DOWN"


def test_low_confidence_runs_normal():
    assert AdaptiveController().decide(q(True), d(0.1)) == "NORMAL SPEED"


def test_missing_frame_stops():
    assert AdaptiveController().decide(None, None) == "NO FRAME"
