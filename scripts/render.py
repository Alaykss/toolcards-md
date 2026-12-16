"""Render data/cards.json to dist/cards.html: A4 pages, 3 x 3 cards of 63 x 88 mm.

Usage: python scripts/render.py [id ...]   (ids limit the output to those cards)
Open dist/cards.html in a browser and print at 100 % scale, no margins.
"""
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DIST = ROOT / "dist"

CATEGORIES = json.loads((DATA / "move_categories.json").read_text(encoding="utf-8"))

TYPE_COLORS = {
    "normal": "#a8a77a", "fire": "#ee8130", "water": "#6390f0", "electric": "#f7d02c",
    "grass": "#7ac74c", "ice": "#96d9d6", "fighting": "#c22e28", "poison": "#a33ea1",
    "ground": "#e2bf65", "flying": "#a98ff3", "psychic": "#f95587", "bug": "#a6b91a",
    "rock": "#b6a136", "ghost": "#735797", "dragon": "#6f35fc", "dark": "#705746",
    "steel": "#b7b7ce", "fairy": "#d685ad",
}
# Three columns of two, filled column by column: PV / Vit, Atq / Atq Spé, Déf / Déf Spé.
STAT_LABELS = [("hp", "PV", "#e05a5a"), ("spe", "Vit", "#d655ab"), ("atk", "Atq", "#e0821f"),
               ("spa", "Atq Spé", "#4a90d9"), ("def", "Déf", "#d4b000"), ("spd", "Déf Spé", "#3cb27a")]


