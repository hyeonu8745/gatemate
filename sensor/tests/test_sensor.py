"""가짜 게이트(실제 HTTP 서버)와 가짜 센서로 센서부의 동작을 확인한다."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from auto_controller import AutoController  # noqa: E402
from event_log import EventLog  # noqa: E402
from gate_client import GateClient  # noqa: E402
from sensor_server import create_app  # noqa: E402


class World:
    """시간, 사람의 위치, 문의 실제 상태."""
    def __init__(self):
        self.now = 0.0
        self.person = False
        self.gate = "open"
        self.gate_fails = False
        self.messages = []

    def person_near(self):
        return self.person, "100cm", None

    def area_clear(self):
        return not self.person


@pytest.fixture
def world():
    return World()


@pytest.fixture
def gate_url(world):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if world.gate_fails:
                self.send_response(503)
                self.end_headers()
                return
            if self.path == "/gate/open":
                world.gate = "open"
            elif self.path == "/gate/close":
                world.gate = "closed"
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"state": world.gate}).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def controller(world, gate_url):
    c = AutoController(GateClient(gate_url), world, lambda m, f=None: world.messages.append(m), lambda: world.now)
    c.set_auto(True)
    return c


def run(controller, world, seconds):
    for _ in range(int(seconds * 5)):
        world.now += 0.2
        controller.tick()


def test_사람이_오면_닫고_떠나면_연다(controller, world):
    world.person = True
    run(controller, world, 1)
    assert world.gate == "closed"
    run(controller, world, 10)
    assert world.gate == "closed"
    world.person = False
    run(controller, world, 5)
    assert world.gate == "open"


def test_닫기가_실패하면_성공할_때까지_다시_시도한다(controller, world):
    world.person = True
    world.gate_fails = True
    run(controller, world, 5)
    assert not controller.closed
    assert world.messages == ["문 닫기 실패, 다시 시도합니다"]  # 로그는 한 번만
    world.gate_fails = False
    run(controller, world, 2)
    assert world.gate == "closed" and controller.closed


def test_게이트부가_꺼져_있어도_멈추지_않는다(world):
    c = AutoController(GateClient("http://127.0.0.1:1"), world, lambda m, f=None: None, lambda: world.now)
    c.set_auto(True)
    world.person = True
    run(c, world, 3)
    assert not c.closed


def test_충격으로_열린_뒤_자동_모드를_다시_켜면_새로_온_사람_앞에서_닫는다(controller, world):
    world.person = True
    run(controller, world, 1)
    assert world.gate == "closed"
    world.gate = "open"           # 게이트부가 충격을 감지해 다시 열고
    controller.set_auto(False)    # 자동 모드를 끔
    run(controller, world, 5)
    assert world.gate == "open"
    controller.set_auto(True)
    run(controller, world, 1)
    assert world.gate == "closed"


def test_앱으로_연_문은_사람이_지나갈_때까지_닫지_않는다(controller, world):
    world.person = True
    run(controller, world, 1)
    world.gate = "open"
    run(controller, world, 10)
    assert world.gate == "open"
    world.person = False
    run(controller, world, 5)
    world.person = True
    run(controller, world, 5)
    assert world.gate == "closed"


def test_자동_모드가_꺼져_있으면_움직이지_않는다(controller, world):
    controller.set_auto(False)
    world.person = True
    run(controller, world, 5)
    assert world.gate == "open"


def test_앱이_쓰는_API(controller, tmp_path):
    log = EventLog(str(tmp_path), lambda path, frame: open(path, "wb").write(frame))
    client = create_app(controller, log).test_client()
    assert client.get("/auto_mode/off").status_code == 200
    assert client.get("/auto_mode/status").json == {"auto_mode": False}
    log.add("사진 있음", b"jpg")
    entry = client.get("/logs").json[0]
    assert entry["message"] == "사진 있음"
    assert client.get(entry["image_url"]).data == b"jpg"


def test_기록은_최근_것만_남기고_다시_켜도_이어진다(tmp_path):
    log = EventLog(str(tmp_path), lambda path, frame: open(path, "wb").write(frame))
    log.MAX_ENTRIES = 3
    for i in range(5):
        log.add(f"{i}", b"x")
    assert [e["message"] for e in EventLog(str(tmp_path)).entries()] == ["4", "3", "2"]
    assert len(list(tmp_path.glob("*.jpg"))) == 3


def test_감지_루프와_웹이_동시에_기록해도_빠지지_않는다(tmp_path):
    log = EventLog(str(tmp_path))
    threads = [threading.Thread(target=lambda: [log.add("x") for _ in range(50)]) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(EventLog(str(tmp_path)).entries()) == 200
