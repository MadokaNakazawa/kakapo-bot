#!/usr/bin/env python3
"""
天気データを受信して WS2812B LED を光らせる
  晴れ = オレンジ / 雨 = 青 / 曇り = 白
  踊ってみた指令 = 虹色が0.2秒ごとに変化

このファイル1つで、パソコンでも Raspberry Pi でも動く。
  Raspberry Pi : 本物の LED (GPIO21 = 物理ピン40) を光らせる
                 GPIO18 はイヤホン端子 (3.5mm) と同じ部品を使ってぶつかるので、GPIO21 を使う
  パソコン     : LED の代わりに、ターミナルに色付きの帯を表示する
  (board と neopixel が入っているかどうかで、自動で切り替わる)

受信方法: HTTP POST (JSON)
  天気:   {"weather": "sunny"}
  踊る:   {"command": "dance"}   秒数指定: {"command": "dance", "duration": 60}
  止める: {"command": "stop"}

実行 (パソコン):
  python weather_led.py
実行 (Raspberry Pi。GPIO21はroot権限が必要):
  sudo pip3 install adafruit-circuitpython-neopixel --break-system-packages   (最初の1回だけ)
  sudo python3 weather_led.py
"""
import colorsys
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

try:
    import board  # type: ignore
    import neopixel  # type: ignore
    ON_PI = True
except (ImportError, NotImplementedError):
    ON_PI = False

PORT = 8000
STALE_SECONDS = 90 * 60

DANCE_INTERVAL = 0.2
DANCE_DEFAULT_SECONDS = 30
DANCE_HUE_STEP = 0.05

if ON_PI:
    LED_COUNT = 60
    BRIGHTNESS = 0.3
    DANCE_STYLE = "flow"
else:
    LED_COUNT = 40
    BRIGHTNESS = 1.0
    DANCE_STYLE = "all"

MAX_AMPS = 1.5
AMPS_PER_LED = 0.06

if ON_PI:
    SAFE_BRIGHTNESS = min(1.0, MAX_AMPS / (LED_COUNT * AMPS_PER_LED))
    if BRIGHTNESS > SAFE_BRIGHTNESS:
        print(f"安全のため: 明るさ {BRIGHTNESS} だと最大 {LED_COUNT * AMPS_PER_LED * BRIGHTNESS:.2f} A 流れるので、"
              f"{SAFE_BRIGHTNESS:.2f} に下げます (上限 {MAX_AMPS} A)")
        BRIGHTNESS = SAFE_BRIGHTNESS

COLORS = {
    "sunny": (255, 100, 0),
    "rain": (0, 0, 255),
    "cloudy": (255, 255, 255),
}

ALIASES = {
    "sunny": "sunny", "clear": "sunny", "sun": "sunny", "晴れ": "sunny", "晴": "sunny",
    "rain": "rain", "rainy": "rain", "drizzle": "rain", "雨": "rain", "小雨": "rain",
    "cloudy": "cloudy", "clouds": "cloudy", "cloud": "cloudy", "overcast": "cloudy",
    "曇り": "cloudy", "くもり": "cloudy", "曇": "cloudy",
}
DANCE_WORDS = {"dance", "踊る", "踊ってみた", "踊って", "rainbow", "虹"}
STOP_WORDS = {"stop", "止める", "停止"}


class FakeNeoPixel:
    """パソコン用: neopixelの代わり。show()でターミナルに色付きの帯を描く"""

    def __init__(self, n, brightness=1.0):
        self.n = n
        self.brightness = brightness
        self.buf = [(0, 0, 0)] * n

    def fill(self, color):
        self.buf = [color] * self.n

    def __setitem__(self, i, color):
        self.buf[i] = color

    def show(self):
        bar = ""
        for r, g, b in self.buf:
            r, g, b = (int(c * self.brightness) for c in (r, g, b))
            bar += f"\033[48;2;{r};{g};{b}m  \033[0m"
        sys.stdout.write("\r" + bar + " ")
        sys.stdout.flush()


if ON_PI:
    pixels = neopixel.NeoPixel(
        board.D21, LED_COUNT, brightness=BRIGHTNESS, auto_write=False,
        pixel_order=neopixel.GRB,
    )
else:
    os.system("")
    pixels = FakeNeoPixel(LED_COUNT, BRIGHTNESS)

lock = threading.Lock()
base_color = (0, 0, 0)
last_update = 0.0
dance_until = 0.0
dance_step = 0


def log(msg):
    print(f"\n[{time.strftime('%H:%M:%S')}] {msg}")


def show(color):
    pixels.fill(color)
    pixels.show()


def hsv(h):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, 1.0, 1.0)
    return int(r * 255), int(g * 255), int(b * 255)


def normalize_weather(value):
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    if v in ALIASES:
        return ALIASES[v]
    for key, kind in ALIASES.items():
        if key in v:
            return kind
    return None


def start_dance(seconds):
    global dance_until, dance_step
    dance_until = time.time() + seconds
    dance_step = 0


def stop_dance():
    global dance_until
    dance_until = 0.0
    show(base_color)


def animation_loop():
    """0.2秒ごとに呼ばれる。踊り中は虹色を更新、終わったら天気色に戻す。データ途絶なら消灯"""
    global dance_until, dance_step, base_color, last_update
    while True:
        time.sleep(DANCE_INTERVAL)
        with lock:
            now = time.time()
            if dance_until:
                if now >= dance_until:
                    stop_dance()
                    continue
                dance_step += 1
                offset = dance_step * DANCE_HUE_STEP
                if DANCE_STYLE == "all":
                    show(hsv(offset))
                else:
                    for i in range(LED_COUNT):
                        pixels[i] = hsv(offset + i / LED_COUNT)
                    pixels.show()
            elif last_update and now - last_update > STALE_SECONDS:
                base_color = (0, 0, 0)
                last_update = 0.0
                log("データ途絶: 消灯")
                show(base_color)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        global base_color, last_update
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or b"{}")

            command = str(data.get("command", "")).strip().lower()
            if command in DANCE_WORDS:
                seconds = float(data.get("duration", DANCE_DEFAULT_SECONDS))
                log(f"dance {seconds}s")
                with lock:
                    start_dance(seconds)
                self._reply(200, "dancing")
                return
            if command in STOP_WORDS:
                log("stop")
                with lock:
                    stop_dance()
                self._reply(200, "stopped")
                return

            kind = normalize_weather(data.get("weather"))
            if kind is None:
                self._reply(400, f"unknown data: {data!r}")
                return
            log(kind)
            with lock:
                base_color = COLORS[kind]
                last_update = time.time()
                stop_dance()
            self._reply(200, "ok")
        except Exception as e:
            self._reply(400, f"error: {e}")

    def _reply(self, code, msg):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(msg.encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    if ON_PI:
        print("Raspberry Pi モード: 本物の LED を光らせます")
    else:
        print("パソコンモード: LED の代わりにターミナルに色を出します")
    print(f"待機中: port {PORT} (Ctrl+Cで終了)")
    show((0, 0, 0))
    threading.Thread(target=animation_loop, daemon=True).start()
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        show((0, 0, 0))
        print()
