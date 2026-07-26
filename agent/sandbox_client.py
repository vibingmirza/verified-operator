"""Thin client the orchestrator uses to talk to the sandbox container's action_server.py"""
import base64
import requests

from config import SANDBOX_URL


class SandboxClient:
    def __init__(self, base_url: str = SANDBOX_URL):
        self.base_url = base_url.rstrip("/")

    def health(self) -> bool:
        try:
            r = requests.get(f"{self.base_url}/health", timeout=5)
            return r.status_code == 200
        except requests.RequestException:
            return False

    def screenshot(self) -> bytes:
        r = requests.get(f"{self.base_url}/screenshot", timeout=15)
        r.raise_for_status()
        return base64.b64decode(r.json()["image_base64"])

    def act(self, action_type: str, **params) -> dict:
        payload = {"type": action_type, **params}
        r = requests.post(f"{self.base_url}/action", json=payload, timeout=15)
        r.raise_for_status()
        return r.json()

    def navigate(self, url: str) -> dict:
        r = requests.post(f"{self.base_url}/navigate", params={"url": url}, timeout=15)
        r.raise_for_status()
        return r.json()

    # --- convenience wrappers matching Claude's computer-use action vocabulary ---

    def left_click(self, x: int, y: int):
        return self.act("click", x=x, y=y)

    def double_click(self, x: int, y: int):
        return self.act("double_click", x=x, y=y)

    def right_click(self, x: int, y: int):
        return self.act("right_click", x=x, y=y)

    def mouse_move(self, x: int, y: int):
        return self.act("move", x=x, y=y)

    def type_text(self, text: str):
        return self.act("type", text=text)

    def key(self, key: str):
        return self.act("key", key=key)

    def scroll(self, amount: int):
        return self.act("scroll", amount=amount)

    def drag(self, x: int, y: int, x2: int, y2: int):
        return self.act("drag", x=x, y=y, x2=x2, y2=y2)
