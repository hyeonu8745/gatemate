"""감지 기록과 사진을 저장한다."""
import json
import os
import threading
from datetime import datetime


class EventLog:
    MAX_ENTRIES = 500  # SD카드가 차지 않게 오래된 기록과 사진은 지운다

    def __init__(self, directory, save_image=None):
        self.directory = directory
        self.path = os.path.join(directory, "logs.json")
        self.save_image = save_image  # save_image(경로, 사진)
        self._lock = threading.Lock()  # 감지 루프와 웹 요청이 함께 기록한다
        os.makedirs(directory, exist_ok=True)
        self._entries = self._load()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return []

    def add(self, message, frame=None):
        now = datetime.now()
        with self._lock:
            image_url = ""
            if frame is not None and self.save_image:
                name = f"{now:%Y%m%d_%H%M%S_%f}.jpg"
                self.save_image(os.path.join(self.directory, name), frame)
                image_url = f"/static/{name}"
            self._entries.insert(0, {
                "time": f"{now:%Y-%m-%d %H:%M:%S}", "message": message, "image_url": image_url,
            })
            for old in self._entries[self.MAX_ENTRIES:]:
                if old["image_url"]:
                    try:
                        os.remove(os.path.join(self.directory, os.path.basename(old["image_url"])))
                    except OSError:
                        pass
            del self._entries[self.MAX_ENTRIES:]

            # 쓰는 도중 전원이 꺼져도 기존 기록이 깨지지 않게, 새 파일을 쓴 뒤 바꾼다.
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._entries, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        print("[기록]", message)

    def entries(self):
        with self._lock:
            return list(self._entries)
