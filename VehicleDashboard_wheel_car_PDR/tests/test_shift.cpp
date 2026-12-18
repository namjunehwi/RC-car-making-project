#include <cassert>
#include <iostream>
#include "../VehicleDashboard_Arduino/VehicleDashboard_Arduino.ino"
void packet(unsigned long dt,uint16_t m,uint16_t buttons=0,uint16_t pov=65535,uint16_t steer=32768,uint16_t accel=0,uint16_t brake=0){
 clockMs+=dt;Serial.in={0xaa,0x55};
 for(uint16_t x: {steer,brake,accel,(uint16_t)(buttons|(m<<13)),pov}) {Serial.in.push_back(x&255);Serial.in.push_back(x>>8);}
 Serial.in.push_back(0x55);Serial.in.push_back(0xaa);Serial.buf.clear();loop();assert(Serial.buf.size()==14 || Serial.buf.size()==25);
 if(Serial.buf.size()==25){assert(Serial.buf[14]==0xbb && Serial.buf[15]==0x66 && Serial.buf[22]&128 && Serial.buf[24]==0xbb);}
}
int main(){
 setup(); packet(30,1); assert(armed);
 for(int i=0;i<20;i++) packet(30,2); assert(mode==1 && gear==0 && !autoGear);
 // 1) standstill: upshift blocked, message window opens
 packet(30,2,2); assert(gear==0 && shiftBlockedUntil>clockMs); packet(30,2);
 // 2) accelerate in gear 1 (full throttle) until fast enough
 for(int i=0;i<60;i++) packet(30,2,0,65535,32768,65535);
 float dev=fabs(curSpeed-90); assert(dev>=9.0);
 packet(30,2,0,65535,32768,65535); packet(30,2,2,65535,32768,65535); assert(gear==1);
 // 3) dip: speed drops then recovers toward the new gear's higher target
 float minDev=1000; for(int i=0;i<50;i++){ packet(30,2,0,65535,32768,65535); float d=fabs(curSpeed-90); if(d<minDev)minDev=d; }
 assert(minDev < dev - 1.0);
 for(int i=0;i<80;i++) packet(30,2,0,65535,32768,65535);
 assert(fabs(curSpeed-90) > dev + 3.0);
 // 4) upshift to 3rd needs speed too; get to gear 3
 packet(30,2,2,65535,32768,65535); assert(gear==2);
 for(int i=0;i<150;i++) packet(30,2,0,65535,32768,65535);
 float fast=fabs(curSpeed-90); assert(fast>=25.0);
 // 5) downshift at high speed is blocked
 packet(30,2,1,65535,32768,65535); assert(gear==2 && shiftBlockedUntil>clockMs);
 // 6) lift off, brake, downshift once slow enough
 for(int i=0;i<120;i++) packet(30,2,0,65535,32768,0,65535);
 assert(fabs(curSpeed-90) < 8.0);
 packet(30,2,1,65535,32768,0,65535); assert(gear==1);
 std::cout<<"PASS manual shift limits + dip\n";
 // 7) auto mode still shifts and also dips
 for(int i=0;i<40;i++) packet(30,2,0,65535,32768,0,65535);
 packet(30,2,256); assert(autoGear);
 for(int i=0;i<500;i++) packet(30,2,0,65535,32768,65535); assert(gear==2);
 for(int i=0;i<700;i++) packet(30,2,0,65535,32768,0); assert(gear==0 && autoGear);
 packet(30,1); assert(mode==0 && !autoGear);
 std::cout<<"PASS auto still works\n";
}
