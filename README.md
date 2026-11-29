# Adaptive Industry Inspection Rover

[![ROS 2 Eloquent](https://img.shields.io/badge/ROS%202-Eloquent-blue.svg)](https://docs.ros.org/en/eloquent/)
[![Platform](https://img.shields.io/badge/Platform-NVIDIA%20Jetson%20Nano-76B900.svg)](https://developer.nvidia.com/embedded/jetson-nano-developer-kit)
[![Model](https://img.shields.io/badge/Model-YOLOv8%20ONNX-00ADD8.svg)](adaptive_inspection_ros2/models/README.txt)
[![CI](https://github.com/kamalesh310707/Adaptive-Industry-Inspection-Rover/actions/workflows/ci.yml/badge.svg)](https://github.com/kamalesh310707/Adaptive-Industry-Inspection-Rover/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An autonomous mobile surface-inspection rover built on **ROS 2 Eloquent** and **NVIDIA Jetson Nano**. It combines **real-time YOLOv8 ONNX defect detection**, an **image-quality-gated adaptive motor controller**, **RPLiDAR obstacle safety with hysteresis**, **encoder-free 2D SLAM mapping (`slam_toolbox`)**, and a **live WebSocket telemetry dashboard**.

---

## Key Features

- **Real-Time Image Quality Gate (`quality.py`)**  
  Evaluates Laplacian sharpness, grayscale contrast, and brightness with EMA smoothing (`alpha=0.35`) before inference, automatically slowing the rover when motion blur or poor lighting occurs.
- **Edge YOLOv8 ONNX Defect Detection (`detector.py`)**  
  Runs `models/best_defect.onnx` (416×416, 6 NEU-DET surface defect classes) via ONNX Runtime (`CUDAExecutionProvider` with CPU fallback), throttled every 12th frame to sustain real-time edge performance.
- **Closed-Loop Adaptive Controller (`controller.py`)**  
  Modulates rover behavior dynamically:
  - `NORMAL SPEED` — clear frame & confidence `< 0.45`
  - `SLOW DOWN` — poor image quality (`score < 50`) or medium defect confidence (`0.45–0.79`)
  - `TURN LEFT` / `TURN RIGHT` — high defect confidence (`>= 0.80`), alternating with a 4-cycle hold to inspect from another angle
  - `NO FRAME` — immediate motor stop if the camera stream stalls
- **LiDAR Safety Override (`lidar_safety_node.py`)**  
  Monitors `/scan` across Front (`±30°`) and Side (`±30°–70°`) sectors, ignoring chassis self-hits (`< 0.28 m`):
  - Hard stop at `< 0.35 m` (with optional smart recovery turn/reverse)
  - Hysteresis slow zone (`< 0.65 m` enter, `> 0.77 m` exit)
  - Fail-safe stop if `/scan` times out (`> 1.0 s`)
- **Encoder-Free Laser Odometry & 2D SLAM (`laser_odom.py`, `slam_toolbox`)**  
  Estimates `/odom` and `odom → base_link` directly from consecutive LiDAR scans, feeding `slam_toolbox` to build a live `/map` occupancy grid with geo-tagged defect pins (`/inspection/defect_map`).
- **Live WebSocket Dashboard (`dashboard_server.py`)**  
  Zero-install web UI on port `5000` (WebSocket stream on `5001`) displaying the annotated camera feed, color-coded motor action, FPS/inference latency, quality metrics, defect coordinate table, and live 2D SLAM map.

---

## System Architecture

```mermaid
flowchart LR
    CAM["Intel RealSense D455<br/>(640x480 @ 15 FPS)"] --> INSP["inspection_node<br/>(Quality + YOLOv8 ONNX)"]
    LIDAR["RPLiDAR (/scan)"] --> ODOM["laser_odom<br/>(/odom + TF)"]
    LIDAR --> SAFE["lidar_safety_node"]
    LIDAR --> SLAM["slam_toolbox<br/>(/map)"]
    ODOM --> SLAM
    INSP -->|"/inspection/action"| SAFE
    INSP -->|"/inspection/action"| MOT["motor_driver_node<br/>(GPIO PWM -> L298N)"]
    SAFE -->|"/inspection/lidar_override"| MOT
    INSP -->|"/inspection/defect_map"| BRIDGE["map_dashboard_bridge"]
    SLAM -->|"/map"| BRIDGE
    INSP -->|"WS :5001"| DASH["dashboard_server<br/>(HTTP :5000)"]
    BRIDGE -->|"WS :5001"| DASH
```

---

## Hardware & Jetson Nano GPIO Wiring

Direct **40-pin Jetson.GPIO (BOARD numbering)** to an L298N-style dual H-bridge — **no Arduino or serial bridge required**:

| Jetson Nano Pin (BOARD) | L298N Pin | Function |
|---|---|---|
| **32** | `ENA` | Left motor PWM / Enable |
| **11** | `IN1` | Left direction A |
| **13** | `IN2` | Left direction B |
| **33** | `ENB` | Right motor PWM / Enable |
| **15** | `IN3` | Right direction A |
| **29** | `IN4` | Right direction B |
| **GND** | `GND` | Common ground with motor supply |

> **Safety:** Power motors from a dedicated battery pack (never the Jetson 5V rail), common the grounds, and test with wheels elevated before floor trials.

---

## Model & Dataset

- **Model:** Ultralytics **YOLOv8** exported to ONNX (`adaptive_inspection_ros2/models/best_defect.onnx`, `imgsz=416`, `opset=12`, MIT License). Original PyTorch weights are included at `adaptive_inspection_ros2/models/best.pt`.
- **Dataset:** **NEU-DET** (Northeastern University Steel Surface Defect Dataset) — **1,800 images** and **1,800 XML annotations** across 6 balanced classes (300 images each):
  - `crazing` • `inclusion` • `patches` • `pitted_surface` • `rolled-in_scale` • `scratches`

---

## Quick Start

### 1. Build the ROS 2 Workspace (Jetson Nano / Ubuntu 18.04 + ROS 2 Eloquent)

```bash
source /opt/ros/eloquent/setup.bash
mkdir -p ~/ros2_ws/src
cp -r adaptive_inspection_ros2 rplidar_ros ~/ros2_ws/src/
cd ~/ros2_ws
colcon build --symlink-install
source install/setup.bash
```

### 2. Launch the Full Inspection System

```bash
ros2 launch adaptive_inspection_ros2 full_system.launch.py
```

Staged startup order: LiDAR + odometry + dashboard (`t=0s`) → camera + inspection (`t=8s`) → LiDAR safety (`t=10s`) → motors (`t=20s`) → `slam_toolbox` + map bridge (`t=25s`).

Open the live dashboard from any browser on the same network:

```text
http://<jetson-ip>:5000
```

### 3. Software-Only Testing (Webcam / No Hardware)

In `adaptive_inspection_ros2/adaptive_inspection_ros2/config.py`, set:

```python
MOTOR_ENABLED = False
USE_WEBCAM = True
```

### 4. Run Unit Tests

```bash
pytest adaptive_inspection_ros2/tests
```

---

## Repository Structure

```text
Adaptive-Industry-Inspection-Rover/
├── .github/workflows/ci.yml              # Automated pytest CI
├── adaptive_inspection_ros2/             # Core ROS 2 Python package (v1.3.0)
│   ├── adaptive_inspection_ros2/         # Nodes: inspection, motor, lidar_safety, laser_odom, dashboard
│   ├── launch/                           # full_system, full_mapping, inspection, motor_only, slam_mapping
│   ├── models/                           # best.pt & best_defect.onnx (YOLOv8 NEU-DET)
│   ├── scripts/                          # jetson_prepare.sh
│   ├── tests/                            # Unit tests (controller, quality, motor pin mapping)
│   └── tools/                            # export_yolo_onnx.py
├── rplidar_ros/                          # RPLiDAR ROS 2 driver package
├── Adaptive_Visual_Inspection_Robot.pptx # Project presentation deck
├── NEU-DET.zip                           # NEU-DET surface defect dataset archive
├── LICENSE                               # MIT License
└── README.md
```

---

## License

This project is released under the [MIT License](LICENSE).
