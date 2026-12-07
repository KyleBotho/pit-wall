"""Refresh the Fantasy Pit Wall planner with the latest F1 Fantasy prices and this season's results.

Run:  python refresh.py              fetch everything, then build build/index.html (GitHub Pages)
      python refresh.py --offline    rebuild the page from cache/data.json without fetching (page/CSS/JS edits)
      python refresh.py --offline --data other.json --out somewhere/   build from another data file

Sources (public, no login):
  - fantasy.formula1.com/feeds/...   prices, ownership, per-race fantasy points
  - api.jolpi.ca/ergast/f1/...        qualifying / sprint / race classifications
  - api.openf1.org                    practice laps (practice.py)
Requests are paced slowly on purpose (f1feeds.py); cached files are reused for locked (finished) gamedays.

Season archive (committed by the workflow, so history survives F1 changing or dropping old feeds):
  history/<season>/players/gdNN.json      raw player feed per finished gameday (prices, ownership, points)
  history/<season>/playerstats/<id>.json  latest per-asset scoring events (every round so far)
  history/<season>/projections/gdNN.json  this model's projection for that race, frozen at lock, with its record
                                          (commit, settings, seeds, input hashes, the exact simulation inputs)
  history/<season>/challengers/gdNN.json  the challengers' projections (engine CHALLENGERS), frozen alongside
  history/<season>/samples/gdNN.json      the first 2,000 joint samples at lock (int16, gzip, base64)
  history/<season>/rebuilt/gdNN.json      projections rebuilt for the rounds before that archive (npm run rebuild)
  history/<season>/practice/gdNN.json     analysed OpenF1 practice sessions (OpenF1 closes during live sessions)
  history/<season>/laps/gdNN.json         every race / sprint lap with its context (laps.py), from OpenF1
  history/<season>/elite/<feedTime>_<hash>.json  top-10/100/500 ownership each time the global line-ups change,
                                          with the time we first saw it (when does the feed update: at lock?)
"""

import argparse
import base64
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import collect as gather  # collect.py (refresh.py has its own collect())
import extras
import health
import practice
import skills
from f1feeds import (
    EV_SESSION,
    PAUSE,
    UA,
    FeedError,
    ev_code,
    feed_time,
    get,
    get_optional,
    get_soft,
    load_config,
    post_json,
    write_text,
)

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
BUILD = os.path.join(HERE, "build")
CFG = load_config("season")
SEASON = CFG["season"]
ARCHIVE = os.path.join(HERE, "history", str(SEASON))
F1 = "https://fantasy.formula1.com/feeds"
PAGE = os.path.join(HERE, "web", "app.html")
DATA_MARK = re.compile(r"__PITWALL_DATA__")  # the JSON data block in web/app.html

# Jolpica constructorId -> F1 Fantasy team name
JOLPICA_TEAM = {jid: name for name, t in CFG["teams"].items() if not name.startswith("_") for jid in t["jolpica"]}


def cached(name):
    return os.path.join(CACHE, name)


def archived(*parts):
    path = os.path.join(ARCHIVE, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def iso(t):
    return datetime.fromisoformat(t)


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj, **kw):
    write_text(path, json.dumps(obj, **kw))


# ---------------------------------------------------------------- schedule


def load_schedule(now):
    """Gamedays with their sessions, lock (first session) and race start; which are done, which is next (None once
    the season is over) and which weekend Live Scoring shows (the last one whose first session has started)."""
    sched = get(f"{F1}/schedule/raceday_en.json", cached("raceday.json"))["Data"]["Value"]
    gds = {}
    for s in sched:
        g = gds.setdefault(
            s["GamedayId"],
            {
                "gd": s["GamedayId"],
                "name": s["MeetingName"],
                "loc": s["CircuitLocation"],
                "country": s["CountryName"],
                "sprint": False,
                "lock": None,
                "raceStart": None,
                "locked": s["GDIsLocked"] == 1,
                "sessions": [],
            },
        )
        g["locked"] = g["locked"] and s["GDIsLocked"] == 1
        start = s["SessionStartDateISO8601"]
        g["sessions"].append({"type": s["SessionType"], "start": start, "end": s.get("SessionEndDateISO8601")})
        if "Sprint" in s["SessionType"]:
            g["sprint"] = True
        if g["lock"] is None or iso(start) < iso(g["lock"]):
            g["lock"] = start
        if s["SessionType"] == "Race":
            g["raceStart"] = start
            # F1 Fantasy's MatchStatus: 4 once the race's points are certified (5 = being certified, 3 = live)
            g["certified"] = str(s.get("MatchStatus")) == "4"
    schedule = [gds[k] for k in sorted(gds)]
    for g in schedule:
        g["sessions"].sort(key=lambda s: s["start"])
    done = [g["gd"] for g in schedule if g["locked"] and g["raceStart"] and iso(g["raceStart"]) < now]
    nxt = next((g["gd"] for g in schedule if g["gd"] not in done), None)
    live_gd = max([g["gd"] for g in schedule if iso(g["lock"]) <= now], default=None)
    return schedule, done, nxt, live_gd


# ---------------------------------------------------------------- fantasy player feeds


def load_player_feeds(done, nxt):
    """Raw player feed per gameday: finished ones from the archive (the latest is refetched for late corrections),
    the next one fresh."""
    feeds, times = {}, {}
    for g in done + ([nxt] if nxt else []):
        path = archived("players", f"gd{g:02d}.json") if g in done else cached(f"players{g}.json")
        d = get(f"{F1}/drivers/{g}_en.json", path, reuse=(g in done[:-1]))["Data"]
        feeds[g], times[g] = d["Value"], feed_time(d)
    # Right after a race F1's feed for the next gameday can still be empty (seen 2026-09-26 after Baku): until it's
    # published, the next gameday starts from the last round's players and prices, so the page never has no assets.
    if nxt and not feeds[nxt] and done:
        print(f"  ! gameday {nxt}'s player feed is empty so far: using gameday {done[-1]}'s until F1 publishes it")
        feeds[nxt], times[nxt] = feeds[done[-1]], times[done[-1]]
    return feeds, times


def build_assets(feeds, done, cur_gd):
    """One record per driver/constructor: today's price and status plus a history row per finished round."""
    assets = []
    for p in feeds[cur_gd]:
        kind = "D" if p["PositionName"] == "DRIVER" else "C"
        hist = []
        for g in done:
            q = next((x for x in feeds[g] if x["PlayerId"] == p["PlayerId"]), None)
            if q is None:
                hist.append(None)
                continue
            sess = {s["sessiontype"]: s["points"] for s in q.get("SessionWisePoints") or []}
            hist.append(
                {
                    "gd": g,
                    "price": q["Value"],
                    "pts": float(q["GamedayPoints"] or 0),
                    "own": float(q.get("SelectedPercentage") or 0),
                    "active": q["IsActive"] == "1",
                    "team": q["TeamName"] if kind == "D" else q["FUllName"],
                    "q": sess.get("Qualifying"),
                    "s": sess.get("Sprint Qualifying"),
                    "r": sess.get("Race"),
                }
            )
        extra = p.get("AdditionalStats") or {}
        assets.append(
            {
                "id": p["PlayerId"],
                "kind": kind,
                "name": p["FUllName"],
                "short": p["DisplayName"],
                "tla": p["DriverTLA"],
                "team": p["TeamName"] if kind == "D" else p["FUllName"],
                "price": p["Value"],
                "own": float(p["SelectedPercentage"] or 0),
                "active": p["IsActive"] == "1",
                "total": float(p["OverallPpints"] or 0),
                "overtakePts": extra.get("overtaking_pts", 0),
                "hist": hist,
            }
        )
    return assets


