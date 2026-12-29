// PC에서 게이트부 코드를 돌리기 위한 가짜 Arduino 환경. 시간은 테스트가 직접 흘려보낸다.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <functional>
#include <map>
#include <string>
#include <vector>

#define IRAM_ATTR
#define INPUT 0
#define RISING 1
#define HTTP_GET 1

namespace fake {
inline uint32_t now = 0;
inline void (*isr)() = nullptr;
inline int servoAngle = -1;
inline std::vector<std::string> sentUrls;
inline int httpResult = 200;
inline std::string log;
}

class String {
public:
    std::string s;
    String(const char* v = "") : s(v) {}
    String(const std::string& v) : s(v) {}
    String(int v) : s(std::to_string(v)) {}
    const char* c_str() const { return s.c_str(); }
    String& operator+=(const String& o) { s += o.s; return *this; }
};
inline String operator+(const String& a, const String& b) { return String(a.s + b.s); }

struct IPAddress {
    int a, b, c, d;
    IPAddress(int a, int b, int c, int d) : a(a), b(b), c(c), d(d) {}
    String toString() const { return String(std::to_string(a)); }
};

struct FakeSerial {
    void begin(int) {}
    void print(const char*) {}
    void println(const char* v) { fake::log += v; fake::log += "\n"; }
    void printf(const char* f, ...) {
        char b[256]; va_list v; va_start(v, f); vsnprintf(b, sizeof b, f, v); va_end(v); fake::log += b;
    }
};
inline FakeSerial Serial;

inline uint32_t millis() { return fake::now; }
inline void delay(int ms) { fake::now += ms; }
inline void pinMode(int, int) {}
inline int digitalPinToInterrupt(int p) { return p; }
inline void attachInterrupt(int, void (*f)(), int) { fake::isr = f; }
