#!/usr/bin/env python3
"""
Color Counter — Conveyor Belt Color Recognition + Serial Output
Based on robot_centroid_jh.py from JhonnNinaja/Python-OpenCV-Color-Tracking

Detects ORANGE / YELLOW / BLUE / PINK objects via webcam,
sends single-char commands over serial to MCU (RA4M2).

Usage:
    python color_counter.py --port COM3          # Windows
    python color_counter.py --port /dev/ttyACM0  # Linux

Controls:
    q / Esc     — quit
    1/2/3/4     — select colour to tune (ORN/YEL/BLU/PNK)
    s           — save current HSV ranges to hsv_presets.txt
    l           — load HSV ranges from hsv_presets.txt
"""

from __future__ import print_function
import cv2 as cv
import argparse
import serial
import serial.tools.list_ports
import time
import sys
import os

# =============================================================================
#  HSV presets  (tune with trackbars + press 's' to save)
# =============================================================================
# fmt: off
HSV = {
    "ORN_L":  [  5, 130, 130],  "ORN_H":  [ 20, 255, 255],
    "YEL_L":  [ 22, 130, 130],  "YEL_H":  [ 35, 255, 255],
    "BLU_L":  [ 95,  80,  80],  "BLU_H":  [125, 255, 255],
    "PNK_L":  [150,  60, 100],  "PNK_H":  [170, 255, 255],
}
# fmt: on

PRESET_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hsv_presets.txt")

ACTIVE_COLOR = 0  # 0=ORN, 1=YEL, 2=BLU, 3=PNK
COLOR_NAMES = ["ORN", "YEL", "BLU", "PNK"]
COLOR_CODES = ["O", "Y", "B", "P"]  # sent over serial
COLOR_BGR   = [(0, 140, 255), (0, 255, 255), (255, 0, 0), (203, 192, 255)]


def save_presets():
    """Write current HSV ranges to preset file."""
    try:
        with open(PRESET_FILE, "w") as f:
            for k, v in HSV.items():
                f.write(f"{k} {v[0]} {v[1]} {v[2]}\n")
        print(f"[OK] HSV presets saved → {PRESET_FILE}")
    except OSError:
        print("[ERR] Could not save presets")


def load_presets():
    """Read HSV ranges from preset file."""
    if not os.path.isfile(PRESET_FILE):
        print("[!] No preset file found, using defaults")
        return
    try:
        with open(PRESET_FILE, "r") as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) != 4:
                    continue
                key = parts[0]
                if key in HSV:
                    HSV[key] = [int(parts[1]), int(parts[2]), int(parts[3])]
        print(f"[OK] HSV presets loaded ← {PRESET_FILE}")
    except (OSError, ValueError):
        print("[ERR] Could not load presets")


def find_serial_port():
    """Auto-detect a likely serial port (CH340 / CP210x / FTDI)."""
    ports = serial.tools.list_ports.comports()
    for p in ports:
        name = (p.description or "") + (p.manufacturer or "")
        if any(k in name.lower() for k in ["ch340", "cp210", "ftdi", "usb serial", "usb-serial", "arduino"]):
            return p.device
    # fallback: return first available port
    for p in ports:
        return p.device
    return None


# =============================================================================
#  Trackbar callbacks  (preserve original style from robot_centroid_jh.py)
# =============================================================================
max_value = 255
max_value_H = 180  # OpenCV H range is 0-179

def _active_key():
    """Return base key name (e.g. 'RED','YEL',...) for the active colour."""
    return COLOR_NAMES[ACTIVE_COLOR]

def _active_low():
    return COLOR_NAMES[ACTIVE_COLOR] + "_L"

def _active_high():
    return COLOR_NAMES[ACTIVE_COLOR] + "_H"

low_H  = HSV[_active_low()][0]
low_S  = HSV[_active_low()][1]
low_V  = HSV[_active_low()][2]
high_H = HSV[_active_high()][0]
high_S = HSV[_active_high()][1]
high_V = HSV[_active_high()][2]

low_H_name  = "Low H"
low_S_name  = "Low S"
low_V_name  = "Low V"
high_H_name = "High H"
high_S_name = "High S"
high_V_name = "High V"

win_capture  = "Video Capture"
win_detect   = "Object Detection"
win_combined = "Combined Mask"



def _sync_hsv_to_globals():
    """Copy active HSV range into the global trackbar variables."""
    global low_H, low_S, low_V, high_H, high_S, high_V
    lo = _active_low()
    hi = _active_high()
    low_H, low_S, low_V = HSV[lo][0], HSV[lo][1], HSV[lo][2]
    high_H, high_S, high_V = HSV[hi][0], HSV[hi][1], HSV[hi][2]


