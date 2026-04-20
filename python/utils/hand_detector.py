"""
MediaPipe-based detector for Hand Tracking using the modern Tasks API.
Perfect for strictly tracking a professor's writing hand on a blackboard/whiteboard.
"""

import os
import cv2
import urllib.request
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

class HandDetector:
    def __init__(self, confidence=0.5):
        print("[HandDetector] Initializing MediaPipe HandLandmarker Tasks API...")
        
        # The modern API requires the model asset physically available
        self.model_path = "hand_landmarker.task"
        if not os.path.exists(self.model_path):
            print(f"[HandDetector] Downloading {self.model_path} from Google...")
            url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
            try:
                urllib.request.urlretrieve(url, self.model_path)
                print("[HandDetector] Download complete!")
            except Exception as e:
                print(f"[HandDetector] Error downloading model: {e}")
                raise

        base_options = python.BaseOptions(model_asset_path=self.model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            num_hands=1,
            min_hand_detection_confidence=confidence,
            min_hand_presence_confidence=confidence,
            min_tracking_confidence=confidence
        )
        
        self.detector = vision.HandLandmarker.create_from_options(options)
        print("[HandDetector] MediaPipe Hand tracking engine loaded.")

    def detect(self, frame):
        """
        Run hand tracking on a single frame.

        Args:
            frame: BGR image (numpy array) from the webcam.

        Returns:
            dict with {name, x, y, w, h, cx, cy, confidence, scale}
            or None if no hand is detected.
        """
        # Convert to RGB and wrap into MediaPipe Image object
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        
        detection_result = self.detector.detect(mp_image)

        if not detection_result.hand_landmarks:
            return None

        # Process the primary detected hand
        hand_landmarks = detection_result.hand_landmarks[0]
        
        h, w, _ = frame.shape
        
        # Calculate bounding box encompassing the hand
        x_min, y_min = w, h
        x_max, y_max = 0, 0
        
        for lm in hand_landmarks:
            x, y = int(lm.x * w), int(lm.y * h)
            if x < x_min: x_min = x
            if y < y_min: y_min = y
            if x > x_max: x_max = x
            if y > y_max: y_max = y
            
        bw = x_max - x_min
        bh = y_max - y_min
        
        # Calculate visual center of the hand
        cx = x_min + bw // 2
        cy = y_min + bh // 2

        return {
            "name": "writing hand",
            "x": x_min,
            "y": y_min,
            "w": bw,
            "h": bh,
            "cx": cx,
            "cy": cy,
            "confidence": 0.99,  # Task API doesn't cleanly expose global confidence simply
            "scale": 1.0
        }

    def template_count(self):
        """Compatibility method."""
        return 1
