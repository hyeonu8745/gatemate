// GateMate 게이트부 (ESP32-CAM)
// - HTTP 요청을 받아 서보모터로 문을 천천히 여닫는다.
// - 닫히는 중에 충격이 감지되면 다시 열고, 센서부의 자동 모드를 끈다.
//
// 문을 움직이는 코드는 모두 loop()에서만 실행한다. HTTP 처리와 인터럽트는
// 값만 남겨서, 여러 작업이 동시에 모터를 건드리지 않게 한다.
#include <WiFi.h>
#include <ESPAsyncWebServer.h>
#include <ESP32Servo.h>
#include <HTTPClient.h>
#include <atomic>
#include "config.h"

const int SHOCK_PIN = 13;
const int SERVO_PIN = 14;

const int OPEN_ANGLE  = 0;
const int CLOSE_ANGLE = 180;
const uint32_t STEP_MS = 15;  // 1도 움직이는 간격. 0도에서 180도까지 2.7초

const int NOTIFY_TRIES = 3;
const uint32_t NOTIFY_RETRY_MS = 2000;

enum class GateState { Open, Opening, Closing, Closed };
enum class Command { None, Open, Close };

Servo gate;
AsyncWebServer server(80);

// HTTP 처리, 인터럽트와 loop()가 함께 쓰는 값
std::atomic<GateState> state{GateState::Open};
std::atomic<Command>   command{Command::None};
std::atomic<bool>      shockStopped{false};  // 마지막으로 닫을 때 충격으로 다시 열렸는가
std::atomic<int>       angle{OPEN_ANGLE};
std::atomic<uint32_t>  shockPulses{0};

// loop()에서만 쓰는 값
uint32_t lastStepAt = 0;
uint32_t closingStartedAt = 0;
uint32_t windowStartedAt = 0;
uint32_t windowPulses = 0;
uint32_t maxPulses = 0;
int      notifyLeft = 0;
uint32_t nextNotifyAt = 0;

void IRAM_ATTR onShock() { shockPulses.fetch_add(1, std::memory_order_relaxed); }

const char* stateName(GateState s) {
  switch (s) {
    case GateState::Open:    return "open";
    case GateState::Opening: return "opening";
    case GateState::Closing: return "closing";
    default:                 return "closed";
  }
}

// ---------- HTTP ----------

// 열기는 안전한 동작이므로 닫히는 중이라도 언제나 받는다.
void handleOpen(AsyncWebServerRequest* req) {
  command = Command::Open;
  req->send(200, "text/plain", "OPEN");
}

// 열리는 중에는 닫지 않는다. 받아들이지 않은 요청에 성공(200)으로 답하지 않는다.
void handleClose(AsyncWebServerRequest* req) {
  if (state == GateState::Opening || command == Command::Open) {
    req->send(409, "text/plain", "OPENING");
    return;
  }
  command = Command::Close;
  req->send(200, "text/plain", "CLOSE");
}

void handleStatus(AsyncWebServerRequest* req) {
  String json = String("{\"state\":\"") + stateName(state) +
                "\",\"angle\":" + String(angle.load()) +
                ",\"shock_stopped\":" + (shockStopped ? "true" : "false") + "}";
  req->send(200, "application/json", json);
}

void handlePage(AsyncWebServerRequest* req) {
  String html = String(
    "<!DOCTYPE html><html><head><meta charset='UTF-8'><title>GateMate</title></head>"
    "<body style='text-align:center'><h2>GateMate</h2>"
    "<button onclick=\"fetch('/gate/open')\">열기</button> "
    "<button onclick=\"fetch('/gate/close')\">닫기</button>"
    "<p>상태: ") + stateName(state) + "</p></body></html>";
  req->send(200, "text/html; charset=UTF-8", html);
}

// ---------- 문 ----------

void startOpening() {
  if (state == GateState::Open) return;
  state = GateState::Opening;
}

