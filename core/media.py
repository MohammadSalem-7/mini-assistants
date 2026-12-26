import json
import logging
import re
import urllib.parse
import urllib.request
import webbrowser

import extras
import persona
import system
from persona import _

log = logging.getLogger(persona.ID)

AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/124.0 Safari/537.36")


def allowed() -> bool:
    return extras.settings()["media"]


def denied() -> str:
    return _("ما معيش صلاحية التحكم في المشغّل. فعّلها من «اسألني من الأول».")


def control(action: str) -> str:
    if not allowed():
        return denied()
    return system.media_key(action)


def find_video(query: str):
    url = "https://www.youtube.com/results?hl=en&search_query=" + urllib.parse.quote(query)
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(request, timeout=10) as response:
        page = response.read().decode("utf-8", "ignore")
    found = re.search(r'"videoRenderer":\{"videoId":"([\w-]{11})"', page)
    if not found:
        return None
    video = found.group(1)
    title = ""
    named = re.search(r'"videoRenderer":\{"videoId":"' + video + r'".{0,2500}?"title":\{"runs":\[\{"text":"(.*?)"\}',
                      page, re.S)
    if named:
        try:
            title = json.loads('"' + named.group(1) + '"')
        except ValueError:
            title = named.group(1)
    return video, title


def play_youtube(query: str) -> str:
    if not allowed():
        return denied()
    query = query.strip()
    if not query:
        return _("قولّي إيه اللي أشغله من اليوتيوب.")
    try:
        result = find_video(query)
    except Exception:
        log.warning("فشل البحث في يوتيوب", exc_info=True)
        result = None
    if result:
        webbrowser.open(f"https://www.youtube.com/watch?v={result[0]}")
        return f"▶️ {result[1]}" if result[1] else _("▶️ شغلتلك أول نتيجة على اليوتيوب")
    webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote(query))
    return _("فتحتلك نتايج البحث على اليوتيوب.")


def search_youtube(query: str) -> str:
    webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote(query.strip()))
    return _("فتحتلك نتايج البحث على اليوتيوب.")


def now_playing() -> str:
    if not allowed():
        return denied()
    info = system.now_playing()
    if not info:
        return _("مفيش حاجة شغالة دلوقتي.")
    app, title, artist = info
    app = re.sub(r"\.exe$|!.*$", "", app.split("\\")[-1])
    return f"🎵 {title}" + (f" — {artist}" if artist else "") + f"  ({app})"


def command(t: str):
    m = re.fullmatch(r"(?:شغل|شغلي|شغللي|هات|هاتلي|العب|play) (.+?) (?:من|علي|ع|في|ف) (?:ال)?(?:يوتيوب|youtube)", t)
    if m:
        return play_youtube(m.group(1))
    m = re.fullmatch(r"(?:دور|ابحث|search)(?: علي| عن)? (.+?) (?:من|علي|ع|في|ف) (?:ال)?(?:يوتيوب|youtube)", t)
    if m:
        return search_youtube(m.group(1))
    if re.fullmatch(r"(?:ايه|اي|مين|ما) (?:هي )?(?:اللي )?(?:شغال|بيشتغل|بيغني|الاغنيه(?: دي)?)(?: دلوقتي)?"
                    r"|(?:اسم )?(?:ال)?اغنيه(?: دي)?(?: اسمها ايه)?|الاغنيه دي(?: اسمها ايه)?", t):
        return now_playing()
    return None
