"""
YOLO-based detector for satellite and weather balloon tracking.
Uses a pre-trained YOLOv8 model — no custom training required.
Auto-downloads the model weights on first run.
"""

from ultralytics import YOLO


class YOLODetector:
    """
    Detects objects in video frames using a pre-trained YOLOv8 model.
    Returns detections in the same dict format as TemplateDetector
    so the tracker can use either interchangeably.
    """

    def __init__(self, model_name="yolov8n.pt", confidence=0.35,
                 target_classes=None, fallback_any=True):
        """
        Args:
            model_name: YOLOv8 model file (auto-downloaded if not present).
                        Options: yolov8n.pt (fastest), yolov8s.pt, yolov8m.pt
            confidence: Minimum detection confidence (0.0 - 1.0).
            target_classes: List of COCO class names to prioritize
                            (e.g. ["airplane", "kite", "bird", "frisbee"]).
                            If None, tracks any detected object.
            fallback_any: If True, and no target_class object is found,
                          fall back to the highest-confidence detection of any class.
        """
        print(f"[YOLODetector] Loading model: {model_name}")
        self.model = YOLO(model_name)
        self.confidence = confidence
        self.target_classes = [c.lower() for c in target_classes] if target_classes else None
        self.fallback_any = fallback_any

        # Build a reverse lookup: class_id -> class_name
        self.class_names = self.model.names  # {0: 'person', 1: 'bicycle', ...}
        print(f"[YOLODetector] Model loaded — {len(self.class_names)} classes available")

        if self.target_classes:
            available = [n for n in self.class_names.values() if n.lower() in self.target_classes]
            print(f"[YOLODetector] Tracking classes: {available}")
            if not available and not self.fallback_any:
                print("[YOLODetector] WARNING: None of the target classes exist in the model!")

    def detect(self, frame):
        """
        Run YOLO inference on a single frame.

        Args:
            frame: BGR image (numpy array) from the webcam.

        Returns:
            dict with {name, x, y, w, h, cx, cy, confidence, scale}
            or None if nothing detected above the threshold.
        """
        # Run inference (verbose=False to suppress per-frame logs)
        results = self.model(frame, conf=self.confidence, verbose=False)

        if not results or len(results) == 0:
            return None

        detections = results[0].boxes
        if detections is None or len(detections) == 0:
            return None

        best_target = None   # Best match among target classes
        best_any = None      # Best match among all classes (fallback)

        for box in detections:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            cls_name = self.class_names.get(cls_id, f"class_{cls_id}")

            # Get bounding box (xyxy format)
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
            w = x2 - x1
            h = y2 - y1

            detection = {
                "name": cls_name,
                "x": x1,
                "y": y1,
                "w": w,
                "h": h,
                "cx": x1 + w // 2,
                "cy": y1 + h // 2,
                "confidence": conf,
                "scale": 1.0,  # YOLO doesn't use scale concept, keep for compatibility
            }

            # Check if this is a target class
            if self.target_classes and cls_name.lower() in self.target_classes:
                if best_target is None or conf > best_target["confidence"]:
                    best_target = detection

            # Track best overall detection (for fallback)
            if best_any is None or conf > best_any["confidence"]:
                best_any = detection

        # Return target class match first; fall back to any if enabled
        if best_target is not None:
            return best_target

        if self.fallback_any and best_any is not None:
            return best_any

        return None

    def template_count(self):
        """Compatibility method — returns number of COCO classes available."""
        return len(self.class_names)
