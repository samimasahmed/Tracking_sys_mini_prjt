"""
Serial communication module for sending angle commands to the ESP32 gimbal controller.
Protocol: "A<angle_degrees>\n"  e.g. "A12.5\n" or "A-7.3\n"
"""

import time
import serial


class GimbalSerial:
    """
    Manages the serial connection to the ESP32 running SimpleFOC.
    Sends target angle commands and reads back status.
    """

    def __init__(self, port, baud=115200, timeout=0.05, command_prefix="A",
                 min_interval_ms=50, enabled=True):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.command_prefix = command_prefix
        self.min_interval_s = min_interval_ms / 1000.0
        self.enabled = enabled

        self._ser = None
        self._last_send_time = 0
        self._current_angle = 0.0

        if self.enabled:
            self._connect()

    def _connect(self):
        """Open the serial port."""
        try:
            self._ser = serial.Serial(
                port=self.port,
                baudrate=self.baud,
                timeout=self.timeout,
            )
            # Give the ESP32 time to reset after serial connection
            time.sleep(2.0)
            # Flush any startup messages
            self._ser.reset_input_buffer()
            print(f"[GimbalSerial] Connected to {self.port} at {self.baud} baud")
        except serial.SerialException as e:
            print(f"[GimbalSerial] ERROR: Could not open {self.port}: {e}")
            print("[GimbalSerial] Running in offline mode (no motor control)")
            self._ser = None
            self.enabled = False

    def send_angle(self, angle_degrees):
        """
        Send an angle command to the ESP32.

        Args:
            angle_degrees: Target angle in degrees (float). 
                           Positive = rotate right, Negative = rotate left.
        Returns:
            True if command was sent, False if skipped (rate limiting or not connected).
        """
        now = time.monotonic()

        # Rate limiting
        if now - self._last_send_time < self.min_interval_s:
            return False

        self._current_angle = angle_degrees

        if not self.enabled or self._ser is None:
            return False

        try:
            cmd = f"{self.command_prefix}{angle_degrees:.2f}\n"
            self._ser.write(cmd.encode("ascii"))
            self._last_send_time = now
            return True
        except serial.SerialException as e:
            print(f"[GimbalSerial] Write error: {e}")
            return False

    def read_response(self):
        """
        Read any available response from the ESP32 (non-blocking).

        Returns:
            Response string or None if nothing available.
        """
        if not self.enabled or self._ser is None:
            return None

        try:
            if self._ser.in_waiting > 0:
                line = self._ser.readline().decode("ascii", errors="replace").strip()
                return line if line else None
        except serial.SerialException:
            pass
        return None

    def go_to_center(self):
        """Command the motor to return to 0 degrees (center position)."""
        self._current_angle = 0.0
        if self.enabled and self._ser is not None:
            try:
                cmd = f"{self.command_prefix}0.00\n"
                self._ser.write(cmd.encode("ascii"))
            except serial.SerialException:
                pass

    def get_current_angle(self):
        """Return the last commanded angle."""
        return self._current_angle

    def close(self):
        """Close the serial connection."""
        if self._ser is not None and self._ser.is_open:
            self.go_to_center()
            time.sleep(0.1)
            self._ser.close()
            print("[GimbalSerial] Serial port closed")

    def is_connected(self):
        """Return True if serial port is open."""
        return self._ser is not None and self._ser.is_open
