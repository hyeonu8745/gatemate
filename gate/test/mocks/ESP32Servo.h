#pragma once
#include "Arduino.h"
struct Servo {
    void setPeriodHertz(int) {}
    void attach(int, int, int) {}
    void write(int a) { fake::servoAngle = a; }
};
