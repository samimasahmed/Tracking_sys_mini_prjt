"""
Configuration file for Satellite/Weather Balloon Tracker
All tunable parameters in one place.
"""

# =============================================================================
# CAMERA SETTINGS
# =============================================================================
CAMERA_INDEX = 0                # Webcam index (0 = default camera)
CAMERA_WIDTH = 1280             # Frame width in pixels
CAMERA_HEIGHT = 720             # Frame height in pixels
CAMERA_FPS = 30                 # Target FPS

# =============================================================================
# DETECTION MODE — Choose which detector to use
# =============================================================================
DETECTION_MODE = "hand"          # "hand" (mediapipe), "yolo" (pre-trained), or "template" (legacy)

# =============================================================================
# YOLO DETECTION SETTINGS (used when DETECTION_MODE = "yolo")
# =============================================================================
YOLO_MODEL = "yolov8n.pt"        # Model: yolov8n.pt (fast), yolov8s.pt (balanced), yolov8m.pt (accurate)
YOLO_CONFIDENCE = 0.35           # Minimum detection confidence (0.0 - 1.0)

# Target classes to track — these are COCO class names.
# The detector will prioritize these. Set to None to track any detected object.
YOLO_TARGET_CLASSES = [
    "person",                    # Professor / speaker
]
YOLO_FALLBACK_ANY = False        # Don't track random objects if the person is lost

# =============================================================================
# TEMPLATE MATCHING SETTINGS (used when DETECTION_MODE = "template")
# =============================================================================
TEMPLATE_DIR = "templates"      # Directory containing reference printout images
MATCH_THRESHOLD = 0.55          # Minimum confidence to consider a match (0.0 - 1.0)
MATCH_METHOD = "TM_CCOEFF_NORMED"  # OpenCV matching method

# Multi-scale matching: search at different scales to handle distance variation
MULTI_SCALE_ENABLED = True
SCALE_MIN = 0.3                 # Minimum scale factor
SCALE_MAX = 1.5                 # Maximum scale factor
SCALE_STEPS = 15                # Number of scale steps to try

# =============================================================================
# PID CONTROLLER SETTINGS (Horizontal axis - pan)
# =============================================================================
PID_KP = 0.05                   # Proportional gain (was 0.4, heavily reduced for stability)
PID_KI = 0.00                   # Integral gain
PID_KD = 0.01                   # Derivative gain
PID_OUTPUT_MIN = -45.0          # Minimum angle output (degrees)
PID_OUTPUT_MAX = 45.0           # Maximum angle output (degrees)
PID_DEADZONE = 15               # Pixel deadzone around center (no correction if within)
PID_INTEGRAL_WINDUP = 100.0     # Max integral accumulation to prevent windup

# =============================================================================
# SERIAL / ESP32 COMMUNICATION
# =============================================================================
SERIAL_PORT = "/dev/ttyUSB0"     # Serial port (/dev/ttyUSB0 on Linux, COM3 on Windows)
SERIAL_BAUD = 115200            # Baud rate (must match ESP32)
SERIAL_TIMEOUT = 0.05           # Read timeout in seconds
SERIAL_ENABLED = True           # Set False to run without ESP32 connected (debug mode)

# Command format sent to ESP32: "A<angle>\n" e.g. "A12.5\n" or "A-7.3\n"
COMMAND_PREFIX = "A"
COMMAND_INTERVAL_MS = 50        # Minimum ms between serial commands (rate limiting)

# =============================================================================
# TRACKING BEHAVIOR
# =============================================================================
LOST_TARGET_TIMEOUT_S = 3.0     # Seconds without detection before target is "lost"
RETURN_TO_CENTER_ON_LOST = True  # Return motor to 0 degrees when target is lost
SMOOTHING_FACTOR = 0.3          # Exponential smoothing for angle output (0=no smoothing, 1=full)

# =============================================================================
# DISPLAY / DEBUG & ZOOM
# =============================================================================
# Auto-Zoom
ZOOM_ENABLED = True             # Automatically crop and zoom into the tracked target
ZOOM_FACTOR = 1.5               # Fixed digital zoom factor (1.5x exactly)
ZOOM_SMOOTHING = 0.05           # Low-pass filter for smooth camera gliding (lower = smoother)

SHOW_VIDEO = True               # Show live video feed with overlays
SHOW_FPS = True                 # Show FPS counter on video
DRAW_BOUNDING_BOX = True        # Draw rectangle around detected object
DRAW_CROSSHAIR = True           # Draw center crosshair on frame
DRAW_ERROR_ARROW = True         # Draw arrow showing tracking error
DEBUG_LOG = True                # Print detailed debug info to console (press 'd' to toggle)

# Window name
WINDOW_NAME = "Satellite Tracker"

# =============================================================================
# DASHBOARD SETTINGS
# =============================================================================
DASHBOARD_HOST = "0.0.0.0"      # Dashboard host (0.0.0.0 = accessible on network)
DASHBOARD_PORT = 5000           # Dashboard web server port
