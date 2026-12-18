# 자동 생성 파일: make_dashboard_cam.py 로 만듦 (직접 고치지 마세요)
_pdr_old_name = __name__
__name__ = "wheel_monitor_original"
import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import ttk, messagebox
import math
import struct
import time

import serial
from serial.tools import list_ports


MMSYSERR_NOERROR = 0
JOYERR_NOERROR = 0
JOY_RETURNALL = 0x000000FF
JOY_POVCENTERED = 0xFFFF
SERIAL_START_MARKER = b"\xAA\x55"
SERIAL_END_MARKER = b"\x55\xAA"

ENGLISH = {
    "레이싱 휠 입력 모니터": "Racing Wheel Input Monitor",
    "HID 게임 컨트롤러": "HID Game Controller",
    "선택 방식": "Selection mode",
    "자동 선택": "Auto select",
    "수동 선택": "Manual select",
    "장치": "Device",
    "새로고침": "Refresh",
    "아두이노 시리얼": "Arduino Serial",
    "포트": "Port",
    "주기(ms)": "Interval (ms)",
    "연결": "Connect",
    "연결 해제": "Disconnect",
    "보낸 값 (TX)": "Sent values (TX)",
    "받은 값 (RX)": "Received values (RX)",
    "조향": "Steering",
    "방향 패드": "D-pad",
    "버튼": "Buttons",
    "중앙 컨트롤": "Center controls",
    "브레이크  (Y축 · 반전)": "Brake (Y axis · inverted)",
    "엑셀  (회전 R · 반전)": "Accelerator (R axis · inverted)",
    "다이얼": "Dial",
    "◀ 패들 L\n버튼 1": "◀ Paddle L\nButton 1",
    "패들 R ▶\n버튼 2": "Paddle R ▶\nButton 2",
    "L2\n버튼 10": "L2\nButton 10",
    "R2\n버튼 9": "R2\nButton 9",
    "L3\n버튼 11": "L3\nButton 11",
    "R3\n버튼 12": "R3\nButton 12",
    "버튼 7": "Button 7",
    "버튼 8": "Button 8",
    "버튼 13": "Button 13",
    "장치를 찾는 중…": "Searching for a device…",
    "아직 전송된 데이터가 없습니다.": "No data has been sent yet.",
    "유효한 14바이트 프레임을 기다리는 중입니다.": "Waiting for a valid 14-byte frame.",
    "연결 안 됨": "Not connected",
    "중립": "Centered",
}


class JOYINFOEX(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("dwXpos", wintypes.DWORD),
        ("dwYpos", wintypes.DWORD),
        ("dwZpos", wintypes.DWORD),
        ("dwRpos", wintypes.DWORD),
        ("dwUpos", wintypes.DWORD),
        ("dwVpos", wintypes.DWORD),
        ("dwButtons", wintypes.DWORD),
        ("dwButtonNumber", wintypes.DWORD),
        ("dwPOV", wintypes.DWORD),
        ("dwReserved1", wintypes.DWORD),
        ("dwReserved2", wintypes.DWORD),
    ]


class JOYCAPS(ctypes.Structure):
    _fields_ = [
        ("wMid", wintypes.WORD), ("wPid", wintypes.WORD),
        ("szPname", wintypes.WCHAR * 32),
        ("wXmin", wintypes.UINT), ("wXmax", wintypes.UINT),
        ("wYmin", wintypes.UINT), ("wYmax", wintypes.UINT),
        ("wZmin", wintypes.UINT), ("wZmax", wintypes.UINT),
        ("wNumButtons", wintypes.UINT),
        ("wPeriodMin", wintypes.UINT), ("wPeriodMax", wintypes.UINT),
        ("wRmin", wintypes.UINT), ("wRmax", wintypes.UINT),
        ("wUmin", wintypes.UINT), ("wUmax", wintypes.UINT),
        ("wVmin", wintypes.UINT), ("wVmax", wintypes.UINT),
        ("wCaps", wintypes.UINT),
        ("wMaxAxes", wintypes.UINT), ("wNumAxes", wintypes.UINT),
        ("wMaxButtons", wintypes.UINT),
        ("szRegKey", wintypes.WCHAR * 32),
        ("szOEMVxD", wintypes.WCHAR * 260),
    ]


winmm = ctypes.WinDLL("winmm")
winmm.joyGetNumDevs.restype = wintypes.UINT
winmm.joyGetPosEx.argtypes = [wintypes.UINT, ctypes.POINTER(JOYINFOEX)]
winmm.joyGetDevCapsW.argtypes = [wintypes.UINT, ctypes.POINTER(JOYCAPS), wintypes.UINT]


def list_controllers():
    controllers = []
    for device_id in range(winmm.joyGetNumDevs()):
        info = JOYINFOEX(ctypes.sizeof(JOYINFOEX), JOY_RETURNALL)
        if winmm.joyGetPosEx(device_id, ctypes.byref(info)) == JOYERR_NOERROR:
            caps = JOYCAPS()
            result = winmm.joyGetDevCapsW(device_id, ctypes.byref(caps), ctypes.sizeof(caps))
            name = caps.szPname if result == MMSYSERR_NOERROR else f"게임 컨트롤러 {device_id + 1}"
            controllers.append((device_id, name))
    return controllers