# ---------------------------------------------------------------- results


def load_results(done):
    """Jolpica classifications per round, and whether this build had to keep a saved copy.

    Results only change when a round completes, so pages are cached per number of completed rounds. A round counts
    as done once its race starts, before Jolpica has it, and Jolpica's first upload can lack the grid (both seen
    2026-09-26 at Baku), so pages missing either are refetched; until the grid arrives, the qualifying order stands
    in for it. A refusal (the 403 challenge after the 2026 finale) does not abort the build when a saved copy
    exists: the health check says so, and the fantasy points still publish."""
    results = {"race": {}, "quali": {}, "sprint": {}}
    stale, down = False, False

    def load(path, reuse):
        nonlocal stale, down
        if down:
            pages = jolpica_from_cache(path, len(done))
            if pages is None:
                print(f"  ! Jolpica {path}: no cached copy")
            return pages or []
        try:
            return jolpica_pages(path, len(done), reuse)
        except FeedError as e:
            pages = jolpica_from_cache(path, len(done))
            if pages is None:
                raise
            print(f"  ! Jolpica {path}: {e}; using the cached copy")
            stale, down = True, True
            return pages

    for kind, key, path in (
        ("race", "Results", "results"),
        ("quali", "QualifyingResults", "qualifying"),
        ("sprint", "SprintResults", "sprint"),
    ):
        pages = load(path, reuse=True)
        # a refusal already fell back once: don't ask again this run (retries into a block are how a ban starts)
        if not down and kind != "sprint" and not jolpica_complete(pages, key, done):
            pages = load(path, reuse=False)
        for d in pages:
            for race in d["RaceTable"]["Races"]:
                rows = results[kind].setdefault(int(race["round"]), [])
                for r in race[key]:
                    cid = r["Constructor"]["constructorId"]
                    row = {
                        # stand-ins can arrive without a code (R20 Camara); F1 Fantasy uses the surname's first 3
                        "tla": r["Driver"].get("code") or r["Driver"]["familyName"][:3].upper(),
                        "team": JOLPICA_TEAM.get(cid, r["Constructor"]["name"]),
                        "pos": int(r["position"]),
                    }
                    if kind != "quali":
                        row["grid"] = int(r["grid"]) if r.get("grid") else None
                        row["cls"] = r["positionText"].isdigit()
                        row["fl"] = (r.get("FastestLap") or {}).get("rank") == "1"
                        row["num"] = int(r["number"])
                        # laps run (a retired car's overtakes scale with them), and whether it started at all
                        row["laps"] = int(r.get("laps") or 0)
                        if r.get("status") == "Did not start":
                            row["dns"] = True
                        # not classified for a rules breach, not a failure (reliability leaves it out)
                        if r.get("status") == "Disqualified":
                            row["dsq"] = True
                    else:
                        row["qt"] = [lap_secs(r.get(k)) for k in ("Q1", "Q2", "Q3")]
                    rows.append(row)
    for kind in ("race", "sprint"):
        for rnd, rows in results[kind].items():
            if any(r["grid"] is None for r in rows):
                qpos = {q["tla"]: q["pos"] for q in results["quali"].get(rnd, [])}
                print(f"  ! round {rnd} {kind}: no grid from Jolpica yet, using the qualifying order")
                for r in rows:
                    if r["grid"] is None:
                        r["grid"] = qpos.get(r["tla"], 0)
                        r["gridFromQuali"] = True  # health.py warns if Jolpica never fills it in
    for rows in results["quali"].values():
        # the season table's rows can come out of order (R19: 1-7, 12, 13, 8, 8, 9 ...)
        rows.sort(key=lambda r: r["pos"])
        quali_gaps(rows)
    return results, stale


def jolpica_complete(pages, key, done):
    """Whether cached pages already hold the last completed round, with its grid (race tables)."""
    if not done:
        return True
    last = [race for d in pages for race in d["RaceTable"]["Races"] if int(race["round"]) == done[-1]]
    return bool(last) and all(r.get("grid") for race in last for r in race[key] if key != "QualifyingResults")


def jolpica_pages(path, n_done, reuse):
    """Every page of one Jolpica season table, cached per number of completed rounds."""
    pages, off, total = [], 0, 1
    while off < total:
        d = get(
            f"https://api.jolpi.ca/ergast/f1/{SEASON}/{path}.json?limit=100&offset={off}",
            cached(f"j_{path}_{n_done}_{off}.json"),
            reuse=reuse,
        )["MRData"]
        total = int(d["total"])
        pages.append(d)
        off += 100
    return pages


def _saved_json(path):
    try:
        return read_json(path)
    except (OSError, ValueError):
        return None


def jolpica_from_cache(path, n_done):
    """Pages saved for one Jolpica table at this completed-round count, or the newest earlier one.

    The cache key changes when a round completes, so the file for the new count does not exist yet. None when
    nothing usable is saved: the build still stops, because there is no classification to publish."""
    for k in range(n_done, -1, -1):
        first = _saved_json(cached(f"j_{path}_{k}_0.json"))
        mr = (first or {}).get("MRData") if isinstance(first, dict) else None
        if not isinstance(mr, dict) or "total" not in mr:
            continue
        try:
            total = int(mr["total"])
        except (TypeError, ValueError):
            continue
        pages, off, ok = [], 0, True
        while off < total:
            raw = first if off == 0 else _saved_json(cached(f"j_{path}_{k}_{off}.json"))
            page = (raw or {}).get("MRData") if isinstance(raw, dict) else None
            if not isinstance(page, dict):
                ok = False
                break
            pages.append(page)
            off += 100
        if ok:
            if k != n_done:
                print(f"  ! Jolpica {path}: cached copy is from {k} completed rounds, not {n_done}")
            return pages
    return None


def lap_secs(t):
    """ "1:23.456" -> 83.456 (None for no time)."""
    try:
        m, s = (t or "").split(":") if ":" in (t or "") else ("0", t)
        return round(int(m) * 60 + float(s), 3)
    except (TypeError, ValueError):
        return None


def quali_gaps(rows):
    """Each driver's qualifying pace as % off the fastest: per session (Q1, Q2, Q3) against that session's fastest
    time, averaged over the sessions they ran. Times over 107% (a scrappy lap, a problem) don't count."""
    for k in range(3):
        best = min((r["qt"][k] for r in rows if r["qt"][k]), default=None)
        for r in rows:
            t = r["qt"][k]
            r.setdefault("_g", [])
            if best and t and t / best < 1.07:
                r["_g"].append((t / best - 1) * 100)
    for r in rows:
        g = r.pop("_g")
        r["gap"] = round(sum(g) / len(g), 3) if g else None
        del r["qt"]


# ---------------------------------------------------------------- per-asset scoring events