def _sync_globals_to_hsv():
    """Store global trackbar values back into HSV dict."""
    lo = _active_low()
    hi = _active_high()
    HSV[lo] = [low_H, low_S, low_V]
    HSV[hi] = [high_H, high_S, high_V]


def _set_trackbar_positions():
    """Force trackbars to reflect current globals."""
    cv.setTrackbarPos(low_H_name,  win_detect, low_H)
    cv.setTrackbarPos(high_H_name, win_detect, high_H)
    cv.setTrackbarPos(low_S_name,  win_detect, low_S)
    cv.setTrackbarPos(high_S_name, win_detect, high_S)
    cv.setTrackbarPos(low_V_name,  win_detect, low_V)
    cv.setTrackbarPos(high_V_name, win_detect, high_V)


# standard trackbar callbacks
def on_low_H_thresh_trackbar(val):
    global low_H, high_H
    low_H = min(val, high_H - 1)
    cv.setTrackbarPos(low_H_name, win_detect, low_H)

def on_high_H_thresh_trackbar(val):
    global low_H, high_H
    high_H = max(val, low_H + 1)
    cv.setTrackbarPos(high_H_name, win_detect, high_H)

def on_low_S_thresh_trackbar(val):
    global low_S, high_S
    low_S = min(val, high_S - 1)
    cv.setTrackbarPos(low_S_name, win_detect, low_S)

def on_high_S_thresh_trackbar(val):
    global low_S, high_S
    high_S = max(val, low_S + 1)
    cv.setTrackbarPos(high_S_name, win_detect, high_S)

def on_low_V_thresh_trackbar(val):
    global low_V, high_V
    low_V = min(val, high_V - 1)
    cv.setTrackbarPos(low_V_name, win_detect, low_V)

def on_high_V_thresh_trackbar(val):
    global low_V, high_V
    high_V = max(val, low_V + 1)
    cv.setTrackbarPos(high_V_name, win_detect, high_V)


def switch_color(idx):
    """Switch active colour for tuning. idx = 0..3."""
    global ACTIVE_COLOR
    _sync_globals_to_hsv()
    ACTIVE_COLOR = idx % 4
    _sync_hsv_to_globals()
    _set_trackbar_positions()
    cname = COLOR_NAMES[ACTIVE_COLOR]
    print(f"[*] tuning: {cname}  (HSV {HSV[_active_low()]} → {HSV[_active_high()]})")


