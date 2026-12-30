# Where the data comes from

I started with a Kaggle dataset someone had shared on Reddit. It was a good start, but it stopped
partway through Series 16, a couple of its tables were empty, and it was missing task-level details
I wanted. So I went looking for something more complete and ended up combining three sources:

| | Source | What I use it for | Licence |
|---|---|---|---|
| 1 | [taskmaster.info](https://taskmaster.info/) database dump | Tasks, scores, briefs, attempt descriptions, winners | Treated as CC BY-NC-SA 4.0 |
| 2 | TdlM database, via [The Median Duck](https://github.com/bluevolvo87/themedianduck) | Swearing, measurements, performance order, handedness | Treated as non-commercial |
| 3 | [Wikidata](https://www.wikidata.org/) | Dates of birth, gender | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |

The build script downloads the exact files into `Data/raw/` and pins each one by checksum. [CLEANING_RULES.md](CLEANING_RULES.md)
explains how they're combined. Since two of the three sources are non-commercial, the whole dataset
is non-commercial.

## 1. taskmaster.info: the main source

[taskmaster.info](https://taskmaster.info/) is a fan database of the whole Taskmaster franchise, run
by Karl Craven since 2021. It has every show, season, episode, task and contestant. The site offers
its core tables as a single MySQL dump,
[tmidb.sql.zip](https://taskmaster.info/files/tmidb.sql.zip), and that's what I use. My copy was
generated on 22 September 2026 and downloaded on 27 December 2026.

**What it holds.** The dump covers 19 Taskmaster shows from around the world. I only use the UK one.
For each UK task it has:
- the episode it's in, and its position in that episode
- the full brief, as read out on the show
- the format (filmed, live, prize or homework)
- objective or subjective judging
- creative/mental/physical/social flags
- noun, verb and adjective tags
- the points each contestant got
- a written description of every attempt

It also keeps both the points as shown on screen and the officially corrected totals.

**Why it's the main source.** It's the only source that links every task to its episode, so I can
order things within a series. It's also the most complete. I checked it against an independent
dataset (silverdavi's, below):
- The per-task points add up to the on-screen episode totals for every contestant in every
  episode of Series 1–20.
- The official totals match silverdavi's in all 910 cases.

**Caveats.**
- The site [has stopped updating and will go offline at the end of 2026](https://taskmaster.info/news.php?id=4).
  Its content moved to [taskmaster.wiki](https://taskmaster.wiki/), which has no bulk download. The
  [Internet Archive has the same zip](https://web.archive.org/web/20261207223104/https://taskmaster.info/files/tmidb.sql.zip)
  (same checksum), and the build script falls back to it.
- There's no licence on taskmaster.info itself. taskmaster.wiki, which was built from it, is
  [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), so I'm applying the same
  terms.

## 2. TdlM: swearing, measurements and the extra bits

TdlM is another fan-built Taskmaster database. It used to be browsable online, and it's what the
Kaggle dataset was exported from. The
[TdlM data dictionary](https://bluevolvo87.github.io/themedianduck/2024/08/tdlm-data-dictionary/)
on [The Median Duck](https://bluevolvo87.github.io/themedianduck/) describes the tables. The online
version (tdlm.fly.dev) was down when I tried it. The Median Duck repo on GitHub keeps a copy of the
whole database as one SQLite file, so I use that, pinned to
[commit 21c5d7f](https://github.com/bluevolvo87/themedianduck/blob/21c5d7f798fa99f5e9dcb3969a510977b8fcb65b/Data/taskmaster.db).

**What it holds.** UK Series 1–16 and the early specials, with some things taskmaster.info doesn't
have:
- **Swearing**: 2,041 logged quotes, with who said them, the swear words, and whether it was in the
  studio or in a filmed task.
- **Raw measurements**: times, weights, distances and counts, for about 370 tasks.
- **Performance order**: the order the attempts were shown in.
- **Handedness**, and a second date of birth to compare with Wikidata.
- A few extra task tags taskmaster.info lacks, such as *hidden rules*, *hidden clues*, *novel brief*
  and *Greg*.

**How it links up.** TdlM uses its own ids, but it stores the matching taskmaster.info id for every
series, episode, person and task. So the two join exactly, with no fuzzy name matching. The only
gap is five tasks from the Series 16 finale, which I matched by hand.

**Caveats.**
- It stops at Series 16, so everything it provides is missing for Series 17–20 (see below).
- The Median Duck's author notes that not every swear may have been logged.
- No licence is stated, so I'm treating it as non-commercial.

## 3. Wikidata: date of birth and gender

Neither database had reliable demographics: taskmaster.info has none, and TdlM stops at Series 16.
So I take them from [Wikidata](https://www.wikidata.org/), which is CC0. Each contestant's
taskmaster.info record links to their English Wikipedia page, and from there to a Wikidata item. I
read three properties:
- [date of birth (P569)](https://www.wikidata.org/wiki/Property:P569)
- [sex or gender (P21)](https://www.wikidata.org/wiki/Property:P21)
- [handedness (P552)](https://www.wikidata.org/wiki/Property:P552)

Values are stored exactly as Wikidata gives them, and nothing is guessed. Where an item has more
than one statement, I take the one Wikidata marks as current (preferred, never deprecated). For
gender that means the gender each person identifies with now, never one assigned at birth. The snapshot was taken
on 27 December 2026. Wikidata changes over time, so the build pins the exact revision of each
item it read, and rebuilds the same snapshot from those.

Wikidata and TdlM agree on gender for every contestant they both cover. Wikidata has no handedness
for anyone, so that comes from TdlM. Dates of birth mostly agree, but a handful don't:
- Some look like a day and month swapped.
- Two are years apart: Lou Sanders (1978 vs 1985) and Johnny Vegas (1971 vs 1970).

I use Wikidata wherever it gives an exact day, because its dates carry references. Both values are
kept in the dataset so you can choose differently.

## Where I started: the Kaggle dataset

[A Ridiculously Comprehensive Taskmaster Database](https://www.kaggle.com/datasets/sujaykapadnis/comedians-challenged-ridiculous-taskmaster-ds)
on Kaggle, first announced in
[this r/taskmaster thread](https://www.reddit.com/r/taskmaster/comments/13zb9nl/i_put_together_a_ridiculously_comprehensive/).
It turned out to be an export of TdlM from mid-2023, so the TdlM file above replaces it. I've kept
the original download in `Data/archive/kaggle_2023/` for reference.

## Things I looked at but didn't use

| Source | What it has | Why not |
|---|---|---|
| [silverdavi/taskmaster-uk-scores](https://github.com/silverdavi/taskmaster-uk-scores) | Per-task scores for Series 1–20 and the specials, from the fan wiki | Its episode totals are right, but its per-task scores don't add up to them in about a quarter of cases. Useful as a cross-check only |
| [simonstu/taskmaster](https://github.com/simonstu/taskmaster) | A 2021 scrape of scores and contestant details | Out of date; TdlM covers it |
| [mikewallis/taskmaster_data](https://github.com/mikewallis/taskmaster_data) | Task briefs with type codes | Only about 110 tasks |
| [brooksryan/taskmaster-stats](https://github.com/brooksryan/taskmaster-stats) | Points-for/against statistics, Series 1–20 | Derived numbers, not raw data |
| [haileyvictory/taskmaster-analytics](https://github.com/haileyvictory/taskmaster-analytics) | Per-contestant summaries | Aggregates of taskmaster.info |
| [k7lim/taskmaster-explorer](https://github.com/k7lim/taskmaster-explorer) | YouTube "most replayed" scores per task, Series 4, 5, 7, 19, 20 | Not yet. Could be a fun "which tasks do viewers love" target |
| [stevenfazzio/taskmaster-map](https://github.com/stevenfazzio/taskmaster-map) | A semantic map of tasks | Not yet. Could feed task-similarity features |
| [jquintus/castmaster](https://github.com/jquintus/castmaster) | Contestant line-ups and photos | Nothing I need |
| [Taskmaster fan wiki](https://taskmaster.fandom.com/wiki/Taskmaster_Wiki) / [taskmaster.wiki](https://taskmaster.wiki/) | Everything, as web pages | No bulk download, and both block scripted access |

## Why it stops at Series 20, and why some columns stop at 16

- **Series 17–20.** taskmaster.info covers them completely: every task, every score, the task types
  and the winners. TdlM doesn't, so swearing, measurements, performance order and handedness are
  missing for them. At first I stopped at Series 16 to keep one consistent set. But most of what I
  want to do (abilities, how much is skill, which tasks are noisy) only needs the scores and task
  types, and four more series is a lot more data for that. So the dataset goes up to Series 20, and
  the analyses that need TdlM stick to Series 1–16. taskmaster.info also has attempt records for
  only a fifth of Series 19 and none of Series 20.
- **Series 21–22.** No source I found has their per-task scores.
- **The specials** (Champion of Champions, New Year's Treats). They use different formats and
  celebrity casts, and most are a single episode.

## Related reading

- [Investigating Audience Preferences Within the Hybrid Competitive-Comedic Format of Taskmaster UK](https://arxiv.org/abs/2505.02886)
  (arXiv 2505.02886). Looks at what drives IMDb ratings and finds contestant "archetypes".
- [All the information (theory) is on the task](https://jasmcole.com/2026/10/06/all-the-information-theory-is-on-the-task)
  by J. Cole. A Bayesian look at whether task order helps the weakest contestant.
- [The Median Duck](https://bluevolvo87.github.io/themedianduck/). Statistics write-ups on the show
  using TdlM.
- [silverdavi/taskmaster-plosone-submission](https://github.com/silverdavi/taskmaster-plosone-submission).
  A paper on Taskmaster scoring.
