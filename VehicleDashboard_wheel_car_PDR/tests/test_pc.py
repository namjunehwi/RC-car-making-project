import sys, struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dashboard_ui import *
echo=b'\xaa\x55'+struct.pack('<5H',*command_values((32768,0,0,32,27000),2))+b'\x55\xaa'
status=b'\xbb\x66'+struct.pack('<BBBBHB',255,2,10,80,20,128|32|16|1|64)+b'\x66\xbb'
for n in range(len(echo+status)+1):
 a,b,tail=split_frames((echo+status)[:n]); c,d,tail=split_frames(tail+(echo+status)[n:]); assert a+c==[echo] and b+d==[status] and not tail
assert decode_status(status)==dict(active=3,gear=3,kmh=10,rpm=80,distance=20,signal=3,lit=True,brake=False,armed=True,reverse=True)
assert decode_status(status[:8]+b'\x00'+status[9:]) is None
assert command_values((32768,0,0,32,27000),2)[3]==(2<<13)|32
x=InputIndicators()
def step(b=0,pov=65535,steer=32768,t=0): x.update((steer,0,0,b,pov),t,2)
step();step(2);assert x.gear==2;step(2);assert x.gear==2;step(0);step(1);assert x.gear==1
step(32);assert x.hazard;step(32);assert x.hazard;step();step(32);assert not x.hazard
step(pov=27000);assert x.signal==1;step(steer=10000);assert x.turned;step();assert x.signal==0
h=HornFilter();assert not h.update(0,0);assert not h.update(0x1000,.1);assert not h.update(0x10,.2);assert h.update(0x10,.24);assert not h.update(0,.25)
print('PASS PC packet splits, status, button mapping and horn filter')
