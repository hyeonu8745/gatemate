// 이 파일을 config.h 로 복사한 뒤 값을 채운다. config.h 는 Git에 올리지 않는다.
#pragma once

// Wi-Fi (휴대폰 핫스팟은 2.4GHz로 켜야 ESP32가 연결된다)
const char* const WIFI_SSID     = "your_wifi_name";
const char* const WIFI_PASSWORD = "your_wifi_password";

// 고정 IP: 핫스팟이나 공유기의 주소 대역에 맞춘다
const IPAddress GATE_IP(192, 168, 0, 200);
const IPAddress GATEWAY_IP(192, 168, 0, 1);
const IPAddress SUBNET_MASK(255, 255, 255, 0);
const IPAddress DNS_IP(8, 8, 8, 8);

// 센서부(라즈베리파이) 주소
const char* const SENSOR_URL = "http://192.168.0.122:5000";

// 충격 판단 기준. 문이 움직일 때 생기는 흔들림과 진짜 충격을 나눈다.
// 아래 값은 임시값이다. 시리얼 모니터의 "흔들림 최대 N회"를 보고
// 평소에 닫힐 때 나오는 값보다 크게 SHOCK_MIN_PULSES 를 정한다.
const uint32_t SHOCK_GRACE_MS   = 300;  // 닫기 시작할 때의 덜컹거림을 무시하는 시간
const uint32_t SHOCK_WINDOW_MS  = 200;  // 이 시간 안에
const uint32_t SHOCK_MIN_PULSES = 5;    // 신호가 이만큼 들어오면 충격으로 본다
