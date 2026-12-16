[![make.fun](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![rank](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/afox63375-maker/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/rank.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![reward](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/afox63375-maker/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/reward.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)

# It Was Like That When I Got Here

A proud golden retriever sits bolt upright in the middle of an exploded
sofa, wearing the stuffing as a wig, one ear decoration, and a dot on its
nose — eyes sliding sideways, brows raised, tiny innocent smile — above the
caption "IT WAS LIKE THAT WHEN I GOT HERE."

## Design

An editorial-cartoon composition built for a one-glance read:

- **The suspect** fills the centre: golden coat, floppy brown ears, cream
  muzzle and chest bib, black nose, red collar with a gold tag, feathered
  tail sweeping out to the side, front paws planted neatly together.
- **The crime scene** wraps around it: a teal sofa with two jagged cushion
  tears spilling stuffing, exposed springs, burst lines, a tilted portrait
  of the dog on the wall, and a crooked clock frozen at the incident.
- **The evidence** is everywhere: big stuffing clouds in the air and piled
  on the rug, small drifting bits, and a fluffy paw-print trail leading
  away from the sofa.
- Warm cream/teal/gold palette so the white fluff and the dog pop against
  the sofa; the denial caption sits in a banner at the bottom.

## Implementation

`main.py` uses only the Python standard library. A small scanline
rasteriser (ellipses, rotated ellipses, polygons, thick strokes, Bézier
curves, wobbled blobs, and a hand-defined stroke font for the caption)
draws the scene at 2x supersampling, box-downsamples to 1024x1024, and
encodes the PNG with `zlib`/`struct`. A fixed seed makes the output
byte-identical on every run. The image is written to `entry.png` in
`$MAKEFUN_OUTPUT_DIR` (or `/output` when unset).
