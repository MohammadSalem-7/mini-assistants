"""تسجيل صوتك، ونطق الرد، وأصوات صغيرة."""
import io
import math
import re
import struct
import wave

from PyQt6.QtCore import QBuffer, QIODevice, QLocale, QObject, QUrl
from PyQt6.QtMultimedia import (QAudioFormat, QAudioSource, QMediaDevices, QSoundEffect)

from paths import HERE


class Recorder(QObject):
    def __init__(self):
        super().__init__()
        self.source = None

    @property
    def recording(self):
        return self.source is not None

    def start(self) -> bool:
        device = QMediaDevices.defaultAudioInput()
        if device.isNull():
            return False
        fmt = QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not device.isFormatSupported(fmt):
            preferred = device.preferredFormat()
            fmt.setSampleRate(preferred.sampleRate())
            fmt.setChannelCount(preferred.channelCount())
        self.format = fmt
        self.buffer = QBuffer()
        self.buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        self.source = QAudioSource(device, fmt)
        self.source.start(self.buffer)
        return True

    def stop(self) -> bytes:
        """بيرجع ملف wav، أو bytes فاضية لو مفيش صوت."""
        self.source.stop()
        self.source = None
        raw = bytes(self.buffer.data())
        if len(raw) < self.format.sampleRate() // 2:
            return b""
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(self.format.channelCount())
            w.setsampwidth(2)
            w.setframerate(self.format.sampleRate())
            w.writeframes(raw)
        return out.getvalue()


class Speaker:
    """صوت ويندوز العربي (مجاني). لازم يكون متسطب من إعدادات اللغة."""

    def __init__(self):
        self.tts = None

    def say(self, text: str) -> bool:
        try:
            from PyQt6.QtTextToSpeech import QTextToSpeech
            if self.tts is None:
                self.tts = QTextToSpeech()
                arabic = [l for l in self.tts.availableLocales()
                          if l.language() == QLocale.Language.Arabic]
                if arabic:
                    self.tts.setLocale(arabic[0])
                self.arabic = bool(arabic)
            if not self.arabic:
                return False
            self.tts.say(re.sub(r"[^\w\s.,!?؟،%:/-]", " ", text)[:400])
            return True
        except Exception:
            return False


class Chirp:
    """ضحكة صغيرة متولدة بالكود. تقدر تبدلها بملف assets صوتك."""

    def __init__(self):
        path = HERE / "giggle.wav"
        if not path.exists():
            rate, frames = 22050, bytearray()
            for pitch in (620, 780, 700, 900):
                for i in range(rate // 14):
                    t = i / rate
                    envelope = math.sin(math.pi * i / (rate // 14))
                    frames += struct.pack("<h", int(6000 * envelope * math.sin(
                        2 * math.pi * (pitch + 900 * t) * t)))
                frames += b"\0\0" * (rate // 40)
            with wave.open(str(path), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(bytes(frames))
        self.effect = QSoundEffect()
        self.effect.setSource(QUrl.fromLocalFile(str(path)))
        self.effect.setVolume(0.5)

    def play(self):
        self.effect.play()
