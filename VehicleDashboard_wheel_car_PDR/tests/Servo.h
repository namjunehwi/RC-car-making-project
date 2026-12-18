#pragma once
#include <cstdint>
#include <cstddef>
#include <cstdlib>
#include <algorithm>
#include <vector>
using std::min;
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT 0
#define CHANGE 2
#define WGM21 1
#define WGM20 0
#define COM2A1 7
#define CS21 1
#define CS20 0
#define _BV(x) (1<<(x))
uint8_t TCCR2A=0,TCCR2B=0,OCR2A=0;
unsigned long clockMs=0; unsigned long millis(){return clockMs;} unsigned long micros(){return clockMs*1000;}
void pinMode(int,int){} int pins[20]={}; void digitalWrite(int p,int v){pins[p]=v;} int digitalRead(int){return 0;} void attachInterrupt(int,void(*)(),int){} int digitalPinToInterrupt(int x){return x;} void noInterrupts(){} void interrupts(){} void delayMicroseconds(int){} void delay(int){}
long map(long x,long a,long b,long c,long d){return (x-a)*(d-c)/(b-a)+c;} template<typename T>T constrain(T x,T a,T b){return std::max(a,std::min(b,x));}
struct SerialMock{std::vector<uint8_t> buf;void begin(int){} std::vector<uint8_t> in; int available(){return in.size();} int read(){int v=in.front(); in.erase(in.begin()); return v;} void write(const uint8_t* p,size_t n){buf.insert(buf.end(),p,p+n);}} Serial;
class Servo{public:void attach(int){} void write(int){} void writeMicroseconds(int){}};
#include <cmath>
#include <cstring>
#include <cstdio>
unsigned long mockEcho=0; unsigned long pulseIn(int,int,unsigned long){return mockEcho;}
