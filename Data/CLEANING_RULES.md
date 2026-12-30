# Cleaning rules

This is every decision that goes into turning the raw sources into the dataset in `Data/main/`. Each
rule has an ID (R1.2, R6.3 …) that also appears as a comment in [scripts/build_dataset.py](../scripts/build_dataset.py), on the line that does it. That way you can go from a rule to the code and back. The sources themselves are described in [SOURCES.md](SOURCES.md).

To check that the dataset matches these rules exactly:

```
python scripts/build_dataset.py --check
```

I refer to the three sources as **TMI** (the taskmaster.info dump), **TdlM** and **Wikidata**.

---

## R0: Getting the sources

**R0.1 — Pinned sources.** Each source file is pinned to a URL and a SHA-256 checksum. If a file in
`Data/raw/` is missing, the script downloads it. If its checksum doesn't match, the script stops.
taskmaster.info closes at the end of 2026, so the script falls back to the
[Internet Archive's copy](https://web.archive.org/web/20261207223104/https://taskmaster.info/files/tmidb.sql.zip)
from 7 December 2026, which is the same file (same checksum). A
changed source might break the rules below, so updating a pin means re-checking them first.

| File in`Data/raw/`            | From                                                                                                                                      | SHA-256                 |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ----------------------- |
| `tmidb.sql.zip`               | [taskmaster.info](https://taskmaster.info/files/tmidb.sql.zip)                                                                             | `2ab22c53…3bb66d702` |
| `tdlm_taskmaster.db`          | [The Median Duck @ 21c5d7f](https://github.com/bluevolvo87/themedianduck/blob/21c5d7f798fa99f5e9dcb3969a510977b8fcb65b/Data/taskmaster.db) | `0e88160c…d66280663` |
| `wikidata_uk_contestants.csv` | made by the script (R0.3)                                                                                                                 | `2e969556…6c1f92d`   |

The full checksums are in the script's `SOURCES` dictionary.

**R0.2 — Reading the TMI dump.** The script reads the SQL `INSERT` statements straight out of the zip. It doesn't edit any values, and SQL `NULL` becomes a missing value. Every row has to have the same number of fields as its table definition.

**R0.3 — Freezing Wikidata.** Wikidata changes over time, so I freeze it. [scripts/wikidata_pins.json](../scripts/wikidata_pins.json) lists, for each contestant, their Wikidata item and the exact revision of it as of 27 December 2026. If the snapshot is missing, the script rebuilds it from those revisions, and it comes out byte-for-byte the same. `--refresh-wikidata` reads the current items instead and rewrites the pins. That changes the checksum, which makes it a new version of the dataset.

## R1: What's in scope

**R1.1** Taskmaster UK only. That's the TMI rows with `show_id == 1`; the dump also has 18 other countries' versions.

**R1.2** Regular Series 1–20 only. That's 20 of the 32 UK seasons in TMI. The others are left out for these reasons:

- **The specials** (Champion of Champions, New Year's Treats, the Edinburgh one-off): different formats, celebrity casts, and mostly one episode each.
- **Series 21–22**: no per-task scores anywhere.

**R1.3** A task is kept if it's in one of those episodes and at least one contestant scored on it.

**R1.4** None of the kept results are marked "out of competition". The script checks this.

**R1.5 — Series 17–20 have no TdlM data.** TdlM stops at Series 16, so for Series 17–20 every column that comes from it is empty:

- swearing (`profanity.csv`) and measurements (`measurements.csv`, `measurement_*`)
- performance order and `simultaneous` (empty, not False), and `live_simultaneous`
- handedness and seat
- task location, TdlM's tags, objectives and YouTube links
- TdlM's rescaled points and episode recording dates

`series.has_tdlm` says which series have these. Anything that needs them should filter to `series <= 16`.

## R2: Linking the sources

**R2.1** Every table uses TMI's ids for contestants, tasks, episodes and seasons.

**R2.2** TdlM stores the TMI id for each of its series, episodes, people and tasks. I join on those. In Series 1–16 they line up for every series, episode and person, and for 782 of the 787 tasks.

**R2.3** The five unlinked tasks are all from the Series 16 finale. I matched them by hand on series, episode, task order and title: TdlM 815–819 → TMI 2895–2899.

**R2.4** Wikidata is reached through each contestant's English Wikipedia link in TMI, following redirects. All 100 contestants link. (One person outside the dataset, Stevie Martin, has no link and was matched by hand.)

## R3: Points, ranks and winners

**R3.1** Task points are TMI's total points (base + any adjustment), as they are. They add up to the on-screen episode totals for every contestant-episode I checked (all of Series 1–20).

**R3.2** Episode points use the official totals. The on-screen total is kept alongside as `points_observed`. They differ only 4 times, all known scoring slips on the show: Katy Wix and Rose Matafeo in S9E8, and Mike Wozniak and Sarah Kendall in S11E1.

**R3.3** Series points are the official series totals. The script checks that each contestant's running episode total at the finale equals their series total.

**R3.4** All ranks put the highest points first, and ties share the better rank, like the show's "1=". This applies to `rank_in_task`, `episode_rank`, `cum_rank` and `series_rank`.

**R3.5** The episode winner is the official winner. In 29 of the 182 episodes two or more people tied on points and a tiebreak task decided it. So coming top on points (`episode_rank == 1`) isn't always the same as winning (`won_episode`).

**R3.6** The series champion is TMI's official winner. The script checks there's exactly one per series. Series 20 ended in a three-way tie on 151 points, and Maisie Adam won the tiebreak. All three share `series_rank` 1, and only she has `is_champion`.

**R3.7** `attempt_size` is how many contestants shared one attempt: 1 is a solo, 2–3 a team, 5 everyone together. Everyone on a team gets the team's points. TMI has attempt records for only a fifth of Series 19 and none of Series 20, so `attempt_id`, `attempt_size` and `attempt_description` are mostly empty there. Team tasks are still marked by `team_task`.

## R4: Task details

**R4.1** Format, judging type, the creative/mental/physical/social flags, solo/team, tie-breaker and the other task flags are TMI's columns, unchanged. A task can be more than one of creative, mental, physical and social.

**R4.2** `brief` is the full task brief from TMI. Paragraph breaks become new lines. When a task has several briefs (say, a secret one for one contestant), they're joined in order with a blank line between them, and `n_brief_parts` counts them.

**R4.3** TMI's tag columns come as `|a|b|`. I strip the outer pipes, giving `a|b`, and treat empty as missing.

**R4.4** `tdlm_tags` is TdlM's list of task tags, joined with `|`. The rarer, interesting ones also get their own True/False column: `tag_hidden_rules`, `tag_hidden_clues`, `tag_novel_brief`, `tag_greg` and `tag_handly`.

**R4.5** `objective_unit` and `objective_target` say what a task was measured on (e.g. `time` / `least`). If there's more than one objective, they're `|`-joined in TdlM's order.

**R4.6** TdlM's YouTube reference (`videoid|seconds`) is split into `yt_video` and `yt_seconds`.

## R5: Contestant details

**R5.1 — Gender is the gender each person identifies with now.** It comes from Wikidata's "sex or gender" (P21), which for people records gender identity. I only read Wikidata's current statements: anything it marks as deprecated (like a gender assigned at birth) is ignored, and if one statement is marked preferred, only that one counts. The values are `man`, `woman` and `non-binary`:

- Trans women are women and trans men are men.
- Every non-binary identity (non-binary, genderqueer, genderfluid, agender) is `non-binary`. Anyone who uses they/them falls in this group.
- Gender comparisons leave `non-binary` out rather than forcing anyone into one of two groups. In Series 1–20 that's one person, Mae Martin (Series 15).

TdlM agrees with Wikidata for everyone it covers.

**R5.2** `hand` comes from TdlM. Wikidata has no handedness for any contestant.

**R5.3** Date of birth comes from Wikidata when its current statement (as in R5.1) gives an exact day (93 people), otherwise from TdlM (6 people). One person has neither: Emma Sidi, whose Wikidata date is only to the month. In that case I use the middle of the month or year Wikidata gives (the 15th, or 2 July), so the age is out by half a month or half a year at most (`dob_source` = `wikidata_partial`). Anything coarser than a year is left empty. Both originals are kept (`dob_wikidata`, `dob_tdlm`). `dob_years_disagree` flags the two people whose birth years differ between sources: Lou Sanders and Johnny Vegas.

**R5.4** Each series' studio recording date is taken from the first of these that exists:

1. TMI's recording date (16 series)
2. TdlM's series recording date (Series 1)
3. TdlM's earliest episode recording date (not needed)
4. the first air date (Series 2, 3 and 11)

`studio_date_source` says which was used.

**R5.5** `age_at_studio` is age in years on that recording date. For Series 2, 3 and 11 it's slightly too high, by however long the gap was between recording and broadcast.

**R5.6** `seat` comes from TdlM. `career_tags` (actor, comedian, podcaster …) comes from TMI.

## R6: Details of each attempt

**R6.1 — Performance order.** `performance_order` is TdlM's value as it is: `1`–`5`, with `=` for a tie. The code `0` appears on 81 live studio tasks, always for all five contestants at once, and never on filmed tasks. I checked what happened in those tasks using the attempt descriptions. They all read as everyone going **at the same time**, e.g. "Jessica's tower fell as a result of James's tower falling". Tasks with a real order read as taking turns, like walking to the drum one by one. So I read `0` as "simultaneous, no order".

- `scores.simultaneous` and `tasks.live_simultaneous` flag these. Both are empty for Series 17–20 (R1.5).
- `0` has nothing to do with disqualification or scoring zero.
- I haven't checked this against the footage itself.

**R6.2 — Measurements.**

- Some tasks are measured on more than one thing. 22 tasks have two to four objectives, e.g.penalties and then time, where both decide the ranking.
- Every measurement is in `measurements.csv`, one row per objective, numbered by `objective_order`.
- `scores.csv` has them side by side as `measurement_1` … `measurement_4`, each with its unit and target, and `n_objectives` says how many there are.
- One TdlM measurement belongs to Alex Horne, who competed against Sally Phillips in "Make the most fish puns". Measurements are only kept for contestants, so that row is dropped.

**R6.3 — Odd measurement values.** 61 measurements aren't numbers:

- 59 are `?`. These aren't failures: those attempts scored anything from 0 to 5 points, and 23 of them won the task. So `?` means the value wasn't stated, not that it was zero.
- `11 trillion gazillion` is a pedometer joke.
- `ongoing|2022-04-03T12:00:00+01:00` is a task that was apparently never finished.

The numeric `measurement` columns treat all of these as missing. `measurements.csv` keeps the original text in `measurement_raw`.

**R6.4** `tdlm_scale`, `tdlm_rigid` and `tdlm_spread` are TdlM's rescaled points, unchanged. TdlM doesn't document them. `scale` looks like 5 × points ÷ the task's top score.

**R6.5** `attempt_description` is TMI's written account of the attempt. It's missing for most of Series 19 and all of Series 20 (see R3.7).

## R7: Swearing

**R7.1** Kept: TdlM's profanity log for the regular series, 1,951 of its 2,041 quotes.

**R7.2** Episode, task and speaker are linked as in R2.2. `speaker_role` is one of:

- `contestant`
- `taskmaster` (Greg Davies)
- `assistant` (Alex Horne)
- `other` (2 unlinked quotes)

**R7.3** `roots` lists the swear words used, joined with `|`, and `n_roots` counts them. TdlM's author says not every swear may have been logged.

## R8: Output

**R8.1** Each table is sorted by its key columns and saved as a UTF-8 CSV. Each file's checksum goes into `Data/main/MANIFEST.sha256`. `--check` rebuilds everything in memory and compares it against that manifest without writing anything.

---

For what every column means, see [DATA_DICTIONARY.md](DATA_DICTIONARY.md).
