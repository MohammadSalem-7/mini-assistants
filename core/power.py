"""فهم أوامر قفل الجهاز بأي صيغة."""
import datetime as dt
import re

DEVICE = r"(?:ال)?(?:جهاز|كمبيوتر|كومبيوتر|لابتوب|لاب|pc)(?:ي)?"
OFF = r"(?:[اتنه])?(?:قفل|طفي)(?:ي|لي|يلي)?"
AGAIN = r"(?:ريستارت|رستر|restart|اعد تشغيل|اعاده تشغيل)"
NUMBERS = {"واحد": 1, "اتنين": 2, "تلت": 3, "تلات": 3, "تلاته": 3, "اربع": 4, "اربعه": 4,
           "خمس": 5, "خمسه": 5, "ست": 6, "سته": 6, "سبع": 7, "سبعه": 7, "تمن": 8, "تمانيه": 8,
           "تسع": 9, "تسعه": 9, "عشر": 10, "عشره": 10, "عشرين": 20, "تلاتين": 30,
           "اربعين": 40, "خمسين": 50, "ستين": 60}
MINUTE = r"(?:دقيقه|دقايق|دقائق|دقيقة)"


def parse(t: str):
    """t متوحد الحروف. بيرجع (shutdown|restart|cancel, التوقيت) أو None."""
    if re.match(r"(?:ازاي|ليه|امتي|هو )", t):
        return None
    if re.search(r"(?:الغي|وقف) (?:ال)?(?:قفل|اطفاء|ريستارت)|(?:ما ?|م)(?:ت)?(?:قفل|طفي)ش", t):
        return "cancel", ""
    if re.search(rf"(?<!\w){OFF} {DEVICE}(?!\w)|(?<!\w)(?:shutdown|shut down)(?!\w)", t):
        return "shutdown", t
    if re.fullmatch(rf"(?:اعمل |اعملي )?{AGAIN}(?: (?:لل|ل)?{DEVICE})?(?: .*)?", t):
        return "restart", t
    return None


def delay(text: str, now: dt.datetime):
    """الثواني المطلوبة. 0 = دلوقتي، None = مش فاهم."""
    t = text
    # «تلت ساعه» و«ربع ساعه» و«نص ساعه»
    for phrase, seconds in (("ربع ساعه", 900), ("تلت ساعه", 1200), ("نص ساعه", 1800)):
        if re.search(rf"(?<!و){phrase}", t):
            return seconds
    for word, value in NUMBERS.items():
        t = re.sub(rf"(?<!\w){word}(?= (?:{MINUTE}|ساعه|ساعات)(?!\w))", str(value), t)

    clock = re.search(r"الساعه (\d{1,2})(?::(\d\d))?", t)
    if clock:
        hour, minute = int(clock.group(1)), int(clock.group(2) or 0)
        if hour > 23 or minute > 59:
            return None
        moments = []
        for h in {hour, (hour + 12) % 24} if 1 <= hour <= 12 else {hour}:
            moment = now.replace(hour=h, minute=minute, second=0, microsecond=0)
            moments.append(moment if moment > now else moment + dt.timedelta(days=1))
        return int((min(moments) - now).total_seconds())

    total = 0
    hours = re.search(r"(\d+) ?(?:ساعه|ساعات)", t)
    if hours:
        total += int(hours.group(1)) * 3600
    elif "ساعتين" in t:
        total += 7200
    elif re.search(r"(?<!\w)ساعه(?!\w)", t):
        total += 3600
    if total and "ونص" in t:
        total += 1800
    elif total and "وربع" in t:
        total += 900
    minutes = re.search(rf"(\d+) ?{MINUTE}", t)
    if minutes:
        total += int(minutes.group(1)) * 60
    elif "دقيقتين" in t:
        total += 120
    elif re.search(r"(?<!\w)دقيقه(?!\w)", t):
        total += 60
    if total:
        return total
    bare = re.search(r"بعد (\d+)", t)
    if bare:
        return int(bare.group(1)) * 60
    return None if re.search(r"(?<!\w)بعد(?!\w)", t) else 0
