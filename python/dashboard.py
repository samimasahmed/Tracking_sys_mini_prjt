"""
Satellite Tracker — Web Dashboard
==================================
Flask-based dashboard for monitoring and controlling the ESP32 FOC gimbal.

Features:
  - Live ESP32 serial output viewer
  - Motor angle control (send commands, center)
  - System status (connection, config)
  - Works in offline mode without ESP32

Usage:
    python dashboard.py
"""

import sys
import time
import threading
from collections import deque

from flask import Flask, render_template, jsonify, request

import config
from utils import GimbalSerial

# ---------------------------------------------------------------------------
# App & state
# ---------------------------------------------------------------------------
app = Flask(__name__)

# Serial log buffer (thread-safe via deque)
serial_log = deque(maxlen=200)
gimbal = None
gimbal_lock = threading.Lock()
reader_thread = None
reader_running = False


def _serial_reader():
    """Background thread that continuously reads from the ESP32."""
    global reader_running
    while reader_running:
        with gimbal_lock:
            if gimbal is None or not gimbal.is_connected():
                time.sleep(0.2)
                continue
            resp = gimbal.read_response()
        if resp:
            serial_log.append({
                "time": time.strftime("%H:%M:%S"),
                "msg": resp,
            })
        time.sleep(0.05)


def _start_reader():
    global reader_thread, reader_running
    if reader_thread and reader_thread.is_alive():
        return
    reader_running = True
    reader_thread = threading.Thread(target=_serial_reader, daemon=True)
    reader_thread.start()


# ---------------------------------------------------------------------------
# Routes — pages
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("dashboard.html")


# ---------------------------------------------------------------------------
# Routes — API
# ---------------------------------------------------------------------------
@app.route("/api/status")
def api_status():
    with gimbal_lock:
        connected = gimbal is not None and gimbal.is_connected()
        angle = gimbal.get_current_angle() if gimbal else 0.0
    return jsonify({
        "connected": connected,
        "current_angle": round(angle, 2),
        "serial_port": config.SERIAL_PORT,
        "serial_baud": config.SERIAL_BAUD,
        "serial_enabled": config.SERIAL_ENABLED,
        "pid": {
            "kp": config.PID_KP,
            "ki": config.PID_KI,
            "kd": config.PID_KD,
            "deadzone": config.PID_DEADZONE,
        },
        "match_threshold": config.MATCH_THRESHOLD,
    })


@app.route("/api/connect", methods=["POST"])
def api_connect():
    global gimbal
    data = request.get_json(silent=True) or {}
    port = data.get("port", config.SERIAL_PORT)
    baud = data.get("baud", config.SERIAL_BAUD)

    with gimbal_lock:
        # Close existing
        if gimbal is not None:
            try:
                gimbal.close()
            except Exception:
                pass

        config.SERIAL_PORT = port
        config.SERIAL_BAUD = baud
        config.SERIAL_ENABLED = True

        gimbal = GimbalSerial(
            port=port,
            baud=baud,
            timeout=config.SERIAL_TIMEOUT,
            command_prefix=config.COMMAND_PREFIX,
            min_interval_ms=config.COMMAND_INTERVAL_MS,
            enabled=True,
        )
        connected = gimbal.is_connected()

    if connected:
        serial_log.append({"time": time.strftime("%H:%M:%S"), "msg": f"Connected to {port}"})
        _start_reader()
    else:
        serial_log.append({"time": time.strftime("%H:%M:%S"), "msg": f"Failed to connect to {port}"})

    return jsonify({"connected": connected, "port": port})


@app.route("/api/disconnect", methods=["POST"])
def api_disconnect():
    global gimbal
    with gimbal_lock:
        if gimbal is not None:
            try:
                gimbal.close()
            except Exception:
                pass
            gimbal = None
        config.SERIAL_ENABLED = False
    serial_log.append({"time": time.strftime("%H:%M:%S"), "msg": "Disconnected"})
    return jsonify({"connected": False})


@app.route("/api/send-angle", methods=["POST"])
def api_send_angle():
    data = request.get_json(silent=True) or {}
    angle = float(data.get("angle", 0))
    angle = max(-90.0, min(90.0, angle))

    with gimbal_lock:
        if gimbal is not None:
            sent = gimbal.send_angle(angle)
        else:
            sent = False

    serial_log.append({
        "time": time.strftime("%H:%M:%S"),
        "msg": f">> A{angle:.2f}" + (" (sent)" if sent else " (offline)"),
    })

    return jsonify({"sent": sent, "angle": angle})


@app.route("/api/center", methods=["POST"])
def api_center():
    with gimbal_lock:
        if gimbal is not None:
            gimbal.go_to_center()
    serial_log.append({
        "time": time.strftime("%H:%M:%S"),
        "msg": ">> A0.00 (center)",
    })
    return jsonify({"ok": True})


@app.route("/api/serial-log")
def api_serial_log():
    since = int(request.args.get("since", 0))
    entries = list(serial_log)
    # Return entries newer than `since` index
    if since < len(entries):
        new_entries = entries[since:]
    else:
        new_entries = []
    return jsonify({"entries": new_entries, "total": len(entries)})


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("  SATELLITE TRACKER — WEB DASHBOARD")
    print(f"  http://localhost:{config.DASHBOARD_PORT}")
    print("=" * 60)

    # Start with offline gimbal so we have the object
    gimbal = GimbalSerial(
        port=config.SERIAL_PORT,
        baud=config.SERIAL_BAUD,
        timeout=config.SERIAL_TIMEOUT,
        command_prefix=config.COMMAND_PREFIX,
        min_interval_ms=config.COMMAND_INTERVAL_MS,
        enabled=config.SERIAL_ENABLED,
    )
    if gimbal.is_connected():
        _start_reader()

    serial_log.append({
        "time": time.strftime("%H:%M:%S"),
        "msg": "Dashboard started"
        + (" — ESP32 connected" if gimbal.is_connected() else " — offline mode"),
    })

    app.run(
        host=config.DASHBOARD_HOST,
        port=config.DASHBOARD_PORT,
        debug=False,
    )
