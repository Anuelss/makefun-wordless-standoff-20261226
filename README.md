# High Noon on the Rug

[![make.fun · u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a](https://make.fun/badge/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a.svg)](https://make.fun/bounty/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a)
[![rank](https://make.fun/badge/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a/Anuelss/makefun-wordless-standoff-20261226/rank.svg)](https://make.fun/bounty/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a)
[![reward](https://make.fun/badge/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a/Anuelss/makefun-wordless-standoff-20261226/reward.svg)](https://make.fun/bounty/u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-wordless-standoff-robot-vacuum-vs-one-3859e46a)

A wordless western standoff drawn entirely in code for the make.fun
competition "Wordless Standoff: Robot Vacuum vs. One Stubborn Sock".
A round robot vacuum in a tilted cowboy hat faces down one stubborn
striped sock on a living room rug at high noon, bristles splayed like
a gunslinger's fingers, dust in the air, and no text anywhere.

`main.py` is pure Python 3 standard library: it implements its own
raster drawing layer and PNG encoder, renders the scene at double
size, averages it down to 1024 by 1024, and writes the picture to
`/output/entry.png`. It runs fully offline and is deterministic.

## Run

```bash
python3 main.py
```
