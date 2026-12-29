"""라즈베리파이에 연결한 센서와 카메라. 이 파일만 실제 기기가 있어야 동작한다."""
import time

import cv2
import numpy as np
import RPi.GPIO as GPIO
import tflite_runtime.interpreter as tflite

PIR_PIN = 17
TRIG_PIN = 23
ECHO_PIN = 24
CAM_INDEX = 0
NEAR_CM = 200   # 이보다 가까우면 접근
CLEAR_CM = 230  # 이보다 멀어야 떠난 것으로 본다. 경계에서 문이 반복해 움직이지 않게 여유를 둔다


class Sensors:
    def __init__(self, model_path):
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(PIR_PIN, GPIO.IN)
        GPIO.setup(TRIG_PIN, GPIO.OUT, initial=False)
        GPIO.setup(ECHO_PIN, GPIO.IN)

        self.model = tflite.Interpreter(model_path=model_path)
        self.model.allocate_tensors()
        self.input = self.model.get_input_details()[0]
        self.output = self.model.get_output_details()[0]
        self.camera = None

    def person_near(self):
        """PIR → 거리 → AI 순서로 확인한다. 무거운 AI는 앞의 둘이 맞을 때만 돌린다."""
        if not GPIO.input(PIR_PIN):
            return False, "", None
        distance = self._distance_cm()
        if distance >= NEAR_CM:
            return False, "", None
        frame = self._frame()
        return self._has_person(frame), f"{distance:.0f}cm", frame

    def area_clear(self):
        return self._distance_cm() > CLEAR_CM and not self._has_person(self._frame())

    def release_camera(self):
        if self.camera is not None:
            self.camera.release()
            self.camera = None

    def _frame(self):
        if self.camera is None:
            self.camera = cv2.VideoCapture(CAM_INDEX)
        ok, frame = self.camera.read()
        if not ok:
            self.release_camera()
            raise RuntimeError("카메라에서 사진을 받지 못함")
        return frame

    def _has_person(self, frame):
        height, width = self.input["shape"][1:3]
        image = cv2.cvtColor(cv2.resize(frame, (int(width), int(height))), cv2.COLOR_BGR2RGB)
        image = image.astype(self.input["dtype"])[None]
        if self.input["dtype"] == np.float32:
            image = image / np.float32(255)
        self.model.set_tensor(self.input["index"], image)
        self.model.invoke()
        scores = self.model.get_tensor(self.output["index"])[..., 2]
        return bool(np.mean(scores > 0.5) > 0.5)  # 관절 17개 중 절반 넘게 보이면 사람

    def _distance_cm(self):
        return sum(self._measure_once() for _ in range(3)) / 3

    @staticmethod
    def _measure_once(timeout=0.03):
        GPIO.output(TRIG_PIN, True)
        time.sleep(1e-5)
        GPIO.output(TRIG_PIN, False)
        start = time.monotonic()
        while GPIO.input(ECHO_PIN) == 0:
            if time.monotonic() - start > timeout:
                return 9999.0
        pulse = time.monotonic()
        while GPIO.input(ECHO_PIN) == 1:
            if time.monotonic() - pulse > timeout:
                return 9999.0
        return (time.monotonic() - pulse) * 17150


def save_image(path, frame):
    cv2.imwrite(path, frame)