def load_playerstats(assets, done, feeds, feed_times, live_gd, results):
    """Scoring lines per asset and round (hist[].ev, hist[].nn), the live weekend's lines, and race overtake points
    per car per round (for the track model). Returns (ev_names, track_stats, live)."""
    ev_names = []  # event name table; ev rows are [name index, points, frequency]

    def ev_rows(m):
        rows = []
        for rd in m.get("RaceDayWise") or []:
            for e in rd.get("StatsWise") or []:
                if e.get("Event") == "Total":  # per-session subtotal, not an event
                    continue
                key = (rd.get("SessionType"), e.get("Event", "").strip())
                if key not in ev_names:
                    ev_names.append(key)
                rows.append([ev_names.index(key), e.get("Value") or 0, e.get("Frequency")])
        return rows

    # Live weekend: session points straight from the player feed, scoring lines from playerstats. The playerstats
    # cache is keyed by a fingerprint of the live weekend's points, so it's refetched whenever anything is scored
    # (and the latest round's race lines are complete, not frozen at race start).
    live_feed = feeds.get(live_gd) or []
    fp = hashlib.sha1(
        json.dumps(
            sorted(
                [
                    str(p["PlayerId"]),
                    str(p.get("GamedayPoints")),
                    [str(s.get("points")) for s in p.get("SessionWisePoints") or []],
                ]
                for p in live_feed
            )
        ).encode()
    ).hexdigest()[:8]
    live = None
    if live_feed:
        live = {
            "gd": live_gd,
            "feedTime": feed_times.get(live_gd),
            "assets": {
                p["PlayerId"]: {
                    "pts": float(p.get("GamedayPoints") or 0),
                    "ev": [],
                    "act": p.get("IsActive") == "1",
                    "sess": {
                        s["sessiontype"]: s["points"]
                        for s in p.get("SessionWisePoints") or []
                        if s.get("points") is not None
                    },
                }
                for p in live_feed
            },
        }

    ovt = {}
    for a in assets:
        ps_path = cached(f"ps_{a['id']}_{live_gd}_{fp}.json")
        for old in glob.glob(cached(f"ps_{a['id']}_*.json")):
            if old != ps_path:
                os.remove(old)
        try:
            ps = get(f"{F1}/popup/playerstats_{a['id']}.json", ps_path, reuse=True)
        except FeedError as e:
            # a new card's file can follow the player feed by hours; any other card failing is an outage: stop
            if os.path.exists(archived("playerstats", f"{a['id']}.json")):
                raise
            print(f"  ! no scoring lines yet for new card {a['id']}: {e}")
            continue
        shutil.copyfile(ps_path, archived("playerstats", f"{a['id']}.json"))
        for m in (ps.get("Value") or {}).get("MatchWiseStats") or []:
            g = m.get("GamedayId")
            if live and g == live_gd and a["id"] in live["assets"]:
                la = live["assets"][a["id"]]
                la["ev"] = ev_rows(m)
                if abs(sum(r[1] for r in la["ev"]) - la["pts"]) > 0.5:
                    os.remove(ps_path)  # playerstats lagging the player feed: fetch again next build
                    la["lag"] = True
            if g not in done:
                continue
            h = a["hist"][done.index(g)]
            if h is not None:
                rows = ev_rows(m)
                h["ev"] = rows
                # No Negative floors every negative event at 0 (checked against official scores)
                h["nn"] = sum(max(0, r[1]) for r in rows) if rows else max(0, h["pts"])
            if a["kind"] != "D":
                continue
            for rd in m.get("RaceDayWise") or []:
                if rd.get("SessionType") == "Race":
                    for e in rd.get("StatsWise") or []:
                        if e.get("Event", "").strip().lower() == "race overtake bonus":
                            ovt[g] = ovt.get(g, 0) + (e.get("Value") or 0)
    # race overtake points per car that started the race
    track_stats = {
        g: {"ovt": round(v / (len(results["race"].get(g) or []) or CFG["field"]), 2)} for g, v in ovt.items()
    }
    return ev_names, track_stats, live


# ---------------------------------------------------------------- practice


def load_practice(g):
    """This weekend's analysed practice sessions. They're archived: OpenF1 refuses everything (past sessions too)
    while any F1 session is live, and a CI runner that only ran during those windows would otherwise have none."""
    path = archived("practice", f"gd{g['gd']:02d}.json")
    saved = read_json(path) if os.path.exists(path) else []
    try:
        prac = practice.practice_for(get_soft, cached, g["lock"], datetime.now(timezone.utc))
    except Exception as e:  # noqa: BLE001 - practice is a bonus; never block a price refresh on it
        print(f"  ! practice from OpenF1 skipped: {e}")
        prac = []
    old = {p["name"]: p for p in saved if p["done"]}
    prac = [old.get(p["name"], p) if not p["done"] else p for p in prac] or saved
    if any(p["done"] for p in prac) and prac != saved:
        write_json(path, prac, indent=1, sort_keys=True)
    return prac


def load_bands():
    """Speed-band shares and each team's loss per band per round (telemetry.py bands; item 9 stage 4), as
    DATA.bands. Written on a machine with the FastF1 cache; the build only reads them."""
    d = os.path.join(ARCHIVE, "telemetry", "bands")
    out = {}
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        rec = read_json(os.path.join(d, f))
        out[str(rec["gd"])] = {k: rec[k] for k in ("Q", "FP") if k in rec}
    return out


def add_lap_refs(track_stats):
    """Each finished round's practice reference lap (fastest session's `ref`, seconds) from the practice archive, as
    trackStats[gd].lap: with the circuit length it gives the track's average speed (engine.js TRACK.speed)."""
    for g, ts in track_stats.items():
        path = os.path.join(ARCHIVE, "practice", f"gd{int(g):02d}.json")
        refs = [p["ref"] for p in (read_json(path) if os.path.exists(path) else []) if p.get("done") and p.get("ref")]
        if refs:
            ts["lap"] = min(refs)
    return track_stats


# ---------------------------------------------------------------- extras (extras.py)


def load_priors():
    path = os.path.join(HERE, "data", "circuit_priors.json")
    return read_json(path) if os.path.exists(path) else None


def load_skills(results, race_info):
    """DATA.skills (skills.py): per-driver skill edges for the skill challengers, from past seasons' observations
    (data/skill_points.json) plus this season's finished rounds: the results, and which qualifying sessions were wet
    (the wet-tyre share extras.race_info keeps per round). None without the past seasons' file."""
    path = os.path.join(HERE, "data", "skill_points.json")
    if not os.path.exists(path):
        return None
    base = read_json(path)
    try:
        wet = {}
        for gd, rec in (race_info or {}).items():
            share = ((rec or {}).get("quali") or {}).get("wetTyres")
            wet[int(gd)] = None if share is None else share >= skills.WET_SHARE
        return skills.build(base, skills.season_points(SEASON, results, wet), SEASON)
    except Exception as e:  # noqa: BLE001 - an extra: past seasons alone then
        print(f"  ! this season's skill observations: {e}")
        return skills.build(base, None, SEASON)


