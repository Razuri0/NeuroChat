import random
import re


def uwufy(text) -> str:
    # Replace "r" and "l" with "w"
    text = re.sub(r'([rl])', r'w', text, flags=re.IGNORECASE)

    # Add " >w<" or similar at the end of the text
    text += random.choice([" uwu", " owo", " >w<", " UwU", " OwO", " ^w^", " :UwU:"])
    if random.random() < 0.33:  # 33% chance of triggering to add ~ to the end
        text += "~"
    return text


def split_message(text: str, limit: int = 2000) -> list[str]:
    """Split text into Discord-sized parts, preferably at line breaks or spaces."""
    parts = []
    text = text.strip()
    while len(text) > limit:
        cut = max(text.rfind("\n", 0, limit), text.rfind(" ", 0, limit))
        if cut < limit // 2:
            cut = limit
        parts.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text:
        parts.append(text)
    return parts
