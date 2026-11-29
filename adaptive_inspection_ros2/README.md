# Adaptive Inspection — ROS 2 Eloquent + Jetson Nano

This is the Jetson-Nano version of the uploaded Adaptive Visual Inspection project.

## Hardware architecture

RealSense D455 -> ROS 2 inspection node -> `/inspection/action` -> direct GPIO motor node -> L298N-style H-bridge -> 4-wheel chassis.

There is **no Arduino, no serial motor link, and no Arduino firmware** in this package.

The Nano uses physical/BOARD pins:

| Nano pin | Driver | Purpose |
|---|---|---|
| 32 | ENA | Left PWM |
| 11 | IN1 | Left direction |
| 13 | IN2 | Left direction |
| 33 | ENB | Right PWM |
| 15 | IN3 | Right direction |
| 29 | IN4 | Right direction |
| GND | GND | Common ground |

The two left motors can share the left driver channel and the two right motors can share the right channel only when the motor-driver current rating is sufficient.

## Safety

- Do not power motors from the Jetson 5V rail.
- Use a separate motor supply and common the grounds.
- Test with wheels lifted before placing the robot on the floor.
- Keep `MOTOR_ENABLED=False` while doing software-only tests.
- The motor node stops if no command is received for `COMMAND_TIMEOUT_SEC` seconds.

## Jetson Nano prerequisites

The original Jetson Nano Developer Kit uses Ubuntu 18.04 / JetPack 4.x. ROS 2 Eloquent is the native ROS 2 choice for that OS. Eloquent is end-of-life, so this package is intentionally version-pinned to that legacy environment.

Install ROS 2 Eloquent and source it:

```bash
source /opt/ros/eloquent/setup.bash
```

Install build tools:

```bash
sudo apt update
sudo apt install python3-colcon-common-extensions python3-rosdep
```

Install Jetson GPIO according to the NVIDIA Jetson.GPIO package for your JetPack image, and configure the Nano 40-pin header so pins 32 and 33 are hardware PWM.

Install RealSense Python bindings that match your JetPack/L4T image.

## Model

`models/best_defect.onnx` (YOLOv8, 416x416, 6 NEU-DET classes) is included and is found automatically
from the source tree or the installed share directory. The Nano runtime uses ONNX Runtime (`pip3 install onnxruntime`).

To re-export from a `.pt` on a PC (`pip install ultralytics`):

```bash
python3 tools/export_yolo_onnx.py --weights ../../../models/model_v2_best.pt --imgsz 416
```

## Build

```bash
mkdir -p ~/ros2_ws/src
cp -r adaptive_inspection_ros2 ~/ros2_ws/src/
cd ~/ros2_ws
source /opt/ros/eloquent/setup.bash
colcon build --symlink-install --packages-select adaptive_inspection_ros2
source install/setup.bash
```

## First motor-only test

Keep the wheels off the ground.

```bash
ros2 run adaptive_inspection_ros2 motor_driver_node
```

In another terminal:

```bash
source /opt/ros/eloquent/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 topic pub --once /inspection/action std_msgs/String "data: 'SLOW DOWN'"
ros2 topic pub --once /inspection/action std_msgs/String "data: 'NORMAL SPEED'"
ros2 topic pub --once /inspection/action std_msgs/String "data: 'STOP + CHANGE VIEW'"
```

## Automatic motor test without camera

```bash
ros2 run adaptive_inspection_ros2 motor_test_node
```

It cycles through NORMAL SPEED, SLOW DOWN, and STOP every three seconds.

## Full robot

```bash
ros2 launch adaptive_inspection_ros2 inspection.launch.py
```

The inspection node publishes:

- `NORMAL SPEED` when quality is acceptable and defect confidence is below the low threshold (`0.45`).
- `SLOW DOWN` when image quality is poor or defect confidence is medium (`0.45`–`0.79`).
- `TURN LEFT` / `TURN RIGHT` (alternating) for high defect confidence (`>= 0.80`).
- `NO FRAME` if the camera does not return a frame.

The motor node maps `NO FRAME` and `STOP` to a physical motor stop, and applies LiDAR safety overrides (`/inspection/lidar_override`) when active.

## Software-only testing

Set in `adaptive_inspection_ros2/config.py`:

```python
MOTOR_ENABLED = False
USE_WEBCAM = True
```

Then use the webcam without GPIO hardware. If Jetson.GPIO is not installed the motor node
automatically falls back to simulation mode with a warning.

## Official implementation references

ROS 2 Eloquent package structure and Python node APIs: https://docs.ros.org/en/eloquent/Tutorials/Creating-Your-First-ROS2-Package.html

NVIDIA Jetson.GPIO PWM: https://github.com/NVIDIA/jetson-gpio/blob/master/README.md

NVIDIA Jetson.GPIO Nano PWM example: https://github.com/NVIDIA/jetson-gpio/blob/master/samples/simple_pwm.py

## Live OpenCV window

When `SHOW_CV_WINDOW = True` in `config.py`, the inspection node opens an OpenCV window on the Nano desktop showing:

- Bounding boxes with class name and confidence
- Pixel coordinates `(x1,y1)-(x2,y2)` under each box
- HUD: FPS, inference ms, quality score, confidence, current action

Press `q` or `Esc` to quit the node.

## WebSocket dashboard

```bash
# started automatically by inspection.launch.py
# or alone:
ros2 run adaptive_inspection_ros2 dashboard_server
```

Open `http://<nano-ip>:5000` from any phone/laptop on the same network.

The dashboard shows:

- Live annotated camera JPEG stream (WebSocket)
- Current motor action (colour-coded)
- FPS, inference time, quality score, blur/contrast/brightness
- Table of every defect: class, confidence, full coordinates, centre point

Protocol: inspection node → `ws://host:5001/ws` (publisher); browsers subscribe on the same URL.

## Dependency clash checklist

| Package | Install how | Do NOT |
|---------|-------------|--------|
| OpenCV | `sudo apt install python3-opencv` | `pip install opencv-python` |
| numpy | system or `numpy==1.19.5` | unpinned latest |
| onnxruntime | `pip3 install onnxruntime==1.10.0` (aarch64) | random version |
| Jetson.GPIO | NVIDIA package for your JetPack | random PyPI |
| websockets | `pip3 install websockets==9.1 websocket-client==1.2.3` | — |

See `requirements-nano.txt` and `scripts/jetson_prepare.sh`.
