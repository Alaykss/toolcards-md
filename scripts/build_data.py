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


def pokeapi_names(table: str, id_col: str, ident_table: str, lang: str = FR) -> dict:
    """Showdown-style id -> name in lang (French by default), for moves / abilities / types / items."""
    idents = {r["id"]: sd.to_id(r["identifier"]) for r in read_csv(ident_table)}
    return {idents[r[id_col]]: r["name"] for r in read_csv(table)
            if r["local_language_id"] == lang and r[id_col] in idents}


MOVE_FR = pokeapi_names("move_names.csv", "move_id", "moves.csv")
ABILITY_FR = pokeapi_names("ability_names.csv", "ability_id", "abilities.csv")
TYPE_FR = pokeapi_names("type_names.csv", "type_id", "types.csv")
ITEM_FR = pokeapi_names("item_names.csv", "item_id", "items.csv") | OVERRIDES["item_name_fr"]
ITEM_EN = pokeapi_names("item_names.csv", "item_id", "items.csv", lang="9")
MEGA_STONES = {sd.to_id(s["requiredItem"]) for s in sd.pokedex().values()
               if s.get("requiredItem") and "Mega" in (s.get("forme") or "")}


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
ABILITY_SHORT_FR = json.loads((DATA / "ability_short_fr.json").read_text(encoding="utf-8"))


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
    """{'moves': {id: share}, 'abilities': {id: share}, 'items': {id: share}} from a cached page,
    or {} when the page is missing or has no data."""
    path = CACHE / "pikalytics" / "pokemon" / f"{page_name}.html"
    if not path.exists():
        return {}
    page = path.read_text(encoding="utf-8")

    listed = set()  # every move in the list, ladder or tournament column

    def section(title: str, merge: bool) -> dict:
        """merge: average of the in-game ranked and tournament shares (the one there is when a row has
        only one). Otherwise in-game ranked only when the list has it, tournament shares if not."""
        m = re.search(rf"<h2[^>]*>{title} for .*?(?=<h2)", page, re.S)
        if not m:
            return {}
        out = {}
        ladder = "pokedex-source-share-ingame" in m.group(0) and not merge
        for entry in re.split(r'<div class="pokedex-move-entry-new', m.group(0))[1:]:
            name = re.search(r'class="pokedex-ref-link">([^<]+)<', entry) or \
                re.search(r'pokedex-inline-text-offset">\s*(?:<[^>]+>)*\s*([^<]+?)\s*<', entry)
            shares = re.findall(r'class="pokedex-source-share( pokedex-source-share-ingame)?"[^>]*>([\d.]+)%', entry)
            if not name or not shares:
                continue
            if title == "Best Moves":
                listed.add(sd.to_id(htmllib.unescape(name.group(1))))
            tournament = [float(v) for ingame, v in shares if not ingame]
            ingame = [float(v) for ingame, v in shares if ingame]
            if ladder and not ingame:
                continue
            if merge:
                vals = ingame[:1] + tournament[:1]
                out[sd.to_id(htmllib.unescape(name.group(1)))] = sum(vals) / len(vals)
            else:
                out[sd.to_id(htmllib.unescape(name.group(1)))] = (ingame or tournament)[0]
        return out

    moves = section("Best Moves", merge=True)
    if not moves:
        return {}
    return {"moves": moves, "listed_moves": listed, "abilities": section("Best Abilities", merge=False),
            "items": section("Best Items", merge=True)}


def ladder_rank(page_name: str) -> int | None:
    """Rank of the species on the Champions ranked ladder ("#12 in-game" on its Pikalytics page)."""
    path = CACHE / "pikalytics" / "pokemon" / f"{page_name}.html"
    if not path.exists():
        return None
    m = re.search(r"#(\d+)\s*(?:<[^>]+>\s*)*in-game", path.read_text(encoding="utf-8"))
    return int(m.group(1)) if m else None


def mega_builds(base: str) -> dict:
    """Held stone id -> {'teams': n, 'moves': {id: share}} from the cached Pikalytics builds page (tournament sets)."""
    path = CACHE / "pikalytics" / "builds" / f"{sd.to_id(base)}.html"
    if not path.exists():
        return {}
    teams, moves = {}, {}
    for block in path.read_text(encoding="utf-8").split("builds-set-card")[1:]:
        paste = re.search(r'data-paste="([^"]*)"', block)
        count = re.search(r'builds-proof-val">([\d,]+) teams', block)
        if not paste or not count:
            continue
        lines = htmllib.unescape(paste.group(1)).splitlines()
        item = sd.to_id(lines[0].split("@", 1)[1]) if "@" in lines[0] else ""
        n = int(count.group(1).replace(",", ""))
        teams[item] = teams.get(item, 0) + n
        for line in lines:
            if line.startswith("- "):
                mv = moves.setdefault(item, {})
                mv[sd.to_id(line[2:])] = mv.get(sd.to_id(line[2:]), 0) + n
    return {i: {"teams": n, "moves": {m: 100 * c / n for m, c in moves.get(i, {}).items()}} for i, n in teams.items()}


