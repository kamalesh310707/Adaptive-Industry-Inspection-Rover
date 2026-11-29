"""YOLOv8 ONNX defect detector using ONNX Runtime."""

import os
import time

import cv2
import numpy as np
import onnxruntime as ort

from . import config


DEFAULT_CLASSES = [
    "crazing",
    "inclusion",
    "patches",
    "pitted_surface",
    "rolled-in_scale",
    "scratches",
]


class DefectDetector:

    def __init__(self, model_path=None):
        self.names = DEFAULT_CLASSES

        self.net = None
        self.input_name = None

        self.last_result = {
            "max_confidence": 0.0,
            "boxes": [],
            "has_defect": False,
            "inference_ms": 0.0,
        }

        self.total_inferences = 0
        self.total_inference_ms = 0.0

        if model_path is None:
            model_path = config.MODEL_PATH

        if not os.path.isabs(model_path) and not os.path.exists(model_path):
            filename = os.path.basename(model_path)
            candidates = [
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", filename),
            ]
            try:
                from ament_index_python.packages import get_package_share_directory
                candidates.append(os.path.join(
                    get_package_share_directory("adaptive_inspection_ros2"), "models", filename))
            except Exception:
                pass
            for candidate in candidates:
                if os.path.exists(candidate):
                    model_path = candidate
                    break

        self.model_path = model_path

        if not os.path.exists(self.model_path):
            raise FileNotFoundError("ONNX model not found: {}".format(self.model_path))

        # Prefer CUDA if available
        self.net = ort.InferenceSession(
            self.model_path,
            providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
        )

        self.input_name = self.net.get_inputs()[0].name

        print("[Detector] ONNX Runtime initialized")
        print("[Detector] Providers:", self.net.get_providers())
        print("[Detector] Model: {}".format(self.model_path))
        print("[Detector] Input: {}".format(self.net.get_inputs()[0].shape))
        print("[Detector] Output: {}".format(self.net.get_outputs()[0].shape))

    def detect(self, image):
        if image is None or self.net is None:
            return self.last_result

        start_time = time.time()

        original_h, original_w = image.shape[:2]
        input_size = config.MODEL_INPUT_SIZE

        scale = min(float(input_size) / original_w, float(input_size) / original_h)
        resized_w = int(round(original_w * scale))
        resized_h = int(round(original_h * scale))

        resized = cv2.resize(image, (resized_w, resized_h), interpolation=cv2.INTER_LINEAR)

        pad_x = (input_size - resized_w) // 2
        pad_y = (input_size - resized_h) // 2

        canvas = np.full((input_size, input_size, 3), 114, dtype=np.uint8)
        canvas[pad_y:pad_y + resized_h, pad_x:pad_x + resized_w] = resized

        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        tensor = rgb.astype(np.float32) / 255.0
        tensor = np.transpose(tensor, (2, 0, 1))
        tensor = np.expand_dims(tensor, axis=0)
        tensor = np.ascontiguousarray(tensor)

        outputs = self.net.run(None, {self.input_name: tensor})
        output = np.asarray(outputs[0])

        if output.ndim == 3:
            output = output[0]

        if output.ndim != 2:
            raise ValueError("Unexpected model output shape: {}".format(output.shape))

        if output.shape[0] < output.shape[1]:
            output = output.T

        if output.shape[1] != 4 + len(self.names):
            raise ValueError(
                "Expected 4 box values and 6 class scores, but received {} values.".format(output.shape[1])
            )

        boxes = []
        scores = []
        class_ids = []

        for row in output:
            cx, cy, bw, bh = row[:4]
            class_scores = row[4:]
            class_id = int(np.argmax(class_scores))
            confidence = float(class_scores[class_id])

            if not np.isfinite(confidence) or confidence < config.CONFIDENCE_LOW:
                continue

            label = self.names[class_id]
            if config.ALLOWED_CLASSES is not None and label not in config.ALLOWED_CLASSES:
                continue

            x1 = (cx - bw / 2.0 - pad_x) / scale
            y1 = (cy - bh / 2.0 - pad_y) / scale
            x2 = (cx + bw / 2.0 - pad_x) / scale
            y2 = (cy + bh / 2.0 - pad_y) / scale

            x1 = int(max(0, min(original_w - 1, x1)))
            y1 = int(max(0, min(original_h - 1, y1)))
            x2 = int(max(0, min(original_w - 1, x2)))
            y2 = int(max(0, min(original_h - 1, y2)))

            if x2 <= x1 or y2 <= y1:
                continue

            boxes.append([x1, y1, x2 - x1, y2 - y1])
            scores.append(confidence)
            class_ids.append(class_id)

        indices = cv2.dnn.NMSBoxes(boxes, scores, config.CONFIDENCE_LOW, config.IOU_THRESHOLD)

        detections = []
        if len(indices) > 0:
            for index in np.array(indices).reshape(-1):
                index = int(index)
                x, y, width, height = boxes[index]
                class_id = class_ids[index]
                detections.append({
                    "xyxy": (x, y, x + width, y + height),
                    "conf": round(scores[index], 3),
                    "label": self.names[class_id],
                })

        max_confidence = max((item["conf"] for item in detections), default=0.0)
        inference_ms = (time.time() - start_time) * 1000.0

        self.last_result = {
            "max_confidence": max_confidence,
            "boxes": detections,
            "has_defect": bool(detections),
            "inference_ms": round(inference_ms, 1),
        }

        self.total_inferences += 1
        self.total_inference_ms += inference_ms
        return self.last_result

    def get_avg_inference_ms(self):
        if self.total_inferences == 0:
            return 0.0
        return self.total_inference_ms / self.total_inferences

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    COLORS = [
        (0, 165, 255),   # crazing
        (0, 255, 0),     # inclusion
        (255, 0, 0),     # patches
        (0, 255, 255),   # pitted
        (255, 0, 255),   # rolled-in
        (255, 255, 0),   # scratches
    ]

    def draw_detections(self, image, result=None, quality=None, action=None, fps=0.0):
        """Return a copy of image with boxes, labels, coordinates and HUD."""
        if image is None:
            return None
        out = image.copy()
        result = result or self.last_result
        boxes = result.get("boxes") or []

        for det in boxes:
            x1, y1, x2, y2 = [int(v) for v in det["xyxy"]]
            label = det.get("label", "?")
            conf = det.get("conf", 0.0)
            try:
                cid = self.names.index(label)
            except ValueError:
                cid = 0
            color = self.COLORS[cid % len(self.COLORS)]

            cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
            caption = "%s %.0f%%" % (label, conf * 100)
            coord = "(%d,%d)-(%d,%d)" % (x1, y1, x2, y2)
            (tw, th), _ = cv2.getTextSize(caption, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
            cv2.rectangle(out, (x1, max(0, y1 - th - 8)), (x1 + tw + 4, y1), color, -1)
            cv2.putText(out, caption, (x1 + 2, y1 - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2, cv2.LINE_AA)
            cv2.putText(out, coord, (x1, min(out.shape[0] - 4, y2 + 16)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

        if config.DRAW_HUD:
            qscore = quality.get("score", 0) if quality else 0
            conf = result.get("max_confidence", 0.0)
            inf = result.get("inference_ms", 0.0)
            lines = [
                "FPS: %.1f  |  Inf: %.0f ms" % (fps, inf),
                "Quality: %d  |  Conf: %.2f" % (qscore, conf),
                "Action: %s" % (action or "-"),
                "Defects: %d" % len(boxes),
            ]
            y = 22
            for line in lines:
                cv2.putText(out, line, (8, y), cv2.FONT_HERSHEY_SIMPLEX,
                            0.55, (0, 0, 0), 3, cv2.LINE_AA)
                cv2.putText(out, line, (8, y), cv2.FONT_HERSHEY_SIMPLEX,
                            0.55, (0, 255, 255), 1, cv2.LINE_AA)
                y += 22
        return out
