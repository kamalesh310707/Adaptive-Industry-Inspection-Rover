"""Central configuration — Jetson Nano stable defaults."""

# Camera
USE_WEBCAM = False
WEBCAM_INDEX = 0
WIDTH = 640
HEIGHT = 480
FPS = 15

# Detection
DETECT_EVERY_N_FRAMES = 12
PRINT_EVERY_N_FRAMES = 30
MODEL_PATH = "models/best_defect.onnx"
MODEL_INPUT_SIZE = 416
CONFIDENCE_LOW = 0.45
CONFIDENCE_HIGH = 0.80
IOU_THRESHOLD = 0.45
ALLOWED_CLASSES = None

# Quality
BLUR_THRESHOLD = 25.0
CONTRAST_THRESHOLD = 18.0
BRIGHTNESS_LOW = 30.0
BRIGHTNESS_HIGH = 220.0
QUALITY_GOOD_SCORE = 50
QUALITY_SMOOTH_ALPHA = 0.35

# Preprocess
ENABLE_PREPROCESS = False
CLAHE_CLIP_LIMIT = 2.0
CLAHE_TILE_SIZE = 8
ENABLE_DENOISE = False
DENOISE_STRENGTH = 3
ENABLE_SHARPEN = False
SHARPEN_AMOUNT = 0.5

# ROS
ACTION_TOPIC = "/inspection/action"

# Motor (digital enable mode)
MOTOR_ENABLED = True
PWM_FREQUENCY_HZ = 120
LEFT_PWM_PIN = 32
RIGHT_PWM_PIN = 33
LEFT_IN1_PIN = 11
LEFT_IN2_PIN = 13
RIGHT_IN1_PIN = 15
RIGHT_IN2_PIN = 29
NORMAL_SPEED = 25.0
SLOW_SPEED = 12.0
STOP_SPEED = 0.0
COMMAND_TIMEOUT_SEC = 3.0

# Display
SHOW_CV_WINDOW = False
CV_WINDOW_NAME = "Defect Detection — Adaptive Inspection"
DRAW_BOXES = True
DRAW_HUD = True

# Dashboard
ENABLE_DASHBOARD = True
DASHBOARD_HOST = "0.0.0.0"
DASHBOARD_HTTP_PORT = 5000
DASHBOARD_WS_PORT = 5001
DASHBOARD_JPEG_QUALITY = 35
DASHBOARD_SEND_EVERY_N = 1
DASHBOARD_MAX_WIDTH = 320

# Map bridge
MAP_SEND_INTERVAL_SEC = 1.0

# Logging
LOG_TO_FILE = False
LOG_FILENAME = "inspection_log.csv"

# --- LiDAR safety (tuned to reduce chatter / self-hits) ---
LIDAR_SAFETY_ENABLED = True
LIDAR_STOP_DISTANCE_M = 0.35          # hard stop only when really close
LIDAR_SLOW_DISTANCE_M = 0.65          # was 0.80 — less permanent slow zone
LIDAR_FRONT_ANGLE_DEG = 30.0          # narrower front cone
LIDAR_SIDE_ANGLE_DEG = 70.0
LIDAR_RANGE_MIN_M = 0.28              # ignore chassis / wheel self-hits (<28 cm)
LIDAR_MIN_VALID_BEAMS = 4
LIDAR_SMART_TURN = True
LIDAR_RECOVERY_ENABLED = False
LIDAR_RECOVERY_HOLD_SEC = 0.9
LIDAR_RECOVERY_COOLDOWN_SEC = 2.5     # do not re-enter recovery immediately
LIDAR_SCAN_TIMEOUT_SEC = 1.0
LIDAR_OVERRIDE_TOPIC = "/inspection/lidar_override"
LIDAR_OVERRIDE_TIMEOUT_SEC = 0.5
LIDAR_FAIL_SAFE = True                # STOP if scan missing
LIDAR_SIDES_AFFECT_FORWARD = False    # sides only matter when turning
