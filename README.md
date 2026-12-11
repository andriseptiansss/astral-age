# astral-age

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/andriseptiansss/astral-age/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/andriseptiansss/astral-age/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Astral Age — a 30-second vertical pilot for an 80s New Age space-magic fantasy series. A hooded traveller crosses starlit dunes under a ringed planet, wakes a crystal portal, raises a light to the phoenix constellation, and steps through the vortex as dawn breaks — and is remembered by the last frame.

Every frame is drawn procedurally by `make_video.py` (Pillow, fixed seeds: starfields, nebulas, auroras, the ringed planet, the traveller) and every note of the soundtrack is synthesised by it (numpy: New Age pad + pentatonic arpeggio). Original characters, original visuals, original sound — nothing borrowed.

## Run it

```sh
python3 make_video.py
```

It renders the six scenes, synthesises the soundtrack, assembles `video.mp4` (1080×1920, H.264 + AAC, 30.5 s) and builds `keyframes.jpg`, the 8-still sheet the judge sees, with the kit's exact ffmpeg commands.

```sh
python3 main.py
```

It copies `keyframes.jpg` to `/output/entry.png` and prints that path.

---

<sub>Entered on [make.fun](https://make.fun/?ref=5n4j6ga1&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
