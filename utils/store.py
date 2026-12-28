"""Tiny JSON storage inside the data folder."""
import json
import os

from utils.config import DATA_DIR


class Store:
    def __init__(self, name: str):
        self.path = DATA_DIR / f"{name}.json"
        try:
            self.data = json.loads(self.path.read_text())
        except FileNotFoundError:
            self.data = {}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False))
        os.replace(tmp, self.path)
