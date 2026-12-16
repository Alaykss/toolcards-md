# toolcards-md

Printable VGC cards for Regulation MD.

Quick-reference cards to help newcomers to VGC (Pokémon Champions doubles).
Each card is the size of a Pokémon trading card (63 × 88 mm), laid out 9 per A4 page.
Card text is in French.

## Card contents

- French and English names, types
- Base stats (with the change from the base form for Megas)
- Final Speed: 0 points, 32 points, 32 points with a + nature
- Abilities, sorted by Reg M-D usage
- Moves, in three groups:
  - **Soutien** and **Contrôle de vitesse**: always shown when the Pokémon learns them
    (lists in [`data/move_categories.json`](data/move_categories.json))
  - **Attaques populaires**: the most used moves in Reg M-D tournaments

## Data sources

| What | Source |
| --- | --- |
| Legal Pokémon, stats, abilities, learnsets | [Pokémon Showdown](https://github.com/smogon/pokemon-showdown), Champions mod, format `[Gen 9 Champions] VGC 2026 Reg M-D` |
| Move and ability usage | [Pikalytics](https://www.pikalytics.com/pokedex/gen9championsvgc2026regmd), Reg M-D tournament teams |
| French names and ability texts | [PokéAPI](https://github.com/PokeAPI/pokeapi) CSV data |

Megas use the usage data of their base form (Pikalytics does not split it by Mega).
Forms that only differ cosmetically share one card. Manual fixes go in
[`data/overrides.json`](data/overrides.json).

## Build

Python 3.10+, no dependencies.

```sh
python scripts/fetch_data.py      # download sources into .cache/ (add --refresh to update)
python scripts/build_data.py      # -> data/cards.json
python scripts/render.py          # -> dist/cards.html (add card ids to render only those)
python scripts/check_overflow.py  # optional: lists cards whose content does not fit (needs Edge or Chrome)
```

Open `dist/cards.html` in a browser and print on A4 at 100 % scale, no margins, with background graphics on.
When a card is too full, the page drops its least used popular moves and shortens ability texts;
a card that still does not fit is outlined in red.
