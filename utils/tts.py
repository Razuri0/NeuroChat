"""Text to speech in German or English.

Microsoft's multilingual voices guess the language and read short German messages as French or
Scandinavian, so there is one voice per language instead. Neither of them can speak anything else.
"""
import asyncio
import re

import edge_tts
from gtts import gTTS

VOICES = {"de": "de-DE-TanjaNeural", "en": "en-US-AvaNeural"}
MAX_CHARS = 1500
REPLACEMENTS = {"<3": " Herz ", "kleiner als drei": "Herz"}

# Everyday words of both languages
ENGLISH = set("""
the a an and or of to for from with at by on this that these those there here is are am be been were being
i i'm i'll i've me my mine you you're your yours he she it it's its we we're our they they're them their
who what what's where when why how which do does did don't doesn't didn't can can't could would should will won't
have has had haven't not no yes yeah please thank thanks sorry hello bye good morning night great nice
let's let go going gonna get got give make come want wants need needs know think like love hate say said tell talk talking
stop look see hear play playing work works working one two more time now never always again just really very too
all some any nobody everyone everybody somebody someone something nothing about up down out over shut suck sucks tomorrow today
""".split())
GERMAN = set("""
der die das den dem des ein eine einen einem einer kein keine keinen und oder aber auch
ich du er sie es wir ihr mich dich mir dir uns euch sich mein meine dein deine sein seine unser euer
ist sind bin bist seid war waren wäre hab habe hast hat haben hatte wird werden wurde kann kannst können muss musst will willst soll sollst
nicht nix nichts ja nein nee ne na jo doch mal halt eben schon noch nur so sehr zu viel mehr immer nie heute morgen gestern jetzt gleich
wer wie wo was warum wann wieso welche mit auf ab an für von vom zum zur im am bei aus nach über unter um durch gegen ohne
alter digga digger junge leute mann gut gute guten dann denn weil wenn dass als hier da alles alle jemand niemand
""".split())
ALSO_ENGLISH = set("die was so an am war will hat bin in da also".split())


def detect_language(text: str) -> str:
    """'en' only if the text is clearly English, otherwise 'de'."""
    text = text.lower().replace("’", "'")
    if re.search("[äöüß]", text):
        return "de"
    words = re.findall(r"[a-z']+", text)
    english = sum(w in ENGLISH for w in words)
    german = sum(w in GERMAN for w in words)
    clearly_german = sum(w in GERMAN - ALSO_ENGLISH for w in words)
    # Germans mix in a lot of English, hardly anyone does it the other way round
    return "en" if english > max(german, 3 * clearly_german) else "de"


def clean_for_speech(text: str) -> str:
    for old, new in REPLACEMENTS.items():
        text = text.replace(old, new)
    text = re.sub(r"<a?:(\w+):\d+>", r"\1", text)      # custom emoji -> its name
    text = re.sub(r"https?://\S+", " Link ", text)
    text = re.sub(r"[*_~`|#>]+", " ", text)             # markdown
    return re.sub(r"\s+", " ", text).strip()[:MAX_CHARS]


async def synthesize(text: str, path: str):
    language = detect_language(text)
    try:
        await asyncio.wait_for(edge_tts.Communicate(text, VOICES[language]).save(path), timeout=30)
    except Exception as error:
        print(f"edge-tts failed, using gTTS instead: {error!r}")
        await asyncio.to_thread(lambda: gTTS(text=text, lang=language).save(path))