def load_extras(now, schedule, done, nxt_g, results, assets):
    """Circuit ids/coordinates on the schedule, and DATA's priors, raceInfo, weather, odds and weekend. Each piece
    fails soft: the model falls back to what it had before."""
    out = {
        "priors": load_priors(),
        "raceInfo": {},
        "weather": {},
        "odds": None,
        "weekend": None,
    }
    try:
        cal = extras.calendar(get, cached, SEASON)
        for g in schedule:
            c = extras.match_round(cal, g["raceStart"])
            if c:
                g.update(circuit=c["circuit"], lat=c["lat"], lon=c["lon"])
    except FeedError as e:
        print(f"  ! Jolpica calendar: {e}")
    num = {gd: {r["num"]: (r["tla"], r["team"]) for r in rows if "num" in r} for gd, rows in results["race"].items()}
    out["raceInfo"] = {
        str(k): v
        for k, v in extras.race_info(
            get_soft, cached, archived, read_json, write_json, SEASON, schedule, done, num, results["race"]
        ).items()
    }
    print(f"  OpenF1 race data: {len(out['raceInfo'])}/{len(done)} rounds")
    out["skills"] = load_skills(results, out["raceInfo"])
    if out["skills"]:
        print(f"  driver skills: {len(out['skills']['drivers'])} drivers, {out['skills']['added']} results this season")
    coming = [g for g in schedule if g["gd"] not in done][:3]
    kept = []

    def keep_weather(g, forecast, ens, at=None):
        if gather.weather_vintage(archived, read_json, write_json, g, forecast, ens, now, at):
            kept.append(f"R{g['gd']} forecast")

    out["weather"] = {str(k): v for k, v in extras.weather(get_soft, cached, coming, now, keep_weather).items()}
    print(f"  rain forecasts: {', '.join(f'R{k}' for k in out['weather']) or 'none in range'}")
    if nxt_g:
        tlas = {a["tla"] for a in assets if a["kind"] == "D"}

        def keep_quotes(event, books):
            if gather.quotes_vintage(archived, read_json, write_json, nxt_g["gd"], event, books, now):
                kept.append("market quotes")

        out["odds"] = extras.odds(get_soft, cached, nxt_g["name"], SEASON, tlas, CFG["field"], keep_quotes)
        if out["odds"]:
            out["odds"]["gd"] = nxt_g["gd"]
            # at (extras.odds) = when the books were fetched, the oldest of them (left out when unknown: engine.js
            # oddsKnown then counts nothing dated as known); checked = this attempt
            out["odds"]["checked"] = now.isoformat(timespec="minutes")
            # frozen at lock like the projections: what the market said going in
            if now < iso(nxt_g["lock"]):
                write_json(archived("odds", f"gd{nxt_g['gd']:02d}.json"), out["odds"], indent=1, sort_keys=True)
        # after lock the page's everyday sim stays as it was at lock (owners see the live one): the market going in
        at_lock = archived("odds", f"gd{nxt_g['gd']:02d}.json")
        if now >= iso(nxt_g["lock"]) and os.path.exists(at_lock):
            out["oddsLock"] = read_json(at_lock)
        print(
            "  market odds: "
            + (", ".join(k for k in out["odds"] if k in extras.KALSHI_SERIES) if out["odds"] else "none")
        )
        # Polymarket (2x plan L2): every race weekend it lists, kept beside Kalshi's quotes; nothing uses them yet
        try:
            drivers = {a["tla"]: a["name"] for a in assets if a["kind"] == "D"}
            pm = gather.polymarket(get_soft, post_json, cached, schedule, drivers, nxt_g["gd"])
            for gd, books in sorted(pm.items()):
                if gd not in done and gather.polymarket_vintage(archived, read_json, write_json, gd, books, now):
                    kept.append(f"R{gd} Polymarket quotes")
        except Exception as e:  # noqa: BLE001 - collection only; never blocks a build
            print(f"  ! Polymarket: {e}")
        out["weekend"] = extras.weekend(get_soft, cached, SEASON, nxt_g, now)
        out["weekend"]["gd"] = nxt_g["gd"]
        w = out["weekend"]
        print(f"  weekend: {len(w['penalties'])} grid penalties, known orders: {', '.join(w['grid']) or 'none'}")
    # the FIA's decision documents (index only: title, PDF link, published, first seen), around race weekends (from
    # three days before lock to a day after the race; its server takes ~30 s to answer)
    busy = any(iso(g["lock"]) - timedelta(days=3) <= now <= iso(g["raceStart"]) + timedelta(days=1) for g in schedule)
    try:
        n = gather.fia_documents(fia_text, archived, read_json, write_json, now) if busy else 0
        if n:
            kept.append(f"{n} FIA documents")
    except Exception as e:  # noqa: BLE001 - collection only; never blocks a build
        print(f"  ! FIA documents: {e}")
    # their technical documents (PU elements, upgrades, parc-fermé changes, the Pirelli preview): text kept, summary
    # parsed; a few PDFs a run until every archived event's are read
    if busy:
        try:
            n = gather.fia_tech(archived, read_json, write_json, fia_bytes, CFG["teams"])
            if n:
                kept.append(f"{n} FIA technical documents")
        except Exception as e:  # noqa: BLE001
            print(f"  ! FIA technical documents: {e}")
    # which kinds the last finished round has (health: none means the FIA page or its event name changed)
    if done:
        g = next(x for x in schedule if x["gd"] == done[-1])
        p = gather.fia_event_path(g["name"], SEASON, archived, CFG.get("fiaNames"))
        docs = read_json(p)["docs"] if os.path.exists(p) else []
        out["fiaRead"] = {"gd": g["gd"], "kinds": sorted({d["read"] for d in docs if d.get("read")})}
    # grid penalties from the stewards' decisions (race control announces none in 2026): the PDFs of the coming
    # event's car infringements and of the last finished event's (one handed out after a race is served at the next:
    # fifth review), read once each; then the season's ledger (collect.grid_ledger: each penalty with the race it's
    # for) -> history/<season>/penalties.json (backtest/walk.js reads it), and the coming race's into the weekend
    if busy:
        last_g = next((x for x in schedule if done and x["gd"] == done[-1]), None)
        for g in (last_g, nxt_g):
            if not g:
                continue
            try:
                f = gather.fia_event_path(g["name"], SEASON, archived, CFG.get("fiaNames"))
                gather.fia_penalties(archived, read_json, write_json, os.path.basename(f)[:-5], fia_bytes)
            except Exception as e:  # noqa: BLE001
                print(f"  ! FIA decisions for R{g['gd']}: {e}")
    try:
        ledger = penalty_ledger(schedule, done, results)
        if nxt_g and out.get("weekend") is not None:
            pen, at, parts = gather.ledger_penalties(ledger, nxt_g["gd"])
            w = out["weekend"]
            for t, places in pen.items():
                w["penalties"][t] = places
                w.setdefault("penAt", {})[t] = at[t]
                w.setdefault("penParts", {})[t] = parts[t]
            if pen:
                print(f"  FIA grid penalties for R{nxt_g['gd']}: {', '.join(f'{t} {p}' for t, p in pen.items())}")
    except Exception as e:  # noqa: BLE001
        print(f"  ! FIA grid penalties: {e}")
    print(f"  archived: {', '.join(kept) or 'nothing new'}")
    return out


PENALTY_FILE = "penalties.json"


def penalty_ledger(schedule, done, results):
    """The season's grid penalties with the race each is for (collect.grid_ledger), from the archived FIA indexes and
    the classifications, kept in history/<season>/penalties.json when it changed. Returns the ledger."""
    race = {int(k): v for k, v in (results.get("race") or {}).items()}

    def num_of(gd):
        return {r["num"]: r["tla"] for r in race.get(gd) or [] if r.get("num")}

    def raced(gd, tla):
        # None: not known (a round still to run, or no classification)
        rows = race.get(gd)
        if gd not in done or not rows:
            return None
        return any(r.get("tla") == tla and not r.get("dns") for r in rows)

    def docs_of(g):
        p = gather.fia_event_path(g["name"], SEASON, archived, CFG.get("fiaNames"))
        return read_json(p)["docs"] if os.path.exists(p) else None

    ledger = gather.grid_ledger(schedule, docs_of, num_of, raced)
    path = archived(PENALTY_FILE)
    body = {"season": SEASON, "ledger": ledger}
    if not os.path.exists(path) or read_json(path) != body:
        write_json(path, body, indent=1)
    return ledger


def fia_bytes(url):
    """An FIA document (PDF bytes), one paced request."""
    import urllib.request

    time.sleep(PAUSE)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def fia_text(url):
    """An FIA documents page (HTML), one paced request."""
    import urllib.request

    time.sleep(PAUSE)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read().decode("utf-8", "replace")


# ---------------------------------------------------------------- global leaderboard (anonymous aggregates)


