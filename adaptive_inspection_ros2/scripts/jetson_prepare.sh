#!/bin/bash
# Run once on a fresh Jetson Nano (JetPack 4.6 recommended)
set -e

echo "=== Adaptive Inspection — Jetson Nano preparation ==="

# ROS 2 Eloquent
if [ -f /opt/ros/eloquent/setup.bash ]; then
  source /opt/ros/eloquent/setup.bash
  echo "ROS 2 Eloquent: found"
else
  echo "WARNING: /opt/ros/eloquent not found. Install ROS 2 Eloquent first."
fi

sudo apt-get update
sudo apt-get install -y python3-colcon-common-extensions python3-rosdep \
  python3-pip python3-numpy libopencv-dev python3-opencv 2>/dev/null || true

echo
echo "--- Upgrade pip (Ubuntu 18.04 pip 9 cannot install aarch64 wheels) ---"
python3 -m pip install --user --upgrade "pip<22" || true
pip3 install --user "numpy==1.19.5" || true

echo
echo "--- Python runtime packages (safe list) ---"
# Prefer system OpenCV – never overwrite with pip opencv-python
python3 -c "import cv2; print('OpenCV (system):', cv2.__version__)" 2>/dev/null || \
  echo "OpenCV missing – install: sudo apt install python3-opencv"

# onnxruntime aarch64
python3 -c "import onnxruntime; print('onnxruntime:', onnxruntime.__version__)" 2>/dev/null || \
  pip3 install --user "onnxruntime==1.10.0" || \
  echo "Install onnxruntime manually for aarch64"

# WebSocket dashboard
pip3 install --user "websocket-client==1.2.3" "websockets==9.1" || true

# Jetson.GPIO
python3 -c "import Jetson.GPIO; print('Jetson.GPIO: OK')" 2>/dev/null || \
  echo "Install Jetson.GPIO from NVIDIA for your JetPack image"

echo
echo "--- Hardware PWM (required for motor pins 32/33) ---"
echo "  sudo /opt/nvidia/jetson-io/jetson-io.py"
echo "  → Configure Jetson 40-pin Header → enable PWM → save & reboot"
echo
echo "--- Build the package ---"
echo "  mkdir -p ~/ros2_ws/src"
echo "  cp -r adaptive_inspection_ros2 ~/ros2_ws/src/"
echo "  cd ~/ros2_ws && source /opt/ros/eloquent/setup.bash"
echo "  colcon build --symlink-install --packages-select adaptive_inspection_ros2"
echo "  source install/setup.bash"
echo
echo "--- Run everything ---"
echo "  ros2 launch adaptive_inspection_ros2 inspection.launch.py"
echo "  # OpenCV window appears on the Nano display"
echo "  # Browser:  http://<nano-ip>:5000"
echo "Done."