class WheelMonitor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("레이싱 휠 입력 모니터")
        self.geometry("900x900")
        self.minsize(800, 820)
        self.device_id = None
        self.language_var = tk.StringVar(value="한국어")
        self.serial_connection = None
        self.last_serial_send = 0.0
        self.latest_packet_values = (0, 0, 0, 0, JOY_POVCENTERED)
        self.tx_count = 0
        self.rx_count = 0
        self.tx_var = tk.StringVar(value="아직 전송된 데이터가 없습니다.")
        self.rx_var = tk.StringVar(value="유효한 14바이트 프레임을 기다리는 중입니다.")
        self.rx_buffer = bytearray()

        style = ttk.Style(self)
        style.configure("Value.TLabel", font=("Consolas", 10))

        language_bar = ttk.Frame(self, padding=(14, 10, 14, 0))
        language_bar.pack(fill="x")
        self.language_label = ttk.Label(language_bar, text="Language")
        self.language_label.pack(side="left")
        self.language_combo = ttk.Combobox(
            language_bar, textvariable=self.language_var, state="readonly",
            values=("한국어", "English"), width=10
        )
        self.language_combo.pack(side="left", padx=(6, 0))
        self.language_combo.bind("<<ComboboxSelected>>", self.apply_language)

        hid_box = ttk.LabelFrame(self, text="HID 게임 컨트롤러", padding=8)
        hid_box.pack(fill="x", padx=14, pady=(14, 10))
        ttk.Label(hid_box, text="선택 방식").grid(row=0, column=0, padx=(0, 4))
        self.hid_mode_var = tk.StringVar(value="자동 선택")
        self.hid_mode_combo = ttk.Combobox(
            hid_box, textvariable=self.hid_mode_var, width=10, state="readonly",
            values=("자동 선택", "수동 선택")
        )
        self.hid_mode_combo.grid(row=0, column=1, padx=(0, 8))
        self.hid_mode_combo.bind("<<ComboboxSelected>>", self.on_hid_mode_change)
        ttk.Label(hid_box, text="장치").grid(row=0, column=2, padx=(0, 4))
        self.controller_var = tk.StringVar()
        self.controller_combo = ttk.Combobox(
            hid_box, textvariable=self.controller_var, state="disabled", width=38
        )
        self.controller_combo.grid(row=0, column=3, sticky="ew")
        self.controller_combo.bind("<<ComboboxSelected>>", self.on_controller_selected)
        ttk.Button(hid_box, text="새로고침", command=self.refresh_controllers).grid(row=0, column=4, padx=(6, 0))
        self.status = ttk.Label(hid_box, text="장치를 찾는 중…", font=("맑은 고딕", 11, "bold"))
        self.status.grid(row=1, column=0, columnspan=5, sticky="w", pady=(7, 0))
        hid_box.columnconfigure(3, weight=1)

        serial_box = ttk.LabelFrame(self, text="아두이노 시리얼", padding=8)
        serial_box.pack(fill="x", padx=14, pady=(0, 10))
        ttk.Label(serial_box, text="포트").grid(row=0, column=0, padx=(0, 4))
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(serial_box, textvariable=self.port_var, width=18, state="readonly")
        self.port_combo.grid(row=0, column=1, sticky="ew")
        ttk.Button(serial_box, text="새로고침", command=self.refresh_serial_ports).grid(row=0, column=2, padx=5)
        ttk.Label(serial_box, text="Baudrate").grid(row=0, column=3, padx=(10, 4))
        self.baud_var = tk.StringVar(value="9600")
        self.baud_combo = ttk.Combobox(serial_box, textvariable=self.baud_var, width=10,
                                      values=("9600", "19200", "38400", "57600", "115200", "230400"))
        self.baud_combo.grid(row=0, column=4)
        ttk.Label(serial_box, text="주기(ms)").grid(row=0, column=5, padx=(10, 4))
        self.interval_var = tk.StringVar(value="20")
        ttk.Entry(serial_box, textvariable=self.interval_var, width=6).grid(row=0, column=6)
        self.serial_button = ttk.Button(serial_box, text="연결", command=self.toggle_serial)
        self.serial_button.grid(row=0, column=7, padx=(8, 4))
        self.serial_status = ttk.Label(serial_box, text="연결 안 됨", foreground="#aa3333")
        self.serial_status.grid(row=1, column=0, columnspan=8, sticky="w", pady=(6, 0))
        serial_box.columnconfigure(1, weight=1)

        serial_values = ttk.Frame(self, padding=(14, 0, 14, 10))
        serial_values.pack(fill="x")
        tx_box = ttk.LabelFrame(serial_values, text="보낸 값 (TX)", padding=8)
        tx_box.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        ttk.Label(tx_box, textvariable=self.tx_var, justify="left", wraplength=410,
                  font=("Consolas", 9)).pack(anchor="w", fill="x")
        rx_box = ttk.LabelFrame(serial_values, text="받은 값 (RX)", padding=8)
        rx_box.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        ttk.Label(rx_box, textvariable=self.rx_var, justify="left", wraplength=410,
                  font=("Consolas", 9)).pack(anchor="w", fill="x")
        serial_values.columnconfigure((0, 1), weight=1, uniform="serial")

        steering_box = ttk.LabelFrame(self, text="조향", padding=8)
        steering_box.pack(fill="x", padx=14, pady=(0, 10))
        steering_row = ttk.Frame(steering_box)
        steering_row.pack(fill="x")
        self.paddle_left = self.make_paddle(steering_row, "◀ 패들 L\n버튼 1")
        self.paddle_left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.steering_canvas = tk.Canvas(steering_row, height=205, bg="#171a1f", highlightthickness=0)
        self.steering_canvas.grid(row=0, column=1, sticky="nsew")
        self.paddle_right = self.make_paddle(steering_row, "패들 R ▶\n버튼 2")
        self.paddle_right.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        steering_row.columnconfigure(1, weight=1)

        controls = ttk.Frame(self, padding=(14, 4, 14, 14))
        controls.pack(fill="x")
        self.l2 = self.make_control_button(controls, "L2\n버튼 10")
        self.l2.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        pov_frame = ttk.LabelFrame(controls, text="방향 패드", padding=5)
        pov_frame.grid(row=0, column=1, sticky="nsew", padx=5)
        self.pov_canvas = tk.Canvas(pov_frame, width=190, height=165, bg="#171a1f", highlightthickness=0)
        self.pov_canvas.pack(fill="both", expand=True)

        face = ttk.LabelFrame(controls, text="버튼", padding=5)
        face.grid(row=0, column=2, sticky="nsew", padx=5)
        self.face_buttons = {}
        for number, row, column in ((3, 0, 1), (4, 1, 2), (5, 1, 0), (6, 2, 1)):
            widget = self.make_control_button(face, f"버튼 {number}", compact=True)
            widget.grid(row=row, column=column, padx=3, pady=3, sticky="nsew")
            self.face_buttons[number] = widget
        for index in range(3):
            face.rowconfigure(index, weight=1)
            face.columnconfigure(index, weight=1)

        self.r2 = self.make_control_button(controls, "R2\n버튼 9")
        self.r2.grid(row=0, column=3, sticky="nsew", padx=(10, 0))
        controls.columnconfigure((1, 2), weight=1)

        center_controls = ttk.LabelFrame(self, text="중앙 컨트롤", padding=8)
        center_controls.pack(fill="x", padx=14, pady=(0, 10))
        center_specs = (
            ("L3\n버튼 11", 11), ("MODE", None), ("버튼 7", 7),
            ("버튼 13", 13), ("버튼 8", 8), ("다이얼", None),
            ("R3\n버튼 12", 12),
        )
        self.center_buttons = {}
        for column, (text, number) in enumerate(center_specs):
            if number is None:
                widget = ttk.Label(center_controls, text=text, anchor="center",
                                   font=("맑은 고딕", 11, "bold"))
            else:
                widget = self.make_control_button(center_controls, text, compact=True)
                widget.config(height=2)
            widget.grid(row=0, column=column, padx=4, pady=2, sticky="nsew")
            if number is not None:
                self.center_buttons[number] = widget
            center_controls.columnconfigure(column, weight=1)

        pedals = ttk.Frame(self, padding=(14, 0, 14, 10))
        pedals.pack(fill="x")
        self.brake_bar, self.brake_value = self.make_pedal(pedals, "브레이크  (Y축 · 반전)", "#e04b4b", 0)
        self.accel_bar, self.accel_value = self.make_pedal(pedals, "엑셀  (회전 R · 반전)", "#38b86a", 1)
        pedals.columnconfigure((0, 1), weight=1)

        ttk.Label(
            self,
            text="Copyright © 2026 Jinseong Lee, WCL, INU",
            anchor="center",
            foreground="#6b7280",
            font=("Segoe UI", 9),
            padding=(8, 2, 8, 10),
        ).pack(fill="x", side="bottom")

        self.refresh_controllers()
        self.refresh_serial_ports()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(20, self.poll)

    def t(self, korean):
        return ENGLISH.get(korean, korean) if self.language_var.get() == "English" else korean

    def apply_language(self, _event=None):
        english = self.language_var.get() == "English"
        reverse = {value: key for key, value in ENGLISH.items()}
        was_manual = self.hid_mode_var.get() in ("수동 선택", "Manual select")

        self.title(self.t("레이싱 휠 입력 모니터"))
        for widget in self.winfo_children():
            self.translate_widget_tree(widget, english, reverse)

        modes = (self.t("자동 선택"), self.t("수동 선택"))
        self.hid_mode_combo["values"] = modes
        self.hid_mode_var.set(modes[1] if was_manual else modes[0])
        self.controller_combo.config(state="readonly" if was_manual else "disabled")

        if self.tx_count == 0:
            self.tx_var.set(self.t("아직 전송된 데이터가 없습니다."))
        if self.rx_count == 0:
            self.rx_var.set(self.t("유효한 14바이트 프레임을 기다리는 중입니다."))
        self.refresh_controllers()
        self.refresh_serial_ports()

    def translate_widget_tree(self, widget, english, reverse):
        try:
            current = widget.cget("text")
            korean = reverse.get(current, current)
            if english and korean.startswith("버튼 "):
                translated = "Button " + korean[3:]
            elif not english and current.startswith("Button "):
                translated = "버튼 " + current[7:]
            else:
                translated = ENGLISH.get(korean, korean) if english else korean
            if current != translated:
                widget.config(text=translated)
        except (tk.TclError, AttributeError):
            pass
        for child in widget.winfo_children():
            self.translate_widget_tree(child, english, reverse)

    def refresh_serial_ports(self):
        ports = list(list_ports.comports())
        labels = [f"{p.device} — {p.description}" for p in ports]
        devices = [p.device for p in ports]
        self.port_combo["values"] = labels
        self.port_devices = dict(zip(labels, devices))
        if labels:
            current = self.port_var.get()
            if current not in labels:
                self.port_var.set(labels[0])
        else:
            self.port_var.set("")
        if labels:
            status = (f"Detected ports: {len(labels)}" if self.language_var.get() == "English"
                      else f"검색된 포트: {len(labels)}개")
        else:
            status = "No serial devices connected" if self.language_var.get() == "English" else "연결된 시리얼 기기 없음"
        self.serial_status.config(text=status)

    def toggle_serial(self):
        if self.serial_connection and self.serial_connection.is_open:
            self.serial_connection.close()
            self.serial_connection = None
            self.serial_button.config(text=self.t("연결"))
            self.serial_status.config(text="Disconnected" if self.language_var.get() == "English" else "연결 해제됨",
                                      foreground="#aa3333")
            return
        label = self.port_var.get()
        device = self.port_devices.get(label)
        if not device:
            messagebox.showwarning("Serial" if self.language_var.get() == "English" else "시리얼",
                                   "Select a port to connect." if self.language_var.get() == "English" else "연결할 포트를 선택하세요.")
            return
        try:
            baud = int(self.baud_var.get())
            interval = int(self.interval_var.get())
            if baud <= 0 or interval < 1:
                raise ValueError
            self.serial_connection = serial.Serial(device, baudrate=baud, timeout=0, write_timeout=0.1)
            self.last_serial_send = 0
            self.serial_button.config(text=self.t("연결 해제"))
            connected = "Connected" if self.language_var.get() == "English" else "연결됨"
            self.serial_status.config(text=f"{connected}: {device} @ {baud} baud / {interval}ms",
                                      foreground="#16833b")
        except (ValueError, serial.SerialException) as error:
            self.serial_connection = None
            title = "Serial connection error" if self.language_var.get() == "English" else "시리얼 연결 오류"
            messagebox.showerror(title, str(error))

    def service_serial(self):
        connection = self.serial_connection
        if not connection or not connection.is_open:
            return
        try:
            now = time.monotonic()
            interval = max(1, int(self.interval_var.get())) / 1000
            if now - self.last_serial_send >= interval:
                payload = struct.pack("<5H", *self.latest_packet_values)
                packet = SERIAL_START_MARKER + payload + SERIAL_END_MARKER
                connection.write(packet)
                self.tx_count += len(packet)
                self.last_serial_send = now
                steering, brake, accel, buttons, pov = self.latest_packet_values
                self.tx_var.set(
                        self.format_packet_values(steering, brake, accel, buttons, pov) + "\n"
                        f"14B: AA 55 | {payload.hex(' ').upper()} | 55 AA"
                        f"  /  {'total' if self.language_var.get() == 'English' else '누적'} {self.tx_count} bytes"
                )
            waiting = connection.in_waiting
            if waiting:
                received = connection.read(waiting)
                self.rx_count += len(received)
                self.rx_buffer.extend(received)
                self.parse_received_frames()
        except (ValueError, serial.SerialException) as error:
            try:
                connection.close()
            except serial.SerialException:
                pass
            self.serial_connection = None
            self.serial_button.config(text=self.t("연결"))
            prefix = "Serial error" if self.language_var.get() == "English" else "시리얼 오류"
            self.serial_status.config(text=f"{prefix}: {error}", foreground="#aa3333")

    def parse_received_frames(self):
        frame_size = 14
        while True:
            start = self.rx_buffer.find(SERIAL_START_MARKER)
            if start < 0:
                self.rx_buffer[:] = self.rx_buffer[-1:]
                return
            if start:
                del self.rx_buffer[:start]
            if len(self.rx_buffer) < frame_size:
                return
            if self.rx_buffer[12:14] != SERIAL_END_MARKER:
                del self.rx_buffer[0]
                continue

            frame = bytes(self.rx_buffer[:frame_size])
            del self.rx_buffer[:frame_size]
            steering, brake, accel, buttons, pov = struct.unpack("<5H", frame[2:12])
            total = "total" if self.language_var.get() == "English" else "누적"
            self.rx_var.set(
                self.format_packet_values(steering, brake, accel, buttons, pov) + "\n"
                f"14B: {frame.hex(' ').upper()}  /  {total} {self.rx_count} bytes"
            )

    def format_packet_values(self, steering, brake, accel, buttons, pov):
        if self.language_var.get() == "English":
            return (f"Steering={steering}  Brake={brake}  Accelerator={accel}\n"
                    f"Buttons=0b{buttons:013b} ({buttons})  POV={pov}")
        return (f"조향={steering}  브레이크={brake}  엑셀={accel}\n"
                f"버튼=0b{buttons:013b} ({buttons})  POV={pov}")

    def on_close(self):
        if self.serial_connection and self.serial_connection.is_open:
            self.serial_connection.close()
        self.destroy()

    def make_paddle(self, parent, text):
        return tk.Label(parent, text=text, width=9, bg="#292d34", fg="#aab0ba",
                        relief="groove", font=("맑은 고딕", 12, "bold"))

    def make_control_button(self, parent, text, compact=False):
        return tk.Label(parent, text=text, width=4 if compact else 9,
                        height=1 if compact else 4, bg="#292d34", fg="#aab0ba",
                        relief="groove", font=("맑은 고딕", 11, "bold"))

    @staticmethod
    def set_button_style(widget, active):
        widget.config(bg="#ffd33d" if active else "#292d34",
                      fg="#111318" if active else "#aab0ba",
                      relief="sunken" if active else "groove")

    def make_pedal(self, parent, title, color, column):
        box = ttk.LabelFrame(parent, text=title, padding=10)
        box.grid(row=0, column=column, sticky="nsew", padx=(0, 5) if column == 0 else (5, 0))
        canvas = tk.Canvas(box, height=40, bg="#252930", highlightthickness=0)
        canvas.pack(fill="x")
        canvas.bar_color = color
        value = ttk.Label(box, text="0.0%", anchor="center", style="Value.TLabel")
        value.pack(fill="x", pady=(5, 0))
        return canvas, value

    def draw_pedal(self, canvas, percent, raw):
        canvas.delete("all")
        width = max(canvas.winfo_width(), 1)
        canvas.create_rectangle(0, 0, width * percent / 100, 40,
                                fill=canvas.bar_color, outline="")
        raw_label = "Raw" if self.language_var.get() == "English" else "원본"
        canvas.create_text(width / 2, 20,
                           text=f"{percent:5.1f}%   {raw_label}: {raw}",
                           fill="white", font=("Consolas", 11, "bold"))

    def draw_steering(self, raw):
        c = self.steering_canvas
        c.delete("all")
        width = max(c.winfo_width(), 1)
        cx, cy, radius = width / 2, 175, min(width * 0.38, 145)
        c.create_arc(cx - radius, cy - radius, cx + radius, cy + radius,
                     start=0, extent=180, style="arc", width=14, outline="#343a44")
        normalized = (raw - 32767.5) / 32767.5
        angle = math.pi * (1 - (normalized + 1) / 2)
        nx, ny = cx + radius * math.cos(angle), cy - radius * math.sin(angle)
        c.create_line(cx, cy, nx, ny, width=6, fill="#42a5f5", capstyle="round")
        c.create_oval(cx - 9, cy - 9, cx + 9, cy + 9, fill="#e8edf3", outline="")
        degrees = normalized * 180
        c.create_text(cx, 35, text=f"{degrees:+.1f}°", fill="white",
                      font=("Consolas", 20, "bold"))
        raw_label = "Raw" if self.language_var.get() == "English" else "원본"
        c.create_text(cx, 65, text=f"{raw_label}: {raw}", fill="#aeb6c2",
                      font=("Consolas", 11))
        c.create_text(cx - radius, cy + 17, text="L", fill="#9ca3ad", font=("Consolas", 11))
        c.create_text(cx + radius, cy + 17, text="R", fill="#9ca3ad", font=("Consolas", 11))

    def draw_pov(self, raw):
        c = self.pov_canvas
        c.delete("all")
        width, height = max(c.winfo_width(), 1), max(c.winfo_height(), 1)
        cx, cy, radius = width / 2, height * 0.42, min(width, height) * 0.27
        active_index = None if raw == JOY_POVCENTERED else int((raw + 2250) // 4500) % 8
        symbols = ("▲", "↗", "▶", "↘", "▼", "↙", "◀", "↖")
        for index, symbol in enumerate(symbols):
            angle = math.radians(index * 45 - 90)
            x, y = cx + radius * math.cos(angle), cy + radius * math.sin(angle)
            active = index == active_index
            c.create_text(x, y, text=symbol, fill="#ffd33d" if active else "#68707d",
                          font=("맑은 고딕", 17, "bold"))
        c.create_oval(cx - 6, cy - 6, cx + 6, cy + 6,
                      fill="#ffd33d" if active_index is None else "#68707d", outline="")
        english = self.language_var.get() == "English"
        angle_text = ("Centered" if english else "중립") if raw == JOY_POVCENTERED else f"{raw / 100:.2f}°"
        raw_label, angle_label = ("Raw", "Angle") if english else ("원본", "각도")
        c.create_text(cx, height - 19, text=f"{raw_label}: {raw}   {angle_label}: {angle_text}",
                      fill="#d5d9e0", font=("Consolas", 9, "bold"))

    def refresh_controllers(self):
        controllers = list_controllers()
        slot = "Slot" if self.language_var.get() == "English" else "슬롯"
        labels = [f"{slot} {device_id} — {name}" for device_id, name in controllers]
        self.controller_devices = {
            label: (device_id, name)
            for label, (device_id, name) in zip(labels, controllers)
        }
        self.controller_combo["values"] = labels

        current = self.controller_var.get()
        if current not in labels:
            self.controller_var.set(labels[0] if labels else "")

        if not labels:
            self.device_id = None
            self.status.config(text="⚠ No game controllers connected" if self.language_var.get() == "English"
                               else "⚠ 연결된 게임 컨트롤러가 없습니다")
            return
        self.connect()

    def on_hid_mode_change(self, _event=None):
        manual = self.hid_mode_var.get() in ("수동 선택", "Manual select")
        self.controller_combo.config(state="readonly" if manual else "disabled")
        if not manual and self.controller_combo["values"]:
            self.controller_var.set(self.controller_combo["values"][0])
        self.connect()

    def on_controller_selected(self, _event=None):
        if self.hid_mode_var.get() in ("수동 선택", "Manual select"):
            self.connect()

    def connect(self):
        if not getattr(self, "controller_devices", None):
            self.device_id = None
            self.status.config(text="⚠ No game controllers connected" if self.language_var.get() == "English"
                               else "⚠ 연결된 게임 컨트롤러가 없습니다")
            return

        if self.hid_mode_var.get() in ("자동 선택", "Auto select"):
            label = next(iter(self.controller_devices))
            self.controller_var.set(label)
        else:
            label = self.controller_var.get()

        selected = self.controller_devices.get(label)
        if selected is None:
            self.device_id = None
            self.status.config(text="⚠ Select a game controller" if self.language_var.get() == "English"
                               else "⚠ 사용할 게임 컨트롤러를 선택하세요")
            return

        device_id, name = selected
        info = JOYINFOEX(ctypes.sizeof(JOYINFOEX), JOY_RETURNALL)
        if winmm.joyGetPosEx(device_id, ctypes.byref(info)) != JOYERR_NOERROR:
            self.device_id = None
            if self.language_var.get() == "English":
                self.status.config(text=f"⚠ Connection failed: {name} (Slot {device_id})")
            else:
                self.status.config(text=f"⚠ 연결 실패: {name} (슬롯 {device_id})")
            return

        self.device_id = device_id
        mode = self.hid_mode_var.get()
        if self.language_var.get() == "English":
            self.status.config(text=f"● Connected: {name} (Slot {device_id}, {mode})")
        else:
            self.status.config(text=f"● 연결됨: {name} (슬롯 {device_id}, {mode})")

    def poll(self):
        if self.device_id is not None:
            info = JOYINFOEX(ctypes.sizeof(JOYINFOEX), JOY_RETURNALL)
            if winmm.joyGetPosEx(self.device_id, ctypes.byref(info)) == JOYERR_NOERROR:
                self.draw_steering(info.dwXpos)
                brake = (65535 - info.dwYpos) / 65535 * 100
                accel = (65535 - info.dwRpos) / 65535 * 100
                self.latest_packet_values = (
                    info.dwXpos,
                    65535 - info.dwYpos,
                    65535 - info.dwRpos,
                    info.dwButtons & 0x1FFF,
                    info.dwPOV & 0xFFFF,
                )
                self.draw_pedal(self.brake_bar, brake, info.dwYpos)
                self.draw_pedal(self.accel_bar, accel, info.dwRpos)
                raw_label = "Raw" if self.language_var.get() == "English" else "원본"
                self.brake_value.config(text=f"{brake:5.1f}%   {raw_label}: {info.dwYpos}")
                self.accel_value.config(text=f"{accel:5.1f}%   {raw_label}: {info.dwRpos}")
                self.set_button_style(self.paddle_left, bool(info.dwButtons & 1))
                self.set_button_style(self.paddle_right, bool(info.dwButtons & 2))
                self.set_button_style(self.l2, bool(info.dwButtons & (1 << 9)))
                self.set_button_style(self.r2, bool(info.dwButtons & (1 << 8)))
                for number, widget in self.face_buttons.items():
                    self.set_button_style(widget, bool(info.dwButtons & (1 << (number - 1))))
                for number, widget in self.center_buttons.items():
                    self.set_button_style(widget, bool(info.dwButtons & (1 << (number - 1))))
                self.draw_pov(info.dwPOV)
                if info.dwPOV == JOY_POVCENTERED:
                    pov_text = "중립"
                else:
                    pov_text = f"{info.dwPOV / 100:.2f}°"
            else:
                self.device_id = None
                self.status.config(text="⚠ Device disconnected" if self.language_var.get() == "English"
                                   else "⚠ 연결이 끊어졌습니다")
        else:
            self.refresh_controllers()
        self.service_serial()
        self.after(20, self.poll)


if __name__ == "__main__":
    WheelMonitor().mainloop()

__name__ = _pdr_old_name
# Executed after the original WheelMonitor module is loaded (without its main loop).
import ctypes as C
from ctypes import wintypes as W
import time as _time
import struct as _struct

VID, PID = 0x044F, 0xB697
MODE_NAMES = {0: '—', 1: 'P', 2: 'D', 3: 'R'}
COLORS = {1: '#ffd33d', 2: '#38b86a', 3: '#e04b4b'}
FRESH = 0.75
STABLE = 0.15

class RawDevice(C.Structure):
    _fields_ = [('handle', W.HANDLE), ('kind', W.DWORD)]
class Registration(C.Structure):
    _fields_ = [('page', W.USHORT), ('usage', W.USHORT), ('flags', W.DWORD), ('target', W.HWND)]
class Header(C.Structure):
    _fields_ = [('kind', W.DWORD), ('size', W.DWORD), ('device', W.HANDLE), ('wparam', W.WPARAM)]
LRESULT = C.c_ssize_t
WNDPROC = C.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
_u = C.WinDLL('user32', use_last_error=True)
def _api(name, restype, args):
    f = getattr(_u, name); f.restype = restype; f.argtypes = args; return f
_getlist = _api('GetRawInputDeviceList', W.UINT, [C.c_void_p,C.POINTER(W.UINT),W.UINT])
_getinfo = _api('GetRawInputDeviceInfoW', W.UINT, [W.HANDLE,W.UINT,C.c_void_p,C.POINTER(W.UINT)])
_register = _api('RegisterRawInputDevices', W.BOOL, [C.POINTER(Registration),W.UINT,W.UINT])
_getraw = _api('GetRawInputData', W.UINT, [W.HANDLE,W.UINT,C.c_void_p,C.POINTER(W.UINT),W.UINT])
_setproc = _api('SetWindowLongPtrW' if C.sizeof(C.c_void_p)==8 else 'SetWindowLongW', C.c_void_p, [W.HWND,C.c_int,C.c_void_p])
_callproc = _api('CallWindowProcW', LRESULT, [C.c_void_p,W.HWND,W.UINT,W.WPARAM,W.LPARAM])

class DialInput:
    def __init__(self, root):
        self.hwnd = root.winfo_id()
        self.device = None; self.value = 0; self.last = -1e9; self.changed = -1e9
        self.error = ''; self.previous = None; self.callback = WNDPROC(self.proc)
        C.set_last_error(0)
        self.previous = _setproc(self.hwnd, -4, C.cast(self.callback,C.c_void_p))
        if not self.previous:
            raise OSError(C.get_last_error(), 'SetWindowLongPtrW')
        reg = Registration(1,4,0x100|0x2000,self.hwnd)
        if not _register(C.byref(reg),1,C.sizeof(Registration)):
            self.error = 'Raw Input registration failed: '+str(C.get_last_error())
            self.close(); return
        self.refresh()
    def refresh(self):
        if not self.previous: return
        self.device = None; self.value = 0; self.last = self.changed = -1e9
        n = W.UINT(0)
        if _getlist(None,C.byref(n),C.sizeof(RawDevice)) == 0xffffffff or not n.value:
            self.error = 'No HID device'; return
        arr = (RawDevice*n.value)()
        got = _getlist(arr,C.byref(n),C.sizeof(RawDevice))
        if got == 0xffffffff:
            self.error = 'HID enumeration failed'; return
        matches=[]
        for d in arr[:got]:
            if d.kind != 2: continue
            info = C.create_string_buffer(32); _struct.pack_into('<I',info,0,32); size=W.UINT(32)
            if _getinfo(d.handle,0x2000000b,info,C.byref(size)) == 0xffffffff: continue
            vendor,product,version,page,usage = _struct.unpack_from('<IIIHH',info,8)
            if (vendor,product,page,usage)==(VID,PID,1,4): matches.append(d.handle)
        if len(matches)==1:
            self.device=matches[0]; self.error=''
        else: self.error='Expected 1 matching wheel; found '+str(len(matches))
    def proc(self, hwnd, msg, wp, lp):
        try:
            if msg==0x00fe: # WM_INPUT_DEVICE_CHANGE
                if wp==2 and lp==self.device:
                    self.device=None; self.last=-1e9; self.value=0; self.error='Wheel disconnected'
                elif wp==1 and self.device is None:
                    self.refresh()
            elif msg==0x00ff and self.device is not None:
                n=W.UINT(0); hs=C.sizeof(Header)
                if _getraw(lp,0x10000003,None,C.byref(n),hs)==0xffffffff: raise ValueError('raw size')
                if hs+8<=n.value<=1048576:
                    buf=C.create_string_buffer(n.value)
                    got=_getraw(lp,0x10000003,buf,C.byref(n),hs)
                    if got!=0xffffffff and got>=hs+8:
                        h=Header.from_buffer_copy(buf)
                        if h.kind==2 and h.device==self.device:
                            length,count=_struct.unpack_from('<II',buf,hs)
                            if length>=11 and count>0 and length*count<=got-hs-8:
                                for i in range(count):
                                    offset=hs+8+i*length
                                    if C.c_ubyte.from_buffer(buf,offset).value!=7: continue
                                    d=(C.c_ubyte.from_buffer(buf,offset+10).value&0xc0)>>6; now=_time.monotonic()
                                    if d!=self.value or now-self.last>FRESH: self.changed=now
                                    self.value=d; self.last=now
        except Exception as exc:
            self.last=-1e9; self.value=0; self.error=str(exc)
        return _callproc(self.previous,hwnd,msg,wp,lp)
    def stable(self):
        now=_time.monotonic()
        return self.device is not None and 1<=self.value<=3 and now-self.last<=FRESH and now-self.changed>=STABLE
    def close(self):
        if self.previous:
            reg=Registration(1,4,1,None)
            _register(C.byref(reg),1,C.sizeof(Registration))
            _setproc(self.hwnd,-4,self.previous)
            self.previous=None
        self.device=None; self.value=0; self.last=-1e9

# PC speaker horn: asynchronous, no additional assets or GUI controls.
import math as _horn_math
import os as _audio_os
import sys as _audio_sys

class PCButtonHorn:
    def __init__(self):
        self.sound = None
        self.wave = None
        self.playing = False
        self.held = False
        self.error = ''
        self.log_path=None; self.audio_dir=None
        try:
            base=_audio_os.environ.get('LOCALAPPDATA') or _audio_os.environ.get('TEMP') or _audio_os.path.expanduser('~')
            self.audio_dir=_audio_os.path.join(base,'VehicleDashboard')
            _audio_os.makedirs(self.audio_dir,exist_ok=True)
            self.log_path=_audio_os.path.join(self.audio_dir,'audio_input.log')
            self.log('--- v6 audio session ---')
        except OSError: self.audio_dir=None
        try:
            self.dll = C.WinDLL('winmm', use_last_error=True)
            self.sound = self.dll.PlaySoundW
            self.sound.argtypes = [C.c_void_p, W.HMODULE, W.DWORD]
            self.sound.restype = W.BOOL
            self.wave = self.prepare_wave("horn",self.make_wave())
        except Exception as exc:
            self.error = str(exc)
            self.sound = None
    def log(self, message):
        if self.log_path:
            try:
                with open(self.log_path,'a',encoding='utf-8') as f:
                    f.write(_time.strftime('%Y-%m-%d %H:%M:%S')+' '+str(message)+'\n')
            except OSError: pass
    def prepare_wave(self, name, data):
        # Prefer a normal WAV file for Windows audio playback. Keep a memory fallback.
        if self.audio_dir:
            try:
                path=_audio_os.path.join(self.audio_dir,name+'_v6.wav')
                with open(path,'wb') as f: f.write(data)
                return (C.create_unicode_buffer(path),0x20000)
            except OSError as exc: self.log('WAV file fallback: '+str(exc))
        return (C.create_string_buffer(data),4)
    def play(self, wave, loop=False):
        if self.sound is None:
            self.error=self.error or 'Windows audio unavailable'; return False
        try:
            buf,kind=wave
            ok=bool(self.sound(C.cast(buf,C.c_void_p),None,kind|3|(8 if loop else 0)))
            if not ok:
                self.error='PlaySoundW failed'; self.log(self.error+' loop='+str(loop))
            else: self.error=''
            return ok
        except Exception as exc:
            self.error=str(exc); self.log('audio: '+self.error); return False
    @staticmethod
    def make_wave():
        # Original synthetic two-tone automotive horn. Loop is phase-continuous.
        rate = 16000
        pcm = bytearray()
        for i in range(rate // 2):
            t = i / rate
            a = 2 * _horn_math.pi * 400 * t
            b = 2 * _horn_math.pi * 500 * t
            sample = (0.34*_horn_math.sin(a) + 0.34*_horn_math.sin(b)
                      + 0.10*_horn_math.sin(2*a) + 0.10*_horn_math.sin(2*b)
                      + 0.035*_horn_math.sin(3*a) + 0.035*_horn_math.sin(3*b))
            pcm.extend(_struct.pack('<h', int(19000*sample)))
        fmt = _struct.pack('<HHIIHH', 1, 1, rate, rate*2, 2, 16)
        return (b'RIFF' + _struct.pack('<I', 36+len(pcm)) + b'WAVEfmt '
                + _struct.pack('<I', 16) + fmt + b'data' + _struct.pack('<I', len(pcm)) + pcm)
    def update(self, pressed):
        pressed = bool(pressed)
        if pressed == self.held:
            return
        self.held = pressed
        if not pressed:
            self.stop()
            return
        self.playing = self.play(self.wave,loop=True)
    def stop(self):
        if self.playing and self.sound is not None:
            try: self.sound(None, None, 0)
            except Exception as exc: self.error = str(exc)
        self.playing = False

class PCSignalClick:
    """One continuous, asynchronous WAV loop while a signal is selected."""
    def __init__(self, horn):
        self.horn=horn; self.signal=0; self.running=False; self.retry_at=0.
        self.source='기본 합성음'; self.warning=''; self.current=None; self.extra={}
        # A user-supplied PCM WAV beside the executable overrides the fallback.
        root=_audio_os.path.dirname(_audio_os.path.abspath(_audio_sys.executable if getattr(_audio_sys,'frozen',False) else _audio_sys.argv[0]))
        path=_audio_os.path.join(root,'turn_signal.wav')
        if _audio_os.path.isfile(path):
            try:
                with open(path,'rb') as f: data=f.read(16*1024*1024+1)
                self.validate_wave(data)
                self.wave=(C.create_unicode_buffer(path),0x20000)
                self.source='외부 WAV'
                horn.log('Indicator source: '+path)
                return
            except Exception as exc:
                self.warning='WAV 형식 오류'; horn.log('Indicator WAV rejected: '+str(exc))
        self.wave=horn.prepare_wave('indicator_loop',self.make_wave())
        horn.log('Indicator source: built-in synthetic mechanical loop (not a recording)')
    @staticmethod
    def validate_wave(data):
        if len(data)>16*1024*1024 or len(data)<44 or data[:4]!=b'RIFF' or data[8:12]!=b'WAVE':
            raise ValueError('Expected PCM WAV, <=16 MiB')
        end=_struct.unpack_from('<I',data,4)[0]+8
        if end>len(data): raise ValueError('Truncated WAV')
        pos=12; fmt=None; size=0
        while pos+8<=end:
            tag,n=_struct.unpack_from('<4sI',data,pos); pos+=8
            if pos+n>end: raise ValueError('Truncated WAV chunk')
            if tag==b'fmt ' and n>=16: fmt=_struct.unpack_from('<HHIIHH',data,pos)
            if tag==b'data': size=n
            pos+=n+(n&1)
        if not fmt or not size: raise ValueError('Missing audio data')
        kind,ch,rate,byte_rate,align,bits=fmt
        if kind!=1 or ch not in (1,2) or bits!=16 or not 8000<=rate<=48000 or align!=ch*2 or byte_rate!=rate*align or size%align:
            raise ValueError('Use uncompressed 16-bit PCM WAV, mono/stereo, 8–48 kHz')
        if not .2<=size/byte_rate<=30: raise ValueError('Use a 0.2–30 second loop')
    @staticmethod
    def make_wave():
        # Original synthetic fallback: short damped mechanical impacts, not beeps.
        # Two transients per one-second period match the existing 500 ms blink.
        rate=22050; pcm=bytearray(); seed=431816
        for i in range(int(rate*.8)):
            half=i//int(rate*.4); j=i%int(rate*.4); t=j/rate
            seed=(1664525*seed+1013904223)&0xffffffff
            noise=(seed/2147483648.-1.)
            f=780 if half==0 else 540
            attack=min(1.,j/7.)
            x=attack*(.64*noise*_horn_math.exp(-t*170)+.22*_horn_math.sin(2*_horn_math.pi*f*t)*_horn_math.exp(-t*105)+.14*_horn_math.sin(2*_horn_math.pi*180*t)*_horn_math.exp(-t*65))
            pcm.extend(_struct.pack('<h',int(28000*x)))
        fmt=_struct.pack('<HHIIHH',1,1,rate,rate*2,2,16)
        return b'RIFF'+_struct.pack('<I',36+len(pcm))+b'WAVEfmt '+_struct.pack('<I',16)+fmt+b'data'+_struct.pack('<I',len(pcm))+pcm
    def reset(self):
        if self.running and not self.horn.held and self.horn.sound is not None:
            try: self.horn.sound(None,None,0)
            except Exception as exc: self.horn.error=str(exc)
        self.running=False; self.current=None; self.signal=0; self.retry_at=0.
    def extra_wave(self,key):
        if key in self.extra: return self.extra[key]
        typ,band=key; rate=16000; pcm=bytearray()
        if typ=='rear':
            period=[0.85,0.55,0.3,0.15,0.2][band]; count=round(period*rate)
            for i in range(count):
                t=i/rate; on=band==4 or t<min(0.095,period*.55)
                vol=[0.20,0.32,0.48,0.66,0.85][band]
                env=min(1.,i/50.) if on else 0.
                if on and band!=4: env*=min(1.,max(0.,(min(.095,period*.55)-t)*rate/50.))
                pcm.extend(_struct.pack('<h',int(22000*vol*env*_horn_math.sin(2*_horn_math.pi*1000*t))))
        else:
            f=40+20*band; count=rate//2
            for i in range(count):
                t=i/rate; a=2*_horn_math.pi*f*t
                pcm.extend(_struct.pack('<h',int(2600*(_horn_math.sin(a)+.35*_horn_math.sin(2*a)+.18*_horn_math.sin(4*a)))))
        fmt=_struct.pack('<HHIIHH',1,1,rate,rate*2,2,16)
        data=b'RIFF'+_struct.pack('<I',36+len(pcm))+b'WAVEfmt '+_struct.pack('<I',16)+fmt+b'data'+_struct.pack('<I',len(pcm))+pcm
        self.extra[key]=self.horn.prepare_wave('%s_%s'%key,data); return self.extra[key]
    def observe(self, signal, lit, now, tele=None):
        # Single PlaySound channel: horn > rear warning > turn signal > synthetic engine.
        self.signal=signal
        if self.horn.held:
            self.running=False; self.current=None; self.retry_at=0.; return
        key=None
        if tele and tele['active']==3 and 0<=tele['distance']<=60:
            d=tele['distance']; key=('rear',4 if d<=20 else 3 if d<=30 else 2 if d<=40 else 1 if d<=50 else 0)
        elif signal: key=('signal',0)
        if key is None: self.reset(); return
        if key!=self.current:
            self.running=False; self.current=key; self.retry_at=0.
        if not self.running and now>=self.retry_at:
            self.running=self.horn.play(self.wave if key[0]=='signal' else self.extra_wave(key),loop=True)
            self.retry_at=now+1.0 if not self.running else 0.
            if not self.running and self.horn.sound is not None:
                try: self.horn.sound(None,None,0)
                except Exception: pass


def _signal_frames(buffer):
    """Peek at complete frames with the same framing as the original parser."""
    data = bytes(buffer)
    pos = 0
    while True:
        start = data.find(b'\xaa\x55',pos)
        if start < 0 or len(data)-start < 14: return
        if data[start+12:start+14] != b'\x55\xaa':
            pos = start+1
            continue
        yield _struct.unpack_from('<5H',data,start+2)
        pos = start+14

_orig_init=WheelMonitor.__init__
_orig_poll=WheelMonitor.poll
_orig_draw=WheelMonitor.draw_steering
_orig_service=WheelMonitor.service_serial
_orig_parse=WheelMonitor.parse_received_frames
_orig_toggle=WheelMonitor.toggle_serial
_orig_close=WheelMonitor.on_close
_orig_format=WheelMonitor.format_packet_values

class PDRWheelMonitor(WheelMonitor):
    def __init__(self):
        self.pdr_input=None; self.pdr_map={}; self.pdr_canvas=None; self.pdr_dialog=None
        self.pdr_status=None; self.pdr_seen_joy=False; self.pdr_error=''; self.pdr_last_ui=None; self.pdr_slot=None
        self.pc_horn=PCButtonHorn()
        self.pc_signal=PCSignalClick(self.pc_horn)
        super().__init__()
        # Reuse original label's exact grid cell and dimensions. The canvas is a child overlay.
        def find(w):
            for child in w.winfo_children():
                try:
                    if child.cget('text') in ('다이얼','Dial'): return child
                except (tk.TclError,AttributeError): pass
                nested=find(child)
                if nested is not None: return nested
            return None
        cell=find(self)
        if cell is None:
            messagebox.showerror('PDR','Original dial cell not found. Serial is locked.')
            return
        self.pdr_canvas=tk.Canvas(cell,bg='#292d34',highlightthickness=0,cursor='hand2')
        self.pdr_canvas.place(relx=0,rely=0,relwidth=1,relheight=1)
        self.pdr_canvas.bind('<Configure>',lambda e:self.pdr_render(True))
        self.pdr_canvas.bind('<Button-1>',lambda e:self.pdr_config())
        self.update_idletasks()
        try: self.pdr_input=DialInput(self)
        except Exception as e: self.pdr_error=str(e)
        self.pdr_render(True)
    def pdr_mode(self):
        d=self.pdr_input
        if d is None or not d.stable() or len(self.pdr_map)!=3: return 0
        return self.pdr_map.get(d.value,0)
    def pdr_serial_open(self):
        c=self.serial_connection
        return bool(c is not None and c.is_open)
    def pdr_render(self, force=False):
        c=self.pdr_canvas
        if c is None: return
        d=self.pdr_input; current=self.pdr_mode()
        english=self.language_var.get()=='English'
        value=d.value if d and d.stable() else 0
        err=self.pdr_error or (d.error if d else '')
        state=(current,value,tuple(sorted(self.pdr_map.items())),english,err,c.winfo_width(),c.winfo_height())
        if not force and state==self.pdr_last_ui: return
        self.pdr_last_ui=state
        w,h=max(1,c.winfo_width()),max(1,c.winfo_height()); c.delete('all')
        # Match the existing dark controls; three distinct status segments occupy the original dial cell.
        for i,m in enumerate((1,2,3)):
            a=3+(w-6)*i/3; b=3+(w-6)*(i+1)/3-2
            active=m==current
            c.create_rectangle(a,3,b,max(5,h-15),fill=COLORS[m] if active else '#343a44',outline='#555d68')
            c.create_text((a+b)/2,max(5,(h-12)/2),text=MODE_NAMES[m],fill='#111318' if active else '#aab0ba',font=('Consolas',12,'bold'))
        text=('ERR' if err else ('0x%02X'%(value<<6) if value else ('WAIT' if english else '대기')))
        if len(self.pdr_map)<3: text+=(' · SET' if english else ' · 설정')
        c.create_text(w/2,h-7,text=text,fill='#aab0ba',font=('Segoe UI',8))
        if self.pdr_status is not None:
            try: self.pdr_update_dialog()
            except tk.TclError: self.pdr_status=None
    def pdr_config(self):
        if self.pdr_dialog is not None and self.pdr_dialog.winfo_exists(): self.pdr_dialog.lift(); return
        win=tk.Toplevel(self); self.pdr_dialog=win; win.title('P · D · R / Dial'); win.resizable(False,False); win.transient(self)
        frame=ttk.Frame(win,padding=12); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='다이얼 위치를 고정한 후 모드를 지정하세요.\nHold the dial position, then assign P / D / R.').pack(anchor='w')
        self.pdr_status=tk.StringVar(value=''); ttk.Label(frame,textvariable=self.pdr_status,justify='left',font=('Consolas',10)).pack(anchor='w',pady=8)
        row=ttk.Frame(frame); row.pack(fill='x')
        for m in (1,2,3): ttk.Button(row,text='현재 위치 = '+MODE_NAMES[m],command=lambda x=m:self.pdr_assign(x)).pack(side='left',padx=3)
        row2=ttk.Frame(frame); row2.pack(fill='x',pady=(8,0))
        ttk.Button(row2,text='초기화 / Reset',command=self.pdr_reset).pack(side='left')
        ttk.Button(row2,text='HID 새로고침',command=self.pdr_refresh).pack(side='left',padx=5)
        ttk.Button(row2,text='닫기 / Close',command=win.destroy).pack(side='right')
        self.pdr_update_dialog()
    def pdr_update_dialog(self):
        d=self.pdr_input; raw='—'
        if d and d.stable(): raw='0x%02X'%(d.value<<6)
        lines=['HID 044F:B697 / report 07 / byte[10]', 'Raw: '+raw+'    Mode: '+MODE_NAMES[self.pdr_mode()]]
        lines += ['0x%02X  →  %s'%(n<<6,MODE_NAMES[self.pdr_map.get(n,0)]) for n in (1,2,3)]
        err=self.pdr_error or (d.error if d else '')
        if err: lines.append(err)
        if self.pdr_serial_open(): lines.append('Serial connected: mapping locked')
        self.pdr_status.set('\n'.join(lines))
    def pdr_assign(self,mode):
        if self.pdr_serial_open(): return messagebox.showwarning('PDR','시리얼 연결을 먼저 해제하세요.')
        d=self.pdr_input
        if not d or not d.stable(): return messagebox.showwarning('PDR','다이얼을 고정하고 원시 입력이 안정된 후 다시 시도하세요.')
        if d.value in self.pdr_map and self.pdr_map[d.value]!=mode:
            return messagebox.showwarning('PDR','이미 다른 모드에 지정된 위치입니다. 초기화 후 다시 설정하세요.')
        self.pdr_map={k:v for k,v in self.pdr_map.items() if v!=mode}; self.pdr_map[d.value]=mode; self.pdr_render(True)
    def pdr_reset(self):
        if self.pdr_serial_open(): return messagebox.showwarning('PDR','시리얼 연결을 먼저 해제하세요.')
        self.pdr_map.clear(); self.pdr_render(True)
    def pdr_refresh(self):
        if self.pdr_serial_open(): return messagebox.showwarning('PDR','시리얼 연결을 먼저 해제하세요.')
        self.pdr_map.clear()
        if self.pdr_input: self.pdr_input.refresh()
        else:
            try: self.pdr_input=DialInput(self); self.pdr_error=''
            except Exception as e: self.pdr_error=str(e)
        self.pdr_render(True)
    def draw_steering(self,raw):
        self.pdr_seen_joy=True
        return _orig_draw(self,raw)
    def poll(self):
        self.pdr_seen_joy=False
        try: return _orig_poll(self)
        finally:
            self.pdr_render()
    def parse_received_frames(self):
        # Read the Arduino RX-only flag; original parser retains its TX/RX UI.
        frames = list(_signal_frames(self.rx_buffer))
        result = _orig_parse(self)
        if frames and self.pdr_serial_open():
            now = _time.monotonic()
            # Use most recent actual state, not a burst of stale clicks.
            pass  # Dashboard owns audio
        return result
    def service_serial(self):
        if not self.pdr_serial_open():
            self.pc_signal.reset()
            return _orig_service(self)
        saved=self.latest_packet_values
        # Original monitor already inverts pedals: 0 released, 65535 fully pressed.
        valid=self.pdr_seen_joy and len(saved)==5 and self.device_id==self.pdr_slot and self.pdr_slot is not None
        mode=self.pdr_mode() if valid else 0
        if mode:
            x,b,a,buttons,pov=saved
            self.latest_packet_values=(x,b,a,(buttons&0x1fff)|(mode<<13),pov)
        else: self.latest_packet_values=(32768,65535,0,0,65535)
        try: return _orig_service(self)
        finally: self.latest_packet_values=saved
    def toggle_serial(self):
        self.pc_signal.reset()
        if self.pdr_serial_open():
            try: self.serial_connection.write(b'\xaa\x55'+_struct.pack('<5H',32768,65535,0,0,65535)+b'\x55\xaa')
            except Exception: pass
            return _orig_toggle(self)
        if self.pdr_mode()!=1 or not self.pdr_seen_joy:
            return messagebox.showwarning('PDR','다이얼 세 위치를 지정한 후 P 위치에서 연결하세요.')
        try:
            controllers=list_controllers()
            if len(controllers)!=1: raise ValueError('다른 게임 컨트롤러를 분리하세요.')
            if self.latest_packet_values[2]>1535: raise ValueError('가속 페달을 놓으세요.')
            if int(self.baud_var.get())!=9600 or not 1<=int(self.interval_var.get())<=100: raise ValueError('9600 baud, 1~100 ms 설정을 사용하세요.')
        except Exception as e: return messagebox.showwarning('PDR',str(e))
        if not messagebox.askyesno('PDR','동봉된 wheel_car PDR 스케치를 업로드했으며 모터 전원을 분리했습니까?\n기존 v4/v6 및 수정 전 wheel_car와는 호환되지 않습니다.'): return
        result=_orig_toggle(self)
        self.pdr_slot=self.device_id if self.pdr_serial_open() else None
        return result
    def format_packet_values(self,steering,brake,accel,buttons,pov):
        text=_orig_format(self,steering,brake,accel,buttons&0x1fff,pov)
        return text+'  PDR='+MODE_NAMES[(buttons>>13)&3]
    def on_close(self):
        self.pc_signal.reset()
        self.pc_horn.stop()
        if self.pdr_serial_open():
            try: self.serial_connection.write(b'\xaa\x55'+_struct.pack('<5H',32768,65535,0,0,65535)+b'\x55\xaa')
            except Exception: pass
        if self.pdr_input: self.pdr_input.close()
        return _orig_close(self)


# UI renderer and RX protocol; no Windows dependencies (preview/test compatible).
import tkinter as tk
import math

RPM_MAX_DISPLAY=8000   # RPM 칸의 최대값 (가상 RPM 100%에 해당)
BG='#0b1017'; PANEL='#131c27'; BORDER='#29394a'; TEXT='#edf3fa'; MUTED='#93a5b9'; GREEN='#55dfa1'; AMBER='#ffbe58'; RED='#ff6570'; BLUE='#75bafc'; DIM='#334453'

import struct

def decode_status(frame):
    if len(frame)!=11 or frame[:2]!=b'\xbb\x66' or frame[-2:]!=b'\x66\xbb': return None
    mode,gear,kmh,rpm,dist,flags=struct.unpack('<BBBBHB',frame[2:9])
    auto=bool(gear&0x40); gear&=0x3f
    if mode not in (0,1,255) or gear>2 or dist>999 or not flags&128: return None
    active={0:1,1:2,255:3}[mode]
    signal=3 if flags&1 else 1 if flags&2 else 2 if flags&4 else 0
    return dict(active=active,gear=gear+1,kmh=kmh,rpm=rpm,distance=dist,signal=signal,lit=bool(flags&16),brake=bool(flags&8),armed=bool(flags&32),reverse=bool(flags&64),auto=auto)

def split_frames(buffer):
    """Parse interleaved echo and status packets, retaining fragmented tails."""
    data=bytes(buffer); echoes=[]; states=[]; pos=0
    while pos<len(data):
        if data[pos:pos+2]==b'\xaa\x55': n=14; end=b'\x55\xaa'; is_status=False
        elif data[pos:pos+2]==b'\xbb\x66': n=11; end=b'\x66\xbb'; is_status=True
        elif pos==len(data)-1 and data[pos] in (0xaa,0xbb): break
        else: pos+=1; continue
        if len(data)-pos<n: break
        frame=data[pos:pos+n]
        if frame[-2:]!=end: pos+=1; continue
        (states if is_status else echoes).append(frame); pos+=n
    return echoes,states,data[pos:]

class HornFilter:
    def __init__(self, hold=0.03, samples=2):
        self.hold=hold; self.samples=samples; self.reset()
    def reset(self):
        self.ready=False; self.since=None; self.count=0; self.active=False
    def update(self, buttons, now):
        if buttons is None: self.reset(); return False
        if not buttons&0x10:
            self.ready=True; self.since=None; self.count=0; self.active=False
        elif self.ready:
            if self.since is None: self.since=now; self.count=0
            self.count+=1; self.active=self.count>=self.samples and now-self.since>=self.hold
        return self.active

class InputIndicators:
    """Offline input preview; actual state comes from Arduino when connected."""
    def __init__(self):
        self.gear=1; self.hazard=False; self.previous=None; self.previous_pov=None
        self.direction=0; self.turned=False; self.signal=0; self.since=0.; self.lit=False
    def update(self, values, now, mode=0):
        if values is None: self.__init__(); return
        steer,brake,accel,buttons,pov=values; buttons &= 0x1fff
        rising=0 if self.previous is None else buttons & ~self.previous
        oldpov=self.previous_pov; self.previous=buttons; self.previous_pov=pov
        if mode==2 and buttons&3!=3:
            if rising&1: self.gear=max(1,self.gear-1)
            if rising&2: self.gear=min(3,self.gear+1)
        if rising&32: self.hazard=not self.hazard
        if oldpov is not None and pov!=oldpov and pov in (27000,9000):
            d=-1 if pov==27000 else 1
            self.direction=0 if self.direction==d else d; self.turned=False
        if self.direction:
            turned=self.direction*(steer-32768)
            if turned>12000: self.turned=True
            elif self.turned and turned<5000: self.direction=0; self.turned=False
        signal=3 if self.hazard else 1 if self.direction==-1 else 2 if self.direction==1 else 0
        if signal!=self.signal: self.signal=signal; self.since=now
        self.lit=bool(signal and int(max(0.,now-self.since)/0.4)%2==0)

def command_values(values,mode):
    if not values or mode not in (1,2,3): return (32768,65535,0,0,65535)
    x,b,a,buttons,pov=values
    return x,b,a,(buttons&0x1fff)|(mode<<13),pov

class Cluster(tk.Canvas):
    def __init__(self, master):
        super().__init__(master,bg=BG,highlightthickness=0)
        self.state={}; self.last=None
        self.bind('<Configure>',lambda e:self.render(True))
    def update_state(self, state):
        self.state=state; self.render()
    def render(self, force=False):
        w,h=self.winfo_width(),self.winfo_height()
        if w<50 or h<50:return
        sig=(w,h,repr(self.state))
        if not force and sig==self.last:return
        self.last=sig; self.delete('all')
        s=self.state; scale=min(w/1120,h/680); ox=(w-1120*scale)/2; oy=(h-680*scale)/2
        def xy(x,y):return ox+x*scale,oy+y*scale
        def rect(x,y,x2,y2,fill=PANEL,outline=BORDER,width=1):
            self.create_rectangle(*xy(x,y),*xy(x2,y2),fill=fill,outline=outline,width=max(1,width*scale))
        def line(*coords,fill=BORDER,width=1):
            self.create_line(*[v for i in range(0,len(coords),2) for v in xy(coords[i],coords[i+1])],fill=fill,width=max(1,width*scale))
        def txt(x,y,t,size=16,color=TEXT,bold=False,anchor='center'):
            self.create_text(*xy(x,y),text=t,fill=color,anchor=anchor,font=('맑은 고딕',max(8,round(size*scale)), 'bold' if bold else 'normal'))
        def oval(x,y,x2,y2,fill='',outline=BORDER,width=1):
            self.create_oval(*xy(x,y),*xy(x2,y2),fill=fill,outline=outline,width=max(1,width*scale))
        def poly(coords,fill,outline=''):
            self.create_polygon(*[v for i in range(0,len(coords),2) for v in xy(coords[i],coords[i+1])],fill=fill,outline=outline)
        def panel(x,y,x2,y2,title):
            rect(x,y,x2,y2); txt(x+18,y+23,title,12,MUTED,True,'w')
        def lamp(x,y,direction,lit):
            c=GREEN if lit else DIM
            a=[(-45,0),(-13,-25),(-13,-12),(45,-12),(45,12),(-13,12),(-13,25)]
            if direction==1:a=[(-a,b) for a,b in a]
            poly([v for a,b in a for v in (x+a,y+b)],c)
        def pedal(x,y,title,value,color,label=None):
            panel(x,y,x+334,y+116,title)
            txt(x+312,y+28,'—' if value is None else (label if label is not None else f'{value}%'),22,color if value is not None else MUTED,True,'e')
            for i in range(20):
                rect(x+18+i*15,y+65,x+30+i*15,y+91,color if value is not None and value >= (i+1)*5 else DIM,'')
        tele=s.get('tele'); mode=s.get('mode',0); active=tele['active'] if tele else 0
        sigmode=s.get('signal',0); lit=s.get('lit',False); shown_gear=s.get('gear',1); requested={0:'—',1:'P',2:'D',3:'R'}
        rect(0,0,1120,680,BG,''); txt(30,26,'VEHICLE  /  CONTROL',19,TEXT,True,'w')
        txt(1090,26,'LIVE  ·  차량 계기판',12,MUTED,True,'e'); line(30,48,1090,48)
        # Top left / right directional output, center drive state.
        panel(30,68,364,306,'방향지시등  /  십자키'); lamp(112,134,0,lit and sigmode in (1,3)); lamp(282,134,1,lit and sigmode in (2,3))
        txt(112,183,'좌측',13,MUTED); txt(282,183,'우측',13,MUTED)
        txt(197,199,('출력 확인: '+('점등' if tele['lit'] else '소등')) if tele else '실제 출력 미확인',9,MUTED)
        line(48,207,346,207)
        hc=RED if sigmode==3 else DIM; poly([86,227,106,263,66,263],hc); poly([86,236,98,257,74,257],PANEL)
        txt(116,245,'비상등  /  버튼 6',13,RED if sigmode==3 else MUTED,True,'w'); txt(346,245,'ON' if sigmode==3 else ('OFF' if s.get('joy') else '—'),14,RED if sigmode==3 else MUTED,True,'e')
        txt(49,283,'브레이크 / 후진등',13,MUTED,False,'w'); txt(346,283,'ON' if tele and tele['brake'] else ('OFF' if tele else '—'),14,BLUE if tele and tele['brake'] else MUTED,True,'e')
        panel(384,68,736,306,'주행 모드  /  선택 기어');
        for i,k in enumerate((1,2,3)):
            x=404+i*108; col={1:AMBER,2:GREEN,3:RED}[k]; rect(x,108,x+98,184,col if mode==k else BG,col if mode==k else BORDER,2)
            txt(x+49,146,requested[k],35,BG if mode==k else MUTED,True)
        txt(404,206,'실제 제어: '+(requested[active]+(' '+str(tele['gear'])+'단' if active==2 else '') if tele else '—'),12,TEXT,False,'w'); txt(716,206,'1: −  /  2: +',11,MUTED,False,'e')
        if tele and tele.get('auto') and active==2:
            rect(404,233,718,281,GREEN,GREEN); txt(561,257,'AUTO   ·   현재 '+str(shown_gear)+'단',18,BG,True)
        else:
          for i,k in enumerate((1,2,3)):
            x=404+i*108; on=shown_gear==k; rect(x,233,x+98,281,GREEN if on else BG,GREEN if on else BORDER)
            txt(x+49,257,str(k)+'단',18,BG if on else MUTED,True)
        panel(756,68,1090,306,'조향'); steer=s.get('steer'); angle=0 if steer is None else (steer-32768)/32768*100
        cx,cy=923,165; oval(cx-57,cy-57,cx+57,cy+57,outline=DIM,width=10); oval(cx-12,cy-12,cx+12,cy+12,fill=BLUE if steer is not None else DIM,outline='')
        rad=math.radians(angle*0.9)
        for a in (0,120,240):
            r=rad+math.radians(a); line(cx+12*math.cos(r),cy+12*math.sin(r),cx+46*math.cos(r),cy+46*math.sin(r),fill=BLUE if steer is not None else DIM,width=7)
        txt(cx,248,'—' if steer is None else ('좌측' if angle < -10 else '우측' if angle>10 else '중앙'),20,BLUE if steer is not None else MUTED,True)
        txt(cx,279,'입력 '+('—' if steer is None else f'{abs(angle):.0f}%'),12,MUTED)
        (pedal(30,326,'엔진 RPM (가상)',round(tele['rpm']*100/255),GREEN,f"{round(tele['rpm']*RPM_MAX_DISPLAY/255)} rpm") if (tele and tele['armed']) else pedal(30,326,'가속 페달',s.get('accel'),GREEN)); pedal(756,326,'브레이크 페달',s.get('brake'),RED)
        panel(30,462,364,594,'클락션  /  버튼 5'); hon=s.get('horn',False); col=BLUE if hon else DIM
        poly([57,514,80,514,105,496,105,552,80,536,57,536],col)
        for r in (12,23): self.create_arc(*xy(102-r,525-r),*xy(102+r,525+r),start=-50,extent=100,style='arc',outline=col,width=max(1,3*scale))
        txt(340,532,'작동 중' if hon else '대기',22,BLUE if hon else MUTED,True,'e')
        # Parking sensor: only real measurements; no echo is not safe clearance.
        panel(384,326,736,594,'후방 센서  /  60 cm'); dist=tele['distance'] if tele else 0
        if mode!=3: value='—'; note='R 모드에서 측정'; c=MUTED
        elif not tele or dist==999: value='—'; note='유효 거리 없음'; c=MUTED
        elif dist>60: value=f'{dist} cm'; note='감속 범위 밖'; c=GREEN
        else: value=f'{dist} cm'; note='자동 중립 명령' if dist<=20 else '후진 감속 구간'; c=RED if dist<=20 else AMBER
        txt(560,384,value,31,c,True); txt(560,420,note,12,MUTED)
        rect(507,444,613,478,DIM,''); rect(514,466,535,473,RED if tele and tele['reverse'] else MUTED,''); rect(585,466,606,473,RED if tele and tele['reverse'] else MUTED,'')
        count=0 if mode!=3 or not 0<=dist<=60 else min(5,5-max(0,dist-1)//12)
        for i in range(5):
            r=45+i*16; self.create_arc(*xy(560-r,465-r*.55),*xy(560+r,465+r*.75),start=205,extent=130,style='arc',outline=c if i<count else DIM,width=max(1,5*scale))
        panel(756,462,1090,594,'구동 상태');
        msg='대기 / 미확인' if not tele else ('주행 허용' if tele['armed'] and active in (2,3) else '중립 / 잠금')
        txt(923,521,msg,20,GREEN if tele and tele['armed'] and active in (2,3) else AMBER if tele else MUTED,True)
        txt(923,560,('가상 속도 %d km/h  ·  RPM 지표 %d%%' % (tele['kmh'],round(tele['rpm']*100/255))) if tele else '실측 속도 및 정차 여부는 미측정',11,MUTED)
        line(30,616,1090,616)
        for x,label,ok in ((43,'컨트롤러',s.get('joy')),(243,'Arduino 응답',bool(tele))):
            oval(x,638,x+11,649,fill=GREEN if ok else RED,outline=''); txt(x+20,643,label+'  '+('연결' if ok else '대기'),12,TEXT,False,'w')
        txt(505,643,s.get('status',''),10,MUTED,False,'w')

# Loaded after original monitor and PDR/horn patch.
class DashboardMonitor(PDRWheelMonitor):
    def __init__(self):
        self.cluster=None; self.cluster_frame=None; self.show_button=None
        self.telemetry=None; self.telemetry_at=-1e9; self.telemetry_link=None
        self.indicators=InputIndicators(); self.rx_frames=0; self.audio_source=None
        self.horn_filter=HornFilter(); self.horn_active=False; self.last_horn_log=None; self.audio_label=None
        super().__init__()
        self.title('Vehicle Dashboard | wheel_car PDR')
        self.update_idletasks(); self.settings_geometry=self.geometry()
        self.resizable(True,True); self.minsize(760,520); self.geometry('1120x745')
        self.cluster_frame=tk.Frame(self,bg=BG)
        toolbar=tk.Frame(self.cluster_frame,bg=BG); toolbar.pack(fill='x',padx=24,pady=(8,0))
        def btn(text,func):
            return tk.Button(toolbar,text=text,command=func,bg=PANEL,fg=TEXT,activebackground=BORDER,activeforeground=TEXT,relief='flat',padx=13,pady=7,font=('맑은 고딕',10))
        btn('연결 / 원본 설정 (F2)',self.toggle_dashboard).pack(side='left',padx=(0,8))
        btn('P·D·R 위치 설정',self.pdr_config).pack(side='left',padx=(0,8))
        btn('COM 연결 / 해제',self.toggle_serial).pack(side='left',padx=(0,8))
        self.audio_label=tk.Label(toolbar,text='PC 소리',bg=BG,fg=MUTED,font=('맑은 고딕',9)); self.audio_label.pack(side='right')
        self.cluster=Cluster(self.cluster_frame); self.cluster.pack(fill='both',expand=True)
        self.cluster_frame.place(x=0,y=0,relwidth=1,relheight=1); self.cluster_frame.lift()
        self.show_button=tk.Button(self,text='계기판 (F2)',command=self.toggle_dashboard,bg=BG,fg=TEXT,relief='flat',padx=8,pady=4)
        self.bind('<F2>',lambda e:self.toggle_dashboard())
        self.render_cluster()
    def toggle_dashboard(self):
        if self.cluster_frame.winfo_ismapped():
            self.cluster_frame.place_forget(); self.show_button.place(relx=1,x=-8,y=4,anchor='ne'); self.show_button.lift()
        else:
            self.show_button.place_forget(); self.cluster_frame.place(x=0,y=0,relwidth=1,relheight=1); self.cluster_frame.lift(); self.render_cluster()
    def pdr_mode(self):
        # Calibration requires stable input. Once connected, immediate valid position
        # is safe: the Arduino itself enforces neutral and direction interlocks.
        d=self.pdr_input
        if getattr(self, "serial_connection", None) is not None and self.pdr_serial_open() and d is not None and d.device is not None and _time.monotonic()-d.last<=FRESH and len(self.pdr_map)==3:
            return self.pdr_map.get(d.value,0)
        return super().pdr_mode()
    def clear_telemetry(self):
        self.telemetry=None; self.telemetry_at=-1e9; self.telemetry_link=None
    def fresh_telemetry(self):
        return self.telemetry if self.pdr_serial_open() and self.serial_connection is self.telemetry_link and _time.monotonic()-self.telemetry_at<0.35 else None
    def parse_received_frames(self):
        echoes,states,tail=split_frames(self.rx_buffer)
        # Preserve original raw echo display without letting its old parser consume status bytes.
        original=self.rx_buffer
        self.rx_buffer=bytearray(b''.join(echoes))
        try: result=_orig_parse(self) if echoes else None
        finally:
            self.rx_buffer=original
            if isinstance(original,bytearray): original[:]=tail
            else: self.rx_buffer=tail
        if self.pdr_serial_open():
            for frame in states:
                t=decode_status(frame)
                if t is not None:
                    self.telemetry=t; self.telemetry_at=_time.monotonic(); self.telemetry_link=self.serial_connection; self.rx_frames+=1
        return result
    def service_serial(self):
        if not self.pdr_serial_open():
            self.clear_telemetry(); return _orig_service(self)
        saved=self.latest_packet_values
        valid=self.pdr_seen_joy and len(saved)==5 and self.device_id==self.pdr_slot and self.pdr_slot is not None and self.fresh_telemetry() is not None
        mode=self.pdr_mode() if valid else 0
        self.latest_packet_values=command_values(saved,mode)
        try: return _orig_service(self)
        finally: self.latest_packet_values=saved
    def toggle_serial(self):
        self.clear_telemetry()
        was_open=self.pdr_serial_open()
        result=super().toggle_serial()
        if not was_open and self.pdr_serial_open():
            self.indicators=InputIndicators()
            self.pc_signal.reset()
        return result
    def poll(self):
        try:return super().poll()
        finally:
            v=getattr(self,'latest_packet_values',())
            joy=self.pdr_seen_joy and len(v)==5
            now=_time.monotonic()
            self.indicators.update(v if joy else None,now,self.pdr_mode() if joy else 0)
            # A single sample per real poll, never from the serial service.
            self.horn_active=self.horn_filter.update(v[3] if joy else None,now)
            raw=bool(joy and v[3]&0x10)
            logstate=(joy,raw,self.horn_active)
            if logstate!=self.last_horn_log:
                self.pc_horn.log('joy=%s raw5=%s accepted=%s buttons=%s steer=%s dial=%s' % (joy,raw,self.horn_active,hex(v[3]) if joy else '-',v[0] if joy else '-',getattr(getattr(self,'pdr_input',None),'value',None)))
                self.last_horn_log=logstate
            self.pc_horn.update(self.horn_active)
            if joy:
                t=self.fresh_telemetry()
                sig=t['signal'] if t else self.indicators.signal
                lit=t['lit'] if t else self.indicators.lit
                self.pc_signal.observe(sig,lit,now,t)
            else:
                self.pc_signal.reset()
            if self.audio_label is not None:
                self.audio_label.config(text='PC 소리 오류 (로그 확인)' if self.pc_horn.error else 'PC 소리 · '+getattr(self.pc_signal,'source','준비')+(' (WAV 오류)' if getattr(self.pc_signal,'warning','') else ''),fg=RED if self.pc_horn.error or getattr(self.pc_signal,'warning','') else MUTED)
            if self.cluster is not None:self.render_cluster()
    def format_packet_values(self,steering,brake,accel,buttons,pov):
        return super().format_packet_values(steering,brake,accel,buttons,pov)
    def render_cluster(self):
        if self.cluster is None or not self.cluster_frame.winfo_ismapped():return
        v=getattr(self,'latest_packet_values',()); joy=self.pdr_seen_joy and len(v)==5
        t=self.fresh_telemetry(); mode=self.pdr_mode() if joy else 0
        actual=bool(t and mode and self.device_id==self.pdr_slot)
        if not self.pdr_serial_open(): status='입력 표시 · COM 미연결 (실제 출력 아님)'
        elif not t: status='구동 차단 · 전용 Arduino 응답 없음'
        elif not mode: status='구동 차단 · PDR 설정 또는 HID 입력 확인'
        elif not actual: status='구동 차단 · 컨트롤러 연결 확인'
        else: status='입력 전송 · Arduino 실제 상태 수신'
        gear=t['gear'] if t else self.indicators.gear
        signal=t['signal'] if t else self.indicators.signal
        lit=t['lit'] if t else self.indicators.lit
        self.cluster.update_state(dict(joy=joy,mode=mode,steer=v[0] if joy else None,accel=round(v[2]*100/65535) if joy else None,brake=round(v[1]*100/65535) if joy else None,horn=self.horn_active,tele=t,status=status,gear=gear,signal=signal,lit=lit,actual_signals=False,actual_gear=False))



# =====================================================================
# 엔진 RPM 소리: 처음에 만들었던 부드러운 실시간 합성 엔진음 (numpy + sounddevice)
# 계기판의 원래 엔진음(PlaySound 한 채널)은 끄고, 이 소리를 따로 재생한다.
# 그래서 방향지시등/비상등/경적과 동시에 나도 엔진음이 끊기지 않는다.
# P 모드에서 엑셀을 밟으면 RPM이 올라가며 소리도 올라간다. 필요 패키지: pip install numpy sounddevice
# =====================================================================
import threading as _eth
try:
    import numpy as _enp
    import sounddevice as _esd
    _ENGINE_IMPORT_ERROR = ''
except Exception as _engine_error:
    _enp = None
    _esd = None
    _ENGINE_IMPORT_ERROR = str(_engine_error)

ENGINE_SAMPLE_RATE = 44100
ENGINE_CYLINDERS = 4        # 4기통 느낌 (6으로 하면 더 부드럽고 높은 소리)
ENGINE_IDLE_RPM = 900.0     # 가상 RPM 0%에 해당하는 엔진 회전수
ENGINE_MAX_RPM = 6500.0     # 가상 RPM 100%에 해당하는 엔진 회전수
ENGINE_VOLUME = 0.30        # RPM 최대일 때 소리 크기
ENGINE_IDLE_VOLUME = 0.0    # RPM 0일 때 공회전 소리 크기 (0 = 무음, 0.05 정도면 공회전 소리가 남)
ENGINE_NOISE = 1.0          # 흡기/배기 바람 소리 비율 (0이면 순수 배음만)


class EngineSound:
    """4행정 엔진 느낌의 실시간 합성음.
    점화 주파수(= 회전수 / 60 x 기통수 / 2)의 배음을 배기관 공명(formant) 모양으로 섞고,
    RPM이 높을수록 밝아지게 하며, 실린더 불균형 떨림과 흡기 바람 소리를 더한다."""
    def __init__(self):
        self._lock = _eth.Lock()
        self._target = 0.0
        self._rpm = 0.0
        self._phase = 0.0
        self._jitter = 0.0
        self._stream = None
        self.mute = False
        rng = _enp.random.RandomState(7) if _enp is not None else None
        self._rng = rng
        self._phi = rng.uniform(0, 2 * _enp.pi, 64) if rng is not None else None

    def start(self):
        if _esd is None or _enp is None:
            return False
        try:
            self._stream = _esd.OutputStream(samplerate=ENGINE_SAMPLE_RATE, channels=1, dtype='float32',
                                             blocksize=512, callback=self._callback)
            self._stream.start()
            return True
        except Exception:
            self._stream = None
            return False

    def stop(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def update(self, rpm):
        """rpm: 0.0 ~ 1.0"""
        with self._lock:
            self._target = min(1.0, max(0.0, rpm))

    def render(self, n):
        np_ = _enp
        with self._lock:
            target = self._target
        prev = self._rpm
        # 엔진은 관성이 있어서 올라갈 때보다 내려갈 때 더 천천히 변한다
        new = prev + (target - prev) * (0.18 if target > prev else 0.07)
        self._rpm = new
        rpms = np_.linspace(prev, new, n)
        erpm = ENGINE_IDLE_RPM + (ENGINE_MAX_RPM - ENGINE_IDLE_RPM) * rpms
        self._jitter = 0.9 * self._jitter + 0.1 * float(self._rng.randn()) * 0.012
        fire = erpm / 60.0 * ENGINE_CYLINDERS / 2.0 * (1.0 + self._jitter)   # 점화 주파수 (Hz)
        phase = self._phase + np_.cumsum(2 * np_.pi * fire / ENGINE_SAMPLE_RATE)
        self._phase = float(phase[-1] % (2 * np_.pi * 2))
        f_mean = float(fire.mean())
        bright = 600.0 + 1800.0 * new                        # RPM이 높을수록 밝은(고음 많은) 소리
        wave = np_.zeros(n)
        power = 0.0
        for k in range(1, 48):
            fk = k * f_mean
            if fk > 6000.0:
                break
            amp = k ** -0.75
            amp *= 1.0 + 2.8 * np_.exp(-((fk - 320.0) / 240.0) ** 2) + 2.2 * np_.exp(-((fk - 900.0) / 420.0) ** 2)
            amp *= np_.exp(-(fk / bright) ** 2)
            wave += amp * np_.sin(k * phase + self._phi[k])
            power += amp * amp
        wave /= np_.sqrt(max(power, 1e-9)) * 1.6
        wave *= 1.0 + 0.14 * np_.sin(0.5 * phase)             # 실린더마다 힘이 조금씩 달라 생기는 울렁임
        noise = self._rng.randn(n)
        noise = np_.convolve(noise, np_.ones(16) / 16.0, mode='same') * 4.0     # 저역 통과: 거친 바람 소리
        noise *= ENGINE_NOISE * (0.03 + 0.10 * rpms)
        out = (wave + noise) * (ENGINE_IDLE_VOLUME + (ENGINE_VOLUME - ENGINE_IDLE_VOLUME) * rpms ** 0.85)
        return np_.tanh(out * 1.4).astype(np_.float32)

    def _callback(self, outdata, frames, _time_info, _status):
        samples = self.render(frames)
        outdata[:, 0] = 0.0 if self.mute else samples


# =====================================================================
# 후면카메라: 계기판의 '후방 센서' 칸 안에 영상을 넣는다.
# R 모드(다이얼 R)에서 영상 + 주차 보조선 + 후방 거리가 표시되고,
# 다른 모드에서는 원래 후방 센서 표시가 그대로 보인다 ('항상 표시'를 켜면 영상만 계속 표시).
# 필요 패키지: pip install opencv-python numpy   (없으면 카메라만 꺼지고 나머지는 정상 동작)
# =====================================================================
import threading as _cth
import base64 as _cb64
try:
    import cv2 as _cv2
    import numpy as _np
    _CAM_IMPORT_ERROR = ''
except Exception as _cam_error:
    _cv2 = None
    _np = None
    _CAM_IMPORT_ERROR = str(_cam_error)

CAMERA_SOURCE = 0              # 시작할 때 쓸 카메라 번호 (앱에서 바꿀 수 있음, 폰 IP 카메라 주소도 가능)
CAMERA_MIRROR = True           # 후방 카메라처럼 좌우 반전해서 보여줌
CAMERA_CAPTURE_WIDTH = 1280    # C920 해상도 (지연이 크면 640 x 480으로 낮추세요)
CAMERA_CAPTURE_HEIGHT = 720
CAMERA_STORE_WIDTH = 640       # 화면에 쓰기 전 줄여 두는 폭 (작을수록 가벼움)
CAMERA_MAX_SCAN = 5            # 카메라 검색: 0 ~ (이 값 - 1)번까지 확인
CAM_SLOW_CM = 60               # 이 거리 안: 노랑 (아두이노 SLOW_DIST_CM과 같게)
CAM_STOP_CM = 20               # 이 거리 이하: 빨강 + 테두리 (아두이노 STOP_DIST_CM과 같게)


def _cam_parse_source(text):
    text = str(text).strip()
    if text.isdigit():
        return int(text)
    tail = text.split()[-1] if text.split() else ''
    if text.startswith('카메라') and tail.isdigit():
        return int(tail)
    return text


def _cam_label(source):
    return '카메라 %d' % source if isinstance(source, int) else str(source)


def _cam_open(source):
    if isinstance(source, int):
        cap = _cv2.VideoCapture(source, _cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release()
            cap = _cv2.VideoCapture(source)
        if cap.isOpened():
            cap.set(_cv2.CAP_PROP_FOURCC, _cv2.VideoWriter_fourcc(*'MJPG'))
            cap.set(_cv2.CAP_PROP_FRAME_WIDTH, CAMERA_CAPTURE_WIDTH)
            cap.set(_cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_CAPTURE_HEIGHT)
            cap.set(_cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap
    return _cv2.VideoCapture(source)


def _cam_scan(current=None):
    """쓸 수 있는 카메라 번호 목록. 지금 쓰는 번호는 이미 열려 있어서 열어 보지 않고 포함한다."""
    found = []
    for index in range(CAMERA_MAX_SCAN):
        if index == current:
            found.append(index)
            continue
        cap = None
        try:
            cap = _cv2.VideoCapture(index, _cv2.CAP_DSHOW)
            if cap.isOpened() and cap.read()[0]:
                found.append(index)
        except Exception:
            pass
        finally:
            if cap is not None:
                cap.release()
    return found


def _cam_overlay(frame, dist_cm):
    """R 표시, 후방 거리, 주차 보조선을 영상 위에 그린다 (BGR 이미지를 직접 수정)."""
    h, w = frame.shape[:2]
    k = max(0.5, h / 360.0)
    if dist_cm >= 999 or dist_cm > CAM_SLOW_CM:
        color = (110, 220, 85)      # 초록
    elif dist_cm > CAM_STOP_CM:
        color = (0, 190, 255)       # 노랑
    else:
        color = (90, 90, 255)       # 빨강
    thick = max(1, int(round(2 * k)))
    top_y, bottom_y = 0.55, 0.88
    top_x, bottom_x = 0.22, 0.12
    _cv2.line(frame, (int(w * top_x), int(h * top_y)), (int(w * bottom_x), int(h * bottom_y)), color, thick)
    _cv2.line(frame, (int(w * (1 - top_x)), int(h * top_y)), (int(w * (1 - bottom_x)), int(h * bottom_y)), color, thick)
    for ratio in (0.55, 0.715, 0.88):
        t = (ratio - top_y) / (bottom_y - top_y)
        left = w * (top_x + (bottom_x - top_x) * t)
        y = int(h * ratio)
        _cv2.line(frame, (int(left), y), (int(w - left), y), color, thick)
    _cv2.putText(frame, 'R', (int(12 * k), int(44 * k)), _cv2.FONT_HERSHEY_SIMPLEX, 1.5 * k, (255, 255, 255), max(1, int(3 * k)))
    text = '--- cm' if dist_cm >= 999 else '%d cm' % dist_cm
    _cv2.putText(frame, text, (int(12 * k), h - int(14 * k)), _cv2.FONT_HERSHEY_SIMPLEX, 1.1 * k, color, max(1, int(3 * k)))
    if dist_cm <= CAM_STOP_CM:
        _cv2.rectangle(frame, (2, 2), (w - 3, h - 3), color, max(2, int(6 * k)))
    return frame


def _cam_compose(frame, box_w, box_h, dist_cm, is_reverse):
    """영상을 칸 크기에 맞춰 줄이고(비율 유지, 검은 여백) 보조선을 그린 뒤 PNG 바이트로 만든다."""
    h, w = frame.shape[:2]
    s = min(box_w / w, box_h / h)
    nw, nh = max(1, int(w * s)), max(1, int(h * s))
    small = _cv2.resize(frame, (nw, nh), interpolation=_cv2.INTER_AREA)
    if is_reverse:
        _cam_overlay(small, dist_cm)
    canvas = _np.zeros((box_h, box_w, 3), dtype=_np.uint8)
    y0, x0 = (box_h - nh) // 2, (box_w - nw) // 2
    canvas[y0:y0 + nh, x0:x0 + nw] = small
    ok, buf = _cv2.imencode('.png', canvas, [_cv2.IMWRITE_PNG_COMPRESSION, 1])
    return buf.tobytes() if ok else None


class CameraFeed:
    """카메라를 읽어 최신 프레임만 보관하는 스레드 (화면 갱신은 UI 쪽에서)."""
    def __init__(self):
        self.lock = _cth.Lock()
        self.frame = None
        self.seq = 0
        self.source = CAMERA_SOURCE
        self.enabled = True
        self.status = '대기'
        self._gen = 0
        self._stop = False
        self._thread = _cth.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop = True

    def set_source(self, source):
        self.source = source
        self._gen += 1
        with self.lock:
            self.frame = None

    def latest(self):
        with self.lock:
            return self.seq, self.frame

    def _run(self):
        cap = None
        gen = -1
        fails = 0
        while not self._stop:
            try:
                if not self.enabled:
                    if cap is not None:
                        cap.release()
                        cap = None
                    self.status = '꺼짐'
                    with self.lock:
                        self.frame = None
                    _time.sleep(0.2)
                    continue
                if cap is None or gen != self._gen:
                    if cap is not None:
                        cap.release()
                        cap = None
                    gen = self._gen
                    self.status = '연결 중...'
                    cap = _cam_open(self.source)
                    if not cap.isOpened():
                        cap.release()
                        cap = None
                        self.status = '카메라를 열 수 없음'
                        _time.sleep(1.0)
                        continue
                    self.status = '연결됨'
                    fails = 0
                ok, frame = cap.read()
                if not ok or frame is None:
                    fails += 1
                    if fails > 30:
                        cap.release()
                        cap = None
                        self.status = '끊김, 다시 시도 중...'
                        _time.sleep(0.5)
                    else:
                        _time.sleep(0.01)
                    continue
                fails = 0
                h, w = frame.shape[:2]
                if w > CAMERA_STORE_WIDTH:
                    frame = _cv2.resize(frame, (CAMERA_STORE_WIDTH, int(h * CAMERA_STORE_WIDTH / w)), interpolation=_cv2.INTER_AREA)
                if CAMERA_MIRROR:
                    frame = _cv2.flip(frame, 1)
                with self.lock:
                    self.frame = frame
                    self.seq += 1
            except Exception as error:
                self.status = '오류: %s' % error
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
                    cap = None
                _time.sleep(1.0)
        if cap is not None:
            cap.release()


class CameraCluster(Cluster):
    """계기판 캔버스에 '후방 센서' 칸 크기로 영상을 얹는다."""
    BOX = (394, 362, 726, 584)    # 후방 센서 패널 안쪽 (계기판 설계 좌표)

    def __init__(self, master):
        self.cam_photo = None
        self.cam_visible = False
        super().__init__(master)

    def _geometry(self):
        w, h = self.winfo_width(), self.winfo_height()
        scale = min(w / 1120, h / 680)
        ox, oy = (w - 1120 * scale) / 2, (h - 680 * scale) / 2
        x1, y1 = ox + self.BOX[0] * scale, oy + self.BOX[1] * scale
        x2, y2 = ox + self.BOX[2] * scale, oy + self.BOX[3] * scale
        return int(x1), int(y1), int(x2 - x1), int(y2 - y1)

    def box_size(self):
        _, _, bw, bh = self._geometry()
        return bw, bh

    def render(self, force=False):
        before = self.last
        super().render(force)
        if force or self.last != before:   # 전체를 다시 그렸으면 영상도 다시 얹는다
            self._draw_camera()

    def _draw_camera(self):
        self.delete('cam')
        if self.cam_visible and self.cam_photo is not None:
            x, y, _, _ = self._geometry()
            self.create_image(x, y, image=self.cam_photo, anchor='nw', tags='cam')

    def set_camera(self, photo, visible):
        self.cam_photo = photo
        self.cam_visible = visible
        self._draw_camera()


Cluster = CameraCluster   # DashboardMonitor가 이 영상 지원 계기판을 쓰게 한다


class CameraDashboardMonitor(DashboardMonitor):
    def __init__(self):
        self.cam_feed = None
        self.cam_last_status = None
        self.cam_scan_result = None
        self.cam_scanning = False
        self.cam_last_draw = 0.0
        self.engine = None
        super().__init__()
        self._init_engine_sound()
        self._init_camera_ui()

    def _init_engine_sound(self):
        toolbar = self.cluster_frame.winfo_children()[0]
        self.engine_on = tk.BooleanVar(value=True)
        self.engine_label = tk.Label(toolbar, text='', bg=BG, fg=MUTED, font=('맑은 고딕', 9))
        self.engine_label.pack(side='right', padx=(0, 12))
        engine = EngineSound()
        if engine.start():
            self.engine = engine
            tk.Checkbutton(toolbar, text='엔진음', variable=self.engine_on, command=self.engine_toggle,
                           bg=BG, fg=TEXT, selectcolor=PANEL, activebackground=BG, activeforeground=TEXT,
                           font=('맑은 고딕', 10)).pack(side='left', padx=(8, 0))
        else:
            self.engine_label.config(text='엔진음 사용 불가: pip install numpy sounddevice', fg=RED)

    def engine_toggle(self):
        if self.engine is not None:
            self.engine.mute = not self.engine_on.get()

    def _engine_tick(self):
        engine = self.engine
        if engine is None:
            return
        tele = self.fresh_telemetry()
        # 아두이노 응답이 있고 시동이 걸린 상태에서만 RPM 소리 (P 모드에서도 엑셀을 밟으면 올라감)
        engine.update(tele['rpm'] / 255.0 if tele and tele['armed'] else 0.0)

    def poll(self):
        try:
            return super().poll()
        finally:
            self._engine_tick()

    def _init_camera_ui(self):
        toolbar = self.cluster_frame.winfo_children()[0]
        self.cam_label = tk.Label(toolbar, text='', bg=BG, fg=MUTED, font=('맑은 고딕', 9))
        self.cam_label.pack(side='right', padx=(0, 12))
        if _cv2 is None:
            self.cam_label.config(text='카메라 사용 불가: pip install opencv-python numpy')
            return
        self.cam_on = tk.BooleanVar(value=True)
        self.cam_always = tk.BooleanVar(value=False)
        check = dict(bg=BG, fg=TEXT, selectcolor=PANEL, activebackground=BG, activeforeground=TEXT, font=('맑은 고딕', 10))
        tk.Checkbutton(toolbar, text='후면카메라', variable=self.cam_on, command=self.cam_toggle, **check).pack(side='left', padx=(8, 0))
        tk.Checkbutton(toolbar, text='항상 표시', variable=self.cam_always, **check).pack(side='left')
        self.cam_source_var = tk.StringVar(value=_cam_label(CAMERA_SOURCE))
        self.cam_combo = ttk.Combobox(toolbar, textvariable=self.cam_source_var, width=16, values=[_cam_label(CAMERA_SOURCE)])
        self.cam_combo.pack(side='left', padx=(6, 0))
        self.cam_combo.bind('<<ComboboxSelected>>', self.cam_source_changed)
        self.cam_combo.bind('<Return>', self.cam_source_changed)
        tk.Button(toolbar, text='검색', command=self.cam_scan, bg=PANEL, fg=TEXT, activebackground=BORDER,
                  activeforeground=TEXT, relief='flat', padx=10, pady=5, font=('맑은 고딕', 10)).pack(side='left', padx=(6, 0))
        self.cam_feed = CameraFeed()
        self.cam_feed.start()
        self.after(600, self.cam_scan)

    def cam_toggle(self):
        if self.cam_feed is not None:
            self.cam_feed.enabled = bool(self.cam_on.get())

    def cam_source_changed(self, _event=None):
        if self.cam_feed is None:
            return
        source = _cam_parse_source(self.cam_source_var.get())
        if source != self.cam_feed.source:
            self.cam_feed.set_source(source)

    def cam_scan(self):
        if self.cam_feed is None or self.cam_scanning:
            return
        self.cam_scanning = True
        self.cam_label.config(text='카메라 검색 중...')
        current = self.cam_feed.source if isinstance(self.cam_feed.source, int) else None

        def work():
            try:
                self.cam_scan_result = _cam_scan(current)
            except Exception:
                self.cam_scan_result = []
        _cth.Thread(target=work, daemon=True).start()

    def _cam_apply_scan(self):
        found = self.cam_scan_result
        self.cam_scan_result = None
        self.cam_scanning = False
        labels = [_cam_label(i) for i in found]
        self.cam_combo['values'] = labels
        if found and _cam_parse_source(self.cam_source_var.get()) not in found:
            self.cam_source_var.set(labels[0])
            self.cam_source_changed()
        self.cam_last_status = None

    def render_cluster(self):
        super().render_cluster()
        feed = self.cam_feed
        if feed is None or self.cluster is None:
            return
        if self.cam_scan_result is not None:
            self._cam_apply_scan()
        if feed.status != self.cam_last_status and not self.cam_scanning:
            self.cam_last_status = feed.status
            self.cam_label.config(text='카메라: ' + feed.status)
        if not self.cluster_frame.winfo_ismapped():
            return
        v = getattr(self, 'latest_packet_values', ())
        joy = self.pdr_seen_joy and len(v) == 5
        mode = self.pdr_mode() if joy else 0
        show = bool(self.cam_on.get()) and (mode == 3 or bool(self.cam_always.get()))
        seq, frame = feed.latest()
        if not show or frame is None:
            if self.cluster.cam_visible:
                self.cluster.set_camera(None, False)
            return
        now = _time.monotonic()
        if self.cluster.cam_visible and now - self.cam_last_draw < 0.05:
            return
        bw, bh = self.cluster.box_size()
        if bw < 40 or bh < 30:
            return
        tele = self.fresh_telemetry()
        dist = tele['distance'] if tele else 999
        png = _cam_compose(frame, bw, bh, dist, mode == 3)
        if png is None:
            return
        self.cam_last_draw = now
        self.cluster.set_camera(tk.PhotoImage(data=_cb64.b64encode(png)), True)

    def on_close(self):
        if self.engine is not None:
            self.engine.stop()
        if self.cam_feed is not None:
            self.cam_feed.stop()
        return super().on_close()


def _cam_crash(text):
    try:
        C.windll.user32.MessageBoxW(0, text[-1500:], 'VehicleDashboard 오류', 0x10)
    except Exception:
        pass


if __name__ == '__main__':
    import traceback as _tb
    try:
        CameraDashboardMonitor().mainloop()
    except Exception:
        _cam_crash(_tb.format_exc())
