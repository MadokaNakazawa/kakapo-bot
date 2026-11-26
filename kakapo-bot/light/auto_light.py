# ダニーデンの15分後の天気を調べて、ライト (weather_led.py) に送るプログラム。
# 話さずに、光らせるだけ。質疑応答 (ai/bot.py) とは別に動く。
#
# 使い方:
#   1. 先に weather_led.py を動かしておく (ライトが指示を待つ)
#   2. python auto_light.py   (Raspberry Pi では python3 auto_light.py)
#   15分ごとに天気を調べ直して、ライトに送る。終わるときは Ctrl+C。

import json
import os
import sys
import time
import urllib.request

# ai フォルダの keywords.py と weather.py を使えるようにする
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "ai"))
import keywords
import weather


# ===== 設定 =====
AHEAD_MINUTES = 15          # 何分後の天気で光らせるか
INTERVAL_MINUTES = 15       # 何分ごとに調べ直すか
RETRY_SECONDS = 60          # 天気が取れなかったり、ライトにつながらなかったりしたとき、何秒後にやり直すか
LIGHT_URL = "http://localhost:8000/"   # ライト (weather_led.py) の場所。同じ機械の中なら localhost


def get_kind():
    # ダニーデンの AHEAD_MINUTES 分後の天気を調べて、[天気の種類, 時刻] を返す
    # 天気の種類は "clear" / "cloudy" / "rain" のどれか
    place = keywords.PLACES[0]   # ダニーデン
    data = weather.get_weather(place[2], place[3])
    c = weather.get_conditions(data, AHEAD_MINUTES)
    return [weather.code_to_kind(c["weather_code"]), c["time"]]


def send_to_light(kind):
    # ライトに {"weather": 天気の種類} を送る
    body = json.dumps({"weather": kind}).encode("utf-8")
    request = urllib.request.Request(LIGHT_URL, data=body, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(request, timeout=5)


# ここからプログラムが始まる
if __name__ == "__main__":
    print("天気を調べて、ライトに送ります (Ctrl+C で終了)")
    while True:
        # 1. 天気を調べる
        try:
            result = get_kind()
        except OSError:
            print("天気が取れませんでした。", RETRY_SECONDS, "秒後にやり直します")
            time.sleep(RETRY_SECONDS)
            continue

        # 2. ライトに送る
        try:
            send_to_light(result[0])
        except OSError:
            print("ライトにつながりませんでした。weather_led.py は動いていますか？", RETRY_SECONDS, "秒後にやり直します")
            time.sleep(RETRY_SECONDS)
            continue

        print(time.strftime("%H:%M"), "ライトに送りました:", result[0], "(", result[1], "の天気 )")

        # 3. 次まで待つ
        time.sleep(INTERVAL_MINUTES * 60)
