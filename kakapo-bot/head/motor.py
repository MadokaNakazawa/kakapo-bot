#!/usr/bin/env python3
"""
指令 (dance / roading) を受信して、サーボ(360°連続回転)を一定時間回す (Raspberry Pi 3B)
使うサーボ: SparkFun ROB-10189 (SM-S3317S) 4.8〜6.0V

このファイル1つで、パソコンでも Raspberry Pi でも動く。
  Raspberry Pi : 本物のサーボを回す (gpiozero を使う)
  パソコン     : サーボの代わりに、ターミナルに速度バーを表示する
  (ラズパイかどうかは、起動時に自動で調べて切り替わる)

配線 (サーボの3本線):
  オレンジ/黄 (信号) → GPIO17 (物理ピン11)
  赤 (電源)          → 5V〜6V の電源 (できればラズパイとは別の電池やアダプタ)
  茶/黒 (GND)        → GND (ラズパイのGNDと電源のGNDを必ずつなぐ)

受信方法: HTTP POST (JSON)   ※ポートは 8001 (ライトの 8000 とは別)
  踊る:     {"command": "dance"}
  ロード:   {"command": "roading"}
  秒数指定: {"command": "dance", "duration": 10}
  止める:   {"command": "stop"}

実行 (パソコン):
  python motor.py
実行 (Raspberry Pi):
  python3 motor.py        (gpiozero はラズパイOSに最初から入っている)
"""
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

# ===== 設定 (ここだけ変えればOK) =====
PORT = 8001
RUN_SECONDS = 30             # サーボを回す秒数

# 指令ごとの速度 (-1.0〜1.0 / 1.0が最大速度。マイナスで逆回転 / 0は止まる)
SPEEDS = {
    "dance": 0.6,
    "roading": 0.4,
}

SERVO_PIN = 17               # 信号線をつなぐGPIO番号 (BCM番号)。GPIO21はライトが使うので避ける

# 指令の表記ゆれ
COMMANDS = {
    "dance": "dance", "踊る": "dance", "踊ってみた": "dance", "踊って": "dance",
    "rainbow": "dance", "虹": "dance",
    "roading": "roading", "loading": "roading", "ロード": "roading",
}
STOP_WORDS = {"stop", "止める", "停止"}


def is_raspberry_pi():
    try:
        with open("/proc/device-tree/model") as f:
            return "Raspberry Pi" in f.read()
    except OSError:
        return False


ON_PI = is_raspberry_pi()

if ON_PI:
    from gpiozero import Servo  # type: ignore


class FakeServo:
    """パソコン用: サーボの代わり。速度をターミナルに表示する"""

    def __init__(self):
        self.speed = 0.0

    def run(self, speed):
        self.speed = speed
        self.draw()

    def stop(self):
        self.speed = 0.0
        self.draw()

    def draw(self):
        n = int(abs(self.speed) * 20)
        direction = "右回り" if self.speed >= 0 else "左回り"
        bar = "█" * n + "░" * (20 - n)
        sys.stdout.write(f"\r[{bar}] {direction} {abs(self.speed) * 100:3.0f}%   ")
        sys.stdout.flush()


class RealServo:
    """ラズパイ用: gpiozero の Servo を包んだもの。
    連続回転サーボは、信号のパルス幅で速度が決まる。
      1.5ms = 止まる / 2.0ms に近いほど右回りが速い / 1.0ms に近いほど左回りが速い
    """

    def __init__(self):
        self.servo = Servo(SERVO_PIN, initial_value=None,
                           min_pulse_width=1 / 1000, max_pulse_width=2 / 1000)

    def run(self, speed):
        self.servo.value = max(-1.0, min(1.0, speed))

    def stop(self):
        # 信号を出すのをやめる。value=0 だと、サーボの個体差でゆっくり回り続けることがあるため
        self.servo.value = None


motor = RealServo() if ON_PI else FakeServo()

lock = threading.Lock()
run_until = 0.0              # この時刻まで回す (0なら止まっている)


def log(msg):
    print(f"\n[{time.strftime('%H:%M:%S')}] {msg}")


def start_motor(name, seconds):
    global run_until
    run_until = time.time() + seconds
    motor.run(SPEEDS[name])


def stop_motor():
    global run_until
    run_until = 0.0
    motor.stop()


def timer_loop():
    """0.1秒ごとに見張って、時間が来たらサーボを止める"""
    while True:
        time.sleep(0.1)
        with lock:
            if run_until and time.time() >= run_until:
                log("時間になったので停止")
                stop_motor()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or b"{}")
            command = str(data.get("command", "")).strip().lower()

            if command in STOP_WORDS:
                log("stop")
                with lock:
                    stop_motor()
                self._reply(200, "stopped")
                return

            name = COMMANDS.get(command)
            if name is None:
                self._reply(400, f"unknown command: {data!r}")
                return

            seconds = float(data.get("duration", RUN_SECONDS))
            log(f"{name}: 速度 {SPEEDS[name]} で {seconds} 秒")
            with lock:
                start_motor(name, seconds)   # 回っている最中に来たら、やり直し
            self._reply(200, "running")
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
        print("Raspberry Pi モード: 本物のサーボを回します")
    else:
        print("パソコンモード: サーボの代わりにターミナルに表示します")
    print(f"待機中: port {PORT} (Ctrl+Cで終了)")
    motor.stop()
    threading.Thread(target=timer_loop, daemon=True).start()
    server = HTTPServer(("0.0.0.0", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        motor.stop()   # 終了するときは必ずサーボを止める
        print()
