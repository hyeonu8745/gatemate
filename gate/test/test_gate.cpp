// 게이트부 코드를 가짜 장치에서 실행해 동작 순서를 확인한다. 실제 진동의 세기는 확인할 수 없다.
//   g++ -std=c++17 -Igate/test/mocks -Igate/gate_controller gate/test/test_gate.cpp -o test_gate
#include "Arduino.h"
#include "../gate_controller/gate_controller.ino"
#include <cstdlib>
#include <iostream>

static int passed = 0;
static void check(bool ok, const char* what) {
  std::cout << (ok ? "[통과] " : "[실패] ") << what << "\n";
  if (!ok) std::exit(1);
  passed++;
}
static AsyncWebServerRequest get(const char* path) {
  AsyncWebServerRequest r;
  AsyncWebServer::routes.at(path)(&r);
  return r;
}
static void run(uint32_t ms) { for (uint32_t i = 0; i < ms; i++) { fake::now++; loop(); } }
static void pulses(int count, int gapMs) { for (int i = 0; i < count; i++) { fake::isr(); run(gapMs); } }
static bool isOpen() { return fake::servoAngle == 0 && state == GateState::Open; }
static bool isClosed() { return fake::servoAngle == 180 && state == GateState::Closed; }
static void openGate() { get("/gate/open"); run(4000); }

int main() {
  setup();

  check(get("/gate/close").code == 200, "닫기 요청을 받는다");
  run(4000);
  check(isClosed(), "문이 끝까지 닫힌다");
  check(get("/gate/status").body.find("\"closed\"") != std::string::npos, "상태를 closed로 알려 준다");

  get("/gate/open");
  run(100);
  check(get("/gate/close").code == 409, "열리는 중의 닫기 요청은 거절하고, 성공이라고 답하지 않는다");
  pulses(20, 50);
  run(4000);
  check(isOpen(), "열리는 중의 흔들림은 무시하고 끝까지 열린다");

  get("/gate/close");
  run(4000);
  check(isClosed(), "그 뒤에 닫으면 다시 열리지 않고 닫힌다");

  openGate();
  get("/gate/close");
  run(1);
  pulses(10, 20);
  run(4000);
  check(isClosed(), "닫기 시작할 때의 덜컹거림은 무시한다");

  openGate();
  get("/gate/close");
  run(400);
  pulses(10, 150);
  run(4000);
  check(isClosed(), "닫히는 동안 드문드문 들어오는 흔들림은 무시한다");

  openGate();
  fake::sentUrls.clear();
  get("/gate/close");
  run(1000);
  const int before = fake::servoAngle;
  pulses(5, 10);
  check(state == GateState::Opening, "신호가 짧은 시간에 몰리면 바로 다시 연다");
  check(fake::servoAngle <= before + 5 && fake::sentUrls.empty(), "여는 동안에는 통신으로 멈추지 않는다");
  run(4000);
  check(isOpen(), "충격 뒤에 끝까지 열린다");
  check(fake::sentUrls.size() == 1 && fake::sentUrls[0].find("/auto_mode/off") != std::string::npos,
        "다 열린 뒤 센서부의 자동 모드를 끈다");
  check(get("/gate/status").body.find("\"shock_stopped\":true") != std::string::npos, "충격으로 열렸다고 알려 준다");

  fake::sentUrls.clear();
  fake::httpResult = -1;
  get("/gate/close");
  run(1000);
  pulses(5, 10);
  run(20000);
  check(isOpen() && fake::sentUrls.size() == 3, "센서부가 응답하지 않으면 3번까지만 다시 알린다");
  fake::httpResult = 200;

  get("/gate/close");
  run(1000);
  check(get("/gate/open").code == 200, "닫히는 중에도 열기 요청을 받는다");
  run(4000);
  check(isOpen(), "닫히던 문이 다시 열린다");

  std::cout << passed << "개 모두 통과\n";
}
