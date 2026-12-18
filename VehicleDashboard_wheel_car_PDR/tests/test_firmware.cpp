#include <cassert>
#include <iostream>
#include "../VehicleDashboard_Arduino/VehicleDashboard_Arduino.ino"
void packet(unsigned long dt,uint16_t m,uint16_t buttons=0,uint16_t pov=65535,uint16_t steer=32768,uint16_t accel=0,uint16_t brake=0){
 clockMs+=dt;Serial.in={0xaa,0x55};
 for(uint16_t x: {steer,brake,accel,(uint16_t)(buttons|(m<<13)),pov}) {Serial.in.push_back(x&255);Serial.in.push_back(x>>8);}
 Serial.in.push_back(0x55);Serial.in.push_back(0xaa);Serial.buf.clear();loop();assert(Serial.buf.size()==14 || Serial.buf.size()==25);
 if(Serial.buf.size()==25){assert(Serial.buf[14]==0xbb && Serial.buf[15]==0x66 && Serial.buf[22]&128 && Serial.buf[24]==0xbb);}
}
int main(){setup();assert(mode==0);packet(30,2,0,65535,32768,65535);assert(!armed&&curSpeed==90);packet(30,1);assert(armed);for(int i=0;i<20;i++)packet(30,2);assert(mode==1);packet(30,2,2);assert(gear==1);packet(30,2,2);assert(gear==1);packet(30,2);packet(30,2,2);assert(gear==2);packet(30,2,4);assert(mode==1);packet(30,2,8);assert(mode==1);packet(30,2,32);assert(hazard);packet(30,2,32);assert(hazard);packet(30,2);packet(30,2,32);assert(!hazard);packet(30,2,0,27000);assert(signalDir==-1);packet(30,2,0,65535,10000);assert(signalTurned);packet(30,2);assert(signalDir==0);packet(30,2,0,65535,32768,65535);assert(curSpeed<90);packet(30,3,0,65535,32768,65535);assert(mode==0&&curSpeed==90);for(int i=0;i<20;i++)packet(30,3);assert(mode==-1);mockEcho=1000;for(int i=0;i<4;i++)packet(30,3,0,65535,32768,65535);assert(distCm<=20&&curSpeed==90);clockMs+=501;loop();assert(!armed&&mode==0&&curSpeed==90&&!pins[4]&&!pins[5]);std::cout<<"PASS firmware PDR, button map, indicator, rear stop, timeout\n";}
