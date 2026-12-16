"""Read the Showdown data cached in .cache/showdown (Champions mod, Reg M-D)."""
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SD = ROOT / ".cache" / "showdown"


def to_id(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


@lru_cache
def pokedex() -> dict:
    return json.loads((SD / "pokedex.json").read_text(encoding="utf-8"))


@lru_cache
def moves() -> dict:
    return json.loads((SD / "moves.json").read_text(encoding="utf-8"))


def _ts_entries(name: str) -> dict:
    """Top-level `\tkey: {...\n\t},` blocks of a Champions mod .ts file."""
    text = (SD / f"champions-{name}.ts").read_text(encoding="utf-8")
    # Empty entries ("key: {},") must not swallow the next one.
    return {k: body for k, body in re.findall(r"\n\t(\w+): \{(\}|.*?\n\t\})", text, re.S)}


@lru_cache
def learnsets() -> dict:
    out = {}
    for key, body in _ts_entries("learnsets").items():
        out[key] = set(re.findall(r"\n\t\t\t(\w+): \[", body))
    return out


@lru_cache
def legal_species() -> list:
    """Species legal in Reg M-D: present in Champions, not Mythical / Restricted Legendary
    (Flat Rules), no extra banlist in config/formats.ts for Reg M-D."""
    dex = pokedex()
    legal = []
    for key, body in _ts_entries("formats-data").items():
        if "isNonstandard" in body or 'tier: "Illegal"' in body:
            continue
        species = dex.get(key)
        if not species:
            continue
        tags = species.get("tags") or []
        if "Mythical" in tags or "Restricted Legendary" in tags:
            continue
        legal.append(key)
    return legal


def learnset_of(key: str) -> set:
    """Learnset with Showdown's fallback to the form it changes from / its base species."""
    dex, ls = pokedex(), learnsets()
    seen = set()
    while key and key not in seen:
        seen.add(key)
        if key in ls and ls[key]:
            return ls[key]
        s = dex[key]
        parent = s.get("battleOnly") or s.get("changesFrom") or s.get("baseSpecies")
        if isinstance(parent, list):
            parent = parent[0]
        key = to_id(parent) if parent else None
    return set()


def multi_mega_species() -> list:
    """Base species names whose Megas use different stones (Charizard X/Y, Garchomp / Garchomp Z...)."""
    stones = {}
    legal = set(legal_species())
    for key, s in pokedex().items():
        if key in legal and s.get("requiredItem") and "Mega" in (s.get("forme") or ""):
            stones.setdefault(s["baseSpecies"], set()).add(s["requiredItem"])
    return sorted(b for b, st in stones.items() if len(st) > 1)
