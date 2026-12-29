"""GateMate 센서부 (Raspberry Pi 4): 자동 감지와 앱이 쓰는 HTTP API."""
import os
import threading
import time

from flask import Flask, jsonify

from auto_controller import AutoController
from event_log import EventLog
from gate_client import GateClient


def create_app(controller, event_log):
    app = Flask(__name__, static_folder=os.path.abspath(event_log.directory), static_url_path="/static")

    @app.get("/auto_mode/on")
    def auto_on():
        controller.set_auto(True)
        event_log.add("자동 감지 모드 켜짐")
        return "ON"

    @app.get("/auto_mode/off")
    def auto_off():
        controller.set_auto(False)
        event_log.add("자동 감지 모드 꺼짐")
        return "OFF"

    @app.get("/auto_mode/status")
    def status():
        return jsonify({"auto_mode": controller.auto})

    @app.get("/logs")
    def logs():
        return jsonify(event_log.entries())

    return app


def auto_loop(controller, sensors):
    while True:
        try:
            controller.tick()
            time.sleep(0.2)
        except Exception as e:  # 카메라가 잠깐 빠져도 감지를 계속한다
            print("[자동 감지 오류]", e)
            sensors.release_camera()
            time.sleep(5)


def main():
    from hardware import Sensors, save_image  # 실제 기기가 있을 때만 불러온다

    event_log = EventLog(os.environ.get("LOG_DIR", "logs"), save_image)
    gate = GateClient(os.environ.get("GATE_URL", "http://192.168.0.200"))
    sensors = Sensors(os.environ.get("MODEL_PATH", "movenet_lightning.tflite"))
    controller = AutoController(gate, sensors, event_log.add)

    threading.Thread(target=auto_loop, args=(controller, sensors), daemon=True).start()
    create_app(controller, event_log).run(host="0.0.0.0", port=5000)


if __name__ == "__main__":
    main()