def build_elite(assets, schedule):
    """Top-10/100/500 ownership and points cut-offs from the public global leaderboard. Numbers only, no names."""
    try:
        d = get_optional(f"{F1}/leaderboard/public/global/list_1_0_1.json")
    except FeedError as e:
        print(f"  ! global leaderboard skipped: {e}")
        return None
    rows = sorted(((d or {}).get("Value") or {}).get("leaderboard") or [], key=lambda r: r.get("cur_rank") or 1e9)
    if not rows:
        return None
    known = {a["id"] for a in assets}
    tiers = [10, 100, 500]
    own = {}
    for ti, t in enumerate(tiers):
        sub = rows[:t]
        for r in sub:
            for pid in {str(x) for x in r.get("user_team") or []} & known:
                own.setdefault(pid, [0.0] * len(tiers))[ti] += 1 / len(sub)
    elite = {
        "feedTime": feed_time(d),
        "n": len(rows),
        "tiers": tiers,
        "own": {k: [round(v, 3) for v in vs] for k, vs in own.items()},
        "cut": {str(k): rows[min(k, len(rows)) - 1].get("cur_points") for k in (1, 10, 100, 500)},
    }
    elite.update(elite_snapshots(elite, rows, schedule))
    extra = os.path.join(HERE, "data", "elite_top100.json")  # Boost % and chip timing from a top-100 export
    if os.path.exists(extra):
        elite["top100"] = read_json(extra)
    elite["history"] = elite_history((elite.get("top100") or {}).pop("history", []))
    return elite


def elite_snapshots(elite, rows, schedule):
    """Save ownership whenever the top-500 line-ups change (anonymous numbers only), then return the previous
    round's ownership for the Elite ± column and the snapshot log."""
    fp = hashlib.sha1(
        json.dumps([sorted(str(x) for x in r.get("user_team") or []) for r in rows]).encode()
    ).hexdigest()[:10]
    ft = elite["feedTime"] or "unknown"
    # a leaderboard belongs to the last round locked before it was built: F1 updates it once the round's first session
    # is scored, already with that round's line-ups (Baku R15: Friday 14:32 UTC, after qualifying; unchanged after the
    # race). Snapshots saved before 2026-09-26 carry a gd from race starts, so it's worked out again on reading.
    locks = {g["gd"]: iso(g["lock"]) for g in schedule if g.get("lock")}

    def gd_at(t):
        try:
            when = iso(t.replace("Z", "+00:00"))
        except (AttributeError, ValueError):
            return None
        return max([g for g, lk in locks.items() if lk <= when], default=None)

    path = archived("elite", f"{ft.replace(':', '')}_{fp}.json")
    if not os.path.exists(path):
        snap = {
            "feedTime": ft,
            "firstSeen": datetime.now(timezone.utc).isoformat(timespec="minutes"),
            "hash": fp,
            "gd": gd_at(ft),
            "n": elite["n"],
            "own": elite["own"],
            "cut": elite["cut"],
        }
        write_json(path, snap, indent=1, sort_keys=True)
        print(f"  elite line-ups changed: snapshot {ft} {fp}")
    snaps = sorted(
        (read_json(fn) for fn in glob.glob(os.path.join(ARCHIVE, "elite", "*.json"))), key=lambda x: x["firstSeen"]
    )
    for x in snaps:
        x["gd"] = gd_at(x["feedTime"])
    cur = next((x for x in snaps if x["hash"] == fp and x["feedTime"] == ft), snaps[-1])
    prev = [x for x in snaps if x["gd"] is not None and cur["gd"] is not None and x["gd"] < cur["gd"]]
    return {
        "gd": cur["gd"],
        "prevGd": prev[-1]["gd"] if prev else None,
        "ownPrev": prev[-1]["own"] if prev else None,
        "snaps": [{"feedTime": x["feedTime"], "firstSeen": x["firstSeen"], "gd": x["gd"]} for x in snaps],
    }


def elite_history(est):
    """Season cut-offs per gameday: the export's estimate (today's top 100, R1 onward), replaced by the real
    cut-offs the private workflow records after each leaderboard update (data/elite_history.json)."""
    by = {h["gd"]: h for h in est}
    path = os.path.join(HERE, "data", "elite_history.json")
    real = read_json(path) if os.path.exists(path) else []
    prev = None
    for g in sorted(real, key=lambda g: g["gd"]):
        row = {"gd": g["gd"], "est": False, "cut": g["cut"], "avg": {}}
        if prev and prev["gd"] == g["gd"] - 1:  # round average from consecutive real snapshots only
            row["avg"] = {
                k: round(g["mean"][k] - prev["mean"][k], 1)
                for k in ("10", "100")
                if k in g["mean"] and k in prev["mean"]
            }
        elif g["gd"] in by:
            row["avg"] = by[g["gd"]].get("avg", {})
        by[g["gd"]] = row
        prev = g
    return [by[k] for k in sorted(by)]


# ---------------------------------------------------------------- projections archive


# inputs whose hashes go into a frozen forecast's record (which of them changed between two forecasts)
RECORD_INPUTS = (
    "assets",
    "results",
    "trackStats",
    "raceInfo",
    "practice",
    "odds",
    "weather",
    "weekend",
    "live",
    "priors",
    "skills",
    "bands",
    "cfg",
    "schedule",
    "evNames",
)
SAMPLES_BEFORE_LOCK = timedelta(hours=6)  # joint samples only for the last builds before lock (they're ~70 KB)
SAMPLES_N = 2000


def git_commit():
    """The commit this build runs (GITHUB_SHA in CI), with "+dirty" for local uncommitted changes."""
    if os.environ.get("GITHUB_SHA"):
        return os.environ["GITHUB_SHA"]
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE, check=True)
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--", "engine.js", "tools", "config"],
            capture_output=True,
            text=True,
            cwd=HERE,
            check=True,
        )
        return sha.stdout.strip() + ("+dirty" if dirty.stdout.strip() else "")
    except Exception:  # noqa: BLE001
        return None


def input_hashes(data):
    """sha1 (12 hex) of each model input, so two frozen forecasts show which inputs differed."""
    return {k: hashlib.sha1(json.dumps(data.get(k), sort_keys=True).encode()).hexdigest()[:12] for k in RECORD_INPUTS}


LOCK_KEYS = (
    "practice",
    "bands",
)  # data keys the coming race's sim reads that change after lock (weather, weekend below)


def lock_snapshot(data, g):
    """The coming race's inputs as they stood at lock (third review: the "at lock" view used to be the live data with
    the post-lock parts filtered out, so a later refresh could change it): rewritten every build until lock, then
    frozen, and after lock embedded as DATA.lockSnap for Engine.atLock (and the build's "lock" sims)."""
    path = archived("lock", f"gd{g['gd']:02d}.json")
    now = datetime.now(timezone.utc)
    if now < iso(g["lock"]):
        wk = data.get("weekend") or {}
        snap = {
            "gd": g["gd"],
            "built": now.isoformat(timespec="seconds"),
            "weather": (data.get("weather") or {}).get(str(g["gd"])),
            "penalties": wk.get("penalties") or {},
            "penAt": wk.get("penAt") or {},
            "penParts": wk.get("penParts") or {},
            **{k: data.get(k) for k in LOCK_KEYS},
        }
        write_json(path, snap, indent=1, sort_keys=True)
    elif os.path.exists(path):
        data["lockSnap"] = read_json(path)


