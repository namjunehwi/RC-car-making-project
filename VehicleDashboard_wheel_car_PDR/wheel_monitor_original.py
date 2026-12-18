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
        self.baud_var = tk.StringVar(value="115200")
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
