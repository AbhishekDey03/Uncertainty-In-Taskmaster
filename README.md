# Uncertainty in Taskmaster

How much of Taskmaster is skill, and how much is luck, chaos and Greg's mood?

- Estimate each contestant's ability in several different ways, drawing from GLMMs, and other modelling techniques (TBD).
- Turn those into a few independent estimates of how much of the show is skill.
- Use item response theory, entropy and disqualification rates to find out which tasks are mostly noise, and why.
- Bring it all together in a dashboard, with a page for each question.

This repo has the build script for the dataset I built for it, plus the notebooks where I work through it.

The dataset covers **Taskmaster UK, Series 1–20**: 20 series, 182 episodes, 100 contestants, 994 tasks and
4,840 individual task results. Alongside the points it has:

- the task briefs
- what each contestant actually did
- task types
- contestant age and gender
- raw measurements, like times and distances (Series 1–16)
- every logged swear word (Series 1–16)

The Series 1–16 columns come from a source that stops there, so analyses that use them filter on
`series <= 16`. [Data/SOURCES.md](Data/SOURCES.md#why-it-stops-at-series-20-and-why-some-columns-stop-at-16) explains why.

## Getting started

```python
import pandas as pd

D = "Data/main/"
scores   = pd.read_csv(D + "scores.csv")       # one row per contestant per task
tasks    = pd.read_csv(D + "tasks.csv")
contestants = pd.read_csv(D + "contestants.csv")

df = scores.merge(tasks, on=["task_id", "series", "episode_id", "episode", "task_order"]) \
           .merge(contestants, on=["contestant_id", "series"])
```

What every column means is in [Data/DATA_DICTIONARY.md](Data/DATA_DICTIONARY.md).

## What's in here

```
Data/
  main/                  the dataset (8 CSVs) and a checksum manifest
  raw/                   the three source files the dataset is built from
  archive/kaggle_2023/   the Kaggle download I started from (not used any more)
  SOURCES.md             where the data comes from, and why I picked those sources
  CLEANING_RULES.md      every rule used to turn raw/ into main/
  DATA_DICTIONARY.md     what each table and column means
scripts/
  build_dataset.py       rebuilds Data/main/ from Data/raw/
simple_questions.ipynb   simple questions first: episode wins, swearing, ties, edit order, scoring rules
plot_style.py            the shared look for every plot (colours, font, sizes)
```

## Rebuilding it

The data itself isn't in this repo; one script builds all of it. I never edit the files by hand.

```
python scripts/build_dataset.py          # build Data/main/
python scripts/build_dataset.py --check  # build in memory and compare with the checksums
```

The script:

- downloads the two database files into `Data/raw/` and checks each against a fixed SHA-256
- rebuilds the Wikidata snapshot from the exact item revisions listed in
  [scripts/wikidata_pins.json](scripts/wikidata_pins.json), so it comes out the same every time
- applies the [cleaning rules](Data/CLEANING_RULES.md)
- with `--check`, confirms the output is byte-for-byte identical to [Data/main/MANIFEST.sha256](Data/main/MANIFEST.sha256)

It only needs `pandas` and `numpy`.

One warning: taskmaster.info, the main source, shuts down at the end of 2026. After that the script falls back to the
Internet Archive's copy of the file, and only uses it if the checksum matches.

## Sources and licence

The data comes from three places, all covered in more detail in [Data/SOURCES.md](Data/SOURCES.md):

- **[taskmaster.info](https://taskmaster.info/)** by Karl Craven: tasks, scores, briefs and attempt descriptions.
- **TdlM**, a fan-built Taskmaster database, from the [The Median Duck](https://github.com/bluevolvo87/themedianduck) project: swearing, measurements, performance order and handedness.
- **[Wikidata](https://www.wikidata.org/)**: dates of birth and gender.

taskmaster.info's successor site is licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), and I'm treating TdlM as non-commercial too. So this dataset is for **non-commercial use only**, shared under CC BY-NC-SA 4.0 with credit to the sources above.

Taskmaster is © Avalon Television. This is an unofficial fan project and isn't affiliated with or endorsed by Avalon or Channel 4.

**Use of AI.** I chose the sources and set every cleaning rule myself. I used Claude Opus 5.5 to write the build script and the shared plot style, and to draft the documentation for the data and sources. In the analysis, I chose the questions and mathematical methods, checked each step against the data, and wrote the conclusions myself. All model explanations are my own, and I am open to discussing any other methods.