def text_on(bg: str) -> str:
    """Dark or white text, whichever reads better on the type colour."""
    r, g, b = (int(bg[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#1d1530" if (lum + 0.05) / 0.05 >= 1.05 / (lum + 0.05) else "#ffffff"


def esc(s: str) -> str:
    return html.escape(s or "")


def chip(move: dict) -> str:
    bg = TYPE_COLORS.get(move["type"], "#a8a77a")
    return (f'<span class="chip" data-u="{move.get("usage") or 0}" style="background:{bg};color:{text_on(bg)}">'
            f'{esc(move["name_fr"])}</span>')


def card(c: dict) -> str:
    t1 = TYPE_COLORS[c["types"][0]["id"]]
    t2 = TYPE_COLORS[c["types"][-1]["id"]]
    types = "".join(
        f'<span class="type" style="background:{TYPE_COLORS[t["id"]]};color:{text_on(TYPE_COLORS[t["id"]])}">'
        f'{esc(t["name_fr"])}</span>' for t in c["types"])

    stats = []
    for key, label, color in STAT_LABELS:
        delta = c["stat_deltas"].get(key)
        d = f'<span class="delta{" neg" if delta < 0 else ""}">{delta:+d}</span>' if delta else ""
        stats.append(f'<div class="stat" style="border-left-color:{color}"><span class="sl">{label}</span>'
                     f'<span class="sv">{d}{c["stats"][key]}</span></div>')

    sp = c["speed"]
    speed = (f'<span class="spd"><small>0</small><b>{sp["zero"]}</b></span>'
             f'<span class="spd"><small>32</small><b>{sp["max"]}</b></span>'
             f'<span class="spd best"><small>32+</small><b>{sp["max_plus"]}</b></span>')

    abilities = "".join(
        f'<div class="ability"><b>{esc(a["name_fr"])}</b> · {esc(a["desc_fr"])}</div>' for a in c["abilities"])

    move_rows = []
    for group in ("support", "speed", "popular"):
        moves = c["moves"][group]
        if moves:
            move_rows.append(f'<div class="mrow {group}"><div class="mlabel">{esc(CATEGORIES[group]["label"])}</div>'
                             f'<div class="chips">{"".join(chip(m) for m in moves)}</div></div>')
    if c["items"]:
        items = "".join(f'<span class="chip item" data-u="{i.get("usage") or 0}">{esc(i["name_fr"])}</span>'
                        for i in c["items"])
        move_rows.insert(0, f'<div class="mrow items"><div class="mlabel">{esc(CATEGORIES["items"]["label"])}</div>'
                            f'<div class="chips">{items}</div></div>')
    if not c["moves"]["popular"] and not c["has_usage"]:
        move_rows.append('<div class="mrow"><div class="mlabel">Attaques populaires</div>'
                         '<div class="none">Pas assez de données Reg M-D</div></div>')

    return f"""<article class="card" data-id="{c["id"]}" style="--t1:{t1};--t2:{t2}">
<div class="inner">
<header><div><h1>{esc(c["name_fr"])}</h1><div class="en">{esc(c["name_en"])}</div></div><div class="types">{types}</div></header>
<section><h2>Stats de base</h2><div class="stats">{"".join(stats)}</div></section>
<section><h2>Vitesse</h2><div class="speedline">{speed}</div></section>
<section><h2>{"Talents" if len(c["abilities"]) > 1 else "Talent"}</h2><div class="abilities">{abilities}</div></section>
<section class="moves">{"".join(move_rows)}</section>
</div>
</article>"""


CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: 'Inter', system-ui, sans-serif; color: #1d1530; background: #ddd; }
.page { width: 210mm; height: 297mm; padding: 16.5mm 10.5mm; display: grid;
        grid-template-columns: repeat(3, 63mm); grid-template-rows: repeat(3, 88mm);
        background: #fff; margin: 0 auto 8mm; page-break-after: always; break-after: page; }
@media print { body { background: none; } .page { margin: 0; } }
.card { width: 63mm; height: 88mm; padding: 1.6mm; border-radius: 3.2mm; overflow: hidden;
        background: linear-gradient(160deg, var(--t1), var(--t2));
        -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.inner { height: 100%; background: #f7f5fa; border-radius: 2.2mm; padding: 1.6mm 1.8mm;
         display: flex; flex-direction: column; gap: 0.9mm; overflow: hidden; }
header { display: flex; justify-content: space-between; align-items: flex-start; gap: 1mm; }
h1 { margin: 0; font-size: 10.5pt; line-height: 1.1; font-weight: 800; }
.en { font-size: 5.6pt; color: #4a3f63; }
.types { display: flex; flex-direction: column; gap: 0.6mm; align-items: flex-end; }
.type { font-size: 5.2pt; font-weight: 700; letter-spacing: .04em; text-transform: uppercase;
        padding: 0.4mm 1.6mm; border-radius: 9mm; white-space: nowrap; }
h2 { margin: 0 0 0.6mm; font-size: 5pt; font-weight: 800; letter-spacing: .08em; text-transform: uppercase; color: #5a4f6e; }
.stats { display: grid; grid-template-columns: 1fr 1fr 1fr; grid-auto-flow: column; grid-template-rows: repeat(2, auto); gap: 0.7mm 1mm; }
.stat { display: flex; justify-content: space-between; align-items: center; background: #fff; white-space: nowrap;
        border: 0.2mm solid #d3ccdc; border-left: 0.9mm solid; border-radius: 1.2mm; padding: 0.3mm 1mm 0.3mm 1.1mm; }
.sl { font-size: 5.6pt; font-weight: 700; color: #3d3158; }
.sv { font-size: 8.6pt; font-weight: 800; }
.delta { font-size: 4.4pt; font-weight: 700; color: #14693f; margin: 0 0.4mm 0 0.5mm; }
.delta.neg { color: #b02a2a; }
.speedline { display: flex; gap: 1mm; }
.spd { flex: 1; display: flex; align-items: center; justify-content: space-between; gap: 0.6mm; background: #fff;
       border: 0.2mm solid #d3ccdc; border-radius: 1.2mm; padding: 0.9mm 1.1mm; white-space: nowrap; }
.spd b { font-size: 8pt; line-height: 1; text-box: trim-both cap alphabetic; }
.spd small { font-size: 4.6pt; line-height: 1; text-box: trim-both cap alphabetic; color: #4a3f63; }
.spd.best { border: 0.4mm solid #b8860b; background: #fff4cf; }
.abilities { display: flex; flex-direction: column; gap: 0.6mm; }
.ability { background: #fff; border: 0.2mm solid #d3ccdc; border-radius: 1.4mm; padding: 0.5mm 1.4mm;
           font-size: 5pt; line-height: 1.3; color: #3d3158;
           white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ability b { font-size: 5.6pt; color: #1d1530; }
.moves { display: flex; flex-direction: column; gap: 0.9mm; }
.mlabel { font-size: 5pt; font-weight: 800; letter-spacing: .08em; text-transform: uppercase; color: #5a4f6e; margin-bottom: 0.4mm; }
.chips { display: flex; flex-wrap: wrap; gap: 0.6mm; }
.chip.item { background: #fff; color: #1d1530; border: 0.2mm solid #b8a9cc; padding: 0.15mm 1.1mm; }
.chip { font-size: 5.4pt; font-weight: 600; padding: 0.35mm 1.1mm; border-radius: 0.9mm; white-space: nowrap; }

.card.overflow { outline: 0.8mm solid red; }
.none { font-size: 5pt; color: #6a5f7e; font-style: italic; }
"""


def main() -> None:
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))
    only = set(sys.argv[1:])
    if only:
        cards = [c for c in cards if c["id"] in only]
    pages = [cards[i:i + 9] for i in range(0, len(cards), 9)]
    body = "\n".join(f'<div class="page">{"".join(card(c) for c in p)}</div>' for p in pages)
    doc = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><title>Cartes VGC Reg M-D</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap">
<style>{CSS}</style></head><body>
{body}
<pre id="overflow" style="display:none"></pre>
<script>
// Fit each card. Moves compete on usage whatever their category: the least used move chip of the card goes first
// (Soutien, speed control and popular alike), then items, alternately, until the card fits. A row left empty
// disappears with its title. Then every hidden chip is tried again, most used first, and kept if the card still
// fits: this fills the end of the lines. Cards that still overflow are outlined in red.
document.fonts.ready.then(() => {{
  const over = e => e.scrollHeight > e.clientHeight + 1;
  const shown = c => c.style.display !== 'none';
  const sync = inner => inner.querySelectorAll('.mrow').forEach(r => {{
    const chips = r.querySelectorAll('.chip');
    if (chips.length) r.style.display = [...chips].some(shown) ? '' : 'none';
  }});
  const byUsage = list => list.map((c, i) => [c, +c.dataset.u, i]).sort((a, b) => b[1] - a[1] || a[2] - b[2]).map(x => x[0]);
  for (const inner of document.querySelectorAll('.inner')) {{
    const moves = byUsage([...inner.querySelectorAll('.mrow.support .chip, .mrow.speed .chip, .mrow.popular .chip')]);
    const items = byUsage([...inner.querySelectorAll('.mrow.items .chip')]);
    const drop = (list, keep) => {{
      for (let i = list.filter(shown).length - 1; i >= keep && over(inner); i--) {{
        const c = list.filter(shown)[i]; c.style.display = 'none'; sync(inner);
      }}
    }};
    drop(moves, 8); drop(items, 4); drop(moves, 5); drop(items, 3); drop(moves, 1);
    for (const c of [...moves, ...items]) {{
      if (shown(c)) continue;
      c.style.display = ''; sync(inner);
      if (over(inner)) {{ c.style.display = 'none'; sync(inner); }}
    }}
  }}
  const bad = [...document.querySelectorAll('.inner')].filter(over);
  bad.forEach(e => e.parentElement.classList.add('overflow'));
  const cut = [...new Set([...document.querySelectorAll('.ability')]
    .filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.querySelector('b').textContent))];
  const msg = 'OVERFLOW:' + bad.map(e => e.parentElement.dataset.id).join(',') + ':END ABILITY:' + cut.join('|') + ':END';
  document.getElementById('overflow').textContent = msg;
  console.log(msg);
}});
</script>
</body></html>"""
    DIST.mkdir(exist_ok=True)
    out = DIST / "cards.html"
    out.write_text(doc, encoding="utf-8")
    print(f"{len(cards)} cards, {len(pages)} pages -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
