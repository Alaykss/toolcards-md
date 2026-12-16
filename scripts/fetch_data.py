"""Download raw data into .cache/ (Showdown, PokeAPI French names, Pikalytics Reg M-D usage).

Usage: python scripts/fetch_data.py [--refresh]
Files already in .cache/ are reused unless --refresh is given.
"""
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import showdown

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
UA = "Mozilla/5.0 (compatible; toolcards-md)"
REFRESH = "--refresh" in sys.argv

SHOWDOWN_CLIENT = "https://play.pokemonshowdown.com/data/"
SHOWDOWN_REPO = "https://raw.githubusercontent.com/smogon/pokemon-showdown/master/"
POKEAPI_CSV = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/"
PIKALYTICS_FORMAT = "gen9championsvgc2026regmd"
PIKALYTICS = "https://www.pikalytics.com/pokedex/" + PIKALYTICS_FORMAT

SHOWDOWN_FILES = {
    "showdown/pokedex.json": SHOWDOWN_CLIENT + "pokedex.json",
    "showdown/moves.json": SHOWDOWN_CLIENT + "moves.json",
    "showdown/formats.ts": SHOWDOWN_REPO + "config/formats.ts",
}
for name in ["learnsets", "formats-data", "moves", "abilities", "items", "scripts"]:
    SHOWDOWN_FILES[f"showdown/champions-{name}.ts"] = SHOWDOWN_REPO + f"data/mods/champions/{name}.ts"

POKEAPI_FILES = [
    "pokemon_species.csv",
    "pokemon_species_names.csv",
    "pokemon_form_names.csv",
    "pokemon_forms.csv",
    "move_names.csv",
    "moves.csv",
    "ability_names.csv",
    "abilities.csv",
    "ability_flavor_text.csv",
    "type_names.csv",
    "types.csv",
    "items.csv",
    "item_names.csv",
]


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fetch(rel: str, url: str, delay: float = 0.0) -> Path:
    path = CACHE / rel
    if path.exists() and not REFRESH:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = get(url)
    except Exception as e:  # noqa: BLE001
        print(f"  ! {url}: {e}")
        return path
    path.write_bytes(data)
    print(f"  {rel} ({len(data)} bytes)")
    if delay:
        time.sleep(delay)
    return path


def main() -> None:
    print("Showdown")
    for rel, url in SHOWDOWN_FILES.items():
        fetch(rel, url)

    print("PokeAPI")
    for name in POKEAPI_FILES:
        fetch(f"pokeapi/{name}", POKEAPI_CSV + name)

    print("Pikalytics (Reg M-D)")
    # One page per legal species; Megas share their base form's page.
    dex = showdown.pokedex()
    names = sorted({dex[k]["name"] for k in showdown.legal_species() if not dex[k].get("requiredItem")
                    and not dex[k].get("battleOnly")})
    print(f"  {len(names)} pages")
    for name in names:
        fetch(f"pikalytics/pokemon/{name}.html", f"{PIKALYTICS}/{urllib.parse.quote(name)}", delay=1.5)

    # Species with several Mega stones (Charizard X/Y, Garchomp / Garchomp Z...): the usage pages mix them,
    # the builds page splits sets by held stone.
    print("Pikalytics builds (species with several Megas)")
    for base in showdown.multi_mega_species():
        fetch(f"pikalytics/builds/{showdown.to_id(base)}.html",
              f"https://www.pikalytics.com/builds/{showdown.to_id(base)}", delay=1.5)


if __name__ == "__main__":
    main()
