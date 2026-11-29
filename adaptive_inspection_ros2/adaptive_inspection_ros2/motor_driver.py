"""Digital motor driver — ENB on BOARD pin 33."""

from __future__ import print_function

import time

from . import config

try:
    import Jetson.GPIO as GPIO
except ImportError:
    GPIO = None


class DirectMotorDriver(object):
    def __init__(self):
        self.enabled = bool(getattr(config, "MOTOR_ENABLED", True))
        self.last_command_time = time.monotonic()
        self.last_action = "STOP"
        self._gpio_ok = False

        # Fixed pin map (BOARD numbering)
        self.L_ENA = int(getattr(config, "LEFT_PWM_PIN", 32))   # ENA
        self.L_IN1 = int(getattr(config, "LEFT_IN1_PIN", 11))
        self.L_IN2 = int(getattr(config, "LEFT_IN2_PIN", 13))
        self.R_ENA = 33  # ENB — forced to pin 33
        self.R_IN1 = int(getattr(config, "RIGHT_IN1_PIN", 15))  # IN3
        self.R_IN2 = int(getattr(config, "RIGHT_IN2_PIN", 29))  # IN4

        if not self.enabled:
            print("[Motor] MOTOR_ENABLED=False → simulation")
            return
        if GPIO is None:
            print("[Motor] Jetson.GPIO not found → simulation")
            self.enabled = False
            return

        try:
            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BOARD)
            for pin in (
                self.L_ENA, self.L_IN1, self.L_IN2,
                self.R_ENA, self.R_IN1, self.R_IN2,
            ):
                GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)
            self._gpio_ok = True
            self.stop(silent=True)
            print(
                "[Motor] Ready DIGITAL | "
                "L: ENA=%d IN1=%d IN2=%d | "
                "R: ENB=%d IN3=%d IN4=%d"
                % (
                    self.L_ENA, self.L_IN1, self.L_IN2,
                    self.R_ENA, self.R_IN1, self.R_IN2,
                )
            )
        except Exception as e:
            print("[Motor] GPIO init failed:", e)
            self.enabled = False

    def _out(self, pin, high):
        if not self._gpio_ok:
            return
        try:
            GPIO.output(pin, GPIO.HIGH if high else GPIO.LOW)
        except Exception as e:
            print("[Motor] GPIO error pin %s: %s" % (pin, e))

    def _side(self, ena, in1, in2, on, forward=True):
        if on:
            self._out(ena, True)
            self._out(in1, forward)
            self._out(in2, not forward)
        else:
            self._out(ena, False)
            self._out(in1, False)
            self._out(in2, False)

    def drive(self, left_on, right_on, left_forward=True, right_forward=True):
        """left_on / right_on: True/False or number > 5 means ON."""
        lon = left_on if isinstance(left_on, bool) else (float(left_on) > 5)
        ron = right_on if isinstance(right_on, bool) else (float(right_on) > 5)

        self.last_command_time = time.monotonic()
        self.last_action = "DRIVE"

        if not self.enabled:
            print("[Motor][SIM] L=%s R=%s" % (lon, ron))
            return

        self._side(self.L_ENA, self.L_IN1, self.L_IN2, lon, left_forward)
        self._side(self.R_ENA, self.R_IN1, self.R_IN2, ron, right_forward)
        print(
            "[Motor] drive L=%s R=%s | ENB pin %d -> %s"
            % (lon, ron, self.R_ENA, "HIGH" if ron else "LOW")
        )

    def apply_action(self, action):
        action = str(action or "STOP").strip().upper()
        self.last_command_time = time.monotonic()
        self.last_action = action
        print("[Motor] Action:", action)

        if action == "NORMAL SPEED":
            self.drive(True, True, True, True)
        elif action == "SLOW DOWN":
            self.drive(True, True, True, True)
        elif action == "REVERSE":
            self.drive(True, True, False, False)
        elif action == "TURN LEFT":
            # right wheels only → ENB HIGH
            self.drive(False, True, True, True)
        elif action == "TURN RIGHT":
            # left wheels only
            self.drive(True, False, True, True)
        elif action == "PIVOT LEFT":
            self.drive(True, True, False, True)
        elif action == "PIVOT RIGHT":
            self.drive(True, True, True, False)
        else:
            self.stop()

    def watchdog(self):
        timeout = float(getattr(config, "COMMAND_TIMEOUT_SEC", 3.0))
        if time.monotonic() - self.last_command_time > timeout:
            if self.last_action != "STOP":
                self.stop()

    def stop(self, silent=False):
        if self._gpio_ok:
            for pin in (
                self.L_ENA, self.L_IN1, self.L_IN2,
                self.R_ENA, self.R_IN1, self.R_IN2,
            ):
                self._out(pin, False)
        prev = self.last_action
        self.last_action = "STOP"
        if not silent and prev != "STOP":
            print("[Motor] STOP")

    def close(self):
        try:
            self.stop(silent=True)
        except Exception:
            pass
        try:
            if GPIO is not None and self._gpio_ok:
                GPIO.cleanup()
        except Exception:
            pass
        self._gpio_ok = False
