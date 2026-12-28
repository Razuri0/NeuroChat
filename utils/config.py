"""Settings shared by all parts of the bot."""
import os
from pathlib import Path

MAIN_GUILD_ID = 272000975626043392
OWNER_ID = 265619616284409856

# Survives restarts and rebuilds on the server (mounted volume), ignored by git.
DATA_DIR = Path(os.environ.get("NEUROCHAT_DATA", "data"))


def load_key(name: str) -> str:
    """Read a key from the environment (DISCORD_KEY, ...) or from the file of the same name."""
    value = os.environ.get(name.upper(), "").strip()
    if value:
        return value
    try:
        return Path(name).read_text().strip()
    except FileNotFoundError:
        return ""
