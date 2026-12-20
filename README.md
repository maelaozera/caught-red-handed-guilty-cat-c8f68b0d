# Caught Red-Handed: The Guilty Cat

[![make.fun bounty](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![rank](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/maelaozera/caught-red-handed-guilty-cat-c8f68b0d/rank.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![reward](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/maelaozera/caught-red-handed-guilty-cat-c8f68b0d/reward.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)

A dramatically guilty orange cat sits beside a freshly toppled mug,
one paw still raised over the spill, coffee on the paw and paw prints
sneaking away — while insisting: "IT WAS LIKE THAT WHEN I GOT HERE."

`main.py` uses only the Python standard library. It draws the cartoon
with its own flat-colour primitives (ellipses, polygons, thick lines,
a tiny bitmap font for the speech bubble) at 2x supersampling,
box-downsamples to 960x960 for smooth edges, and writes the result
as a PNG with a small hand-rolled encoder (zlib + struct).

Run it with:

```sh
python3 main.py
```

That writes `/output/entry.png` (960x960, well under the 1 MiB gate).
An optional first argument overrides the output path, which is handy
for a local preview. No third-party packages are needed.
