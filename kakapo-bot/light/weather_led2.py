# # 保留中: weather_led.py に1つにまとめたので、いったん止めている。
# # 元に戻すときは、全部を選んで (Ctrl+A) Ctrl+/ を押す。

# #!/usr/bin/env python3
# """
# 天気データを受信して WS2812B LED を光らせる (Raspberry Pi)
#   晴れ = オレンジ / 雨 = 青 / 曇り = 白
#   踊ってみた指令 = 虹色が0.2秒ごとに変化

# 受信方法: HTTP POST (JSON)
#   天気:   curl -X POST http://<IP>:8000/ -H "Content-Type: application/json" -d '{"weather": "sunny"}'
#   踊る:   curl -X POST http://<IP>:8000/ -H "Content-Type: application/json" -d '{"command": "dance"}'
#           秒数指定: {"command": "dance", "duration": 60}
#   止める: {"command": "stop"}

# 必要ライブラリ:
#   sudo pip3 install adafruit-circuitpython-neopixel --break-system-packages
# 実行 (GPIO18はroot権限が必要):
#   sudo python3 weather_led.py
# """
# import colorsys
# import json
# import threading
# import time
# from http.server import BaseHTTPRequestHandler, HTTPServer

# import board
# import neopixel

# # ===== 設定 =====
# LED_PIN = board.D18         # GPIO18 (DINに接続)
# LED_COUNT = 60              # LEDの数 (例: 60個/m × 1m)
# BRIGHTNESS = 0.3            # 0.0〜1.0 (電源容量に合わせて調整)
# PORT = 8000
# STALE_SECONDS = 90 * 60     # この時間データが来なければ消灯 (30分毎なので3回分)

# DANCE_INTERVAL = 0.2        # 虹色を変える間隔(秒)
# DANCE_DEFAULT_SECONDS = 30  # durationが無い時に踊る秒数
# DANCE_STYLE = "flow"        # "flow" = 虹が流れる / "all" = 全体が同じ色で変化
# DANCE_HUE_STEP = 0.05       # 1回で動く色相 (1.0で一周)

# COLORS = {
#     "sunny": (255, 100, 0),    # オレンジ
#     "rain": (0, 0, 255),       # 青
#     "cloudy": (255, 255, 255), # 白
# }

# # 友達のプログラムが送ってくる表記ゆれを吸収
# ALIASES = {
#     "sunny": "sunny", "clear": "sunny", "sun": "sunny", "晴れ": "sunny", "晴": "sunny",
#     "rain": "rain", "rainy": "rain", "drizzle": "rain", "雨": "rain", "小雨": "rain",
#     "cloudy": "cloudy", "clouds": "cloudy", "cloud": "cloudy", "overcast": "cloudy",
#     "曇り": "cloudy", "くもり": "cloudy", "曇": "cloudy",
# }
# DANCE_WORDS = {"dance", "踊る", "踊ってみた", "踊って", "rainbow", "虹"}
# STOP_WORDS = {"stop", "止める", "停止"}

# pixels = neopixel.NeoPixel(
#     LED_PIN, LED_COUNT, brightness=BRIGHTNESS, auto_write=False,
#     pixel_order=neopixel.GRB,
# )

# lock = threading.Lock()
# base_color = (0, 0, 0)       # 天気の色 (踊り終わったらここに戻る)
# last_update = 0.0            # 最後に天気を受け取った時刻
# dance_until = 0.0            # この時刻まで踊る (0なら踊っていない)
# dance_step = 0


# def show(color):
#     pixels.fill(color)
#     pixels.show()


# def hsv(h):
#     r, g, b = colorsys.hsv_to_rgb(h % 1.0, 1.0, 1.0)
#     return int(r * 255), int(g * 255), int(b * 255)


# def normalize_weather(value):
#     if not isinstance(value, str):
#         return None
#     v = value.strip().lower()
#     if v in ALIASES:
#         return ALIASES[v]
#     # "Light rain" のような文字列も部分一致で拾う
#     for key, kind in ALIASES.items():
#         if key in v:
#             return kind
#     return None


# def start_dance(seconds):
#     global dance_until, dance_step
#     dance_until = time.time() + seconds
#     dance_step = 0


# def stop_dance():
#     global dance_until
#     dance_until = 0.0
#     show(base_color)


# def animation_loop():
#     """0.2秒ごとに呼ばれる。踊り中は虹色を更新、終わったら天気色に戻す。データ途絶なら消灯"""
#     global dance_until, dance_step, base_color, last_update
#     while True:
#         time.sleep(DANCE_INTERVAL)
#         with lock:
#             now = time.time()
#             if dance_until:
#                 if now >= dance_until:
#                     stop_dance()
#                     continue
#                 dance_step += 1
#                 offset = dance_step * DANCE_HUE_STEP
#                 if DANCE_STYLE == "all":
#                     show(hsv(offset))
#                 else:
#                     for i in range(LED_COUNT):
#                         pixels[i] = hsv(offset + i / LED_COUNT)
#                     pixels.show()
#             elif last_update and now - last_update > STALE_SECONDS:
#                 base_color = (0, 0, 0)
#                 last_update = 0.0
#                 show(base_color)
#                 print("データ途絶: 消灯")


# class Handler(BaseHTTPRequestHandler):
#     def do_POST(self):
#         global base_color, last_update
#         try:
#             length = int(self.headers.get("Content-Length", 0))
#             data = json.loads(self.rfile.read(length) or b"{}")

#             command = str(data.get("command", "")).strip().lower()
#             if command in DANCE_WORDS:
#                 seconds = float(data.get("duration", DANCE_DEFAULT_SECONDS))
#                 with lock:
#                     start_dance(seconds)
#                 print(f"[{time.strftime('%H:%M:%S')}] dance {seconds}s")
#                 self._reply(200, "dancing")
#                 return
#             if command in STOP_WORDS:
#                 with lock:
#                     stop_dance()
#                 print(f"[{time.strftime('%H:%M:%S')}] stop")
#                 self._reply(200, "stopped")
#                 return

#             kind = normalize_weather(data.get("weather"))
#             if kind is None:
#                 self._reply(400, f"unknown data: {data!r}")
#                 return
#             with lock:
#                 base_color = COLORS[kind]
#                 last_update = time.time()
#                 stop_dance()  # 踊り中でも、天気が届いたらすぐ踊りをやめて天気の色にする
#             print(f"[{time.strftime('%H:%M:%S')}] {kind}")
#             self._reply(200, "ok")
#         except Exception as e:
#             self._reply(400, f"error: {e}")

#     def _reply(self, code, msg):
#         self.send_response(code)
#         self.end_headers()
#         self.wfile.write(msg.encode())

#     def log_message(self, *args):
#         pass


# if __name__ == "__main__":
#     show((0, 0, 0))
#     threading.Thread(target=animation_loop, daemon=True).start()
#     server = HTTPServer(("0.0.0.0", PORT), Handler)
#     print(f"待機中: port {PORT}")
#     try:
#         server.serve_forever()
#     finally:
#         show((0, 0, 0))
