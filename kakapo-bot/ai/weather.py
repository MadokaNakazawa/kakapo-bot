# ニュージーランドの天気を Open-Meteo から取ってくるプログラム。
# 場所(緯度と経度)を渡すと、今の天気・15分きざみの予報・1時間ごとの予報・今日と明日の予報をまとめて取る。
# Open-Meteo は無料で、登録もAPIキーもいらない。
#
# python weather.py と直接動かすと、ダニーデンの天気を画面に出して確かめられる。

import json
import urllib.request
from datetime import datetime, timedelta, timezone


def make_url(latitude, longitude):
    # Open-Meteo に聞くための URL を作る
    # current      = 今の天気
    # minutely_15  = 15分きざみの予報
    # hourly       = 1時間ごとの予報 (雨の確率は minutely_15 の公式の項目にないので、ここで取る)
    # daily        = 1日ごとの予報
    # forecast_days=2 で今日と明日だけ (minutely_15 も明日の終わりまで取れる)
    return (
        "https://api.open-meteo.com/v1/forecast"
        + "?latitude=" + str(latitude)
        + "&longitude=" + str(longitude)
        + "&current=temperature_2m,weather_code,wind_speed_10m,precipitation"
        + "&minutely_15=temperature_2m,weather_code,wind_speed_10m,precipitation"
        + "&hourly=precipitation_probability"
        + "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max"
        + "&timezone=Pacific/Auckland"
        + "&forecast_days=2"
    )


def get_weather(latitude, longitude):
    # インターネットで Open-Meteo に聞いて、答えを辞書にして返す
    response = urllib.request.urlopen(make_url(latitude, longitude), timeout=10)
    text = response.read().decode("utf-8")
    data = json.loads(text)
    return data


def code_to_kind(code):
    # Open-Meteo の天気コード(数字)を、3種類の天気の名前 (clear / cloudy / rain) にまとめる
    # (ライトが晴れ・雨・くもりの3色しかないので、今は3種類だけにしている)
    # コードの意味: https://open-meteo.com/en/docs の「WMO Weather interpretation codes」
    if code == 0 or code == 1:
        return "clear"      # 晴れ、ほぼ晴れ
    elif code == 2 or code == 3:
        return "cloudy"     # 少しくもり、くもり
    elif code == 45 or code == 48:
        return "cloudy"     # 霧 → くもりにする
    elif code >= 51 and code <= 67:
        return "rain"       # 霧雨、雨、凍る雨
    elif code >= 71 and code <= 77:
        return "rain"       # 雪 → 雨にする (空から降ってくるので)
    elif code >= 80 and code <= 82:
        return "rain"       # にわか雨
    elif code == 85 or code == 86:
        return "rain"       # にわか雪 → 雨にする
    elif code >= 95:
        return "rain"       # 雷 → 雨にする (雷のときは雨も降っている)
    else:
        return "cloudy"     # 知らないコードのときは、くもりにしておく


def to_time(text):
    # "2026-11-25T13:45" の形の文字列を、計算できる時刻にする
    return datetime.strptime(text, "%Y-%m-%dT%H:%M")


def get_rain_chance(data, time_text):
    # 1時間ごとの予報から、その時刻をふくむ1時間の雨の確率を返す
    # 例: 13:45 なら 13:00 の値
    hourly = data["hourly"]
    hour_text = time_text[:14] + "00"
    i = hourly["time"].index(hour_text)
    return hourly["precipitation_probability"][i]


def get_conditions(data, minutes):
    # 何分後かの天気を、辞書で返す
    #   minutes が 0     → current (今の天気) を使う
    #   minutes が 1以上 → minutely_15 の中で、その分数だけ先の時刻に一番近いものを使う
    # 雨の確率だけは、どちらのときも1時間ごとの予報で代用する

    if minutes == 0:
        current = data["current"]
        return {
            "time": current["time"],
            "temperature": current["temperature_2m"],
            "weather_code": current["weather_code"],
            "wind_speed": current["wind_speed_10m"],
            "precipitation": current["precipitation"],
            "rain_chance": get_rain_chance(data, current["time"]),
        }

    # その場所の今の時刻を計算する
    # (utc_offset_seconds は、世界の標準時刻とその場所の時刻のずれ。秒で入っている)
    now = datetime.now(timezone.utc) + timedelta(seconds=data["utc_offset_seconds"])
    now = now.replace(tzinfo=None)
    target = now + timedelta(minutes=minutes)

    # minutely_15 の時刻をひとつずつ見て、target との差が一番小さいものをさがす
    minutely = data["minutely_15"]
    best = 0
    best_diff = None
    for i in range(len(minutely["time"])):
        diff = abs((to_time(minutely["time"][i]) - target).total_seconds())
        if best_diff is None or diff < best_diff:
            best = i
            best_diff = diff

    return {
        "time": minutely["time"][best],
        "temperature": minutely["temperature_2m"][best],
        "weather_code": minutely["weather_code"][best],
        "wind_speed": minutely["wind_speed_10m"][best],
        "precipitation": minutely["precipitation"][best],
        "rain_chance": get_rain_chance(data, minutely["time"][best]),
    }


def get_tomorrow(data):
    # 明日の予報を、辞書で返す (daily のリストの1番目が明日)
    daily = data["daily"]
    return {
        "time": daily["time"][1],
        "weather_code": daily["weather_code"][1],
        "temperature_max": daily["temperature_2m_max"][1],
        "temperature_min": daily["temperature_2m_min"][1],
        "rain_chance": daily["precipitation_probability_max"][1],
        "wind_speed": daily["wind_speed_10m_max"][1],
    }


# ここからプログラムが始まる (python weather.py と直接動かしたときだけ)
if __name__ == "__main__":
    data = get_weather(-45.87, 170.50)   # ダニーデン

    for minutes in [0, 15, 30, 60, 120, 180]:
        c = get_conditions(data, minutes)
        print("===", minutes, "分後 ===")
        print("時刻:", c["time"])
        print("気温:", c["temperature"], "°C")
        print("天気:", code_to_kind(c["weather_code"]), "(コード", c["weather_code"], ")")
        print("風の速さ:", c["wind_speed"], "km/h")
        print("雨の量:", c["precipitation"], "mm (15分間)")
        print("雨の確率:", c["rain_chance"], "% (1時間ごとの予報で代用)")
        print()

    t = get_tomorrow(data)
    print("=== 明日", t["time"], "===")
    print("天気:", code_to_kind(t["weather_code"]))
    print("最高気温:", t["temperature_max"], "°C")
    print("最低気温:", t["temperature_min"], "°C")
    print("雨の確率:", t["rain_chance"], "%")
    print("一番強い風:", t["wind_speed"], "km/h")
