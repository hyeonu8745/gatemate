"""자동 모드에서 문을 언제 닫고 열지 정한다. 하드웨어를 직접 쓰지 않아 PC에서도 시험할 수 있다.

원칙: 문의 상태를 추측하지 않는다.
- 게이트부가 요청을 받아들였을 때만 닫힌 것으로 본다. 실패하면 다시 시도한다.
- 닫힌 동안에도 실제 상태를 물어봐서, 충격이나 수동 조작으로 열렸는지 확인한다.
"""
import time


class AutoController:
    RECHECK_SEC = 2  # 닫힌 뒤 주변을 다시 확인하는 간격
    RETRY_SEC = 1    # 요청이 실패했을 때 다시 시도하는 간격

    def __init__(self, gate, sensors, log, clock=time.monotonic):
        self.gate = gate
        self.sensors = sensors  # person_near() -> (bool, 설명, 사진), area_clear() -> bool
        self.log = log
        self.clock = clock
        self.auto = False
        self.closed = False
        self._resync = False
        self._wait_clear = False  # 밖에서 문을 열었다면, 사람이 지나갈 때까지 닫지 않는다
        self._next_at = 0
        self._failing = False

    # 웹 요청에서 부른다. 게이트부가 짧은 시간만 기다리므로 여기서는 값만 바꾼다.
    def set_auto(self, on):
        if on and not self.auto:
            self._resync = True
        self.auto = on

    def tick(self):
        now = self.clock()
        if not self.auto or now < self._next_at:
            return

        if self._resync:
            self._resync = False
            self._wait_clear = False
            # 상태를 모르면 열린 것으로 본다. 이미 닫혀 있어도 닫기 요청은 해가 없다.
            self.closed = self.gate.state() in ("closed", "closing")

        if self.closed:
            self._next_at = now + self.RECHECK_SEC
            self._while_closed()
        else:
            self._while_open(now)

    def _while_open(self, now):
        if self._wait_clear:
            self._next_at = now + self.RECHECK_SEC
            if self.sensors.area_clear():
                self._wait_clear = False
            return

        near, detail, frame = self.sensors.person_near()
        if not near or not self.auto:
            return
        if self.gate.close():
            self.closed = True
            self._failing = False
            self._next_at = now + self.RECHECK_SEC
            self.log(f"접근 감지 ({detail}), 문 닫음", frame)
        else:
            self._next_at = now + self.RETRY_SEC
            self._log_failure("문 닫기 실패, 다시 시도합니다")

    def _while_closed(self):
        if self.gate.state() in ("open", "opening"):
            self.closed = False
            self._wait_clear = True
            self.log("문이 밖에서 열림. 사람이 지나간 뒤 다시 감지합니다")
            return
        if not self.sensors.area_clear() or not self.auto:
            return
        if self.gate.open():
            self.closed = False
            self._failing = False
            self.log("주변에 사람이 없어 문 열음")
        else:
            self._log_failure("문 열기 실패, 다시 시도합니다")

    # 같은 실패가 이어질 때 로그가 쌓이지 않게 처음 한 번만 남긴다.
    def _log_failure(self, message):
        if not self._failing:
            self._failing = True
            self.log(message)
