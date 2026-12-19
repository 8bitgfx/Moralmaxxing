# Moralmaxxing brand

**The mark.** The agent is a terminal cursor. It finally behaves, so it gets a halo. The eyes look sideways because it has opinions and is keeping them to itself.

**Construction.** 256 grid. Cursor block 124 x 144 with square corners. Two eyes, 22 x 40, cut right through. The halo is one flat ring, tilted 9 degrees. The name is outlined Geist SemiBold, lowercase, at -0.045em, on the cursor's baseline.

## Colour

| Name | Hex | Use |
|---|---|---|
| Ink | `#0B0B0C` | Main ground, and the mark on light or yellow |
| Paper | `#F4F4F2` | Light ground, and the cursor on Ink (17.9:1) |
| Halo | `#FFD52E` | The halo on Ink (13.9:1), the app icon, one big moment at a time |
| Ash | `#8A8A86` | Small secondary text on Ink only |

Yellow on Paper is only 1.3:1, so on light grounds the halo turns Ink. Never use a yellow halo on white.

## Type

Geist SemiBold for big lines, Geist Medium for text, Geist Mono for commands. All free under the SIL Open Font License.

## Voice

Short and deadpan. State the thing, then stop. "Less lecture. More engineering." Don't preach about not preaching, and don't suggest the tool removes real security protections, because it doesn't.

## Faces

`faces/` has four: `side` (default), `left`, `shut` and `done`. Use them in docs and status messages. Don't add mouths, arms or wings.

## Use

- Keep one eye-height (40 units on the grid) clear on every side.
- At 16 and 32px use the files in `icons/`: their halo is heavier so it survives.
- Minimum size: symbol 16px, full logo 120px wide.
- No gradients, glow, outlines or rounded corners on the cursor. Don't straighten the halo.

## Files

| File | For |
|---|---|
| `logo/svg/logo-on-dark.svg`, `logo-on-light.svg` | Full logo (PNG copies in `logo/png`) |
| `logo/svg/symbol-*.svg` | Cursor alone |
| `logo/svg/symbol-blink.svg` | Animated icon that blinks; still when reduced motion is on |
| `icons/` | App icon and favicons |
| `social/avatar.png` | Profile picture |
| `social/github-card.png` | GitHub social preview, 1280 x 640 |
| `readme/banner-dark.svg`, `banner-light.svg` | README header |
| `board/brand-sheet.png` | The brand on one page |

Rebuild everything: `node brand/logo/build.mjs <folder with node_modules>` (needs `opentype.js`, `@resvg/resvg-js`, `@fontsource/geist-sans`, `@fontsource/geist-mono`). `logo/concepts/` and `board/options.png` hold the ideas that lost.

Not done: trademark search, print colour proofing.