MULTI_MEGA = set(sd.multi_mega_species())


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
    # First Pikalytics page with data among: own page (a Mega's is its base form's), manual override, base species.
    # A page whose abilities share none with this form is another form's (Pikalytics "Lycanroc" is Dusk): skip it,
    # unless the override names it.
    own_abilities = {sd.to_id(a) for a in s["abilities"].values()}
    override = OVERRIDES["usage_page"].get(parent or key, "")
    usage, usage_page = {}, None
    for page in (dex[parent]["name"] if parent else s["name"], override, s.get("baseSpecies", "")):
        data = pikalytics(page) if page else {}
        if data and (parent or page == override or not data["abilities"] or own_abilities & set(data["abilities"])):
            usage, usage_page = data, page
            break
    move_usage = usage.get("moves", {})
    if parent and s["baseSpecies"] in MULTI_MEGA:
        # Base usage mixes this Mega with the other ones: take the tournament sets holding this Mega's stone.
        sets = mega_builds(s["baseSpecies"]).get(sd.to_id(s["requiredItem"]), {})
        move_usage = sets.get("moves", {})
        usage = {**usage, "listed_moves": set(move_usage)}
    learnset = sd.learnset_of(key)

    shown = set()
    groups = {}
    # Pinned moves: only those used at min_usage % or more; all learned ones when there is no usage data at all.
    listed = usage.get("listed_moves")
    for group in ("support", "speed"):
        groups[group] = [move_entry(m, move_usage.get(m)) for m in CATEGORIES[group]["moves"]
                         if m in learnset and (not listed or (move_usage.get(m) or 0) >= CATEGORIES[group]["min_usage"])]
        groups[group].sort(key=lambda e: -(e["usage"] or 0))  # most used first, list order breaks ties
        shown |= {m["id"] for m in groups[group]}
    pop = CATEGORIES["popular"]
    popular = sorted(((m, u) for m, u in move_usage.items()
                      if m in learnset and m not in shown and u >= pop["min_usage"]), key=lambda x: -x[1])
    groups["popular"] = [move_entry(m, u) for m, u in popular[: pop["max"]]]

    # Held items; a Mega always holds its stone (no row), the base form lists its Mega stones too.
    items = []
    if not parent:
        it = CATEGORIES["items"]
        ranked = sorted(((i, u) for i, u in usage.get("items", {}).items()
                         if u >= it["min_usage"]), key=lambda x: -x[1])
        items = [{"id": i, "name_fr": ITEM_FR.get(i) or ITEM_EN.get(i, i), "name_en": ITEM_EN.get(i, i), "usage": u}
                 for i, u in ranked[: it["max"]]]

    ability_usage = usage.get("abilities", {})
    abilities = []
    for slot, ab in s["abilities"].items():
        aid = sd.to_id(ab)
        abilities.append({"id": aid, "name_fr": OVERRIDES["ability_name_fr"].get(aid) or ABILITY_FR.get(aid, ab), "name_en": ab,
                          "desc_fr": ABILITY_SHORT_FR.get(aid) or ABILITY_DESC_FR.get(aid, ""),
                          "hidden": slot == "H", "usage": ability_usage.get(aid)})
    abilities.sort(key=lambda a: -(a["usage"] or 0))

    stats = s["baseStats"]
    deltas = {}
    if parent:
        pstats = dex[parent]["baseStats"]
        deltas = {k: stats[k] - pstats[k] for k in STATS if stats[k] != pstats[k]}

    # Print order: species ladder rank, then within a species the share of its form
    # (Mega: share of its stone in held items; base form: what is left).
    base_page = dex[parent]["name"] if parent else s["name"]
    rank = ladder_rank(usage_page) if usage_page else None
    base_items = (pikalytics(base_page) or {}).get("items", {})
    if parent:
        form_share = base_items.get(sd.to_id(s["requiredItem"]), 0.0)
    else:
        form_share = 100.0 - sum(v for i, v in base_items.items() if i in MEGA_STONES)

    return {
        "id": key,
        "ladder_rank": rank,
        "form_share": round(form_share, 1),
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
        "items": items,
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
    # Most used first, so printing can stop anywhere: species ladder rank, then form share.
    cards.sort(key=lambda c: (c["ladder_rank"] or 10_000, -c["form_share"], c["num"], c["id"]))

    out = DATA / "cards.json"
    out.write_text(json.dumps(cards, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(cards)} cards -> {out.relative_to(ROOT)} "
          f"({sum(c['mega'] for c in cards)} Mega, {len(keys) - len(cards)} cosmetic forms merged)")
    no_short = sorted({a["name_en"] for c in cards for a in c["abilities"] if a["id"] not in ABILITY_SHORT_FR})
    if no_short:
        print(f"  no short text in ability_short_fr.json for: {', '.join(no_short)}")
    no_fr = sorted({i["name_en"] for c in cards for i in c["items"] if i["id"] not in ITEM_FR})
    if no_fr:
        print(f"  no French name for items: {', '.join(no_fr)}")
    missing = [c["name_en"] for c in cards if not c["has_usage"] and not c["mega"]]
    if missing:
        print(f"  no Reg M-D usage data for {len(missing)}: {', '.join(missing)}")


if __name__ == "__main__":
    main()
