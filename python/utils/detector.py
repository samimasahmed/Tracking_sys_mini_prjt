"""
Template-based detector for satellite and weather balloon printouts.
Loads reference images and performs multi-scale template matching on each frame.
"""

import os
import cv2
import numpy as np


class TemplateDetector:
    """
    Detects objects in a video frame by matching against a set of reference
    template images. Supports multi-scale matching to handle varying distances.
    """

    # Map config string to OpenCV constant
    METHOD_MAP = {
        "TM_CCOEFF_NORMED": cv2.TM_CCOEFF_NORMED,
        "TM_CCORR_NORMED": cv2.TM_CCORR_NORMED,
        "TM_SQDIFF_NORMED": cv2.TM_SQDIFF_NORMED,
    }

    def __init__(self, template_dir, threshold=0.55, method_name="TM_CCOEFF_NORMED",
                 multi_scale=True, scale_min=0.3, scale_max=1.5, scale_steps=15):
        self.template_dir = template_dir
        self.threshold = threshold
        self.method = self.METHOD_MAP.get(method_name, cv2.TM_CCOEFF_NORMED)
        self.multi_scale = multi_scale
        self.scales = np.linspace(scale_min, scale_max, scale_steps) if multi_scale else [1.0]

        # Whether lower score = better match (only for SQDIFF methods)
        self.invert_score = method_name.startswith("TM_SQDIFF")

        self.templates = []  # List of (name, grayscale_image) tuples
        self._load_templates()

    def _load_templates(self):
        """Load all images from the template directory."""
        if not os.path.isdir(self.template_dir):
            print(f"[TemplateDetector] WARNING: Template directory not found: {self.template_dir}")
            print(f"[TemplateDetector] Create the directory and add reference images.")
            return

        valid_ext = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
        for fname in sorted(os.listdir(self.template_dir)):
            if not fname.lower().endswith(valid_ext):
                continue
            path = os.path.join(self.template_dir, fname)
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                print(f"[TemplateDetector] WARNING: Could not load {path}")
                continue
            self.templates.append((fname, img))
            print(f"[TemplateDetector] Loaded template: {fname} ({img.shape[1]}x{img.shape[0]})")

        if not self.templates:
            print("[TemplateDetector] WARNING: No templates loaded. Detection will not work.")
            print("[TemplateDetector] Add .png/.jpg images of satellites/balloons to the templates/ folder.")

    def detect(self, frame):
        """
        Run template matching on the given frame.

        Args:
            frame: BGR image (numpy array) from the webcam.

        Returns:
            best_match: dict with keys {name, x, y, w, h, cx, cy, confidence}
                        or None if no match exceeds the threshold.
        """
        if not self.templates:
            return None

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        frame_h, frame_w = gray.shape[:2]

        best = None

        for tpl_name, tpl_img in self.templates:
            for scale in self.scales:
                # Resize template
                new_w = int(tpl_img.shape[1] * scale)
                new_h = int(tpl_img.shape[0] * scale)

                # Skip if template is larger than the frame
                if new_w >= frame_w or new_h >= frame_h or new_w < 10 or new_h < 10:
                    continue

                resized = cv2.resize(tpl_img, (new_w, new_h), interpolation=cv2.INTER_AREA)

                result = cv2.matchTemplate(gray, resized, self.method)
                min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

                if self.invert_score:
                    score = 1.0 - min_val
                    loc = min_loc
                else:
                    score = max_val
                    loc = max_loc

                if score < self.threshold:
                    continue

                if best is None or score > best["confidence"]:
                    x, y = loc
                    best = {
                        "name": tpl_name,
                        "x": x,
                        "y": y,
                        "w": new_w,
                        "h": new_h,
                        "cx": x + new_w // 2,    # Center x of the bounding box
                        "cy": y + new_h // 2,    # Center y of the bounding box
                        "confidence": score,
                        "scale": scale,
                    }

        return best

    def template_count(self):
        """Return the number of loaded templates."""
        return len(self.templates)