def freeze_projection(data, g):
    """Before lock, save this build's default-settings projection for the coming race, with its record (commit,
    settings, seeds, input hashes and the exact simulation inputs: enough to rerun it), the challengers' projections
    and, in the last hours before lock, the first joint samples. After lock the last one stands: what the model said
    going in, for checking against the result later."""
    now = datetime.now(timezone.utc)
    if now >= iso(g["lock"]):
        return
    samples = SAMPLES_N if iso(g["lock"]) - now <= SAMPLES_BEFORE_LOCK else 0
    try:
        res = subprocess.run(
            ["node", os.path.join("tools", "freeze.js"), "--samples", str(samples)],
            input=json.dumps(data),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            cwd=HERE,
        )
        out = json.loads(res.stdout)
    except Exception as e:  # noqa: BLE001 - a bonus; never block a price refresh on it
        print(f"  ! projection not frozen: {e}")
        return
    if not out:
        return
    proj = out["projection"]
    proj["record"].update(
        {
            "commit": git_commit(),
            "built": now.isoformat(timespec="seconds"),
            "dataGenerated": data.get("generated"),
            "lock": g["lock"],
            "inputs": input_hashes(data),
        }
    )
    name = f"gd{g['gd']:02d}.json"
    # the fits behind it that didn't converge or couldn't pin a term down (health.py warns)
    data["fitHealth"] = proj["record"].get("fits")
    write_json(archived("projections", name), proj, indent=1, sort_keys=True)
    if out.get("challengers"):
        write_json(
            archived("challengers", name),
            {"gd": g["gd"], "built": proj["record"]["built"], "challengers": out["challengers"]},
            indent=1,
            sort_keys=True,
        )
    if out.get("joint"):
        write_json(archived("samples", name), {**out["joint"], "built": proj["record"]["built"]}, sort_keys=True)
    print(
        f"  projection for gameday {g['gd']} saved (practice: {', '.join(proj['practice']) or 'none'}"
        f"{', challengers: ' + ', '.join(out['challengers']) if out.get('challengers') else ''}"
        f"{f', {samples} joint samples' if out.get('joint') else ''})"
    )


def load_projections(kind="projections"):
    """Expected points per round per asset: frozen at lock ("projections") or rebuilt afterwards for the rounds
    before the archive ("rebuilt", backtest/rebuild_projections.js)."""
    folder = os.path.join(ARCHIVE, kind)
    out = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        p = read_json(os.path.join(folder, name))
        out[str(p["gd"])] = {k: v["x"] for k, v in p["assets"].items()}
    return out


def load_wx_lock():
    """Each round's rain chances as they stood at lock ({gd: {q, s, r}}), for the rain recalibration (engine
    rainCalRatios, challenger raincal): the frozen projection's (refresh.py's own forecast at lock, R15 on), else
    backtest/weather_by_round.json's values from runs issued before lock (backtest/weather_rounds.py; its `latest`
    ones were issued after lock and are left out). A session without one is left out (the climatology stands)."""
    out = {}
    wbr = os.path.join(HERE, "backtest", "weather_by_round.json")
    for gd, w in (read_json(wbr) if os.path.exists(wbr) else {}).items():
        got = {k: w[k] for k in ("q", "s", "r") if w.get(k) is not None}
        if got:
            out[str(gd)] = got
    folder = os.path.join(ARCHIVE, "projections")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        p = read_json(os.path.join(folder, name))
        rain = p.get("rain")
        if rain and not p.get("rebuilt"):
            out[str(p["gd"])] = {k: round(rain[k], 4) for k in ("q", "s", "r") if rain.get(k) is not None}
    return out


# ---------------------------------------------------------------- page


def inline_page(data):
    """web/app.html with its local stylesheet and scripts inlined and DATA embedded: one self-contained file."""
    with open(PAGE, encoding="utf-8") as f:
        html = f.read()

    def local(path):
        with open(os.path.join(HERE, path), encoding="utf-8") as f:
            return f.read()

    # local files only (no ":" in the path, so fonts and CDN links stay); tags may be self-closing
    html = re.sub(
        r'<link rel="stylesheet" href="([^":]+)"\s*/?>',
        lambda m: "<style>\n" + local(m.group(1)) + "</style>",
        html,
    )
    html = re.sub(
        r'<script src="([^":]+)"\s*></script>',
        lambda m: "<script>\n" + local(m.group(1)).replace("</script", "<\\/script") + "</script>",
        html,
    )
    # the page's ES modules (and the npm packages they import), bundled into one classic script
    html = re.sub(
        r'<script type="module" src="([^":]+)"\s*></script>',
        lambda m: "<script>\n" + bundle(m.group(1)).replace("</script", "<\\/script") + "</script>",
        html,
    )
    left = re.findall(r'<(?:script|link)\b[^>]*\b(?:src|href)="([^":]+)"', html)
    if left:
        raise RuntimeError(f"local files not inlined (check the tag format in web/app.html): {left}")
    if len(DATA_MARK.findall(html)) != 1:
        raise RuntimeError("expected exactly one __PITWALL_DATA__ placeholder in the page")
    # every "<" escaped, so nothing in the data (a team name, say) can end the <script> block it sits in
    js = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    return DATA_MARK.sub(lambda _: js, html)


def bundle(entry):
    """tools/bundle.js: the page's modules as one script (needs `npm ci`: esbuild and supabase-js)."""
    res = subprocess.run(
        ["node", os.path.join(HERE, "tools", "bundle.js"), entry],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=HERE,
    )
    if res.returncode:
        raise RuntimeError(f"bundling {entry} failed:\n{res.stderr}")
    return res.stdout


def content_policy(html):
    """Content-Security-Policy for the page: only its own inline scripts run (each allowed by its SHA-256 hash, so an
    injected <script> or onclick= doesn't), and it talks only to Supabase and Google Fonts. Styles stay inline-able:
    the views build style="" attributes."""
    with open(os.path.join(HERE, "web", "js", "sync.js"), encoding="utf-8") as f:
        sb = re.search(r'^(?:export )?const SB_URL = "(https://[^"]+)";', f.read(), re.M)
    if not sb:
        raise RuntimeError("SB_URL not found in web/js/sync.js")
    hashes = " ".join(
        "'sha256-" + base64.b64encode(hashlib.sha256(s.encode("utf-8")).digest()).decode() + "'"
        for s in re.findall(r"<script>(.*?)</script>", html, re.S)
    )
    return "; ".join(
        [
            "default-src 'none'",
            f"script-src {hashes}",
            "style-src 'unsafe-inline' https://fonts.googleapis.com",
            "font-src https://fonts.gstatic.com",
            "img-src 'self' data:",
            # Supabase, and this site itself for the build's sims (presim-*.bin) and the lab's data (lab-*.json)
            f"connect-src 'self' {sb.group(1)}",
            # the Sim lab's worker: built in the page from its own (hash-allowed) engine script
            "worker-src blob:",
            "base-uri 'none'",
            "form-action 'self'",
            "object-src 'none'",
        ]
    )


def presim(data, out_dir):
    """The page's default-settings sims, run here once instead of on every visitor's device (tools/presim.js): the
    simulated weekends go next to index.html, the summaries into the page (DATA.presim). A failure leaves the page to
    run them itself, as before."""
    try:
        res = subprocess.run(
            ["node", os.path.join("tools", "presim.js"), "--out", os.path.abspath(out_dir)],
            input=json.dumps(data),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            cwd=HERE,
            timeout=600,
        )
        return json.loads(res.stdout)
    except Exception as e:  # noqa: BLE001 - the page can do without
        detail = getattr(e, "stderr", "") or ""
        print(f"  ! sims not run at build time (the page runs them): {e} {detail.strip()[-300:]}")
        return None


