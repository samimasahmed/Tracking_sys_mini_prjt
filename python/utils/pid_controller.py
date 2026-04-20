"""
PID Controller for single-axis gimbal tracking.
Calculates the correction angle to keep the detected object centered in frame.
"""

import time


class PIDController:
    """
    Discrete PID controller with anti-windup and deadzone support.
    
    Input:  pixel error (object offset from frame center)
    Output: angle correction in degrees to send to the gimbal motor
    """

    def __init__(self, kp, ki, kd, output_min, output_max, deadzone=0, integral_limit=100.0):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.output_min = output_min
        self.output_max = output_max
        self.deadzone = deadzone
        self.integral_limit = integral_limit

        # Internal state
        self._integral = 0.0
        self._prev_error = 0.0
        self._prev_time = None

    def reset(self):
        """Reset the PID controller state."""
        self._integral = 0.0
        self._prev_error = 0.0
        self._prev_time = None

    def update(self, error):
        """
        Compute PID output given the current error.
        
        Args:
            error: Pixel offset from center (positive = object is right of center)
            
        Returns:
            Angle correction in degrees, clamped to [output_min, output_max].
            Returns 0.0 if error is within the deadzone.
        """
        now = time.monotonic()

        # First call — initialize time, no derivative yet
        if self._prev_time is None:
            self._prev_time = now
            self._prev_error = error
            return 0.0

        dt = now - self._prev_time
        if dt <= 0:
            return 0.0

        # Deadzone: ignore small errors to prevent jitter
        if abs(error) < self.deadzone:
            self._prev_time = now
            # Slowly decay integral in deadzone to avoid drift
            self._integral *= 0.95
            return 0.0

        # --- Proportional term ---
        p_term = self.kp * error

        # --- Integral term with anti-windup ---
        self._integral += error * dt
        self._integral = max(-self.integral_limit, min(self.integral_limit, self._integral))
        i_term = self.ki * self._integral

        # --- Derivative term (on error, not on measurement) ---
        derivative = (error - self._prev_error) / dt
        d_term = self.kd * derivative

        # --- Sum and clamp ---
        output = p_term + i_term + d_term
        output = max(self.output_min, min(self.output_max, output))

        # Save state
        self._prev_error = error
        self._prev_time = now

        return output

    def get_state_str(self):
        """Return a human-readable string of the PID internal state (for debug overlay)."""
        return (
            f"P={self.kp * self._prev_error:+.2f}  "
            f"I={self.ki * self._integral:+.2f}  "
            f"D={self.kd:.2f}  "
            f"err={self._prev_error:+.1f}px"
        )
