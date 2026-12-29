#pragma once
#include "Arduino.h"
struct HTTPClient {
    void setTimeout(int) {}
    void setConnectTimeout(int) {}
    void begin(const String& u) { fake::sentUrls.push_back(u.s); }
    int GET() { return fake::httpResult; }
    void end() {}
};
