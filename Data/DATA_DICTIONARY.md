# Data dictionary

Eight CSVs in `Data/main/`, all covering Taskmaster UK Series 1–20. Rule IDs in brackets, like
(R3.5), point to [CLEANING_RULES.md](CLEANING_RULES.md) for how a column was made.

Conventions:
- A missing value is an empty field.
- Flags copied from the sources (`creative_task`, `tie_breaker`, `disqualified`, `studio` …) are `1` / `0`.
  Flags I worked out myself (`is_champion`, `simultaneous`, `tag_greg` …) are `True` / `False`.
- Lists are joined with `|`, e.g. `actor|comedian|podcaster`.
- Ids are taskmaster.info ids, and they're the same across every table.
- Anything from TdlM only goes up to Series 16 and is empty for Series 17–20 (R1.5). Those columns are
  marked **(S1–16)** below. To stay within them, filter on `series <= 16` or `series.has_tdlm`.

How the tables fit together:

```
series ─┬─ episodes ─┬─ tasks ─┬─ scores ── measurements
        │            │         └─ profanity
        │            └─ episode_scores
        └─ contestants ─ (scores, episode_scores, profanity via contestant_id)
```

| File | One row per | Rows |
|---|---|---|
| [series.csv](#seriescsv) | series | 20 |
| [episodes.csv](#episodescsv) | episode | 182 |
| [contestants.csv](#contestantscsv) | contestant | 100 |
| [tasks.csv](#taskscsv) | task | 994 |
| [scores.csv](#scorescsv) | contestant × task | 4,840 |
| [measurements.csv](#measurementscsv) | contestant × task × measured objective, **(S1–16)** | 1,961 |
| [episode_scores.csv](#episode_scorescsv) | contestant × episode | 910 |
| [profanity.csv](#profanitycsv) | logged swearing quote, **(S1–16)** | 1,951 |

## series.csv

| Column | Meaning |
|---|---|
| `series` | Series number, 1–20 |
| `season_id` | taskmaster.info season id |
| `air_start`, `air_end` | First and last broadcast dates |
| `champion_id` | `contestant_id` of the series winner |
| `tdlm_series_id` | TdlM's id for the series **(S1–16)** |
| `has_tdlm` | True if TdlM covers the series, so the (S1–16) columns are filled in (R1.5) |
| `studio_date` | Date studio recording started (R5.4) |
| `studio_date_source` | Where `studio_date` came from: `tmidb`, `tdlm_series` or `air_start` |

## episodes.csv

| Column | Meaning |
|---|---|
| `episode_id` | Episode id |
| `series`, `episode` | Series number and episode number within it |
| `title` | Episode title |
| `air_date` | Broadcast date |
| `studio_date` | Recording date, from TdlM **(S1–16)**, and missing for 38 episodes there |
| `is_finale` | Last episode of the series |
| `winner_ids` | `contestant_id` of the official winner (R3.5) |
| `n_episode_winners` | Number of winners (always 1 in this set) |
| `title_coiner_id` | Who said the line the episode is named after. Not always a contestant: it can be Greg, Alex or a guest |
| `tdlm_episode_id` | TdlM's id for the episode **(S1–16)** |

## contestants.csv

| Column | Meaning |
|---|---|
| `contestant_id` | Contestant id |
| `name` | Name |
| `series` | Their series |
| `seat` | Seat number on the show, 1–5 **(S1–16)** |
| `gender` | The gender they identify with now, from Wikidata: `man`, `woman` or `non-binary`. Gender comparisons leave `non-binary` out (R5.1) |
| `hand` | `R` or `L`, from TdlM (R5.2) **(S1–16)** |
| `dob` | Date of birth used in the dataset (R5.3) |
| `dob_source` | `wikidata`, `tdlm`, or `wikidata_partial` when only the month or year is known (R5.3) |
| `dob_wikidata`, `dob_wikidata_precision` | Wikidata's date and its precision (11 = day, 10 = month, 9 = year) |
| `dob_tdlm` | TdlM's date **(S1–16)** |
| `dob_years_disagree` | True if the two sources give different birth years |
| `age_at_studio` | Age in years when the series was recorded (R5.5) |
| `career_tags` | What they do, e.g. `actor\|comedian\|podcaster` |
| `series_points`, `series_rank` | Official final total and finishing position (1 = most points; Series 20 has three joint 1sts, R3.6) |
| `is_champion` | Won the series |
| `wikidata_qid` | Wikidata item, e.g. `Q5489658` |
| `tdlm_person_id` | TdlM's id for the person **(S1–16)** |

## tasks.csv

**Where and what**

| Column | Meaning |
|---|---|
| `task_id` | Task id |
| `series`, `episode_id`, `episode` | Where it aired |
| `task_order` | Position within the episode (the prize task is usually 1) |
| `title` | Short title |
| `brief` | Full brief text (R4.2) |
| `n_brief_parts` | Number of separate briefs, e.g. a secret brief for one contestant |
| `location` | Where it happened: `lab`, `lounge`, `garden`, `stage` … **(S1–16)** |

**Type of task**

| Column | Meaning |
|---|---|
| `task_format` | `filmed`, `live` (in the studio), `prize` or `homework` |
| `live_simultaneous` | A live task where everyone went at once (R6.1) **(S1–16)** |
| `judgment_type` | `objective`, `subjective`, `combination` or `none` |
| `creative_task`, `mental_task`, `physical_task`, `social_task` | 1/0 flags. A task can be more than one |
| `solo_task`, `team_task`, `split_task`, `special_task` | 1/0. *Split*: contestants did two different tasks. *Special*: only one contestant took part |
| `tie_breaker` | 1/0 |
| `non_competition` | 1/0 (always 0 here) |
| `winner_takes_all` | 1/0: only the winner scores |
| `bonus_points_available`, `deduction_points_available` | 1/0: the brief mentions bonus points or deductions |
| `multiple_briefs` | True if contestants got different briefs |
| `novel_task_brief_format` | 1/0: the brief was presented in an unusual way (mostly missing) |
| `originality` | `original`, or `adapted` from another show's task |
| `points_awarded` | Total points handed out on the task |

**Tags**

| Column | Meaning |
|---|---|
| `noun_tags`, `verb_tags`, `descriptor_tags` | Word tags from taskmaster.info, e.g. `balls\|treadmills` |
| `tdlm_tags` | TdlM's tags, e.g. `solo\|filmed\|physical\|objective\|single-brief\|original` **(S1–16)** |
| `tag_hidden_rules`, `tag_hidden_clues`, `tag_novel_brief`, `tag_greg`, `tag_handly` | True if TdlM gave the task that tag (R4.4) **(S1–16)** |
| `objective_unit`, `objective_target` | What was measured and which way is better, e.g. `time` / `least` (R4.5) **(S1–16)** |

**Links**

| Column | Meaning |
|---|---|
| `yt_video`, `yt_seconds` | YouTube video id and the timestamp where the task starts **(S1–16)** |
| `tdlm_task_id` | TdlM's id for the task **(S1–16)** |

## scores.csv

The main table: one row for each contestant on each task.

| Column | Meaning |
|---|---|
| `task_id`, `contestant_id` | The key |
| `series`, `episode_id`, `episode`, `task_order` | Copied from `tasks` for convenience |
| `points` | Points scored, the official figure (R3.1). Usually 0–5, occasionally fractional or much higher on bonus tasks |
| `base`, `adjustment` | `points` = `base` + `adjustment`, for bonuses and deductions |
| `disqualified` | 1 if disqualified on this task |
| `rank_in_task` | 1 = most points on the task; ties share a rank (R3.4) |
| `max_points_in_task` | The top score anyone got on this task |
| `attempt_id` | Id of the attempt. Team-mates share one. Mostly missing in Series 19 and 20 (R3.7) |
| `attempt_size` | 1 = solo, 2–3 = team, 5 = everyone together (R3.7). Missing where `attempt_id` is |
| `performance_order` | Order the attempt was shown in: `1`–`5`, `2=` for a tie, `0` for simultaneous (R6.1) **(S1–16)** |
| `simultaneous` | True when `performance_order` is `0` **(S1–16)** |
| `n_objectives` | How many things the attempt was measured on (missing if not measured) **(S1–16)** |
| `measurement_k`, `measurement_unit_k`, `measurement_target_k` | For k = 1–4: the value, its unit, and whether `most`, `least` or `median` is best (R6.2) **(S1–16)** |
| `tdlm_scale`, `tdlm_rigid`, `tdlm_spread` | TdlM's rescaled points (R6.4) **(S1–16)** |
| `attempt_description` | Written description of what they did (R6.5). Mostly missing in Series 19 and 20 |

## measurements.csv

The same measurements as in `scores`, in long format. This is the easier shape for modelling.

| Column | Meaning |
|---|---|
| `task_id`, `contestant_id`, `objective_order` | The key. `objective_order` 1 is the main objective |
| `measurement` | Numeric value, missing if not a number (R6.3) |
| `measurement_raw` | The value exactly as in TdlM, including `?` for "not stated" |
| `measurement_unit` | e.g. `time`, `grams`, `meters`, `penalties` |
| `measurement_target` | `most`, `least` or `median` |

## episode_scores.csv

One row per contestant per episode, with the running series standings. Built for questions like
"does the leader after episode 3 go on to win?".

| Column | Meaning |
|---|---|
| `series`, `episode`, `episode_id`, `contestant_id` | The key |
| `points` | Official points that episode (R3.2) |
| `points_observed` | Points as shown on screen (differs 4 times) |
| `episode_rank` | Rank on points that episode; ties share a rank |
| `won_episode` | Official winner, after any tiebreak (R3.5) |
| `cum_points`, `cum_rank` | Running series total and rank after this episode |
| `n_episodes` | Episodes in the series |
| `series_rank`, `is_champion` | Final outcome, repeated on every row |

## profanity.csv

| Column | Meaning |
|---|---|
| `series`, `episode_id` | Where it happened |
| `task_id` | The task it happened in (missing for 15 quotes) |
| `speaker_id`, `speaker_name` | Who said it |
| `speaker_role` | `contestant`, `taskmaster`, `assistant` or `other` (R7.2) |
| `studio` | 1 = in the studio, 0 = in a filmed segment |
| `roots`, `n_roots` | The swear words used, and how many (R7.3) |
| `quote` | The line itself |
