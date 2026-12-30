"""
Rebuild the Taskmaster UK Series 1–20 analysis dataset from its sources, exactly.

    python scripts/build_dataset.py              # fetch/verify sources, build Data/main/, write MANIFEST
    python scripts/build_dataset.py --check      # rebuild and confirm outputs match Data/main/MANIFEST.sha256
    python scripts/build_dataset.py --refresh-wikidata   # re-query Wikidata (changes the snapshot; see R0.3)

Data/raw/ and Data/main/ aren't in the repo. On a fresh clone the script downloads the first two sources and
rebuilds the Wikidata snapshot from the item revisions pinned in scripts/wikidata_pins.json (R0.3), so
`--check` reproduces the published MANIFEST from nothing but this script.
    python scripts/build_dataset.py --export-tmidb       # also write every tmidb table as CSV, for browsing

Every step is labelled with the rule it implements (R0.1, R3.4, ...). The rules, with their sources and
justification, are in Data/CLEANING_RULES.md. The sources are described in Data/SOURCES.md.

Run from the project root. Needs only pandas and numpy.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import numpy as np
import pandas as pd

RAW, OUT = "Data/raw", "Data/main"
LAST_SERIES = 20       # R1.2
LAST_TDLM_SERIES = 16  # R1.5: TdlM stops here; its columns are empty for later series
UA = {"User-Agent": "UncertaintyInTaskmaster/0.2 (https://github.com/AbhishekDey03/Uncertainty-In-Taskmaster; non-commercial)"}

# R0.1: every source is pinned to a URL and a SHA-256 checksum.
SOURCES = {
    "tmidb": dict(
        path=f"{RAW}/tmidb.sql.zip",
        url="https://taskmaster.info/files/tmidb.sql.zip",
        # taskmaster.info closes at the end of 2026; the checksum decides whether an archived copy is the same file
        mirrors=["https://web.archive.org/web/20261207223104id_/https://taskmaster.info/files/tmidb.sql.zip"],
        sha256="2ab22c535912811af1a9aae79d3a68cedcf7f646d499476d971fd3b9bb66d702"),
    "tdlm": dict(
        path=f"{RAW}/tdlm_taskmaster.db",
        url="https://raw.githubusercontent.com/bluevolvo87/themedianduck/"
            "21c5d7f798fa99f5e9dcb3969a510977b8fcb65b/Data/taskmaster.db",
        sha256="0e88160cad339a2b046d7761ac0830374e6d6f7202529539a5e5535d66280663"),
    "wikidata": dict(
        path=f"{RAW}/wikidata_uk_contestants.csv",
        url=None,  # built by query_wikidata() below, from the revisions in PINS (R0.3)
        sha256="2e96955647faaac85fd62b253f1875be7649b1cf3c4687767d576a3af6c1f92d"),
}

# R2.3: TdlM tasks from the S16 finale had no TMI id yet; matched by hand on series, episode, order and title.
TDLM_TASK_TO_TMIDB = {815: 2895, 816: 2896, 817: 2897, 818: 2898, 819: 2899}
# R2.4: UK contestants with no Wikipedia link in tmidb, resolved by hand (enwiki title).
WIKI_TITLE_OVERRIDES = {"Stevie Martin": "Stevie Martin"}
WIKIDATA_LABELS = {
    "Q6581097": "male", "Q6581072": "female", "Q48270": "non-binary",
    "Q1052281": "trans woman", "Q2449503": "trans man",
    "Q12964198": "genderqueer", "Q18116794": "genderfluid", "Q1097630": "agender",
    "Q3039938": "right-handed", "Q789447": "left-handed", "Q3029952": "ambidextrous",
}
# R5.1: the gender someone identifies with now. Trans women and men are women and men; every non-binary identity is
# "non-binary", which gender comparisons leave out.
GENDER = {"male": "man", "female": "woman", "trans woman": "woman", "trans man": "man", "non-binary": "non-binary",
          "genderqueer": "non-binary", "genderfluid": "non-binary", "agender": "non-binary"}
PINS = "scripts/wikidata_pins.json"  # R0.3: Wikidata item + revision per contestant, and the snapshot date
TMIDB_TABLES = ["seasons", "episodes", "tasks", "task_points", "task_briefs", "people", "attempts",
                "episode_points", "episode_points_official", "season_points_official"]


# =============================================================================================== R0
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(name, tm=None):
    """R0.1: use the local copy if present, otherwise download (trying mirrors in turn) or, for Wikidata,
    rebuild from the pinned revisions; abort if the checksum differs."""
    s = SOURCES[name]
    if not os.path.exists(s["path"]):
        os.makedirs(RAW, exist_ok=True)
        if s["url"] is None:
            print(f"rebuilding {s['path']} from the revisions pinned in {PINS}")
            query_wikidata(tm, pinned=True)
        for url in [s["url"], *s.get("mirrors", [])] if s["url"] else []:
            try:
                print(f"downloading {name} from {url}")
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                    data = r.read()
            except (urllib.error.URLError, TimeoutError) as e:
                print(f"  failed: {e}")
                continue
            if hashlib.sha256(data).hexdigest() == s["sha256"]:
                with open(s["path"], "wb") as f:
                    f.write(data)
                break
            print("  checksum differs from the pinned file; trying the next source")
        if not os.path.exists(s["path"]):
            sys.exit(f"{name}: no source gave the pinned file (sha256 {s['sha256']}).")
    got = sha256(s["path"])
    if got != s["sha256"]:
        sys.exit(f"{name}: checksum mismatch\n  expected {s['sha256']}\n  got      {got}\n"
                 f"The source has changed since the dataset was defined. Don't update the pin without "
                 f"re-checking the rules in Data/CLEANING_RULES.md.")
    return s["path"]


_ESC = {"n": "\n", "r": "\r", "t": "\t", "0": "\0", "Z": "\x1a", "\\": "\\", "'": "'", '"': '"'}


def _parse_values(s, i, out):
    """Parse one MySQL `VALUES (...), (...);` list starting at s[i], appending each tuple to `out`."""
    n = len(s)
    while i < n:
        while s[i] in " \n\r\t,":
            i += 1
        if s[i] == ";":
            return
        assert s[i] == "(", s[i - 50:i + 50]
        i += 1
        row, tok, in_str, quoted = [], [], False, False
        while True:
            c = s[i]
            if in_str:
                if c == "\\":
                    tok.append(_ESC.get(s[i + 1], s[i + 1])); i += 2; continue
                if c == "'":
                    if s[i + 1] == "'":
                        tok.append("'"); i += 2; continue
                    in_str = False; i += 1; continue
                tok.append(c); i += 1; continue
            if c == "'":
                tok = []  # drop whitespace between the comma and the opening quote
                in_str, quoted = True, True; i += 1; continue
            if c in ",)":
                v = "".join(tok)
                row.append(v if quoted else (None if v.strip() == "NULL" else v.strip()))
                tok, quoted = [], False
                i += 1
                if c == ")":
                    out.append(row)
                    break
                continue
            tok.append(c); i += 1


def read_tmidb(zip_path, tables):
    """R0.2: parse the INSERT statements of each table into a DataFrame. Values are not edited; SQL NULL
    becomes missing. Rows pass through CSV text so pandas infers types the same way every time."""
    dfs = {}
    with zipfile.ZipFile(zip_path) as z:
        for t in tables:
            s = z.read(f"tmidb_table_{t}.sql").decode("utf-8")
            cols = re.findall(r"^\s+`(\w+)`", s[s.index("CREATE TABLE"):s.index("ENGINE=")], re.M)
            rows = []
            for m in re.finditer(r"INSERT INTO `\w+` \([^)]*\) VALUES", s):
                _parse_values(s, m.end(), rows)
            assert all(len(r) == len(cols) for r in rows), t
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(cols)
            w.writerows(rows)
            buf.seek(0)
            dfs[t] = pd.read_csv(buf, low_memory=False)
    return dfs


def _get_json(api, params, tries=5):
    url = api + "?" + urllib.parse.urlencode({**params, "format": "json"})
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == tries - 1:
                raise
            time.sleep(int(e.headers.get("retry-after") or 0) or 10 * 2 ** k)


def query_wikidata(tm, pinned=False):
    """R0.3 / R2.4: snapshot P569 (date of birth), P21 (sex or gender) and P552 (handedness) for every
    UK contestant, linked through the contestant's enwiki URL in tmidb (redirects followed).
    pinned=True reads each item at the revision in PINS instead, which reproduces the snapshot exactly;
    otherwise the current items are read and PINS is rewritten to match."""
    people, points = tm["people"], tm["task_points"]
    uk = people[people.id.isin(points.loc[points.show_id == 1, "contestant_id"].unique())].copy()
    uk["enwiki"] = uk.wikipedia.str.rsplit("/wiki/", n=1).str[-1].map(
        lambda t: urllib.parse.unquote(t).replace("_", " ") if isinstance(t, str) else None)
    uk["enwiki"] = uk.enwiki.fillna(uk.name.map(WIKI_TITLE_OVERRIDES))
    titles = uk.enwiki.dropna().unique().tolist()
    chunks = lambda xs: (xs[i:i + 50] for i in range(0, len(xs), 50))

    if pinned:
        pins = json.load(open(PINS))
        rev_of = {q: r for q, r in pins["revisions"].items()}
        qid_of = {t: q for t, q in pins["qid_of_enwiki"].items()}
        titles = []
    else:
        qid_of = {}
    for batch in chunks(titles):
        r = _get_json("https://en.wikipedia.org/w/api.php",
                      {"action": "query", "titles": "|".join(batch), "prop": "pageprops",
                       "ppprop": "wikibase_item", "redirects": 1})["query"]
        alias = {x["from"]: x["to"] for x in r.get("normalized", []) + r.get("redirects", [])}
        by_title = {p["title"]: p.get("pageprops", {}).get("wikibase_item") for p in r["pages"].values()}
        for t in batch:
            u = t
            while u in alias:
                u = alias[u]
            qid_of[t] = by_title.get(u)
        time.sleep(1)
    uk["wikidata_qid"] = uk.enwiki.map(qid_of)

    def current(cl, p):
        """R5.1: Wikidata's current statements only: deprecated ones (e.g. a gender assigned at birth) are dropped,
        and if one is marked preferred, only the preferred ones count."""
        cs = [c for c in cl.get(p, []) if c["rank"] != "deprecated" and c["mainsnak"]["snaktype"] == "value"]
        return [c for c in cs if c["rank"] == "preferred"] or cs

    def ids(cl, p):
        return [c["mainsnak"]["datavalue"]["value"]["id"] for c in current(cl, p)]

    rows, ents_rev = [], {}
    for batch in chunks(uk.wikidata_qid.dropna().unique().tolist()):
        if pinned:
            pages = _get_json("https://www.wikidata.org/w/api.php",
                              {"action": "query", "prop": "revisions", "revids": "|".join(str(rev_of[q]) for q in batch),
                               "rvprop": "ids|content", "rvslots": "main"})["query"]["pages"].values()
            ents = {p["title"]: json.loads(p["revisions"][0]["slots"]["main"]["*"]) for p in pages}
            ents = {q: ents[q] for q in batch}  # keep the order wbgetentities would give
        else:
            r = _get_json("https://www.wikidata.org/w/api.php",
                          {"action": "wbgetentities", "ids": "|".join(batch), "props": "claims|info"})["entities"]
            ents = r
        for qid, e in ents.items():
            if not pinned:
                ents_rev[qid] = e["lastrevid"]
            cl = e.get("claims", {})
            dob = next((c["mainsnak"]["datavalue"]["value"] for c in current(cl, "P569")), None)
            rows.append({"wikidata_qid": qid,
                         "dob": dob["time"].lstrip("+")[:10] if dob else None,
                         "dob_precision": dob["precision"] if dob else None,  # 11 day, 10 month, 9 year
                         "gender": "|".join(WIKIDATA_LABELS.get(x, x) for x in ids(cl, "P21")) or None,
                         "handedness": "|".join(WIKIDATA_LABELS.get(x, x) for x in ids(cl, "P552")) or None})
        time.sleep(1)
    out = uk[["id", "name", "enwiki", "wikidata_qid"]].rename(columns={"id": "tmidb_id"}) \
        .merge(pd.DataFrame(rows), on="wikidata_qid", how="left")
    out["retrieved"] = pins["retrieved"] if pinned else dt.date.today().isoformat()
    out.to_csv(SOURCES["wikidata"]["path"], index=False)
    if pinned:
        return
    with open(PINS, "w") as f:
        json.dump({"retrieved": out.retrieved.iat[0],
                   "qid_of_enwiki": {t: q for t, q in sorted(qid_of.items())},
                   "revisions": {q: ents_rev[q] for q in sorted(ents_rev)}}, f, indent=1)
    print(f"wikidata snapshot rewritten: sha256 {sha256(SOURCES['wikidata']['path'])} "
          f"(update SOURCES['wikidata'] and Data/SOURCES.md if you keep it)")


# =============================================================================================== build
def strip_pipes(s):
    """R4.3: '|a|b|' -> 'a|b'; empty -> missing."""
    return s.str.strip("|").replace("", np.nan)


def rank_desc(x):
    """R3.4: rank 1 = most points; ties share the best rank (the show's '1=')."""
    return x.rank(method="min", ascending=False).astype("Int64")


def build(tm, tdlm, wd):
    q = lambda sql: pd.read_sql(sql, tdlm)

    # ---------------------------------------------------------------- series (R1.1, R1.2, R5.4)
    seasons = tm["seasons"]
    seasons = seasons[(seasons.show_id == 1) & seasons.title.str.fullmatch(r"Series \d+")].copy()
    seasons["series"] = seasons.title.str.extract(r"(\d+)").astype(int)
    seasons = seasons[seasons.series <= LAST_SERIES]                                                       # R1.2
    t_series = q("SELECT id AS tdlm_series_id, TMI, studio_start FROM series")
    t_eps = q("SELECT id AS tdlm_episode_id, series AS tdlm_series_id, studio_date, TMI FROM episodes")

    series = seasons[["series", "id", "start_date", "end_date", "live_studio_start_date", "winner_id_official"]] \
        .rename(columns={"id": "season_id", "start_date": "air_start", "end_date": "air_end",
                         "winner_id_official": "champion_id"}) \
        .merge(t_series, left_on="season_id", right_on="TMI", how="left").drop(columns="TMI")  # R2.2
    series["tdlm_series_id"] = series.tdlm_series_id.astype("Int64")
    series["has_tdlm"] = series.series <= LAST_TDLM_SERIES                                                # R1.5
    assert series.tdlm_series_id.notna().eq(series.has_tdlm).all()
    series["studio_start"] = series.studio_start.where(~series.studio_start.astype(str).str.contains(r"\?"))
    first_ep_studio = t_eps.dropna(subset=["studio_date"]).groupby("tdlm_series_id").studio_date.min()
    series["studio_date"] = series["studio_date_source"] = pd.Series(None, index=series.index, dtype=object)
    for name, col in [("tmidb", series.live_studio_start_date), ("tdlm_series", series.studio_start),
                      ("tdlm_episode", series.tdlm_series_id.map(first_ep_studio)), ("air_start", series.air_start)]:
        fill = series.studio_date.isna() & col.notna()
        series.loc[fill, "studio_date"], series.loc[fill, "studio_date_source"] = col[fill], name
    series = series.drop(columns=["live_studio_start_date", "studio_start"])

    # ---------------------------------------------------------------- episodes (R3.5)
    eps = tm["episodes"]
    eps = eps[eps.season_id.isin(series.season_id)].merge(series[["season_id", "series"]], on="season_id")
    eps = eps.rename(columns={"id": "episode_id", "sort_order": "episode", "ep_date": "air_date",
                              "title_coined_by": "title_coiner_id"})
    eps["winner_ids"] = strip_pipes(eps.winner_ids_official.astype(str).replace("nan", np.nan))
    eps["n_episode_winners"] = eps.winner_ids.str.count(r"\|") + 1
    eps = eps.merge(t_eps[["tdlm_episode_id", "studio_date", "TMI"]], left_on="episode_id", right_on="TMI", how="left")
    eps["tdlm_episode_id"] = eps.tdlm_episode_id.astype("Int64")
    eps["is_finale"] = eps.episode == eps.groupby("series").episode.transform("max")
    episodes = eps[["episode_id", "series", "episode", "title", "air_date", "studio_date", "is_finale",
                    "winner_ids", "n_episode_winners", "title_coiner_id", "tdlm_episode_id"]] \
        .sort_values(["series", "episode"]).reset_index(drop=True)

    # ---------------------------------------------------------------- tasks (R1.3, R4.*)
    points = tm["task_points"]
    tasks = tm["tasks"]
    tasks = tasks[tasks.episode_id.isin(episodes.episode_id) & tasks.id.isin(points.task_id)].copy()  # R1.3
    assert tasks.unaired.sum() == 0

    briefs = tm["task_briefs"].sort_values(["task_id", "sort_order"])                                     # R4.2
    briefs = briefs[briefs.brief_text.notna()].copy()
    briefs["text"] = briefs.brief_text.str.replace("||", "\n", regex=False)
    brief = briefs.groupby("task_id").agg(brief=("text", "\n\n".join), n_brief_parts=("text", "size"))

    t_tasks = q("SELECT id AS tdlm_task_id, TMI, tags, location, YT FROM tasks WHERE series > 0")
    t_tasks["TMI"] = t_tasks.TMI.fillna(t_tasks.tdlm_task_id.map(TDLM_TASK_TO_TMIDB))                   # R2.3
    t_tasks["tdlm_tags"] = t_tasks.tags.map(lambda s: "|".join(json.loads(s)) if isinstance(s, str) else np.nan)
    for tag in ["hidden-rules", "hidden-clues", "novel-brief", "Greg", "handly"]:                         # R4.4
        t_tasks["tag_" + tag.lower().replace("-", "_")] = t_tasks.tags.fillna("").str.contains(f'"{tag}"')
    t_tasks[["yt_video", "yt_seconds"]] = t_tasks.YT.str.split("|", expand=True)                          # R4.6
    objs = q("SELECT tbo.task, o.unit, o.target FROM tasks_by_objective tbo "
             "JOIN objectives o ON o.id = tbo.objective ORDER BY tbo.id")                                 # R4.5
    objs = objs.groupby("task").agg(objective_unit=("unit", "|".join), objective_target=("target", "|".join))
    t_tasks = t_tasks.merge(objs, left_on="tdlm_task_id", right_index=True, how="left")

    tasks = tasks.merge(episodes[["episode_id", "series", "episode"]], on="episode_id") \
        .merge(brief, left_on="id", right_index=True, how="left") \
        .merge(t_tasks.drop(columns=["tags", "YT"]), left_on="id", right_on="TMI", how="left")         # R2.2
    tdlm_covered = tasks.series <= LAST_TDLM_SERIES                                                       # R1.5
    assert tasks.tdlm_task_id.notna().eq(tdlm_covered).all()
    tasks["tdlm_task_id"] = tasks.tdlm_task_id.astype("Int64")
    for c in ["tag_hidden_rules", "tag_hidden_clues", "tag_novel_brief", "tag_greg", "tag_handly"]:
        tasks[c] = tasks[c].astype("boolean").where(tdlm_covered)
    for c in ["noun_tags", "verb_tags", "descriptor_tags"]:
        tasks[c] = strip_pipes(tasks[c])
    flag_cols = ["creative_task", "mental_task", "physical_task", "social_task", "solo_task", "team_task",
                 "split_task", "special_task", "tie_breaker", "non_competition", "winner_takes_all",
                 "bonus_points_available", "deduction_points_available"]
    tasks = tasks.rename(columns={"id": "task_id", "sort_order": "task_order"})
    tasks["multiple_briefs"] = tasks.task_briefs.eq("multiple")
    tasks = tasks[["task_id", "series", "episode_id", "episode", "task_order", "title", "brief", "n_brief_parts",
                   "task_format", "judgment_type", *flag_cols, "multiple_briefs", "novel_task_brief_format",
                   "originality", "noun_tags", "verb_tags", "descriptor_tags", "tdlm_tags", "tag_hidden_rules",
                   "tag_hidden_clues", "tag_novel_brief", "tag_greg", "tag_handly", "objective_unit",
                   "objective_target", "location", "points_awarded", "yt_video", "yt_seconds", "tdlm_task_id"]] \
        .sort_values(["series", "episode", "task_order"]).reset_index(drop=True)

    # ---------------------------------------------------------------- contestants (R3.3, R3.6, R5.*)
    sp = tm["season_points_official"]
    sp = sp[sp.season_id.isin(series.season_id)] \
        .merge(series[["season_id", "series", "champion_id", "studio_date"]], on="season_id")
    sp["series_rank"] = sp.groupby("series").total_points.transform(rank_desc)
    t_people = q("SELECT id AS tdlm_person_id, TMI, seat, hand, dob AS dob_tdlm FROM people WHERE series > 0")
    con = sp.rename(columns={"total_points": "series_points"}) \
        .merge(tm["people"][["id", "name", "tags"]], left_on="contestant_id", right_on="id") \
        .merge(t_people, left_on="contestant_id", right_on="TMI", how="left") \
        .merge(wd[["tmidb_id", "wikidata_qid", "dob", "dob_precision", "gender"]].rename(
            columns={"dob": "dob_wikidata", "dob_precision": "dob_wikidata_precision"}),
            left_on="contestant_id", right_on="tmidb_id", how="left")
    assert con.tdlm_person_id.notna().eq(con.series <= LAST_TDLM_SERIES).all() and con.gender.notna().all()  # R1.5
    con[["tdlm_person_id", "seat"]] = con[["tdlm_person_id", "seat"]].astype("Int64")

    genders = con.gender.str.split("|").map(lambda gs: {GENDER.get(g) for g in gs})                      # R5.1
    con["gender"] = genders.map(lambda g: "non-binary" if "non-binary" in g else g.pop() if len(g) == 1 else None)
    assert con.gender.notna().all()

    day = con.dob_wikidata_precision.eq(11)                                                               # R5.3
    con["dob"] = np.where(day, con.dob_wikidata, con.dob_tdlm)
    con["dob_source"] = np.where(day, "wikidata", np.where(con.dob_tdlm.notna(), "tdlm", "wikidata_partial"))
    # R5.3: no exact day anywhere -> the middle of the month or year Wikidata gives; coarser than a year -> missing
    partial = con.dob.isna()
    mid = np.select([con.dob_wikidata_precision.eq(10), con.dob_wikidata_precision.eq(9)],
                    [con.dob_wikidata.str[:7] + "-15", con.dob_wikidata.str[:4] + "-07-02"], None)
    con.loc[partial, "dob"] = mid[partial]
    con.loc[con.dob.isna(), "dob_source"] = pd.NA
    con["dob_years_disagree"] = (con.dob_wikidata.str[:4] != con.dob_tdlm.str[:4]).astype("boolean")
    con.loc[con.dob_tdlm.isna(), "dob_years_disagree"] = pd.NA
    con["age_at_studio"] = ((pd.to_datetime(con.studio_date) - pd.to_datetime(con.dob)).dt.days / 365.25).round(2)  # R5.5
    con["is_champion"] = con.contestant_id.eq(con.champion_id)                                            # R3.6
    con["career_tags"] = strip_pipes(con.tags)                                                            # R5.6
    contestants = con[["contestant_id", "name", "series", "seat", "gender", "hand", "dob", "dob_source",
                       "dob_wikidata", "dob_wikidata_precision", "dob_tdlm", "dob_years_disagree", "age_at_studio",
                       "career_tags", "series_points", "series_rank", "is_champion", "wikidata_qid",
                       "tdlm_person_id"]].sort_values(["series", "seat", "contestant_id"]).reset_index(drop=True)
    assert contestants.groupby("series").size().eq(5).all()
    assert contestants.groupby("series").is_champion.sum().eq(1).all()

    # ---------------------------------------------------------------- scores (R1.4, R3.1, R3.7, R6.*)
    sc = points[points.task_id.isin(tasks.task_id)].drop(columns=["show_id", "season_id", "episode_id"])
    assert sc.out_of_competition.sum() == 0                                                               # R1.4
    sc["attempt_size"] = sc.groupby("attempt_id").contestant_id.transform("size")                         # R3.7
    sc = sc.merge(tm["attempts"][["id", "description"]].rename(
        columns={"id": "attempt_id", "description": "attempt_description"}), on="attempt_id", how="left")  # R6.5

    tdlm_task = dict(zip(tasks.tdlm_task_id, tasks.task_id))
    tdlm_person = q("SELECT id, TMI FROM people").set_index("id").TMI.to_dict()
    t_att = q("SELECT task, contestant, PO FROM attempts")
    t_norm = q("SELECT task, contestant, rigid, spread, scale FROM normalized_scores")
    t_meas = q("SELECT m.task, m.contestant, m.measurement, o.unit, o.target FROM measurements m "
               "JOIN objectives o ON o.id = m.objective ORDER BY m.id")
    for df in (t_att, t_norm, t_meas):
        df["task_id"], df["contestant_id"] = df.task.map(tdlm_task), df.contestant.map(tdlm_person)       # R2.2
        df.dropna(subset=["task_id"], inplace=True)
    t_meas["objective_order"] = t_meas.groupby(["task_id", "contestant_id"]).cumcount() + 1               # R6.2
    t_meas = t_meas[t_meas.set_index(["task_id", "contestant_id"]).index.isin(
        sc.set_index(["task_id", "contestant_id"]).index)].copy()                                           # R6.2
    t_meas["measurement_raw"] = t_meas.measurement                                                          # R6.3
    t_meas["measurement"] = pd.to_numeric(t_meas.measurement, errors="coerce")
    measurements = t_meas.rename(columns={"unit": "measurement_unit", "target": "measurement_target"})[
        ["task_id", "contestant_id", "objective_order", "measurement", "measurement_raw", "measurement_unit",
         "measurement_target"]] \
        .astype({"task_id": int, "contestant_id": int}).sort_values(["task_id", "contestant_id", "objective_order"]) \
        .reset_index(drop=True)
    key = ["task_id", "contestant_id"]
    wide = t_meas.pivot_table(index=key, columns="objective_order", values=["measurement", "unit", "target"],
                              aggfunc="first")                                                             # R6.2
    wide.columns = [f"measurement_{k}" if v == "measurement" else f"measurement_{v}_{k}" for v, k in wide.columns]
    n_obj = int(t_meas.objective_order.max())
    meas_cols = [c for k in range(1, n_obj + 1)
                 for c in (f"measurement_{k}", f"measurement_unit_{k}", f"measurement_target_{k}")]
    wide = wide.reindex(columns=meas_cols).reset_index()
    wide["n_objectives"] = t_meas.groupby(key).objective_order.max().values

    sc = sc.merge(tasks[["task_id", "series", "episode_id", "episode", "task_order"]], on="task_id") \
        .merge(t_att[key + ["PO"]].rename(columns={"PO": "performance_order"}), on=key, how="left") \
        .merge(wide, on=key, how="left") \
        .merge(t_norm[key + ["rigid", "spread", "scale"]].rename(                                              # R6.4
            columns={"rigid": "tdlm_rigid", "spread": "tdlm_spread", "scale": "tdlm_scale"}), on=key, how="left")
    sc["simultaneous"] = sc.performance_order.eq("0").astype("boolean").where(sc.series <= LAST_TDLM_SERIES)  # R6.1, R1.5
    sc["rank_in_task"] = sc.groupby("task_id").total_points.transform(rank_desc)
    sc["max_points_in_task"] = sc.groupby("task_id").total_points.transform("max")
    scores = sc.rename(columns={"base_points": "base", "adjustment_points": "adjustment",
                                "total_points": "points", "disqualification": "disqualified"})[
        ["task_id", "contestant_id", "series", "episode_id", "episode", "task_order", "points", "base",
         "adjustment", "disqualified", "rank_in_task", "max_points_in_task", "attempt_id", "attempt_size",
         "performance_order", "simultaneous", "n_objectives", *meas_cols, "tdlm_scale", "tdlm_rigid",
         "tdlm_spread", "attempt_description"]].sort_values(["series", "episode", "task_order", "contestant_id"]).reset_index(drop=True)
    assert not scores.duplicated(key).any()
    sim = scores.dropna(subset=["simultaneous"]).astype({"simultaneous": bool}) \
        .groupby("task_id").simultaneous.agg(["any", "all"])                                              # R6.1
    assert (sim["any"] == sim["all"]).all()
    tasks.insert(tasks.columns.get_loc("task_format") + 1, "live_simultaneous",
                 tasks.task_id.map(sim["all"]).astype("boolean"))
    assert not tasks[tasks.live_simultaneous.fillna(False)].task_format.ne("live").any()

    # ---------------------------------------------------------------- episode_scores (R3.2–R3.5)
    ep_obs = tm["episode_points"].rename(columns={"total_points": "points_observed"})
    ep_off = tm["episode_points_official"].rename(columns={"total_points": "points"})
    es = ep_off[ep_off.episode_id.isin(episodes.episode_id)][["episode_id", "contestant_id", "points"]] \
        .merge(ep_obs[["episode_id", "contestant_id", "points_observed"]], on=["episode_id", "contestant_id"]) \
        .merge(episodes[["episode_id", "series", "episode", "winner_ids"]], on="episode_id") \
        .sort_values(["series", "episode", "contestant_id"])
    es["episode_rank"] = es.groupby("episode_id").points.transform(rank_desc)
    es["won_episode"] = [str(int(c)) in str(w).split("|") for c, w in zip(es.contestant_id, es.winner_ids)]
    es["cum_points"] = es.groupby("contestant_id").points.cumsum()
    es["cum_rank"] = es.groupby("episode_id").cum_points.transform(rank_desc)
    es["n_episodes"] = es.groupby("series").episode.transform("max")
    es = es.merge(contestants[["contestant_id", "series_rank", "is_champion"]], on="contestant_id")
    episode_scores = es[["series", "episode", "episode_id", "contestant_id", "points", "points_observed",
                         "episode_rank", "won_episode", "cum_points", "cum_rank", "n_episodes", "series_rank",
                         "is_champion"]].reset_index(drop=True)
    fin = episode_scores[episode_scores.episode == episode_scores.n_episodes].set_index("contestant_id")
    assert (fin.cum_points == contestants.set_index("contestant_id").series_points.reindex(fin.index)).all()  # R3.3

    # ---------------------------------------------------------------- profanity (R7.*)
    pr = q("SELECT series, episode, task, speaker, roots, quote, studio FROM profanity WHERE series > 0 ORDER BY id")
    pr["episode_id"] = pr.episode.map(t_eps.set_index("tdlm_episode_id").TMI)
    pr["task_id"] = pr.task.map(tdlm_task)
    pr["speaker_id"] = pr.speaker.map(tdlm_person)
    pr = pr.merge(tm["people"][["id", "name"]].rename(columns={"id": "speaker_id", "name": "speaker_name"}),
                  on="speaker_id", how="left")
    pr["speaker_role"] = np.select(
        [pr.speaker_id.isin(contestants.contestant_id), pr.speaker_name.eq("Greg Davies"), pr.speaker_name.eq("Alex Horne")],
        ["contestant", "taskmaster", "assistant"], "other")
    pr["roots"] = pr.roots.map(lambda s: "|".join(json.loads(s)) if isinstance(s, str) else np.nan)
    pr["n_roots"] = pr.roots.str.count(r"\|") + 1
    profanity = pr[["series", "episode_id", "task_id", "speaker_id", "speaker_name", "speaker_role", "studio",
                    "roots", "n_roots", "quote"]]
    assert profanity.episode_id.notna().all()

    return {"series": series, "episodes": episodes, "contestants": contestants, "tasks": tasks,
            "scores": scores, "measurements": measurements, "episode_scores": episode_scores,
            "profanity": profanity}


# =============================================================================================== main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--check", action="store_true", help="verify outputs against the existing MANIFEST")
    ap.add_argument("--refresh-wikidata", action="store_true", help="re-query Wikidata (R0.3)")
    ap.add_argument("--export-tmidb", action="store_true", help="also write tmidb tables to Data/raw/tmidb_csv/")
    args = ap.parse_args()

    tm = read_tmidb(fetch("tmidb"), TMIDB_TABLES)
    tdlm = sqlite3.connect(f"file:{fetch('tdlm')}?mode=ro", uri=True)
    if args.refresh_wikidata:
        query_wikidata(tm)
    else:
        fetch("wikidata", tm)
    wd = pd.read_csv(SOURCES["wikidata"]["path"])

    if args.export_tmidb:
        os.makedirs(f"{RAW}/tmidb_csv", exist_ok=True)
        with zipfile.ZipFile(SOURCES["tmidb"]["path"]) as z:
            names = [n[len("tmidb_table_"):-4] for n in z.namelist() if n.startswith("tmidb_table_")]
        for t, df in read_tmidb(SOURCES["tmidb"]["path"], names).items():
            df.to_csv(f"{RAW}/tmidb_csv/{t}.csv", index=False)

    tables = build(tm, tdlm, wd)

    os.makedirs(OUT, exist_ok=True)
    manifest_path = f"{OUT}/MANIFEST.sha256"
    old = dict(l.split()[::-1] for l in open(manifest_path)) if os.path.exists(manifest_path) else {}
    new = {}
    for name, df in tables.items():                                                                      # R8
        data = df.to_csv(index=False, lineterminator="\n").encode("utf-8")
        new[f"{name}.csv"] = hashlib.sha256(data).hexdigest()
        if not args.check:
            with open(f"{OUT}/{name}.csv", "wb") as f:
                f.write(data)
        print(f"{name:15s} {len(df):5d} rows  {df.shape[1]:2d} cols  {new[f'{name}.csv'][:12]}")
    if args.check:
        bad = [f for f in new if old.get(f) != new[f]]
        if bad:
            sys.exit(f"MISMATCH vs manifest: {bad}")
        print("check passed: outputs identical to manifest")
        return
    with open(manifest_path, "w") as f:
        f.write("".join(f"{h}  {n}\n" for n, h in new.items()))
    print(f"wrote {manifest_path}")


if __name__ == "__main__":
    main()
