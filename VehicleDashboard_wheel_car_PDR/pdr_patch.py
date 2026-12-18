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
        elif tele and tele['armed'] and tele['rpm']>12: key=('engine',min(4,tele['rpm']//52))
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
            if int(self.baud_var.get())!=115200 or not 1<=int(self.interval_var.get())<=100: raise ValueError('115200 baud, 1~100 ms 설정을 사용하세요.')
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

