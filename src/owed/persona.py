"""Fake persona loaded from data/persona.json. Never real data."""
import json
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"


@dataclass
class Persona:
    raw: dict

    @property
    def name(self) -> str:
        return self.raw["name"]

    @property
    def inbox(self) -> list[dict]:
        return self.raw.get("inbox", [])

    @property
    def transactions(self) -> list[dict]:
        return self.raw.get("transactions", [])

    def seeded(self, source_key: str) -> list[dict]:
        """Ground truth money owed per source. Simulated sources read this; the benchmark scores against it."""
        return self.raw.get("seeded", {}).get(source_key, [])


def load(path: Path = DATA / "persona.json") -> Persona:
    return Persona(json.loads(path.read_text()))
