# toolcards-md

Printable VGC cards for Regulation MD.

Quick-reference cards to help newcomers to VGC (Pokémon Champions doubles).
Each card is the size of a Pokémon trading card (63 × 88 mm), laid out 9 per A4 page.
Card text is in French.
Cards are sorted by usage (species rank on the Champions ranked ladder, then the share of each form),
so printing can stop after the first pages.

## Card contents

- French and English names, types
- Base stats (with the change from the base form for Megas)
- Final Speed: 0 points, 32 points, 32 points with a + nature
- Abilities, sorted by usage
- Held items with at least 1 % usage, Mega stones included (no items on Mega cards, which always hold their stone)
- Moves, in three groups:
  - **Soutien** and **Contrôle de vitesse**: shown when the Pokémon learns them and uses them at 1 % or more,
    most used first (all learned ones when there is no usage data)
    (lists in [`data/move_categories.json`](data/move_categories.json))
  - **Attaques populaires**: every other move used at 1 % or more (Protect and similar moves show up here)

## Data sources

| What | Source |
| --- | --- |
| Legal Pokémon, stats, abilities, learnsets | [Pokémon Showdown](https://github.com/smogon/pokemon-showdown), Champions mod, format `[Gen 9 Champions] VGC 2026 Reg M-D` |
| Move, item and ability usage | [Pikalytics](https://www.pikalytics.com/pokedex/gen9championsvgc2026regmd), moves and items: average of the in-game ranked share (Pokémon Champions Ranked Battle Data, top 10 per list) and the tournament share, or the one there is; abilities: in-game ranked share |
| French names and ability texts | [PokéAPI](https://github.com/PokeAPI/pokeapi) CSV data |

Megas use the usage data of their base form (Pikalytics does not split it by Mega).
When a species has several Mega stones (Charizard X/Y, Garchomp / Garchomp Z...), each Mega card takes its
popular moves from the [Pikalytics builds](https://www.pikalytics.com/builds/charizard) tournament sets holding
its stone instead,, however few they are.
Forms that only differ cosmetically share one card. Manual fixes go in
[`data/overrides.json`](data/overrides.json).

## Build

Python 3.10+, no dependencies.

```sh
python scripts/fetch_data.py      # download sources into .cache/ (add --refresh to update)
python scripts/build_data.py      # -> data/cards.json
python scripts/render.py          # -> dist/cards.html (add card ids to render only those)
python scripts/check_overflow.py  # optional: lists cards and ability texts that do not fit (needs Edge or Chrome)
```

Open `dist/cards.html` in a browser and print on A4 at 100 % scale, no margins, with background graphics on.
Ability texts are one-line summaries from [`data/ability_short_fr.json`](data/ability_short_fr.json).
Each card holds as many moves as its space allows: the page hides the least used move of the card, whatever its
category, then items, alternately, until the card fits (a row left empty disappears with its title). It then tries every
hidden chip again, most used first, and keeps those that still fit, which fills the end of the lines. A card that still
does not fit is outlined in red.
