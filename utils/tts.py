"""Text to speech: Microsoft's multilingual voice (mixes German and English), gTTS as fallback."""
import asyncio
import re

import edge_tts
from gtts import gTTS

VOICE = "en-US-AvaMultilingualNeural"
MAX_CHARS = 1500
REPLACEMENTS = {"<3": " Herz ", "kleiner als drei": "Herz"}


def clean_for_speech(text: str) -> str:
    for old, new in REPLACEMENTS.items():
        text = text.replace(old, new)
    text = re.sub(r"<a?:(\w+):\d+>", r"\1", text)      # custom emoji -> its name
    text = re.sub(r"https?://\S+", " Link ", text)
    text = re.sub(r"[*_~`|#>]+", " ", text)             # markdown
    return re.sub(r"\s+", " ", text).strip()[:MAX_CHARS]


async def synthesize(text: str, path: str):
    try:
        await asyncio.wait_for(edge_tts.Communicate(text, VOICE).save(path), timeout=30)
    except Exception as error:
        print(f"edge-tts failed, using gTTS instead: {error!r}")
        await asyncio.to_thread(lambda: gTTS(text=text, lang="de").save(path))
