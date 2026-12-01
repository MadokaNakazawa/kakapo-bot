# カカポボットを、声で動かすプログラム。
# マイクで質問を聞き取って文字にし、bot.py の answer で答えを作って、声で話す。
#
# 使い方: python voice_bot.py
#   「Hey Kakapo」と呼びかける → 虹色が止まったら、英語で質問を話す。
#   マイクはずっと「Hey Kakapo」を待っている。終わるときは Ctrl+C。
#
# 使うもの (くわしくは下の「準備」を見る)
#   Vosk              : 「Hey Kakapo」を聞き分ける (インターネットはいらない。パソコンの中だけで動く)
#   SpeechRecognition : 質問の声を文字にする (Google の聞き取りを使うので、インターネットが必要)
#   PyAudio           : マイクから音を取る
#   piper-tts         : 文字を声にする (インターネットはいらない。Windows でも Raspberry Pi でも同じ声)
#
# 準備 (Windows のパソコン。ai フォルダの中で打つ)
#   python -m pip install piper-tts SpeechRecognition PyAudio vosk
#   python -m piper.download_voices --download-dir voices en_GB-cori-medium
#   Invoke-WebRequest https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip -OutFile vosk.zip
#   Expand-Archive vosk.zip -DestinationPath models; Remove-Item vosk.zip
# 準備 (Raspberry Pi で1回だけ。ai フォルダの中で打つ)
#   sudo apt install python3-pyaudio flac unzip
#   python3 -m venv --system-site-packages ~/kakapo-env
#   ~/kakapo-env/bin/pip install piper-tts SpeechRecognition vosk
#   ~/kakapo-env/bin/python -m piper.download_voices --download-dir voices en_GB-cori-medium
#   wget https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
#   unzip vosk-model-small-en-us-0.15.zip -d models && rm vosk-model-small-en-us-0.15.zip
# 動かすとき (Raspberry Pi)
#   ~/kakapo-env/bin/python voice_bot.py

# ライトの合図
#   虹色       : 準備中 (まだ話しかけないで)。起動中、聞く準備中、答えを作って話しているあいだ
#   天気の色   : 話しかけてよい (聞いています)、または待っている
# Raspberry Pi 3B は起動や準備に時間がかかるので、虹色が止まってから話しかける

import json
import os
import subprocess
import sys
import urllib.request
import wave


# ライトの設定
LIGHT_URL = "http://localhost:8000/"   # ライト (light/weather_led.py) の場所
RAINBOW_SECONDS = 60                   # 虹色の一番長い秒数 (止める合図が届かなくても、これで天気の色に戻る)

# モーターの設定
MOTOR_URL = "http://localhost:8001/"   # モーター (head/motor.py) の場所


def send_to(url, data):
    # ライトやモーターに指示を送る
    # 相手が動いていなくても、質疑応答は止めない
    body = json.dumps(data).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(request, timeout=2)
    except OSError:
        pass


def rainbow_on():
    # ライトを虹色にして、モーターも回す (友達のプログラムの「踊る」指令) = 準備中
    # モーターも同じ秒数で自動で止まるので、止める合図が届かなくても回りっぱなしにならない
    send_to(LIGHT_URL, {"command": "dance", "duration": RAINBOW_SECONDS})
    send_to(MOTOR_URL, {"command": "dance", "duration": RAINBOW_SECONDS})


def rainbow_off():
    # 虹色をやめて天気の色に戻し、モーターも止める = 話しかけてよい
    send_to(LIGHT_URL, {"command": "stop"})
    send_to(MOTOR_URL, {"command": "stop"})


# 起動の準備 (声のデータやマイクを読みこむ) は時間がかかるので、そのあいだ虹色にしておく
rainbow_on()

import speech_recognition as sr
from piper import PiperVoice, SynthesisConfig
from vosk import KaldiRecognizer, Model, SetLogLevel

import bot


# 呼びかけの設定
WAKE_WORD = "kakapo"                              # この言葉が聞こえたら、質問を聞きはじめる
WAKE_PHRASES = ["hey kakapo", "kakapo", "[unk]"]  # Vosk に聞き分けさせる言い方 ([unk] = それ以外の言葉)
VOSK_MODEL = "vosk-model-small-en-us-0.15"        # 呼びかけを聞き分けるデータ (models フォルダに入っているもの)

# 聞き取りの設定
LANGUAGE = "en-NZ"        # ニュージーランドの英語として聞き取る
WAIT_SECONDS = 5          # 虹色が止まってから、話しはじめるまで待つ秒数
LONGEST_SECONDS = 8       # 1つの質問の、一番長い秒数