# =============================================================================
#  Main
# =============================================================================
def main():
    parser = argparse.ArgumentParser(description="Color Counter — Webcam + Serial")
    parser.add_argument("--camera", type=int, default=0, help="Camera device index")
    parser.add_argument("--image", type=str, default=None,
                        help="Path to a photo for HSV tuning (no webcam needed)")
    parser.add_argument("--port", type=str, default=None,
                        help="Serial port (e.g. COM3, /dev/ttyACM0). Auto-detect if omitted.")
    parser.add_argument("--baud", type=int, default=115200, help="Serial baud rate")
    parser.add_argument("--cooldown", type=float, default=0.6,
                        help="Min seconds between serial sends (debounce)")
    parser.add_argument("--min-area", type=int, default=800,
                        help="Min contour area to count as detection")
    parser.add_argument("--blur", type=int, default=11, help="Blur kernel size (odd)")
    args = parser.parse_args()

    # ── serial ──
    port = args.port
    if port is None:
        port = find_serial_port()
    if port is None:
        print("[!] No serial port found — running in preview-only mode")
        print("    Connect USB-serial and restart, or pass --port COMx")
        ser = None
    else:
        try:
            ser = serial.Serial(port, args.baud, timeout=0.3,
                                 write_timeout=1, rtscts=False, dsrdtr=False)
            print(f"[OK] Serial: {port} @ {args.baud} baud")
        except serial.SerialException as e:
            print(f"[!] Cannot open {port}: {e}")
            print("    Running in preview-only mode")
            ser = None

    # ── camera or image ──
    use_image = args.image is not None
    tune_frame = None  # static image for tuning

    if use_image:
        tune_frame = cv.imread(args.image)
        if tune_frame is None:
            print(f"[ERR] Cannot load image: {args.image}")
            sys.exit(1)
        tune_frame = cv.resize(tune_frame, (640, 480))
        print(f"[OK] Image loaded for tuning: {args.image}  ({tune_frame.shape[1]}x{tune_frame.shape[0]})")
        print("    Adjust HSV sliders → press 's' to save → 'q' to quit")
    else:
        cap = cv.VideoCapture(args.camera, cv.CAP_DSHOW)
        if not cap.isOpened():
            print(f"[ERR] Cannot open camera {args.camera} — try --camera 1")
            sys.exit(1)
        print(f"[OK] Camera {args.camera} opened  ({int(cap.get(cv.CAP_PROP_FRAME_WIDTH))}x{int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))})")

    # ── load saved presets ──
    load_presets()
    _sync_hsv_to_globals()

    # ── windows ──
    cv.namedWindow(win_capture)
    cv.namedWindow(win_detect)
    cv.namedWindow(win_combined)
    cv.resizeWindow(win_combined, 400, 300)

    cv.createTrackbar(low_H_name,  win_detect, low_H,  max_value_H, on_low_H_thresh_trackbar)
    cv.createTrackbar(high_H_name, win_detect, high_H, max_value_H, on_high_H_thresh_trackbar)
    cv.createTrackbar(low_S_name,  win_detect, low_S,  max_value, on_low_S_thresh_trackbar)
    cv.createTrackbar(high_S_name, win_detect, high_S, max_value, on_high_S_thresh_trackbar)
    cv.createTrackbar(low_V_name,  win_detect, low_V,  max_value, on_low_V_thresh_trackbar)
    cv.createTrackbar(high_V_name, win_detect, high_V, max_value, on_high_V_thresh_trackbar)
    # De-duplication
    last_sent   = ""        # last colour code sent
    last_sent_time = 0.0    # timestamp of last send
    detect_start   = None   # (colour_code, timestamp) when a colour first appeared
    DETECT_HOLD    = 0.2    # seconds a colour must be present before sending

    # Persistent colour counters (OLED replacement — displayed on video)
    cnt = {"ORN": 0, "YEL": 0, "BLU": 0, "PNK": 0}

    print("\n" + "=" * 55)
    print("  Color Counter — Conveyor Belt")
    print("  1/2/3/4 = tune ORN/YEL/BLU/PNK")
    print("  s = save HSV    l = load HSV")
    print("  q / Esc = quit")
    print("=" * 55 + "\n")

    while True:
        if use_image:
            frame = tune_frame.copy()
        else:
            ret, frame = cap.read()
            if not ret or frame is None:
                print("[!] Lost camera frame")
                break

        # blur to reduce noise (from robot_centroid_jh.py)
        frame = cv.blur(frame, (args.blur, args.blur))
        hsv = cv.cvtColor(frame, cv.COLOR_BGR2HSV)

        # ── sync HSV from trackbars → dict ──
        _sync_globals_to_hsv()

        # ── build masks for each colour ──
        masks = {}
        masks["O"] = cv.inRange(hsv,
                                (HSV["ORN_L"][0],  HSV["ORN_L"][1],  HSV["ORN_L"][2]),
                                (HSV["ORN_H"][0],  HSV["ORN_H"][1],  HSV["ORN_H"][2]))
        masks["Y"] = cv.inRange(hsv,
                                (HSV["YEL_L"][0],  HSV["YEL_L"][1],  HSV["YEL_L"][2]),
                                (HSV["YEL_H"][0],  HSV["YEL_H"][1],  HSV["YEL_H"][2]))
        masks["B"] = cv.inRange(hsv,
                                (HSV["BLU_L"][0],  HSV["BLU_L"][1],  HSV["BLU_L"][2]),
                                (HSV["BLU_H"][0],  HSV["BLU_H"][1],  HSV["BLU_H"][2]))
        masks["P"] = cv.inRange(hsv,
                                (HSV["PNK_L"][0],  HSV["PNK_L"][1],  HSV["PNK_L"][2]),
                                (HSV["PNK_H"][0],  HSV["PNK_H"][1],  HSV["PNK_H"][2]))

        # ── which colour has the largest blob? ──
        detected_code = None
        detected_area = 0
        detected_bbox = None  # (x, y, w, h)

        for code in ["O", "Y", "B", "P"]:
            cnts, _ = cv.findContours(masks[code], cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
            for c in cnts:
                a = cv.contourArea(c)
                if a > detected_area and a >= args.min_area:
                    detected_area = a
                    detected_code = code
                    detected_bbox = cv.boundingRect(c)

        now = time.time()

        # ── debounce / anti-repeat state machine ──
        if detected_code is not None:
            if detected_code != last_sent:
                # new colour appeared — start hold timer
                if detect_start is None or detect_start[0] != detected_code:
                    detect_start = (detected_code, now)
                # if held long enough → send
                if now - detect_start[1] >= DETECT_HOLD \
                   and now - last_sent_time >= args.cooldown:
                    if ser is not None:
                        try:
                            ser.write(detected_code.encode())
                            ser.flush()
                        except serial.SerialException:
                            print("[!] Serial write failed")
                    name = COLOR_NAMES[COLOR_CODES.index(detected_code)]
                    cnt[name] += 1
                    print(f"  >>>  {name} ({detected_code})  |  ORN:{cnt['ORN']} YEL:{cnt['YEL']} BLU:{cnt['BLU']} PNK:{cnt['PNK']}")
                    last_sent = detected_code
                    last_sent_time = now
                    detect_start = None
            else:
                # same colour still present — reset hold timer
                detect_start = None
        else:
            # no colour — reset so next detection triggers immediately
            last_sent = ""
            detect_start = None

        # ── draw ──
        display = frame.copy()

        # show active colour name at top-left
        cv.putText(display, f"TUNE: {COLOR_NAMES[ACTIVE_COLOR]}", (10, 22),
                   cv.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_BGR[ACTIVE_COLOR], 2)

        # draw detection bounding box
        if detected_code is not None:
            x, y, w, h = detected_bbox
            idx = COLOR_CODES.index(detected_code)
            cv.rectangle(display, (x, y), (x + w, y + h), COLOR_BGR[idx], 2)
            label = f"{COLOR_NAMES[idx]}  {detected_area:.0f}px"
            cv.putText(display, label, (x, max(y - 6, 15)),
                       cv.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_BGR[idx], 2)
            # centroid
            M = cv.moments(masks[detected_code])
            if M["m00"] > 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                cv.circle(display, (cx, cy), 4, (255, 255, 255), -1)

        # ── Counter table overlay (OLED replacement) ──
        tbl_x, tbl_y = display.shape[1] - 160, 10  # top-right
        cv.rectangle(display, (tbl_x - 5, tbl_y - 5),
                     (tbl_x + 150, tbl_y + 120), (40, 40, 40), -1)
        cv.rectangle(display, (tbl_x - 5, tbl_y - 5),
                     (tbl_x + 150, tbl_y + 120), (100, 100, 100), 1)
        cv.putText(display, "COUNTER", (tbl_x + 25, tbl_y + 18),
                   cv.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        for i, (name, code, bgr) in enumerate(zip(COLOR_NAMES, COLOR_CODES, COLOR_BGR)):
            row_y = tbl_y + 40 + i * 22
            cv.putText(display, f"{name}:", (tbl_x, row_y),
                       cv.FONT_HERSHEY_SIMPLEX, 0.55, bgr, 2)
            cv.putText(display, str(cnt[name]), (tbl_x + 70, row_y),
                       cv.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        # serial indicator at bottom
        ser_status = f"SERIAL: {'OK' if ser else 'OFF'} | LAST: {last_sent or '-'}"
        cv.putText(display, ser_status, (10, display.shape[0] - 10),
                   cv.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)

        # show windows
        cv.imshow(win_capture, display)

        # detection window: show mask of active colour only
        if ACTIVE_COLOR == 0:
            active_mask = masks["O"]
        elif ACTIVE_COLOR == 1:
            active_mask = masks["Y"]
        elif ACTIVE_COLOR == 2:
            active_mask = masks["B"]
        else:
            active_mask = masks["P"]
        cv.imshow(win_detect, active_mask)

        # combined mask: all four colours overlaid
        combined = masks["O"] | masks["Y"] | masks["B"] | masks["P"]
        combined_bgr = cv.cvtColor(combined, cv.COLOR_GRAY2BGR)
        cv.imshow(win_combined, combined_bgr)

        # ── keyboard ──
        key = cv.waitKey(5) & 0xFF
        if key == ord("q") or key == 27:  # Esc
            break
        elif key == ord("1"):
            switch_color(0)
        elif key == ord("2"):
            switch_color(1)
        elif key == ord("3"):
            switch_color(2)
        elif key == ord("4"):
            switch_color(3)
        elif key == ord("s"):
            _sync_globals_to_hsv()
            save_presets()
        elif key == ord("l"):
            load_presets()
            _sync_hsv_to_globals()
            _set_trackbar_positions()
            print(f"[*] Loaded — now tuning: {COLOR_NAMES[ACTIVE_COLOR]}")

    # clean up
    if not use_image:
        cap.release()
    cv.destroyAllWindows()
    if ser is not None:
        ser.close()
    _sync_globals_to_hsv()
    save_presets()
    print("[*] Done.")


if __name__ == "__main__":
    main()