void startClosing() {
  if (state == GateState::Closed || state == GateState::Closing) return;
  state = GateState::Closing;
  shockStopped = false;
  closingStartedAt = millis();
  windowStartedAt = closingStartedAt;
  // 서 있거나 열리는 동안 쌓인 신호를 버린다. 남겨 두면 닫자마자 다시 열린다.
  shockPulses = 0;
  windowPulses = 0;
  maxPulses = 0;
}

void moveOneStep() {
  if (state != GateState::Opening && state != GateState::Closing) return;
  if (millis() - lastStepAt < STEP_MS) return;
  lastStepAt = millis();

  const int target = (state == GateState::Opening) ? OPEN_ANGLE : CLOSE_ANGLE;
  if (angle != target) {
    angle = angle + (angle < target ? 1 : -1);
    gate.write(angle);
  }
  if (angle == target) {
    if (state == GateState::Closing) {
      Serial.printf("닫힘. 흔들림 최대 %u회\n", (unsigned)maxPulses);
    }
    state = (target == OPEN_ANGLE) ? GateState::Open : GateState::Closed;
  }
}

// 닫히는 중에만 판단한다. 짧은 시간에 신호가 몰리면 충격, 드문드문하면 문의 흔들림이다.
bool isShocked() {
  if (state != GateState::Closing) return false;
  const uint32_t now = millis();
  const uint32_t pulses = shockPulses.exchange(0);
  if (now - closingStartedAt < SHOCK_GRACE_MS) {
    windowStartedAt = now;
    return false;
  }
  if (now - windowStartedAt >= SHOCK_WINDOW_MS) {
    windowStartedAt = now;
    windowPulses = 0;
  }
  windowPulses += pulses;
  if (windowPulses > maxPulses) maxPulses = windowPulses;
  return windowPulses >= SHOCK_MIN_PULSES;
}

// 문이 다 열린 뒤에 알린다. 통신을 기다리는 동안 모터가 멈추지 않게 하기 위해서다.
void notifySensorIfNeeded() {
  if (notifyLeft == 0 || state != GateState::Open) return;
  if ((int32_t)(millis() - nextNotifyAt) < 0) return;

  HTTPClient http;
  http.setConnectTimeout(1000);
  http.setTimeout(1000);
  http.begin(String(SENSOR_URL) + "/auto_mode/off");
  const int code = http.GET();
  http.end();

  notifyLeft = (code == 200) ? 0 : notifyLeft - 1;
  nextNotifyAt = millis() + NOTIFY_RETRY_MS;
  Serial.printf("센서부 자동 모드 끄기: %d\n", code);
}

void setup() {
  Serial.begin(115200);

  gate.setPeriodHertz(50);
  gate.attach(SERVO_PIN, 500, 2500);
  gate.write(angle);

  pinMode(SHOCK_PIN, INPUT);
  attachInterrupt(digitalPinToInterrupt(SHOCK_PIN), onShock, RISING);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  if (!WiFi.config(GATE_IP, GATEWAY_IP, SUBNET_MASK, DNS_IP)) Serial.println("고정 IP 설정 실패");
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.printf("\nWi-Fi 연결: %s\n", WiFi.localIP().toString().c_str());

  server.on("/", HTTP_GET, handlePage);
  server.on("/gate/open", HTTP_GET, handleOpen);
  server.on("/gate/close", HTTP_GET, handleClose);
  server.on("/gate/status", HTTP_GET, handleStatus);
  server.onNotFound([](AsyncWebServerRequest* req) { req->send(404, "text/plain", "NOT FOUND"); });
  server.begin();
}

void loop() {
  const Command cmd = command.exchange(Command::None);
  if (cmd == Command::Open) startOpening();
  if (cmd == Command::Close) startClosing();

  if (isShocked()) {
    Serial.println("닫히는 중 충격 감지: 다시 연다");
    shockStopped = true;
    notifyLeft = NOTIFY_TRIES;
    nextNotifyAt = millis();
    startOpening();
  }

  moveOneStep();
  notifySensorIfNeeded();
}