# What only the owner-only Sim lab uses (the challengers' inputs and Model health), kept out of the page everyone
# downloads (user, 2026-09-28: challengers have no bearing on normal users): a separate file next to index.html that
# the lab fetches for owners and admins (web/js/lab.js labData). Top-level keys moved whole; per-row fields moved
# out of raceInfo's race / sprint blocks and the priors' rows.
LAB_KEYS = ("modelHealth", "skills", "wxLock")
LAB_RACE_FIELDS = ("pacePool", "paceSePool", "pacePoolV", "scLaps", "scLapsV", "lapsRun")
LAB_PRIOR_FIELDS = ("scLaps", "scLapsV", "lapsRun", "lapsRc", "laps")


def lab_split(data):
    """(the page's data, the lab's payload): LAB_KEYS and the challenger-only fields moved from one to the other."""
    page = {k: v for k, v in data.items() if k not in LAB_KEYS}
    lab = {k: data[k] for k in LAB_KEYS if k in data}
    race, ri = {}, {}
    for gd, rec in (data.get("raceInfo") or {}).items():
        ri[gd], keep = dict(rec), {}
        for s in ("race", "sprint"):
            b = rec.get(s)
            if isinstance(b, dict) and any(f in b for f in LAB_RACE_FIELDS):
                keep[s] = {f: b[f] for f in LAB_RACE_FIELDS if f in b}
                ri[gd][s] = {k: v for k, v in b.items() if k not in LAB_RACE_FIELDS}
        if keep:
            race[gd] = keep
    if "raceInfo" in data:
        page["raceInfo"] = ri
    pri = data.get("priors")
    if pri and pri.get("races"):
        rows = {i: {f: r[f] for f in LAB_PRIOR_FIELDS if f in r} for i, r in enumerate(pri["races"])}
        lab["priorRows"] = {i: v for i, v in rows.items() if v}
        page["priors"] = {
            **pri,
            "races": [{k: v for k, v in r.items() if k not in LAB_PRIOR_FIELDS} for r in pri["races"]],
        }
    lab["raceInfo"] = race
    return page, lab


