#include <cassert>
#include <iostream>
#include "VehicleDashboard_Arduino/VehicleDashboard_Arduino.ino"
void packet(unsigned long dt,uint16_t m,uint16_t buttons=0,uint16_t pov=65535,uint16_t steer=32768,uint16_t accel=0,uint16_t brake=0){
 clockMs+=dt;Serial.in={0xaa,0x55};
 for(uint16_t x: {steer,brake,accel,(uint16_t)(buttons|(m<<13)),pov}) {Serial.in.push_back(x&255);Serial.in.push_back(x>>8);}
 Serial.in.push_back(0x55);Serial.in.push_back(0xaa);Serial.buf.clear();loop();}
int main(){
 setup(); assert(servoLast[6]==90 && !doorOpen);
 packet(30,1,0,65535,32768,65535); packet(30,1); for(int i=0;i<20;i++)packet(30,2);
 packet(30,2,4096); assert(doorOpen && servoLast[6]>90 && servoLast[6]<130); for(int i=0;i<30;i++)packet(30,2,4096); assert(servoLast[6]==130);
 packet(30,2,4096); assert(doorOpen);            // held: no retrigger
 packet(30,2); packet(30,2,4096); assert(!doorOpen); for(int i=0;i<30;i++)packet(30,2); assert(servoLast[6]==90);
 // front LEDs follow blink in D, left turn
 packet(30,2,0,27000); bool seen=false; for(int i=0;i<40;i++){packet(30,2,0,27000>0?65535:0); if(pins[2]==1)seen=true; assert(pins[3]==0);} assert(seen);
 // hazard both
 packet(30,2,32); seen=false; bool seenR=false; for(int i=0;i<40;i++){packet(30,2,0); if(pins[2])seen=true; if(pins[3])seenR=true;} assert(seen&&seenR);
 // reverse: front off even with hazard
 packet(30,3,0,65535,32768,0); for(int i=0;i<20;i++)packet(30,3); assert(mode==-1 && hazard);
 for(int i=0;i<40;i++){packet(30,3); assert(pins[2]==0&&pins[3]==0);}
 std::cout<<"PASS door + front LED\n";}