# 話すときの設定
VOICE = "en_GB-cori-medium"   # 使う声の名前 (voices フォルダに入っているもの)
SLOWNESS = 1.0                # 話す速さ (1.0 がふつう。大きいほどゆっくり、小さいほど速い)

# このファイルがあるフォルダ (ai フォルダ)
HERE = os.path.dirname(os.path.abspath(__file__))
VOICE_FILE = os.path.join(HERE, "voices", VOICE + ".onnx")
ANSWER_FILE = os.path.join(HERE, "answer.wav")   # 話す声を、いったんここに保存する

# 声にすると読みにくい書き方を、読みやすい言葉に替える
SAY_INSTEAD = [
    ["°C", " degrees"],
    ["km/h", " kilometres per hour"],
]

recognizer = sr.Recognizer()
microphone = sr.Microphone()
voice = PiperVoice.load(VOICE_FILE)

SetLogLevel(-1)   # Vosk のこまかいメッセージを出さない
wake_model = Model(os.path.join(HERE, "models", VOSK_MODEL))


def wait_for_wake_word():
    # マイクでずっと聞いて、「Hey Kakapo」が聞こえたら戻る
    # (Vosk はインターネットを使わず、このパソコンの中だけで聞き分ける)
    with microphone as source:
        wake = KaldiRecognizer(wake_model, source.SAMPLE_RATE, json.dumps(WAKE_PHRASES))
        print("(「Hey Kakapo」と呼んでください)")
        while True:
            sound = source.stream.read(source.CHUNK)
            # ひと区切りの言葉が聞こえたら、その中に kakapo があるか調べる
            if wake.AcceptWaveform(sound):
                heard = json.loads(wake.Result())["text"]
                if WAKE_WORD in heard.split():
                    print("呼ばれました:", heard)
                    return


def listen():
    # マイクで聞いて、聞き取った英語の文を返す
    # 聞き取れなかったときは None を返す
    # (呼ばれたときは虹色 = 準備中。聞く準備ができたら天気の色にする)
    with microphone as source:
        # まわりの音の大きさを0.5秒はかって、雑音を聞き取らないようにする
        recognizer.adjust_for_ambient_noise(source, duration=0.5)

        # 準備ができたので、虹色を止めて「話しかけてよい」の合図にする
        rainbow_off()
        print("(聞いています... 話しかけてください)")
        try:
            audio = recognizer.listen(source, timeout=WAIT_SECONDS, phrase_time_limit=LONGEST_SECONDS)
        except sr.WaitTimeoutError:
            rainbow_on()
            return None   # 何も話さなかった

    # 聞き終わったので、また虹色にする (文字にして、答えを作るあいだ)
    rainbow_on()

    try:
        return recognizer.recognize_google(audio, language=LANGUAGE)
    except sr.UnknownValueError:
        return None       # 声だったけど、言葉として聞き取れなかった
    except sr.RequestError:
        return None       # インターネットにつながらなかった


def speak(text):
    # 文を画面に出して、声で話す
    print(text)
    for pair in SAY_INSTEAD:
        text = text.replace(pair[0], pair[1])

    # Piper で声を作って、answer.wav に保存する
    file = wave.open(ANSWER_FILE, "wb")
    voice.synthesize_wav(text, file, syn_config=SynthesisConfig(length_scale=SLOWNESS))
    file.close()

    # answer.wav を鳴らす
    if sys.platform == "win32":
        import winsound   # Windows に最初から入っている、音を鳴らす道具
        winsound.PlaySound(ANSWER_FILE, winsound.SND_FILENAME)
    else:
        subprocess.run(["aplay", "-q", ANSWER_FILE])   # Raspberry Pi で音を鳴らすコマンド


# ここからプログラムが始まる
if __name__ == "__main__":
    bot.save_state()

    # 起動の準備ができたので、虹色を止める
    rainbow_off()

    while True:
        try:
            wait_for_wake_word()
        except KeyboardInterrupt:
            print("\n終わります")
            break

        # 聞く準備のあいだは虹色 (準備ができたら listen の中で天気の色になる)
        rainbow_on()

        question = listen()
        if question is None:
            speak(bot.add_po("Sorry, I didn't catch that."))
        else:
            print("聞き取った文:", question)
            text = bot.answer(question)
            if text is None:
                print("(何もしない)")
            else:
                speak(text)

        bot.save_state()
        # 答え終わったので、虹色を止めて天気の色に戻す
        rainbow_off()
        print()
