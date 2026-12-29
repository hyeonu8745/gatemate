#pragma once
#include "Arduino.h"
struct AsyncWebServerRequest {
    int code = 0; std::string body;
    void send(int c, const char*, const String& b) { code = c; body = b.s; }
};
struct AsyncWebServer {
    static inline std::map<std::string, std::function<void(AsyncWebServerRequest*)>> routes;
    explicit AsyncWebServer(int) {}
    void on(const char* p, int, std::function<void(AsyncWebServerRequest*)> f) { routes[p] = f; }
    void onNotFound(std::function<void(AsyncWebServerRequest*)>) {}
    void begin() {}
};
