"""Build data/cards.json from the cached Showdown, PokeAPI and Pikalytics data.

Usage: python scripts/build_data.py
"""
import csv
import html as htmllib
import json
import math
import re
from pathlib import Path

import showdown as sd

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
DATA = ROOT / "data"
FR = "5"  # PokeAPI language id for French

CATEGORIES = json.loads((DATA / "move_categories.json").read_text(encoding="utf-8"))
OVERRIDES = json.loads((DATA / "overrides.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- PokeAPI (French names)

def read_csv(name: str) -> list:
    with open(CACHE / "pokeapi" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pokeapi_names(table: str, id_col: str, ident_table: str) -> dict:
    """Showdown-style id -> French name, for moves / abilities / types."""
    idents = {r["id"]: sd.to_id(r["identifier"]) for r in read_csv(ident_table)}
    return {idents[r[id_col]]: r["name"] for r in read_csv(table)
            if r["local_language_id"] == FR and r[id_col] in idents}


MOVE_FR = pokeapi_names("move_names.csv", "move_id", "moves.csv")
ABILITY_FR = pokeapi_names("ability_names.csv", "ability_id", "abilities.csv")
TYPE_FR = pokeapi_names("type_names.csv", "type_id", "types.csv")


def ability_desc_fr() -> dict:
    idents = {r["id"]: sd.to_id(r["identifier"]) for r in read_csv("abilities.csv")}
    best = {}  # id -> (version_group, text), keep the latest version group
    for r in read_csv("ability_flavor_text.csv"):
        if r["language_id"] != FR or r["ability_id"] not in idents:
            continue
        key, vg = idents[r["ability_id"]], int(r["version_group_id"])
        if key not in best or vg > best[key][0]:
            best[key] = (vg, " ".join(r["flavor_text"].split()))
    return {k: v[1] for k, v in best.items()}


ABILITY_DESC_FR = ability_desc_fr()


def species_fr() -> dict:
    """PokeAPI pokemon/form identifier -> French display name."""
    forms = {r["id"]: r["identifier"] for r in read_csv("pokemon_forms.csv")}
    out = {}
    for r in read_csv("pokemon_form_names.csv"):
        if r["local_language_id"] == FR and r["pokemon_form_id"] in forms:
            out[forms[r["pokemon_form_id"]]] = r["pokemon_name"] or r["form_name"]
    species_ids = {r["id"]: r["identifier"] for r in read_csv("pokemon_species.csv")}
    for r in read_csv("pokemon_species_names.csv"):
        if r["local_language_id"] == FR and r["pokemon_species_id"] in species_ids:
            out.setdefault(species_ids[r["pokemon_species_id"]], r["name"])
    return out


SPECIES_FR = species_fr()
BASE_FR = {}  # Showdown base species name -> French name, filled lazily


def name_fr(key: str, s: dict) -> str:
    if key in OVERRIDES["name_fr"]:
        return OVERRIDES["name_fr"][key]
    ident = OVERRIDES["pokeapi_form"].get(key) or re.sub(r"[ .'’:]", lambda m: "" if m.group() != " " else "-",
                                                         s["name"].lower())
    if ident in SPECIES_FR:
        return SPECIES_FR[ident]
    base = SPECIES_FR.get(sd.to_id(s.get("baseSpecies", s["name"]))) or s.get("baseSpecies", s["name"])
    print(f"  ! no French name for {s['name']}, using {base}")
    return base if not s.get("forme") else f"{base} ({s['forme']})"


# ---------------------------------------------------------------- Pikalytics (Reg M-D usage)

def pikalytics(page_name: str) -> dict:
    """{'moves': {id: share}, 'abilities': {id: share}, 'teams': text} from a cached page."""
    path = CACHE / "pikalytics" / "pokemon" / f"{page_name}.html"
    if not path.exists():
        return {}
    page = path.read_text(encoding="utf-8")

    def section(title: str) -> dict:
        m = re.search(rf"<h2[^>]*>{title} for .*?(?=<h2)", page, re.S)
        if not m:
            return {}
        out = {}
        for entry in re.split(r'<div class="pokedex-move-entry-new', m.group(0))[1:]:
            name = re.search(r'class="pokedex-ref-link">([^<]+)<', entry) or \
                re.search(r'pokedex-inline-text-offset">\s*(?:<[^>]+>)*\s*([^<]+?)\s*<', entry)
            shares = re.findall(r'class="pokedex-source-share( pokedex-source-share-ingame)?"[^>]*>([\d.]+)%', entry)
            if not name or not shares:
                continue
            tournament = [float(v) for ingame, v in shares if not ingame]
            ingame = [float(v) for ingame, v in shares if ingame]
            out[sd.to_id(htmllib.unescape(name.group(1)))] = (tournament or ingame)[0]
        return out

    return {"moves": section("Best Moves"), "abilities": section("Best Abilities")}


# ---------------------------------------------------------------- cards

STATS = ["hp", "atk", "def", "spa", "spd", "spe"]


def speed_line(base: int) -> dict:
    """Champions stats at level 50: stat = base + points + 20, nature x1.1 (truncated)."""
    return {"zero": base + 20, "max": base + 52, "max_plus": math.floor((base + 52) * 11 / 10)}


def move_entry(move_id: str, usage: float | None) -> dict:
    m = sd.moves().get(move_id, {})
    return {"id": move_id, "name_fr": MOVE_FR.get(move_id, m.get("name", move_id)),
            "name_en": m.get("name", move_id), "type": m.get("type", "Normal").lower(), "usage": usage}


def parent_key(s: dict) -> str | None:
    """Base form a Mega comes from (for stat deltas and usage)."""
    if not s.get("requiredItem") or "Mega" not in (s.get("forme") or ""):
        return None
    return sd.to_id(s.get("battleOnly") or s["baseSpecies"])


def build_card(key: str) -> dict:
    dex = sd.pokedex()
    s = dex[key]
    parent = parent_key(s)
    usage_page = dex[parent]["name"] if parent else s["name"]
    usage = pikalytics(usage_page) or pikalytics(s.get("baseSpecies", usage_page))
    move_usage = usage.get("moves", {})
    learnset = sd.learnset_of(key)

    shown = set()
    groups = {}
    for group in ("support", "speed"):
        groups[group] = [move_entry(m, move_usage.get(m)) for m in CATEGORIES[group]["moves"] if m in learnset]
        shown |= {m["id"] for m in groups[group]}
    pop = CATEGORIES["popular"]
    popular = sorted(((m, u) for m, u in move_usage.items()
                      if m in learnset and m not in shown and u >= pop["min_usage"]), key=lambda x: -x[1])
    groups["popular"] = [move_entry(m, u) for m, u in popular[: pop["max"]]]

    ability_usage = usage.get("abilities", {})
    abilities = []
    for slot, ab in s["abilities"].items():
        aid = sd.to_id(ab)
        abilities.append({"id": aid, "name_fr": OVERRIDES["ability_name_fr"].get(aid) or ABILITY_FR.get(aid, ab), "name_en": ab,
                          "desc_fr": OVERRIDES["ability_desc_fr"].get(aid) or ABILITY_DESC_FR.get(aid, ""),
                          "hidden": slot == "H", "usage": ability_usage.get(aid)})
    abilities.sort(key=lambda a: -(a["usage"] or 0))

    stats = s["baseStats"]
    deltas = {}
    if parent:
        pstats = dex[parent]["baseStats"]
        deltas = {k: stats[k] - pstats[k] for k in STATS if stats[k] != pstats[k]}

    return {
        "id": key,
        "num": s["num"],
        "name_fr": name_fr(key, s),
        "name_en": s["name"],
        "types": [{"id": t.lower(), "name_fr": TYPE_FR.get(t.lower(), t)} for t in s["types"]],
        "mega": bool(parent),
        "mega_of": parent,
        "stats": stats,
        "stat_deltas": deltas,
        "speed": speed_line(stats["spe"]),
        "abilities": abilities,
        "moves": groups,
        "has_usage": bool(move_usage),
    }


def signature(s: dict) -> tuple:
    return (s.get("baseSpecies", s["name"]), tuple(s["types"]), tuple(s["baseStats"][k] for k in STATS),
            tuple(sorted(s["abilities"].values())), bool(s.get("requiredItem")))


def main() -> None:
    dex = sd.pokedex()
    keys = [k for k in sd.legal_species()
            if not (dex[k].get("battleOnly") and not dex[k].get("requiredItem"))]  # in-battle forms
    # Forms that only differ cosmetically (same types, stats, abilities) share one card.
    seen, merged, cards = {}, {}, []
    for key in keys:
        sig = signature(dex[key])
        if sig in seen:
            merged.setdefault(seen[sig], []).append(key)
            continue
        seen[sig] = key
        cards.append(build_card(key))
    for card in cards:
        card["merged_forms"] = merged.get(card["id"], [])
    cards.sort(key=lambda c: (c["num"], c["mega"], c["id"]))

    out = DATA / "cards.json"
    out.write_text(json.dumps(cards, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cards)} cards -> {out.relative_to(ROOT)} "
          f"({sum(c['mega'] for c in cards)} Mega, {len(keys) - len(cards)} cosmetic forms merged)")
    missing = [c["name_en"] for c in cards if not c["has_usage"] and not c["mega"]]
    if missing:
        print(f"  no Reg M-D usage data for {len(missing)}: {', '.join(missing)}")


if __name__ == "__main__":
    main()
