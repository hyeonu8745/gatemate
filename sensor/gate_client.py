"""게이트부(ESP32)에 HTTP로 명령을 보낸다."""
import requests


class GateClient:
    def __init__(self, base_url, timeout=2):
        self.base_url = base_url
        self.timeout = timeout

    def _get(self, path):
        try:
            res = requests.get(self.base_url + path, timeout=self.timeout)
        except requests.RequestException as e:
            print(f"[게이트] {path} 실패: {e}")
            return None
        return res if res.status_code == 200 else None

    def open(self):
        """게이트부가 요청을 받아들였을 때만 True."""
        return self._get("/gate/open") is not None

    def close(self):
        return self._get("/gate/close") is not None

    def state(self):
        """open, opening, closing, closed 중 하나. 알 수 없으면 None."""
        res = self._get("/gate/status")
        try:
            return res.json()["state"] if res is not None else None
        except (ValueError, KeyError):
            return None
