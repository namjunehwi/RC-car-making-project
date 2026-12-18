"""VehicleDashboard_cam.py 를 만든다 (원본 모니터 + PDR + 계기판 + 후면카메라를 한 파일로).
사용: python make_dashboard_cam.py   (같은 폴더에 wheel_monitor_original.py, pdr_patch.py,
      dashboard_ui.py, dashboard_patch.py, camera_patch.py 가 있어야 함)
"""
import pathlib
base = pathlib.Path(__file__).resolve().parent
read = lambda n: (base / n).read_text(encoding='utf-8')


def patch_pdr(text):
    """계기판의 원래 엔진음(PlaySound 한 채널)을 끈다. 엔진음은 engine_patch.py 의 소리를 쓴다."""
    old = "        elif tele and tele['armed'] and tele['rpm']>12: key=('engine',min(4,tele['rpm']//52))\n"
    assert text.count(old) == 1
    return text.replace(old, '')


def patch_ui(text):
    """계기판의 '가속 페달 %' 칸을 '엔진 RPM' 칸으로 바꾼다 (아두이노가 보내는 가상 RPM 사용)."""
    def once(old, new):
        assert text.count(old) == 1, old
        return text.replace(old, new)
    # 자동 변속: 아두이노가 기어 바이트의 0x40 비트로 알려 준다
    text = once("mode,gear,kmh,rpm,dist,flags=struct.unpack('<BBBBHB',frame[2:9])\n",
                "mode,gear,kmh,rpm,dist,flags=struct.unpack('<BBBBHB',frame[2:9])\n    auto=bool(gear&0x40); gear&=0x3f\n")
    text = once("reverse=bool(flags&64))", "reverse=bool(flags&64),auto=auto)")
    text = once("""        for i,k in enumerate((1,2,3)):
            x=404+i*108; on=shown_gear==k; rect(x,233,x+98,281,GREEN if on else BG,GREEN if on else BORDER)
            txt(x+49,257,str(k)+'단',18,BG if on else MUTED,True)
""", """        if tele and tele.get('auto') and active==2:
            rect(404,233,718,281,GREEN,GREEN); txt(561,257,'AUTO   ·   현재 '+str(shown_gear)+'단',18,BG,True)
        else:
          for i,k in enumerate((1,2,3)):
            x=404+i*108; on=shown_gear==k; rect(x,233,x+98,281,GREEN if on else BG,GREEN if on else BORDER)
            txt(x+49,257,str(k)+'단',18,BG if on else MUTED,True)
""")
    text = once("BG='#0b1017';", "RPM_MAX_DISPLAY=8000   # RPM 칸의 최대값 (가상 RPM 100%에 해당)\nBG='#0b1017';")
    text = once("def pedal(x,y,title,value,color):", "def pedal(x,y,title,value,color,label=None):")
    text = once("'—' if value is None else f'{value}%'", "'—' if value is None else (label if label is not None else f'{value}%')")
    # 아두이노가 응답하고 시동(armed)이 걸렸을 때만 RPM 표시. 아니면 예전처럼 휠의 가속 페달 %를 그대로 보여 준다.
    text = once("pedal(30,326,'가속 페달',s.get('accel'),GREEN)",
                "(pedal(30,326,'엔진 RPM (가상)',round(tele['rpm']*100/255),GREEN,f\"{round(tele['rpm']*RPM_MAX_DISPLAY/255)} rpm\") if (tele and tele['armed']) else pedal(30,326,'가속 페달',s.get('accel'),GREEN))")
    return text


dash = read('dashboard_patch.py')
last = 'DashboardMonitor().mainloop()'
assert dash.rstrip().endswith(last), 'dashboard_patch.py 끝이 예상과 다릅니다'
dash = dash.rstrip()[:-len(last)]
source = (
    '# 자동 생성 파일: make_dashboard_cam.py 로 만듦 (직접 고치지 마세요)\n'
    '_pdr_old_name = __name__\n__name__ = "wheel_monitor_original"\n'
    + read('wheel_monitor_original.py') +
    '\n__name__ = _pdr_old_name\n'
    + patch_pdr(read('pdr_patch.py')) + '\n' + patch_ui(read('dashboard_ui.py')) + '\n' + dash + '\n' + read('engine_patch.py') + '\n' + read('camera_patch.py')
)
# 통신 속도 9600 baud (아두이노 Serial.begin(9600) 과 맞춰야 함)
BAUD = 9600
_chk = "int(self.baud_var.get())!=115200 or not 1<=int(self.interval_var.get())<=100: raise ValueError('115200 baud, 1~100 ms 설정을 사용하세요.')"
assert source.count(_chk) == 1
source = source.replace(_chk, "int(self.baud_var.get())!=%d or not 1<=int(self.interval_var.get())<=100: raise ValueError('%d baud, 1~100 ms 설정을 사용하세요.')" % (BAUD, BAUD))
_def = 'self.baud_var = tk.StringVar(value="115200")'
assert source.count(_def) == 1
source = source.replace(_def, 'self.baud_var = tk.StringVar(value="%d")' % BAUD)
compile(source, 'VehicleDashboard_cam.py', 'exec')
(base / 'VehicleDashboard_cam.py').write_text(source, encoding='utf-8')
print('만들었습니다: VehicleDashboard_cam.py', len(source), 'chars')
