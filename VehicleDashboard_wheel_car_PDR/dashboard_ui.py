# UI renderer and RX protocol; no Windows dependencies (preview/test compatible).
import tkinter as tk
import math

BG='#0b1017'; PANEL='#131c27'; BORDER='#29394a'; TEXT='#edf3fa'; MUTED='#93a5b9'; GREEN='#55dfa1'; AMBER='#ffbe58'; RED='#ff6570'; BLUE='#75bafc'; DIM='#334453'

import struct

def decode_status(frame):
    if len(frame)!=11 or frame[:2]!=b'\xbb\x66' or frame[-2:]!=b'\x66\xbb': return None
    mode,gear,kmh,rpm,dist,flags=struct.unpack('<BBBBHB',frame[2:9])
    if mode not in (0,1,255) or gear>2 or dist>999 or not flags&128: return None
    active={0:1,1:2,255:3}[mode]
    signal=3 if flags&1 else 1 if flags&2 else 2 if flags&4 else 0
    return dict(active=active,gear=gear+1,kmh=kmh,rpm=rpm,distance=dist,signal=signal,lit=bool(flags&16),brake=bool(flags&8),armed=bool(flags&32),reverse=bool(flags&64))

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
        def pedal(x,y,title,value,color):
            panel(x,y,x+334,y+116,title)
            txt(x+312,y+28,'—' if value is None else f'{value}%',22,color if value is not None else MUTED,True,'e')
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
        pedal(30,326,'가속 페달',s.get('accel'),GREEN); pedal(756,326,'브레이크 페달',s.get('brake'),RED)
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
