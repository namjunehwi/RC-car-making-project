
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
