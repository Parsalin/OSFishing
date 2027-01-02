# Building the market stall

A player's market in-world: a striped-awning stall whose screen shows what the
owner is selling. Touching any part of it opens the market in the toucher's HUD.
Rules and design: `docs/MARKET.md`.

1. Upload every `market_*.png` here, keeping the names.
2. Rez **10 cubes** on the ground and link them (root + 9). Prim names don't matter.
3. Put the textures and `lsl/MarketDisplay.lsl` in the root prim.
4. Drop in `lsl/Extra Tools/MarketDisplay_Builder.lsl`. It builds the stall and
   removes itself. `SCALE` at its top changes the size.
5. Touch the stall: your HUD opens your market, where you name it and put things on sale.

The front is the root's −X side. A single prim with only `MarketDisplay.lsl` in it
also works: the page shows on its −X face. For players, hand out the finished
stall as copy / transfer with the scripts no-modify.

## Prims (metres at 100%, offsets from the root's centre, which is 2.0 up)

| Prim | Size | Offset | Texture |
|---|---|---|---|
| root (board) | 0.10 × 3.10 × 1.86 | – | `market_board` front |
| `MarketScreen` | 0.04 × 2.88 × 1.62 | −0.06, 0, 0 | `market_screen` until the page loads (1024×576) |
| `PostLeft` / `PostRight` | 0.16 × 0.16 × 3.30 | 0, ±1.65, −0.35 | plain white |
| `Awning` | 1.10 × 3.70 × 0.06, tilted −20° | −0.42, 0, 1.32 | `market_awning` |
| `Valance` | 0.04 × 3.70 × 0.28 | −0.94, 0, 1.01 | `market_valance` |
| `MarketSign` | 0.05 × 2.24 × 0.56 | 0, 0, 1.80 | `market_sign`; the market's name floats above it |
| `Counter` | 0.70 × 3.30 × 0.10 | −0.30, 0, −1.12 | `market_wood` |
| `Skirt` | 0.06 × 3.10 × 0.83 | −0.55, 0, −1.585 | `market_wood` |
| `MarketButton` | 0.06 × 1.80 × 0.45 | −0.60, 0, −1.55 | `market_button` |

The script finds `MarketScreen` and `MarketSign` by name; the rest can be
changed freely. The art is made by `make_textures.py` (HTML in `src/`,
screenshotted with Chrome, sharing the HUD's shapes and colours).
