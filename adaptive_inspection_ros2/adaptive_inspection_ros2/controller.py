"""Adaptive controller: drive, slow, and turn to inspect defects."""

from .config import CONFIDENCE_LOW, CONFIDENCE_HIGH

ACTION_NORMAL = "NORMAL SPEED"
ACTION_SLOW = "SLOW DOWN"
ACTION_TURN_LEFT = "TURN LEFT"
ACTION_TURN_RIGHT = "TURN RIGHT"
ACTION_NO_FRAME = "NO FRAME"


class AdaptiveController(object):
    """
    Decision table:
      - No / bad quality frame     → SLOW DOWN  (or NO FRAME if missing)
      - High defect confidence     → alternate TURN LEFT / TURN RIGHT (hold)
      - Medium defect confidence   → SLOW DOWN  (creep closer)
      - Low / no defect            → NORMAL SPEED
    """

    def __init__(self):
        self._turn_left_next = True
        self._turn_hold = 0
        self._pending_turn = ACTION_TURN_LEFT

    def decide(self, quality_result, detection_result):
        if quality_result is None or detection_result is None:
            self._turn_hold = 0
            return ACTION_NO_FRAME

        # Keep turning for a few decide() cycles so the rover actually rotates
        if self._turn_hold > 0:
            self._turn_hold -= 1
            return self._pending_turn

        if not quality_result.get("is_good", False):
            return ACTION_SLOW

        confidence = float(detection_result.get("max_confidence", 0.0))

        if confidence >= CONFIDENCE_HIGH:
            if self._turn_left_next:
                self._pending_turn = ACTION_TURN_LEFT
            else:
                self._pending_turn = ACTION_TURN_RIGHT
            self._turn_left_next = not self._turn_left_next
            self._turn_hold = 4   # hold turn for several decide cycles
            return self._pending_turn

        if confidence >= CONFIDENCE_LOW:
            return ACTION_SLOW

        return ACTION_NORMAL
