# キーボードで打った英語の質問から、何を聞かれたかを判定するプログラム。
# ステップ2: まだ答えは作らず、判定の結果だけを画面に出す。
#
# 使い方: python keywords.py
#   質問を英語で打って Enter。終わるときは quit と打つ。

import re


# ==========================================================
# キーワードの一覧
# キーワードを増やしたいときは、ここだけを書きかえればよい。
#   - 単語は小文字で書く
#   - 「about you」のように、2語以上でもよい
#   - 新しい種類を足すときは、下の NAMES にも日本語の名前を足す
# ==========================================================
KEYWORDS = {
    # いつのことか
    "today":       ["weather", "today"],
    "tomorrow":    ["tomorrow"],
    # 何のことか
    "rain":        ["rain", "raining", "umbrella"],
    "clothes":     ["wear", "clothes", "jacket"],
    "temperature": ["cold", "hot", "temperature"],
    "wind":        ["wind", "windy"],
    "kakapo":      ["about you", "fun fact"],
}

# 画面に出すときの日本語の名前
NAMES = {
    "rain":        "雨が降るか・傘が要るか",
    "clothes":     "服装",
    "temperature": "気温",
    "wind":        "風",
}


def find_keywords(question):
    # 質問の中にあるキーワードの種類を、リストにして返す
    # 例: "What should I wear tomorrow?" → ["tomorrow", "clothes"]

    # 小文字にして、英字以外(?や,など)を空白にする
    text = question.lower()
    text = re.sub("[^a-z]+", " ", text)
    # 前後に空白をつけておくと、単語の区切りで探せる
    # (こうしないと "weather" の中の "wear" や "window" の中の "wind" まで見つけてしまう)
    text = " " + text + " "

    found = []
    for kind in KEYWORDS:
        for word in KEYWORDS[kind]:
            if " " + word + " " in text:
                found.append(kind)
                break   # この種類は見つかったので、次の種類へ
    return found


def judge(question):
    # 質問を判定して、結果を辞書で返す
    #   "day"    : "today" か "tomorrow"
    #   "topics" : 聞かれたことのリスト (空なら、天気と予報そのもの)
    # キーワードがひとつもなければ None を返す (= 何もしない)
    found = find_keywords(question)
    if len(found) == 0:
        return None

    # カカポの雑学は、天気とは関係ないので先に決める
    if "kakapo" in found:
        return {"day": None, "topics": ["kakapo"]}

    # tomorrow があれば明日、なければ今日
    if "tomorrow" in found:
        day = "tomorrow"
    else:
        day = "today"

    # today / tomorrow 以外のものが「何のことか」
    topics = []
    for kind in found:
        if kind != "today" and kind != "tomorrow":
            topics.append(kind)

    return {"day": day, "topics": topics}


def result_to_text(result):
    # 判定の結果を、日本語の文にする
    if result is None:
        return "何もしない"

    if result["topics"] == ["kakapo"]:
        return "カカポの雑学"

    if result["day"] == "tomorrow":
        day_name = "明日の"
    else:
        day_name = "今日の"

    # 何のことかがなければ、天気と予報そのもの
    if len(result["topics"]) == 0:
        if result["day"] == "tomorrow":
            return "明日の予報"
        else:
            return "今の天気と今日の予報"

    texts = []
    for kind in result["topics"]:
        texts.append(day_name + NAMES[kind])
    return "、".join(texts)


# 時間の言い方と、それが何分後かの対応表。
# 「half an hour」は「an hour」を含むので、先に調べるように一番上に置く。
TIMES = [
    ["half an hour", 30],
    ["fifteen minutes", 15], ["15 minutes", 15],
    ["thirty minutes", 30], ["30 minutes", 30],
    ["forty five minutes", 45], ["45 minutes", 45],
    ["three hours", 180], ["3 hours", 180],
    ["two hours", 120], ["2 hours", 120],
    ["an hour", 60], ["one hour", 60], ["1 hour", 60],
]

# 時間の指定がないときに使う分数(0 は「今」という意味)
DEFAULT_MINUTES = 0


def check_minutes(question):
    # 質問の中の時間の言い方を探して、何分後かを返す
    question = question.lower()
    for pair in TIMES:
        if pair[0] in question:
            return pair[1]
    return DEFAULT_MINUTES


# 地名の対応表。[質問の中で探す言葉, 答えで使う名前, 緯度, 経度]
# 一番上が、場所の指定がないときに使う場所。
PLACES = [
    ["dunedin", "Dunedin", -45.87, 170.50],
    ["polytechnic", "Otago Polytechnic", -45.87, 170.52],
    ["otago", "Otago Polytechnic", -45.87, 170.52],
    ["auckland", "Auckland", -36.85, 174.76],
    ["queenstown", "Queenstown", -45.03, 168.66],
]


def check_place(question):
    # 質問の中の地名を探して、その場所の情報を返す
    question = question.lower()
    for place in PLACES:
        if place[0] in question:
            return place
    return PLACES[0]


# ここからプログラムが始まる
if __name__ == "__main__":
    print("英語で質問してください。終わるときは quit と打ってください。")
    while True:
        question = input("> ")
        if question.strip().lower() == "quit":
            break
        result = judge(question)
        print("判定:", result_to_text(result))
        print("(中身:", result, ")")
        print()
