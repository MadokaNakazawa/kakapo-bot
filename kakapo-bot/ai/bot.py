# カカポボットの質問に答えるプログラム。
# keywords.py で「何を・いつ・どこの」を聞かれたかを調べて、weather.py で天気を取り、英語で答える。
#
# 使い方: python bot.py
#   質問を英語で打って Enter。終わるときは quit と打つ。

import json
import os
import random

import keywords
import weather


# 待機中のライトの色に使うファイル (kakapo-bot/state.json)
STATE_FILE = os.path.join(os.path.dirname(__file__), "..", "state.json")

# 天気が取れなかったときの答え
NO_WEATHER = "Sorry, I can't get the weather right now."

# カカポの雑学。増やしたいときは、ここに文を足す。
FUN_FACTS = [
    "I'm a kakapo, the heaviest parrot in the world!",
    "Kakapo can't fly, but we are very good at climbing trees.",
    "Kakapo are awake at night and sleep in the day.",
    "Kakapo can live for more than 60 years.",
    "Kakapo smell sweet, a bit like honey.",
]

# 天気の種類を、英語の言葉にする
KIND_WORDS = {
    "clear":   "clear",
    "cloudy":  "cloudy",
    "rain":    "rainy",
}


def save_state():
    # state.json の weather を、ダニーデンの今の天気にする
    # (質問でほかの場所や時間を聞かれても、ライトはいつもダニーデンの今)
    place = keywords.PLACES[0]
    try:
        data = weather.get_weather(place[2], place[3])
    except OSError:
        # インターネットにつながらないときは、state.json を書きかえずにそのままにする
        print("(天気が取れなかったので、state.json はそのままにしました)")
        return
    kind = weather.code_to_kind(data["current"]["weather_code"])
    file = open(STATE_FILE, "w", encoding="utf-8")
    json.dump({"weather": kind}, file)
    file.close()


def minutes_to_text(minutes):
    # 何分後かを英語にする 例: 30 → "in 30 minutes"、120 → "in 2 hours"
    if minutes == 0:
        return "right now"
    if minutes == 60:
        return "in an hour"
    if minutes % 60 == 0:
        return "in " + str(minutes // 60) + " hours"
    return "in " + str(minutes) + " minutes"


def make_start(place, when):
    # 文のはじめの「どこの・いつの」の部分を作る
    # 例: "Right now, "  "In Auckland, in 2 hours, "
    # ダニーデンのときは、場所の名前を省く
    if place[1] == "Dunedin":
        start = when + ", "
    elif "Polytechnic" in place[1]:
        start = "At " + place[1] + ", " + when + ", "
    else:
        start = "In " + place[1] + ", " + when + ", "
    return start[0].upper() + start[1:]   # 最初の1文字だけ大文字にする


def clothes_advice(temperature):
    # 気温から、服装のアドバイスを返す
    if temperature < 10:
        return "wear a warm coat"
    elif temperature < 18:
        return "wear a jacket"
    else:
        return "a T-shirt is fine"


def answer_soon(topics, c, now):
    # 今か、何分後かの天気の答え (c は weather.get_conditions の結果)
    # now が True なら "it is"、False なら "it will be" で話す
    if now:
        be = "it is "
        wind_be = "the wind is "
    else:
        be = "it will be "
        wind_be = "the wind will be "
    kind = weather.code_to_kind(c["weather_code"])
    temp = str(c["temperature"]) + "°C"

    # 何のことかがなければ、天気そのもの
    if len(topics) == 0:
        return be + KIND_WORDS[kind] + " and " + temp + "."

    texts = []
    for topic in topics:
        if topic == "temperature":
            texts.append(be + temp)
        elif topic == "wind":
            texts.append(wind_be + str(c["wind_speed"]) + " km/h")
        elif topic == "rain":
            if kind == "rain" or c["precipitation"] > 0:
                texts.append(be + "raining, so take an umbrella")
            elif c["rain_chance"] >= 50:
                texts.append("there is a " + str(c["rain_chance"]) + "% chance of rain, so take an umbrella")
            else:
                texts.append("there is a " + str(c["rain_chance"]) + "% chance of rain, so you don't need an umbrella")
        elif topic == "clothes":
            texts.append(be + temp + ", so " + clothes_advice(c["temperature"]))
    return ", and ".join(texts) + "."


def answer_tomorrow(topics, t):
    # 明日の天気の答え (t は weather.get_tomorrow の結果)
    kind = weather.code_to_kind(t["weather_code"])
    high = str(t["temperature_max"]) + "°C"
    low = str(t["temperature_min"]) + "°C"

    if len(topics) == 0:
        return "it will be " + KIND_WORDS[kind] + ", with a high of " + high + " and a low of " + low + "."

    texts = []
    for topic in topics:
        if topic == "temperature":
            texts.append("the high will be " + high + " and the low will be " + low)
        elif topic == "wind":
            texts.append("the strongest wind will be " + str(t["wind_speed"]) + " km/h")
        elif topic == "rain":
            if t["rain_chance"] >= 50:
                texts.append("there is a " + str(t["rain_chance"]) + "% chance of rain, so take an umbrella")
            else:
                texts.append("there is a " + str(t["rain_chance"]) + "% chance of rain, so you don't need an umbrella")
        elif topic == "clothes":
            texts.append("the high will be " + high + " and the low will be " + low
                         + ", so " + clothes_advice(t["temperature_min"]))
    return ", and ".join(texts) + "."


# 答えの語尾 (カカポの口ぐせ)。変えたいときは、ここだけを書きかえる
ENDING = "kakapo"


def add_po(text):
    # 語尾に ENDING をつける
    # 例: "It is rainy." → "It is rainy kakapo."
    # 最後が「.」「!」「?」なら、その前に入れる
    if text[-1] == "." or text[-1] == "!" or text[-1] == "?":
        return text[:-1] + " " + ENDING + text[-1]
    return text + " " + ENDING


def answer(question):
    # 質問に英語で答える (語尾に po をつける)。答えないときは None を返す
    text = make_answer(question)
    if text is None:
        return None
    return add_po(text)


def make_answer(question):
    # 質問に英語で答える。答えないときは None を返す
    result = keywords.judge(question)
    if result is None:
        return None

    # カカポの雑学は、時間にも場所にも関係ない
    if result["topics"] == ["kakapo"]:
        return random.choice(FUN_FACTS)

    place = keywords.check_place(question)
    try:
        data = weather.get_weather(place[2], place[3])
    except OSError:
        # インターネットにつながらない、Open-Meteo が答えない、などのとき
        return NO_WEATHER

    # tomorrow が入っていれば、何分後かは使わない
    if result["day"] == "tomorrow":
        t = weather.get_tomorrow(data)
        return make_start(place, "tomorrow") + answer_tomorrow(result["topics"], t)

    minutes = keywords.check_minutes(question)
    c = weather.get_conditions(data, minutes)
    return make_start(place, minutes_to_text(minutes)) + answer_soon(result["topics"], c, minutes == 0)


# ここからプログラムが始まる
if __name__ == "__main__":
    save_state()
    print("英語で質問してください。終わるときは quit と打ってください。")
    while True:
        question = input("> ")
        if question.strip().lower() == "quit":
            break
        text = answer(question)
        if text is None:
            print("(何もしない)")
        else:
            print(text)
        save_state()
        print()
