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

DashboardMonitor().mainloop()
