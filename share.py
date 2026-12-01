"""프린터 대신 QR로 사진을 전달한다.

방식: 라즈베리파이가 자체 와이파이(핫스팟)를 켜고, 이 파일이 작은 웹 서버를 띄운다.
사용자는 화면의 와이파이 QR로 연결한 뒤 사진 QR을 찍어 휴대폰 브라우저에서 사진을 저장한다.
인터넷이 없어도 동작하고, 사진은 이 기기 밖으로 나가지 않는다.

printer.ThermalPrinter와 같은 모양(print_image, is_real)으로 만들어서 booth.py를 거의 고치지 않고 바꿔 끼울 수 있다.
사진 주소에는 추측할 수 없는 무작위 코드를 붙인다. 다른 사람이 번호만 바꿔 남의 사진을 보지 못하게 하기 위해서다.
사진은 SHARE_KEEP_SECONDS가 지나면 지운다.
"""
import html
import os
import secrets
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PHOTOBOOTH</title>
<style>
body {{ margin: 0; background: #0c0d0f; color: #e4e8ed; font-family: sans-serif; text-align: center; }}
img {{ max-width: 92%; max-height: 75vh; margin: 16px auto 8px; display: block; }}
a {{ display: inline-block; margin: 8px; padding: 12px 24px; border: 2px solid #b0b7c0; color: #e4e8ed; text-decoration: none; }}
p {{ color: #b0b7c0; font-size: 14px; margin: 6px 16px; }}
</style></head><body>
<img src="/i/{token}.jpg" alt="photo">
<a href="/i/{token}.jpg" download="photobooth_{token}.jpg">사진 저장</a>
<p>저장 버튼이 동작하지 않으면 사진을 길게 눌러 저장하세요.</p>
<p>이 사진은 {minutes}분 뒤 포토부스에서 삭제됩니다.</p>
</body></html>
"""


def local_ip():
    """휴대폰이 접속할 이 기기의 주소. config.SHARE_HOST가 있으면 그 값, 없으면 자동으로 찾는다.

    라즈베리파이에서 핫스팟을 켜면 보통 10.42.0.1이다.
    """
    host = getattr(config, "SHARE_HOST", None)
    if host:
        return host
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=2).stdout.split()
        if out:
            return out[0]
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))          # 실제로 보내지는 않고, 나가는 쪽 주소만 확인한다
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def wifi_qr_text():
    """휴대폰 카메라가 읽으면 바로 와이파이에 연결되는 QR 내용. 설정이 없으면 None."""
    ssid = getattr(config, "WIFI_SSID", None)
    if not ssid:
        return None
    pw = getattr(config, "WIFI_PASSWORD", None)

    def esc(s):                                         # QR 와이파이 형식에서 특수문자는 \로 감싼다
        return "".join("\\" + c if c in '\\;,:"' else c for c in s)

    if pw:
        return f"WIFI:T:WPA;S:{esc(ssid)};P:{esc(pw)};;"
    return f"WIFI:T:nopass;S:{esc(ssid)};;"


class PhotoShare:
    wants_color = True                                  # 감열 프린터가 아니므로 컬러 스트립을 받는다

    def __init__(self, port=None, out_dir=None, keep_seconds=None):
        self.out_dir = out_dir or os.path.join(config.OUTPUT_DIR, "share")
        os.makedirs(self.out_dir, exist_ok=True)
        self.keep = getattr(config, "SHARE_KEEP_SECONDS", 600) if keep_seconds is None else keep_seconds
        self._items = {}                                # 무작위 코드 -> (파일 경로, 저장 시각)
        self._lock = threading.Lock()
        self.last_url = None
        self.error = ""
        share = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):               # 접속할 때마다 터미널에 기록이 찍히지 않게
                pass

            def do_GET(self):
                share.cleanup()
                parts = self.path.split("?")[0].strip("/").split("/")
                if len(parts) == 2 and parts[0] == "p":
                    self._send_page(parts[1])
                elif len(parts) == 2 and parts[0] == "i" and parts[1].endswith(".jpg"):
                    self._send_image(parts[1][:-4])
                else:
                    self.send_error(404)

            def _send_page(self, token):
                if share.path_of(token) is None:
                    self.send_error(404, "Photo not found or already deleted")
                    return
                body = PAGE.format(token=html.escape(token), minutes=max(1, share.keep // 60)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_image(self, token):
                path = share.path_of(token)
                if path is None:
                    self.send_error(404)
                    return
                with open(path, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

        port = getattr(config, "SHARE_PORT", 8000) if port is None else port
        try:
            self._server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
        except OSError as e:                            # 포트를 이미 쓰고 있는 경우 등
            self._server = None
            self.error = f"SHARE SERVER ERROR: {e}"
        self.is_real = self._server is not None
        self.port = self._server.server_address[1] if self._server else port
        self.host = local_ip()
        if self._server:
            threading.Thread(target=self._server.serve_forever, daemon=True).start()
            threading.Thread(target=self._cleanup_loop, daemon=True).start()

    # ---------- printer.ThermalPrinter와 같은 사용법 ----------
    def print_image(self, img):
        """사진을 저장하고 휴대폰에서 열 주소를 last_url에 남긴다. 저장한 파일 경로를 반환한다."""
        if not self.is_real:
            raise RuntimeError(self.error or "share server is not running")
        token = secrets.token_urlsafe(6)                # 예: Xq3_9aKz (추측하기 어려운 8글자)
        path = os.path.join(self.out_dir, f"{token}.jpg")
        img.convert("RGB").save(path, quality=90)
        with self._lock:
            self._items[token] = (path, time.time())
        self.last_url = f"http://{self.host}:{self.port}/p/{token}"
        self.cleanup()
        return path

    # ---------- 내부 ----------
    def path_of(self, token):
        with self._lock:
            item = self._items.get(token)
        return item[0] if item and os.path.exists(item[0]) else None

    def cleanup(self, now=None):
        """보관 시간이 지난 사진을 지운다."""
        now = time.time() if now is None else now
        with self._lock:
            old = [t for t, (_, saved) in self._items.items() if now - saved >= self.keep]
            for t in old:
                path, _ = self._items.pop(t)
                try:
                    os.remove(path)
                except OSError:
                    pass
        return len(old)

    def _cleanup_loop(self):
        while True:
            time.sleep(30)
            self.cleanup()

    def close(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
        self.cleanup(now=float("inf"))                 # 종료할 때 남은 사진도 지운다


def make_output():
    """config.OUTPUT_MODE에 따라 QR 공유("share") 또는 감열 프린터("print")를 만든다."""
    if getattr(config, "OUTPUT_MODE", "share") == "print":
        from printer import ThermalPrinter
        return ThermalPrinter()
    return PhotoShare()