def build_page(data, out_dir=BUILD):
    os.makedirs(out_dir, exist_ok=True)
    pre = presim({k: v for k, v in data.items() if k != "presim"}, out_dir)
    page, lab = lab_split(data)
    # content-named, like the presim files: a new build never meets an old file in the browser's cache
    body = json.dumps(lab, separators=(",", ":"))
    lab_file = f"lab-{hashlib.sha256(body.encode('utf-8')).hexdigest()[:12]}.json"
    for f in os.listdir(out_dir):
        if re.match(r"lab-[0-9a-f]+\.json$", f):
            os.remove(os.path.join(out_dir, f))
    with open(os.path.join(out_dir, lab_file), "w", encoding="utf-8") as f:
        f.write(body)
    out = inline_page({**page, "presim": pre, "labFile": lab_file})
    # logo files sit next to index.html; link previews need an absolute image URL
    shutil.copytree(os.path.join(HERE, "web", "brand"), os.path.join(out_dir, "brand"), dirs_exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(
            '<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'<meta http-equiv="Content-Security-Policy" content="{content_policy(out)}">\n'
            '<meta name="theme-color" content="#050505">\n'
            '<link rel="icon" type="image/svg+xml" href="brand/fantasy-pit-wall-icon.svg">\n'
            '<link rel="apple-touch-icon" href="brand/apple-touch-icon.png">\n'
            '<meta property="og:title" content="Fantasy Pit Wall">\n'
            '<meta property="og:image" content="https://kylebotho.github.io/pit-wall/brand/fantasy-pit-wall-banner.png">\n'
            '<meta name="twitter:card" content="summary_large_image">\n' + out + "\n</html>\n"
        )
    return len(out)


# ---------------------------------------------------------------- model health


def model_health():
    """How the model did on each certified round (backtest/accuracy.js -> history/<season>/accuracy.json). It reads
    cache/data.json and skips itself when nothing changed; a failure never blocks a build."""
    try:
        res = subprocess.run(
            ["node", "backtest/accuracy.js"], capture_output=True, text=True, encoding="utf-8", cwd=HERE, timeout=600
        )
        print((res.stdout or "").rstrip() or f"  ! model health: {(res.stderr or '').strip()[-300:]}")
    except Exception as e:  # noqa: BLE001
        print(f"  ! model health not updated: {e}")
    # the 2x scorecard (docs/plans/2x-predictions.md): T1-T3 and the floor from the archive and accuracy.json above
    try:
        res = subprocess.run(
            [sys.executable, os.path.join("backtest", "scorecard.py"), "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=HERE,
            timeout=300,
            check=True,
        )
        sc = json.loads(res.stdout)
        write_json(archived("scorecard.json"), sc, indent=1)
        t1 = sc.get("T1") or {}
        print(f"  scorecard: CRPS skill over naive {t1.get('skill', 0):.1%} ({len(sc['rounds'])} rounds)")
    except Exception as e:  # noqa: BLE001 - never blocks a build
        print(f"  ! scorecard not updated: {e}")


def load_model_health():
    """accuracy.json, the 2x scorecard (scorecard.json), the stats team (stats-team.json) and the settings-fit
    proposal (fit.json; both weekly, .github/workflows/fit.yml), the season fold-over's report (season-report.json,
    fold.json; .github/workflows/fold.yml), for the Sim lab and Admin."""
    out = {}
    # report / fold: the season fold-over's comparison of the challengers and what it folded (fold.yml)
    for k, name in (
        ("accuracy", "accuracy.json"),
        ("fit", "fit.json"),
        ("report", "season-report.json"),
        ("fold", "fold.json"),
        ("scorecard", "scorecard.json"),
        ("statsTeam", "stats-team.json"),
    ):
        path = os.path.join(ARCHIVE, name)
        if os.path.exists(path):
            out[k] = read_json(path)
    return out


# ---------------------------------------------------------------- refresh plan

PLAN_FILE = "refresh-plan.json"
PRACTICE_MIN = 60  # a practice session's length (OpenF1 lists only starts for sessions still to come)
# (minutes after a session ends, why): when new data is expected. OpenF1 publishes laps shortly after a session and
# refuses everything while any session is live; F1's leaderboards (line-ups, league points) follow qualifying by
# 1.5-2.5 h (Baku: 13:00 end -> 14:32 feed); certification comes 3-5 h after the race (Baku: ~4.5 h).
AFTER = {
    "practice": [(25, "after {s}: practice laps"), (100, "after {s}: practice laps (second try)")],
    "session": [(20, "after {s}: points and order"), (150, "after {s}: line-ups and league points")],
    "race": [(20, "after the race: results"), (90, "after the race: results and race data"), (180, "after the race")],
}
BEFORE_LOCK = [(60, "before lock: final projection"), (20, "before lock: last projection and prices")]
CERTIFY_EVERY, CERTIFY_FROM, CERTIFY_UNTIL = 30, 210, 12 * 60  # minutes after the race ends
DAILY = "06:17"  # UTC, every day: prices, odds and weather even in a quiet week
# The workflow's own timer (refresh.yml, every 6 h at :47) is only a fallback for when the scheduler stops.
# Once the season is over, a build younger than this already covers that day, so the timer skips and the daily
# entry below is the cadence. A dispatch or a push still refreshes.
OFFSEASON_FALLBACK = timedelta(hours=20)


def refresh_plan(data, now):
    """When the site should rebuild itself: [{at, why}], soonest first, from 12 h ago to 10 days ahead. Read by the
    Supabase function "refresh" (supabase/functions/refresh), which starts the workflow when an entry falls due."""
    out = []

    def add(t, why):
        if now - timedelta(hours=12) <= t <= now + timedelta(days=10):
            out.append((t, why))

    nxt = data.get("next")
    for g in data.get("schedule") or []:
        lock = iso(g["lock"])
        for mins, why in BEFORE_LOCK:
            add(lock - timedelta(minutes=mins), why)
        for s in g["sessions"]:
            end = iso(s.get("end") or s["start"])
            kind = "race" if s["type"] == "Race" else "session"
            for mins, why in AFTER[kind]:
                add(end + timedelta(minutes=mins), why.format(s=s["type"].lower()))
            if kind == "race" and not g.get("certified"):
                for mins in range(CERTIFY_FROM, CERTIFY_UNTIL + 1, CERTIFY_EVERY):
                    add(end + timedelta(minutes=mins), "after the race: waiting for certified points")
        if g["gd"] == nxt:
            for p in data.get("practice") or []:
                end = iso(p["start"]) + timedelta(minutes=PRACTICE_MIN)
                for mins, why in AFTER["practice"]:
                    add(end + timedelta(minutes=mins), why.format(s=p["name"]))
    hh, mm = map(int, DAILY.split(":"))
    day = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    # next is None once the last race has started: the finale is still polled until its points are certified
    # (the loop above, and only inside the 12 h window). After that, one refresh a day.
    season_over = data.get("next") is None and bool(data.get("schedule"))
    daily = "off-season: daily check" if season_over else "daily: prices, odds and weather"
    for k in range(-1, 11):
        add(day + timedelta(days=k), daily)
    plan = sorted({t: why for t, why in sorted(out, reverse=True)}.items())  # one entry per time
    return {
        "generated": now.isoformat(timespec="minutes"),
        "plan": [{"at": t.astimezone(timezone.utc).isoformat(timespec="minutes"), "why": why} for t, why in plan],
    }


def fallback_not_needed(prev, now, event):
    """Whether this run is the 6-hourly cron with nothing to fetch.

    During a season the cron always runs (it is the fallback if the scheduler stops). Once the season is over and
    the cached build is younger than OFFSEASON_FALLBACK, the plan's daily entry is enough."""
    if event != "schedule" or not prev or prev.get("next") is not None or not prev.get("done"):
        return False
    try:
        generated = iso(prev["generated"])
        age = now - generated
    except (TypeError, ValueError, KeyError):
        return False
    return age < OFFSEASON_FALLBACK


def _skip_fallback():
    print(
        "Off-season: a build from the last day is already cached, so this 6-hourly fallback does nothing. "
        "The daily refresh still runs."
    )
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as f:
        f.write("skipped=true\n")


# ---------------------------------------------------------------- main


def collect(prev=None):
    """Fetch everything and build the page data. prev = the previous build's data (health notices compare with it)."""
    now = datetime.now(timezone.utc)
    print("Schedule…")
    schedule, done, nxt, live_gd = load_schedule(now)
    print(f"  completed gamedays: {done[-1] if done else 0}, next: {nxt or 'none (season over)'}, live: {live_gd}")

    print("Fantasy player feeds…")
    feeds, feed_times = load_player_feeds(done, nxt)
    # the next gameday's prices aren't published yet (load_player_feeds used the last round's)
    prices_pending = bool(nxt and done and feeds[nxt] is feeds[done[-1]])
    assets = build_assets(feeds, done, nxt or done[-1])

    print("Jolpica results…")
    results, jolpica_stale = load_results(done)

    print("Player stats (per-round scoring events)…")
    ev_names, track_stats, live = load_playerstats(assets, done, feeds, feed_times, live_gd, results)
    add_lap_refs(track_stats)

    nxt_g = next((g for g in schedule if g["gd"] == nxt), None)
    prac = []
    if nxt_g:
        print("OpenF1 practice…")
        prac = load_practice(nxt_g)
        print(
            "  "
            + ", ".join(
                f"{p['name']}: {len(p['drivers'])} drivers" if p["done"] else f"{p['name']}: pending" for p in prac
            )
        )

    print("Race extras (calendar, OpenF1 race data, weather, market odds)…")
    ext = load_extras(now, schedule, done, nxt_g, results, assets)

    print("Leaderboards…")
    elite = build_elite(assets, schedule)
    print("  global top 500: " + (f"{elite['n']} teams" if elite else "unavailable"))

    data = {
        "generated": now.isoformat(timespec="minutes"),
        "season": SEASON,
        "cfg": CFG,
        "next": nxt,
        "pricesPending": prices_pending,
        "done": done,
        "schedule": schedule,
        "assets": assets,
        "evNames": [{"s": EV_SESSION.get(st, "?"), "n": n, "c": ev_code(st, n)} for st, n in ev_names],
        "practice": prac,
        "trackStats": track_stats,
        "bands": load_bands(),
        "elite": elite,
        "live": live,
        "results": {k: {str(r): v for r, v in sorted(rs.items())} for k, rs in results.items()},
        "jolpicaStale": jolpica_stale,
        **ext,
    }
    data["wxLock"] = load_wx_lock()  # before the freeze: the raincal challenger reads it
    if nxt_g:
        freeze_projection(data, nxt_g)
        lock_snapshot(data, nxt_g)
    data["projHist"] = load_projections()
    data["projRebuilt"] = load_projections("rebuilt")
    log_path = archived("health.json")
    data["health"], log = health.check(data, prev, read_json(log_path) if os.path.exists(log_path) else {}, now)
    write_json(log_path, log, indent=1, sort_keys=True)
    for it in data["health"]["items"]:
        print(f"  health {it['level']}: {it['msg']}")
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--offline", action="store_true", help="rebuild the page from saved data without fetching")
    ap.add_argument("--data", default=os.path.join(CACHE, "data.json"), help="with --offline: the data file")
    ap.add_argument("--out", default=BUILD, help="output folder")
    args = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    if not args.offline and fallback_not_needed(
        read_json(cached("data.json")) if os.path.exists(cached("data.json")) else None,
        datetime.now(timezone.utc),
        os.environ.get("GITHUB_EVENT_NAME"),
    ):
        _skip_fallback()
        return
    if args.offline:
        data = read_json(args.data)
        data["cfg"] = CFG  # the page and engine always use the current config
        data["trackStats"] = add_lap_refs({str(k): v for k, v in data.get("trackStats", {}).items()})
        data["bands"] = load_bands()
        data["skills"] = load_skills(data.get("results") or {}, data.get("raceInfo"))
        data["projRebuilt"] = load_projections("rebuilt")
        data["wxLock"] = load_wx_lock()
    else:
        prev = read_json(cached("data.json")) if os.path.exists(cached("data.json")) else None
        try:
            data = collect(prev)
        except FeedError as e:
            sys.exit(f"Giving up: {e}\nIf this is a block/CAPTCHA, wait before retrying.")
        with open(cached("data.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"), ensure_ascii=False)
        model_health()
    data["modelHealth"] = load_model_health()
    size = build_page(data, args.out)
    write_json(os.path.join(args.out, "health.json"), data.get("health") or {"items": []}, indent=1)
    plan = refresh_plan(data, datetime.now(timezone.utc))
    write_json(os.path.join(args.out, PLAN_FILE), plan, indent=1)
    upcoming = [p for p in plan["plan"] if iso(p["at"]) > datetime.now(timezone.utc)]
    if upcoming:
        print(f"  next refresh: {upcoming[0]['at']} ({upcoming[0]['why']}), {len(upcoming)} planned")
    nxt = data.get("next")
    out = os.path.relpath(args.out, HERE)
    print(f"Built {out}/index.html ({size // 1024} KB), next race: {nxt or 'none (season over)'}")


if __name__ == "__main__":
    main()
