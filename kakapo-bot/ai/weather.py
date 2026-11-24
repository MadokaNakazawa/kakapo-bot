# ダニーデン(ニュージーランド)の天気を Open-Meteo から取ってくるプログラム。
# 今の気温・天気・風の速さと、今日と明日の予報(最高気温、最低気温、雨の確率)を画面に出す。
# Open-Meteo は無料で、登録もAPIキーもいらない。

import json
import urllib.request

# ダニーデンの場所(緯度と経度)
LATITUDE = -45.8788
LONGITUDE = 170.5028

# Open-Meteo に聞くための URL
# current = 今の天気、daily = 1日ごとの予報、forecast_days=2 で今日と明日だけ
URL = (
    "https://api.open-meteo.com/v1/forecast"
    + "?latitude=" + str(LATITUDE)
    + "&longitude=" + str(LONGITUDE)
    + "&current=temperature_2m,weather_code,wind_speed_10m"
    + "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
    + "&timezone=Pacific/Auckland"
    + "&forecast_days=2"
)


def code_to_kind(code):
    # Open-Meteo の天気コード(数字)を、6種類の天気の名前にまとめる
    # コードの意味: https://open-meteo.com/en/docs の「WMO Weather interpretation codes」
    if code == 0 or code == 1:
        return "clear"      # 晴れ、ほぼ晴れ
    elif code == 2 or code == 3:
        return "cloudy"     # 少しくもり、くもり
    elif code == 45 or code == 48:
        return "fog"        # 霧
    elif code >= 51 and code <= 67:
        return "rain"       # 霧雨、雨、凍る雨
    elif code >= 71 and code <= 77:
        return "snow"       # 雪
    elif code >= 80 and code <= 82:
        return "rain"       # にわか雨
    elif code == 85 or code == 86:
        return "snow"       # にわか雪
    elif code >= 95:
        return "thunder"    # 雷
    else:
        return "cloudy"     # 知らないコードのときは、くもりにしておく


def get_weather():
    # インターネットで Open-Meteo に聞いて、答えを辞書にして返す
    response = urllib.request.urlopen(URL, timeout=10)
    text = response.read().decode("utf-8")
    data = json.loads(text)
    return data


# ここからプログラムが始まる
data = get_weather()

# 今の天気
current = data["current"]
print("=== 今のダニーデン ===")
print("時刻:", current["time"])
print("気温:", current["temperature_2m"], "°C")
print("天気:", code_to_kind(current["weather_code"]), "(コード", current["weather_code"], ")")
print("風の速さ:", current["wind_speed_10m"], "km/h")
print()

# 今日と明日の予報(リストの0番目が今日、1番目が明日)
daily = data["daily"]
names = ["今日", "明日"]
for i in range(2):
    print("===", names[i], daily["time"][i], "===")
    print("天気:", code_to_kind(daily["weather_code"][i]))
    print("最高気温:", daily["temperature_2m_max"][i], "°C")
    print("最低気温:", daily["temperature_2m_min"][i], "°C")
    print("雨の確率:", daily["precipitation_probability_max"][i], "%")
    print()
