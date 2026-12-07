"""Tests for the Python side: shared feed helpers and the page build. Run:  python -m unittest discover tests"""

import base64
import hashlib
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import f1feeds  # noqa: E402
import health  # noqa: E402
import practice  # noqa: E402
import refresh  # noqa: E402
import telemetry  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tools"))
import health_issue  # noqa: E402


class FeedHelpers(unittest.TestCase):
    def test_feed_time(self):
        self.assertEqual(f1feeds.feed_time({"FeedTime": {"UTCTime": "9/17/2026 1:59:44 PM"}}), "2026-09-17T13:59:44Z")
        self.assertEqual(f1feeds.feed_time({"FeedTime": {"UTCTime": "12/1/2026 12:05:00 AM"}}), "2026-12-01T00:05:00Z")
        self.assertIsNone(f1feeds.feed_time({}))
        self.assertIsNone(f1feeds.feed_time(None))

    def test_vsc_in_either_wording(self):
        # 2026 race control says "VSC DEPLOYED"; the old wording was counted alone until 2026-09-28 (all 0)
        for m in ("VSC DEPLOYED", "VIRTUAL SAFETY CAR DEPLOYED"):
            self.assertTrue(m.startswith(f1feeds.VSC_DEPLOYED))
        self.assertFalse("SAFETY CAR DEPLOYED".startswith(f1feeds.VSC_DEPLOYED))

    def test_ev_code(self):
        self.assertEqual(f1feeds.ev_code("Race", "Race Position Gained"), "R PG")
        self.assertEqual(f1feeds.ev_code("Race", "2nd Fastest Pitstop"), "R FP2")
        self.assertEqual(f1feeds.ev_code("Qualifying", "Qualifying Not Classified"), "Q NC")
        self.assertEqual(f1feeds.ev_code("Sprint Qualifying", "Something new"), "S OTH")

    def test_team_key(self):
        # the page's teamTk (web/js/core.js) must give the same: tests/shared.test.js checks this vector
        self.assertEqual(f1feeds.team_key("guid-example", 2), "b533aeb1cc9b3744")
        self.assertEqual(f1feeds.team_key("guid-example", "2"), "b533aeb1cc9b3744")
        self.assertIsNone(f1feeds.team_key(None, 2))
        self.assertIsNone(f1feeds.team_key("guid-example", None))

    def test_account_key(self):
        # the page's accountKey (web/js/core.js) must give the same: tests/shared.test.js checks this vector
        self.assertEqual(f1feeds.account_key("guid-example"), "e13e0b890006eb4b")
        self.assertIsNone(f1feeds.account_key(None))
        self.assertIsNone(f1feeds.account_key(""))

    def test_optional_feed_missing_is_none(self):
        err = urllib.error.HTTPError("u", 403, "Forbidden", {}, None)
        with mock.patch.object(f1feeds, "_read", side_effect=err), mock.patch.object(f1feeds.time, "sleep"):
            self.assertIsNone(f1feeds.get_optional("https://example.invalid/x"))

    def test_failures_raise_feed_error_after_retries(self):
        calls = []

        def boom(url):
            calls.append(url)
            raise OSError("down")

        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(f1feeds, "_read", boom),
            mock.patch.object(f1feeds.time, "sleep"),
        ):
            with self.assertRaises(f1feeds.FeedError):
                f1feeds.get("https://example.invalid/x", os.path.join(d, "x.json"), attempts=3)
        self.assertEqual(len(calls), 3)

    def test_soft_fetch_falls_back_to_the_cached_copy(self):
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(f1feeds, "_read", side_effect=OSError("401")),
            mock.patch.object(f1feeds.time, "sleep"),
        ):
            p = os.path.join(d, "x.json")
            with self.assertRaises(f1feeds.FeedError):
                f1feeds.get_soft("https://example.invalid/x", p)
            with open(p, "w") as f:
                json.dump([1, 2], f)
            self.assertEqual(f1feeds.get_soft("https://example.invalid/x", p), [1, 2])

    def test_soft_fetch_says_when_its_answer_was_fetched(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(f1feeds.time, "sleep"):
            p = os.path.join(d, "x.json")
            meta = {}
            with mock.patch.object(f1feeds, "_read", return_value="[1]"):
                f1feeds.get_soft("https://example.invalid/x", p, meta=meta)
            self.assertTrue(meta["fresh"])
            with open(p + ".at", "w") as f:
                f.write("2026-09-01T10:00+00:00")
            meta = {}
            with mock.patch.object(f1feeds, "_read", side_effect=OSError("401")):
                self.assertEqual(f1feeds.get_soft("https://example.invalid/x", p, meta=meta), [1])
            # the cached copy keeps its own time, not the time of the failed attempt
            self.assertEqual(meta, {"fresh": False, "at": "2026-09-01T10:00+00:00"})

    def test_a_block_page_is_not_cached_or_retried(self):
        calls = []

        def captcha(url):
            calls.append(url)
            return "<html>Are you a robot?</html>"

        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(f1feeds, "_read", captcha),
            mock.patch.object(f1feeds.time, "sleep"),
        ):
            p = os.path.join(d, "x.json")
            with self.assertRaises(f1feeds.FeedError):
                f1feeds.get("https://example.invalid/x", p, attempts=3)
            self.assertEqual(len(calls), 1)
            self.assertFalse(os.path.exists(p))
            with open(p, "w") as f:
                json.dump([1, 2], f)
            self.assertEqual(f1feeds.get_soft("https://example.invalid/x", p), [1, 2])
            with open(p) as f:
                self.assertEqual(json.load(f), [1, 2])
            with self.assertRaises(f1feeds.FeedError):
                f1feeds.get_optional("https://example.invalid/x")

    def test_jolpica_gets_an_identifying_user_agent(self):
        # Cloudflare answers the shared browser agent with a 403 challenge page; a plain agent gets the JSON
        jolp = f1feeds.user_agent_for("https://api.jolpi.ca/ergast/f1/2026/results.json?limit=100&offset=0")
        other = f1feeds.user_agent_for("https://fantasy.formula1.com/feeds/schedule/raceday_en.json")
        self.assertNotIn("Mozilla", jolp)
        self.assertIn("pit-wall", jolp)
        self.assertEqual(other, f1feeds.UA)
        self.assertIn("Mozilla", other)

    def test_a_bad_saved_copy_is_fetched_again(self):
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(f1feeds, "_read", return_value='{"ok": 1}'),
            mock.patch.object(f1feeds.time, "sleep"),
        ):
            p = os.path.join(d, "x.json")
            with open(p, "w") as f:
                f.write("<html>blocked</html>")
            self.assertEqual(f1feeds.get("https://example.invalid/x", p, reuse=True), {"ok": 1})
            self.assertEqual(f1feeds.get("https://example.invalid/x", p, reuse=True), {"ok": 1})
            self.assertEqual(os.listdir(d), ["x.json"])


class Results(unittest.TestCase):
    def test_rows_in_position_order_whatever_order_jolpica_sends_them(self):
        # R19: the season table's rows came as 1-7, 12, 13, 8, 8, 9 ...
        def row(tla, pos):
            return {"position": str(pos), "Driver": {"code": tla}, "Constructor": {"constructorId": "x", "name": "X"}}

        rows = [row("AAA", 1), row("CCC", 12), row("BBB", 8)]
        page = {
            "RaceTable": {"Races": [{"round": "19", "QualifyingResults": rows, "Results": [], "SprintResults": []}]}
        }
        with mock.patch.object(refresh, "jolpica_pages", return_value=[page]):
            out, stale = refresh.load_results([19])
        self.assertFalse(stale)
        self.assertEqual([r["tla"] for r in out["quali"][19]], ["AAA", "BBB", "CCC"])

    def test_an_incomplete_cache_is_refetched_while_jolpica_answers(self):
        def page(grid):
            row = {
                "position": "1",
                "positionText": "1",
                "grid": grid,
                "number": "1",
                "laps": "58",
                "Driver": {"code": "VER"},
                "Constructor": {"constructorId": "red_bull", "name": "Red Bull"},
            }
            q = {
                "position": "1",
                "Driver": {"code": "VER"},
                "Constructor": {"constructorId": "red_bull", "name": "Red Bull"},
            }
            return {
                "RaceTable": {
                    "Races": [{"round": "23", "Results": [row], "QualifyingResults": [q], "SprintResults": []}]
                }
            }

        calls = []

        def fake(path, n_done, reuse):
            calls.append((path, reuse))
            return [page(None if path == "results" and reuse else "4")]

        with mock.patch.object(refresh, "jolpica_pages", fake):
            out, stale = refresh.load_results([23])
        self.assertEqual(calls, [("results", True), ("results", False), ("qualifying", True), ("sprint", True)])
        self.assertEqual(out["race"][23][0]["grid"], 4)
        self.assertFalse(stale)

    def test_a_jolpica_refusal_keeps_the_previous_rounds_cache(self):
        body = {
            "MRData": {
                "total": "1",
                "RaceTable": {
                    "Races": [
                        {
                            "round": "22",
                            "Results": [
                                {
                                    "position": "1",
                                    "positionText": "1",
                                    "grid": "4",
                                    "number": "1",
                                    "laps": "58",
                                    "Driver": {"code": "VER"},
                                    "Constructor": {"constructorId": "red_bull", "name": "Red Bull"},
                                }
                            ],
                        }
                    ]
                },
            }
        }
        calls = []

        def boom(*a, **k):
            calls.append(a[0] if a else "")
            raise f1feeds.FeedError("403")

        with tempfile.TemporaryDirectory() as d:
            cached = lambda name: os.path.join(d, name)  # noqa: E731
            with open(cached("j_results_22_0.json"), "w", encoding="utf-8") as f:
                json.dump(body, f)
            with (
                mock.patch.object(refresh, "get", boom),
                mock.patch.object(refresh, "cached", cached),
            ):
                out, stale = refresh.load_results(list(range(1, 24)))
        self.assertTrue(stale)
        self.assertEqual(out["race"][22][0]["tla"], "VER")
        self.assertNotIn(23, out["race"])
        self.assertEqual(len(calls), 1)  # one refusal, then the saved pages; no second pass into the block

    def test_a_jolpica_refusal_with_nothing_saved_still_stops_the_build(self):
        with tempfile.TemporaryDirectory() as d:
            with (
                mock.patch.object(refresh, "get", side_effect=f1feeds.FeedError("403")),
                mock.patch.object(refresh, "cached", lambda name: os.path.join(d, name)),
                self.assertRaises(f1feeds.FeedError),
            ):
                refresh.load_results([1])


class PlayerStats(unittest.TestCase):
    def run_stats(self, published):
        """load_playerstats for a card whose stats file 404s; published: it had stats in an earlier build."""
        with tempfile.TemporaryDirectory() as tmp:
            path = lambda *a: os.path.join(tmp, "-".join(a))  # noqa: E731
            if published:
                open(path("playerstats", "1.json"), "w").close()
            feed = [{"PlayerId": "1", "IsActive": "1", "GamedayPoints": 0}]
            with (
                mock.patch.object(refresh, "cached", path),
                mock.patch.object(refresh, "archived", path),
                mock.patch.object(refresh, "get", side_effect=f1feeds.FeedError("404")),
            ):
                return refresh.load_playerstats(
                    [{"id": "1", "kind": "D", "hist": []}], [], {19: feed}, {}, 19, {"race": {}}
                )

    def test_a_new_cards_missing_stats_file_doesnt_stop_the_build(self):
        _, _, live = self.run_stats(published=False)
        self.assertEqual(live["assets"]["1"]["ev"], [])

    def test_a_known_cards_failure_still_stops_it(self):
        with self.assertRaises(f1feeds.FeedError):
            self.run_stats(published=True)


class MarketOdds(unittest.TestCase):
    def test_a_cached_book_keeps_its_own_time(self):
        import extras

        tlas = [f"D{i:02d}" for i in range(12)]

        def fake(url, path, reuse=False, meta=None):
            if "events?" in url:
                return {"events": [{"event_ticker": "KXF1RACE-AZEGP26", "sub_title": "Azerbaijan Grand Prix 26"}]}
            series = url.split("event_ticker=")[1].split("-")[0]
            if meta is not None:
                # the winner book fresh; the others failed and came from the cache, fetched before qualifying
                fresh = series == "KXF1RACE"
                meta.update(fresh=fresh, at="2026-09-19T15:00+00:00" if fresh else "2026-09-18T09:00+00:00")
            ms = [
                {"ticker": f"{series}-AZEGP26-{t}", "yes_bid_dollars": "0.05", "yes_ask_dollars": "0.07"} for t in tlas
            ]
            return {"markets": ms}

        kept = []
        o = extras.odds(fake, lambda n: n, "Azerbaijan Grand Prix", 2026, set(tlas), 22, lambda e, b: kept.append(b))
        self.assertEqual(o["at"], "2026-09-18T09:00+00:00")  # the oldest book decides what the market knew
        self.assertEqual(o["asOf"]["win"], "2026-09-19T15:00+00:00")
        self.assertEqual(sorted(o["stale"]), ["fl", "podium", "pole", "top10"])
        self.assertEqual(list(kept[0]), ["win"])  # only fresh quotes go into the archive


class SessionClassification(unittest.TestCase):
    def test_flags_follow_the_classification_not_openf1s_dnf(self):
        import extras

        num2 = {1: "AAA", 2: "BBB", 3: "CCC", 4: "DDD", 5: "EEE"}
        sprint = [
            {"driver_number": 1, "position": 1, "number_of_laps": 24},
            {"driver_number": 2, "position": 2, "number_of_laps": 22, "dnf": True},  # retired, still classified
            {"driver_number": 3, "position": 3, "number_of_laps": 21},  # under 90% of 24 (21.6 -> 21 laps: in)
            {"driver_number": 4, "position": 4, "number_of_laps": 20},  # not classified, though not flagged
            {"driver_number": 5, "position": None, "number_of_laps": 7, "dsq": True},
        ]
        self.assertEqual(extras.session_flags(sprint, num2, "s"), {"DDD": "dnf", "EEE": "dsq"})
        quali = [
            {"driver_number": 1, "duration": [90.1, 89.9, 89.5]},
            {"driver_number": 2, "duration": [91.0, None, None], "dnf": True},  # crashed after setting a time
            {"driver_number": 3, "duration": [None, None, None]},
            {"driver_number": 4, "duration": [90.5, None, None], "dsq": True},
        ]
        self.assertEqual(extras.session_flags(quali, num2, "q"), {"CCC": "notime", "DDD": "dsq"})
        laps = [{"driver_number": 1, "lap_duration": 92.1}, {"driver_number": 3, "lap_duration": 91.7}, {}]
        self.assertEqual(extras.fastest_lap(laps, num2), "CCC")


class Polymarket(unittest.TestCase):
    def test_weekend_markets_by_round_kind_and_driver(self):
        import collect

        sched = [
            {"gd": 18, "lock": "2026-10-24T16:00:00-05:00", "raceStart": "2026-10-25T15:00:00-05:00"},
            {"gd": 19, "lock": "2026-10-31T15:00:00-06:00", "raceStart": "2026-11-01T14:00:00-06:00"},
        ]
        drivers = {"SAI": "Carlos Sainz", "NOR": "Lando Norris", "COL": "Franco Colapinto", "GAS": "Pierre Gasly"}

        def mk(title, bid, ask, tok, outcomes='["Yes", "No"]'):
            return {
                "groupItemTitle": title,
                "bestBid": bid,
                "bestAsk": ask,
                "outcomePrices": '["0.3", "0.7"]',
                "outcomes": outcomes,
                "clobTokenIds": f'["{tok}", "x"]',
                "liquidityNum": 10,
            }

        events = [
            {
                "slug": "f1-united-states-grand-prix-driver-podium-2026-10-25",
                "markets": [mk("Carlos Sainz Jr.", 0.1, 0.2, "t1"), mk("Lando Norris", None, 0.5, "t2")],
            },
            {
                "slug": "f1-united-states-grand-prix-practice-1-fastest-lap-2026-10-23",
                "markets": [mk("Norris", 0.2, 0.3, "t3")],
            },
            {"slug": "f1-united-states-grand-prix-safety-car-2026-10-25", "markets": [mk("", 0.4, 0.6, "t4")]},
            {
                "slug": "f1-mexican-grand-prix-h2h-2026-11-01",
                "markets": [mk("", 0.4, 0.6, "t5", '["Colapinto", "Gasly"]')],
            },
            {"slug": "2026-f1-drivers-champion", "markets": [mk("Lando Norris", 0.5, 0.6, "t6")]},  # season-long
        ]
        books, tokens = collect.poly_books(events, sched, drivers)
        self.assertEqual(sorted(books), [18, 19])
        self.assertEqual(sorted(books[18]), ["driver-podium", "practice-1-fastest-lap", "safety-car"])
        self.assertEqual(books[18]["driver-podium"]["SAI"][:4], [0.1, 0.2, None, 0.3])
        self.assertEqual(list(books[18]["practice-1-fastest-lap"]), ["NOR"])  # a surname only one driver has
        self.assertEqual(list(books[18]["safety-car"]), ["yes"])
        self.assertEqual(list(books[19]["h2h"]), ["COL > GAS"])
        # depth from the order books: the best bid / ask and their sizes
        answer = [
            {
                "asset_id": "t2",
                "bids": [{"price": "0.02", "size": "100"}],
                "asks": [{"price": "0.99", "size": "5"}, {"price": "0.5", "size": "500"}],
            }
        ]
        collect.poly_depth(books, tokens, answer)
        self.assertEqual(books[18]["driver-podium"]["NOR"], [0.02, 0.5, None, 0.3, None, 10.0, 100.0, 500.0])


class FiaPenalties(unittest.TestCase):
    def test_decisions_to_grid_places(self):
        import collect

        head = "Stewards Decision Document 20 From The Stewards To The Team Manager "
        self.assertEqual(
            collect.parse_decision(
                head + "Decision Drop of 25 grid positions for the next Race in which the driver participates "
                "Reason The penalty is imposed in accordance with Article B8.2.8 ... a 10 grid place penalty ..."
            ),
            25,
        )
        self.assertEqual(collect.parse_decision(head + "Decision Required to start the race from the pit lane."), 99)
        self.assertEqual(collect.parse_decision(head + "Decision Reprimand (driving) Reason ... 5 grid places"), 0)
        self.assertEqual(collect.parse_decision(head + "Decision 3 place grid penalty for the next Sprint."), 0)
        self.assertEqual(collect.event_slug("Azerbaijan Grand Prix", 2026), "2026_azerbaijan_grand_prix")

    def test_decisions_add_up_and_each_pdf_is_read_once(self):
        import collect

        rec = {
            "event": "e",
            "docs": [
                {"title": "Doc 20 - Infringement - Car 14 - PU elements", "url": "a", "published": "T1"},
                {"title": "Doc 34 - Infringement - Car 14 - PU element", "url": "b", "published": "T2"},
                {"title": "Doc 48 - Infringement - Car 11 - Impeding Car 81", "url": "c", "published": "T3"},
                {"title": "Doc 52 - Provisional Starting Grid", "url": "d", "published": "T4"},
            ],
        }
        store, reads = {"x": rec}, []
        texts = {
            "a": "Decision Drop of 25 grid positions",
            "b": "Decision Drop of 5 grid positions",
            "c": "Decision Reprimand",
        }

        def read_bytes(url):
            reads.append(url)
            return texts[url]

        with mock.patch.object(collect, "pdf_text", lambda b: b), mock.patch("os.path.exists", return_value=True):
            args = (lambda *p: "x", lambda p: store[p], lambda p, v, **k: store.__setitem__(p, v), "e", read_bytes)
            pen, at, parts = collect.fia_penalties(*args)
            self.assertEqual(pen, {14: 30})
            self.assertEqual(at, {14: "T2"})
            self.assertEqual(parts, {14: [[25, "T1"], [5, "T2"]]})
            collect.fia_penalties(*args)
        self.assertEqual(reads, ["a", "b", "c"])


class QualifyingRef(unittest.TestCase):
    def test_median_of_the_ten_fastest_best_laps(self):
        """priors.py qref: each driver's best Q1-Q3 lap, the median of the ten fastest; too few times = None."""
        import priors

        self.assertEqual(priors.lap_seconds("1:15.096"), 75.096)
        self.assertEqual(priors.lap_seconds("59.5"), 59.5)
        self.assertIsNone(priors.lap_seconds(""))
        rows = [{"Q1": f"1:{20 + k}.000", "Q2": f"1:{19 + k}.500" if k < 15 else ""} for k in range(20)]
        rows.append({"Q1": ""})  # no time set
        # best laps 79.5, 80.5, ... the ten fastest end at 88.5: median (83.5 + 84.5) / 2
        self.assertEqual(priors.qualifying_ref(rows), 84.0)
        self.assertIsNone(priors.qualifying_ref(rows[:4]))


class ScLaps(unittest.TestCase):
    def test_safety_car_windows_by_lap(self):
        """The timed safety car's data: [deployed lap, in lap] per safety car, VSCs left out, an unclosed one open."""
        import laps

        def m(t, lap, msg):
            return {"date": f"2026-09-20T12:{t:02d}:00Z", "lap_number": lap, "message": msg}

        rc = [
            m(1, 3, "VSC DEPLOYED"),
            m(2, 4, "VSC ENDING"),
            m(10, 22, "SAFETY CAR DEPLOYED"),
            m(11, 23, "SAFETY CAR DEPLOYED"),  # repeated while it's out: the same one
            m(15, 27, "SAFETY CAR IN THIS LAP"),
            m(30, 51, "SAFETY CAR DEPLOYED"),
        ]
        self.assertEqual(laps.sc_laps(rc), [[22, 27, "in"], [51, None, "open"]])
        self.assertEqual(laps.sc_laps([]), [])

    def test_a_red_flag_ends_the_safety_car(self):
        """Fifth review: Australia 2023's race control (safety cars on laps 1, 7 and 54, the last two stopped by red
        flags) was read as [1, 3], [7, open]: the lap-54 one, the last, was lost."""
        import laps

        def m(t, lap, msg, flag=None):
            return {"date": f"2023-04-02T05:{t:02d}:00Z", "lap_number": lap, "message": msg, "flag": flag}

        rc = [
            m(1, 1, "SAFETY CAR DEPLOYED"),
            m(5, 3, "SAFETY CAR IN THIS LAP"),
            m(6, 3, "TRACK CLEAR", "CLEAR"),
            m(10, 7, "SAFETY CAR DEPLOYED"),
            m(12, 8, "RED FLAG", "RED"),
            m(20, 9, "RACE WILL RESUME AT 15:33 - STANDING START PROCEDURE"),
            m(40, 54, "SAFETY CAR DEPLOYED"),
            m(42, 55, "RED FLAG", "RED"),
            m(50, 58, "SAFETY CAR WILL ENTER PITS: ROLLING START PROCEDURE"),
            m(55, 58, "CHEQUERED FLAG", "CHEQUERED"),
        ]
        self.assertEqual(laps.sc_laps(rc), [[1, 3, "in"], [7, 8, "red"], [54, 55, "red"]])
        # the real cached file, where there is one
        p = os.path.join(ROOT, "cache", "of_rc_7787.json")
        if os.path.exists(p):
            self.assertEqual([s[0] for s in laps.sc_laps(refresh.read_json(p))], [1, 7, 54])


class HierPace(unittest.TestCase):
    def test_pooled_pace_of_a_round_never_sees_a_later_one(self):
        """pool_rounds (the racepool challenger's input): round k's pooled pace is the same whether the season stops
        at k or runs on, so the walk-forward and the frozen forecasts never use a later race."""
        import shutil

        import laps

        src = os.path.join(ROOT, "history", "2026", "laps")
        if not os.path.isdir(src) or len(os.listdir(src)) < 5:
            self.skipTest("no lap archive")
        gds = sorted(int(f[2:4]) for f in os.listdir(src) if re.match(r"gd\d\d\.json$", f))[:6]
        with tempfile.TemporaryDirectory() as d:

            def archived(*p):
                return os.path.join(d, *p)

            os.makedirs(archived("laps"))
            os.makedirs(archived("races"))
            for gd in gds:
                shutil.copy(os.path.join(src, f"gd{gd:02d}.json"), archived("laps", f"gd{gd:02d}.json"))
                refresh.write_json(archived("races", f"gd{gd:02d}.json"), {"race": {}})
            k = gds[3]
            laps.pool_rounds(archived, refresh.read_json, refresh.write_json, [g for g in gds if g <= k])
            early = refresh.read_json(archived("races", f"gd{k:02d}.json"))["race"].get("pacePool")
            self.assertTrue(early)
            wrote = laps.pool_rounds(archived, refresh.read_json, refresh.write_json, gds)
            self.assertNotIn(k, wrote)  # unchanged: nothing to rewrite
            self.assertEqual(refresh.read_json(archived("races", f"gd{k:02d}.json"))["race"]["pacePool"], early)

    def test_pooled_pace_is_revoked_with_its_source(self):
        """Fifth review: a round whose lap records fail the FastF1 check afterwards kept its old pacePool (the pooling
        pass skipped it and the engine used it at full weight). Now it's removed, with its errors and version."""
        import shutil

        import laps

        src = os.path.join(ROOT, "history", "2026", "laps")
        if not os.path.isdir(src) or len(os.listdir(src)) < 5:
            self.skipTest("no lap archive")
        gds = sorted(int(f[2:4]) for f in os.listdir(src) if re.match(r"gd\d\d\.json$", f))[:4]
        with tempfile.TemporaryDirectory() as d:

            def archived(*p):
                return os.path.join(d, *p)

            os.makedirs(archived("laps"))
            os.makedirs(archived("races"))
            for gd in gds:
                shutil.copy(os.path.join(src, f"gd{gd:02d}.json"), archived("laps", f"gd{gd:02d}.json"))
                refresh.write_json(archived("races", f"gd{gd:02d}.json"), {"race": {}})
            laps.pool_rounds(archived, refresh.read_json, refresh.write_json, gds)
            k = gds[-1]
            race = refresh.read_json(archived("races", f"gd{k:02d}.json"))["race"]
            self.assertTrue(race.get("pacePool") and race.get("paceSePool") and race.get("pacePoolV"))
            # the round's lap records now fail the cross-check
            lp = archived("laps", f"gd{k:02d}.json")
            rec = refresh.read_json(lp)
            rec["race"].setdefault("quality", {})["ff"] = {"ok": False}
            refresh.write_json(lp, rec)
            wrote = laps.pool_rounds(archived, refresh.read_json, refresh.write_json, gds)
            self.assertIn(k, wrote)
            race = refresh.read_json(archived("races", f"gd{k:02d}.json"))["race"]
            self.assertFalse(any(f in race for f in laps.POOL_FIELDS))

    def test_pooling_follows_the_spread_between_races(self):
        import laps

        n = len(laps.HIER_TERMS)

        def fit(b, v, support=100):
            return {"ctx": [b] * n, "ctxVar": [v] * n, "support": [support] * n}

        # races that agree within their errors: tau 0, the mean is the precision-weighted one
        mu, tau2 = laps.pool_terms([fit(1.0, 0.01), fit(1.1, 0.01), fit(0.9, 0.01)])
        self.assertAlmostEqual(mu[0], 1.0)
        self.assertAlmostEqual(tau2[0], 0.0)
        # races far apart against their errors: tau2 about their spread (variance 1)
        mu, tau2 = laps.pool_terms([fit(0.0, 1e-4), fit(1.0, 1e-4), fit(2.0, 1e-4)])
        self.assertAlmostEqual(mu[0], 1.0, places=3)
        self.assertAlmostEqual(tau2[0], 1.0, places=2)
        # too few races, or too few laps on the term: not pooled
        self.assertEqual(laps.pool_terms([fit(1, 0.1), fit(2, 0.1)]), ([None] * n, [None] * n))
        self.assertIsNone(laps.pool_terms([fit(1, 0.1, 5)] * 4)[0][0])


class GridLedger(unittest.TestCase):
    """collect.grid_ledger (fifth review): each stewards' grid penalty with the race it's for."""

    SCHED = [
        {"gd": 1, "raceStart": "2026-03-08T15:00:00+11:00"},  # 04:00 UTC
        {"gd": 2, "raceStart": "2026-03-15T15:00:00+08:00"},  # 07:00 UTC
        {"gd": 3, "raceStart": "2026-03-29T14:00:00+09:00"},
    ]

    def ledger(self, docs, raced=None):
        import collect

        return collect.grid_ledger(self.SCHED, lambda g: docs.get(g["gd"]), lambda gd: {4: "NOR", 1: "VER"}, raced)

    def doc(self, title, grid, pub):
        return {"title": title, "grid": grid, "published": pub, "url": title}

    def test_before_the_race_it_is_this_race_after_it_the_next(self):
        docs = {
            1: [
                self.doc("Doc 20 - Infringement - Car 4 - PU elements", 10, "2026-03-07T10:00+00:00"),
                self.doc("Doc 60 - Infringement - Car 1 - Collision with Car 4", 5, "2026-03-08T06:00+00:00"),
                self.doc("Doc 61 - Infringement - Car 4 - Speeding", 0, "2026-03-08T06:10+00:00"),  # no grid drop
            ]
        }
        got = {(e["tla"], e["target"], e["places"]) for e in self.ledger(docs)}
        self.assertEqual(got, {("NOR", 1, 10), ("VER", 2, 5)})

    def test_a_driver_who_misses_the_next_race_serves_it_at_the_one_after(self):
        docs = {1: [self.doc("Doc 60 - Infringement - Car 1 - Collision", 5, "2026-03-08T06:00+00:00")]}
        (e,) = self.ledger(docs, raced=lambda gd, t: False if gd == 2 else None)
        self.assertEqual(e["target"], 3)
        # a penalty for this race lapses if he doesn't start: not carried
        docs = {2: [self.doc("Doc 68 - Infringement - Car 1 - Parc Ferme", 99, "2026-03-15T04:41+00:00")]}
        (e,) = self.ledger(docs, raced=lambda gd, t: False)
        self.assertEqual(e["target"], 2)

    def test_a_correction_replaces_the_decision_it_corrects(self):
        import collect

        docs = {
            1: [
                self.doc("Doc 22 - Infringement - Car 4 - Change to PU element", 10, "2026-03-07T10:00+00:00"),
                self.doc(
                    "Doc 44 - Corrected Infringement - Car 4 - Change to PU element", 30, "2026-03-07T12:00+00:00"
                ),
                self.doc("Doc 30 - Infringement - Car 1 - PU", 10, "2026-03-07T11:00+00:00"),
                self.doc("Doc 45 - Corrected Infringement - Car 1 - PU", 0, "2026-03-07T12:30+00:00"),  # withdrawn
            ]
        }
        led = self.ledger(docs)
        self.assertEqual([(e["tla"], e["places"]) for e in led], [("NOR", 30)])
        self.assertEqual(collect.ledger_penalties(led, 1)[0], {"NOR": 30})
        # only what was published before a given time (the backtest's "known at lock")
        self.assertEqual(collect.ledger_penalties(led, 1, before="2026-03-07T11:00+00:00")[0], {})

    def test_sprint_only_penalties_are_not_grid_penalties_for_the_race(self):
        import collect

        head = "The Stewards ... Decision "
        self.assertEqual(collect.parse_decision(head + "3 place grid penalty for the next Sprint."), 0)


class FiaTech(unittest.TestCase):
    TEAMS = {
        "_comment": "",
        "Red Bull Racing": {"code": "RED"},
        "Racing Bulls": {"code": "VRB"},
        "Audi": {"code": "AUD"},
    }

    def test_a_past_events_nested_title_is_plain_text(self):
        import collect

        page = (
            '<a href="/system/files/decision-document/2026_monaco_grand_prix_-_car_presentation_submissions.pdf">'
            '<div class="title"><div class="field"><div class="field-items"><div class="field-item even">Doc 15 - Car '
            "Presentation Submissions</div></div></div></div>"
            '<span class="date-display-single">05.06.26 11:00</span> CET'
        )
        (row,) = collect.parse_fia(page)
        self.assertEqual((row["doc"], row["title"]), (15, "Doc 15 - Car Presentation Submissions"))
        self.assertEqual(row["event"], "2026_monaco_grand_prix")
        self.assertEqual(collect.tech_kind(row["title"]), "upgrades")
        # the parts list, not the stewards' parc-fermé decisions
        self.assertEqual(collect.tech_kind("Doc 57 - Parts and Parameters replaced during Parc Ferme"), "parcFerme")
        self.assertIsNone(collect.tech_kind("Doc 50 - Infringement - Car 11 - Changes made under Parc Ferme"))
        self.assertIsNone(collect.tech_kind("Doc 40 - Parc Ferme Issues"))

    def test_power_unit_tables(self):
        import collect

        used = (
            "24 - 26 September 2026\nN° Car Driver ICE TC EXH MGU\n-K ES PU-\nCE\n"
            "14 Aston Martin Aramco Honda Fernando Alonso 4 4 2 5 6 6 8 \n"
            "27 Audi Nico Hülkenber g 4 4 4 3 1 1 5 \n"
            "30 Red Bull Racing RB Ford Liam Lawson  6  6  6  4 4 4 7 \n"  # some PDFs space columns unevenly
        )
        self.assertEqual(
            collect.parse_pu_used(used)[14], {"ICE": 4, "TC": 4, "EXH": 2, "MGU-K": 5, "ES": 6, "PU-CE": 6, "PU-ANC": 8}
        )
        self.assertEqual(len(collect.parse_pu_used(used)), 3)
        new = (
            "start the fifteenth Competition of the 2026 Formula One World \nChampionship with a new internal "
            "combustion engine (ICE): \n \nNumber Car Driver Previously used ICE \n41 Racing Bulls RB Ford Arvid "
            "Lindblad 3 \n14 Aston Martin Aramco Honda Fernando Alonso 4 \n \nThe internal combustion engine used by "
            "Fernando Alonso is the fifth (5th) of the four (4) new \n2026 Formula One Sporting Regulations. \n"
            "Championship with a new energy store unit (ES): \nNumber Car Driver Previously used ES \n"
            "81 McLaren Mercedes Oscar Piastri 2 \n"
            "The following driver is using a new MGU-Kinetic (MGU-K)  for the remainder of the \nCompetition: \n"
            "Number Car Driver Previously used MGU-K \n    \n18 Aston Martin Aramco Honda Lance Stroll 6 \n"
            # a heading the header doesn't match: skipped, not read as the element before
            "The following driver is using a new thing (XYZ) for the remainder: \n"
            "Number Car Driver Previously used ES \n18 Aston Martin Aramco Honda Lance Stroll 9 \n"
        )
        self.assertEqual(collect.parse_pu_new(new), {41: {"ICE": 3}, 14: {"ICE": 4}, 81: {"ES": 2}, 18: {"MGU-K": 6}})
        # the same car given two counts for one element: unknown, not the last one read
        twice = "a new energy store (ES): \nNumber Car Driver Previously used ES \n5 Audi Gabriel Bortoleto 2 \n"
        self.assertEqual(collect.parse_pu_new(twice + twice.replace(" 2 ", " 3 ")), {})

    def test_new_power_unit_elements_real_documents(self):
        """Fourth review: "( PU-ANC)" (a space inside the brackets) went unrecognised and its table was read as
        MGU-K, overwriting Stroll's 4 with 6 (Spain) and giving Pérez's PU-ANC to MGU-K (Monaco)."""
        import collect

        def doc(event, name):
            p = os.path.join(ROOT, "history", "2026", "fia", "text", event, name)
            if not os.path.exists(p):
                self.skipTest("no archived FIA text")
            with open(p, encoding="utf-8") as f:
                return f.read().replace("\xa0", " ")

        spain = doc("2026_spanish_grand_prix", "2026_spanish_grand_prix_-_new_pu_elements_for_this_competition.txt")
        self.assertEqual(collect.parse_pu_new(spain), {18: {"ICE": 4, "TC": 4, "ES": 5, "MGU-K": 4, "PU-ANC": 6}})
        monaco = doc("2026_monaco_grand_prix", "2026_monaco_grand_prix_-_new_pu_elements_for_this_competition_1.txt")
        self.assertEqual(collect.parse_pu_new(monaco), {23: {"ES": 1, "PU-CE": 1}, 1: {"MGU-K": 1}, 11: {"PU-ANC": 2}})

    def test_fia_event_file_under_the_fias_own_name(self):
        import collect

        with tempfile.TemporaryDirectory() as d:

            def archived(*p):
                return os.path.join(d, *p)

            os.makedirs(archived("fia"))
            for f in ["2026_barcelona-catalunya_grand_prix.json", "2026_monaco_grand_prix.json"]:
                open(archived("fia", f), "w").close()
            aliases = {"Barcelona Grand Prix": ["Barcelona-Catalunya Grand Prix"]}
            path = collect.fia_event_path
            self.assertEqual(
                os.path.basename(path("Barcelona Grand Prix", 2026, archived, aliases)),
                "2026_barcelona-catalunya_grand_prix.json",
            )
            self.assertEqual(
                os.path.basename(path("Monaco Grand Prix", 2026, archived, aliases)), "2026_monaco_grand_prix.json"
            )
            # none yet: its own name's path
            self.assertEqual(
                os.path.basename(path("Qatar Grand Prix", 2026, archived, {})), "2026_qatar_grand_prix.json"
            )

    def test_upgrades_count_wrapped_items_and_teams_with_none(self):
        import collect

        text = (
            "Car Presentation – Azerbaijan Grand Prix \nVisa Cash App Racing Bulls F1 Team \n  Updated \ncomponent \n"
            "(min 20, max 100 words) \n1 Front Wing Performance - \nFlow Conditioning New front wing \n2 Front Corner "
            "Performance - \nthe floor to perform effectively. 3 Front \nSuspension \nReliability \n"
            "Car Presentation – Azerbaijan Grand Prix \nOracle Red Bull Racing \n \nNo updates submitted for this "
            "event. \nCar Presentation - Azerbaijan Grand Prix \nSomeone New \n1 Floor Circuit specific \n"
        )
        self.assertEqual(
            collect.parse_upgrades(text, self.TEAMS),
            {
                "VRB": {"n": 3, "reasons": {"Performance": 2, "Reliability": 1}},
                "RED": {"n": 0, "reasons": {}},
                "Someone New": {"n": 1, "reasons": {"Circuit specific": 1}},
            },
        )
        # a header with only part of the name ("HAAS" for "Haas F1 Team")
        self.assertEqual(collect.team_code("HAAS", {"Haas F1 Team": {"code": "HAA"}}), "HAA")

    def test_parc_ferme_parts_per_car_across_a_page_break(self):
        import collect

        text = (
            "McLaren\xa0Mercedes:\n\xa0\nCar\xa081:\xa0\xa0\xa0Steering\xa0wheel\n\xa0\nRed Bull Racing RB Ford:\n"
            "Car 03:           Fuel pump\n                        ICE (new)\n \nFrom The FIA Formula 1 Technical "
            "Delegate\nDocument 57\nTime 13:50\nCar 06:           Clutch sensor\n \nFerrari:\n"
        )
        self.assertEqual(
            collect.tech_summary("parcFerme", text, {}),
            {81: ["Steering wheel"], 3: ["Fuel pump", "ICE (new)"], 6: ["Clutch sensor"]},
        )

    def test_tyres(self):
        import collect

        text = "Wet\nCompound\nC4\nC3\nC5\nQ3 tyre\nC5\nMandatory race tyres\nC3\nC4\n10\n12"
        self.assertEqual(collect.parse_tyres(text), {"compounds": ["C3", "C4", "C5"], "q3": "C5", "race": ["C3", "C4"]})
        self.assertEqual(collect.parse_tyres("no table"), {})

    def test_each_pdf_is_read_once_and_new_pu_adds_up(self):
        import tempfile

        import collect

        with tempfile.TemporaryDirectory() as tmp:

            def archived(*p):
                path = os.path.join(tmp, *p)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                return path

            def read_json(p):
                with open(p, encoding="utf-8") as f:
                    return json.load(f)

            def write_json(p, v, **k):
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(v, f)

            docs = [
                {"doc": 14, "title": "Doc 14 - New PU Elements", "url": "u/a.pdf", "published": "T1"},
                {"doc": 20, "title": "Doc 20 - Infringement - Car 14", "url": "u/x.pdf", "published": "T2"},
                {"doc": 33, "title": "Doc 33 - New PU Elements", "url": "u/b.pdf", "published": "T3"},
            ]
            write_json(archived("fia", "e.json"), {"event": "e", "docs": docs})
            texts = {
                "u/a.pdf": "Championship with a new turbocharger (TC): \nNumber Car Driver Previously used TC \n"
                "14 Aston Martin Fernando Alonso 4 \n",
                "u/b.pdf": "Championship with a new exhaust set (EXH): \nNumber Car Driver Previously used EXH \n"
                "14 Aston Martin Fernando Alonso 2 \n",
            }
            reads = []

            def read_bytes(url):
                reads.append(url)
                return texts[url]

            with mock.patch.object(collect, "pdf_text", lambda b: b):
                self.assertEqual(collect.fia_tech(archived, read_json, write_json, read_bytes, self.TEAMS, most=1), 1)
                self.assertEqual(collect.fia_tech(archived, read_json, write_json, read_bytes, self.TEAMS), 1)
                self.assertEqual(collect.fia_tech(archived, read_json, write_json, read_bytes, self.TEAMS), 0)
            self.assertEqual(reads, ["u/a.pdf", "u/b.pdf"])
            rec = read_json(archived("fia", "e.json"))
            self.assertEqual(rec["tech"], {"puNew": {"14": {"TC": 4, "EXH": 2}}})
            self.assertTrue(os.path.exists(archived("fia", "text", "e", "b.txt")))


class LockSnapshot(unittest.TestCase):
    def test_written_until_lock_then_read_back(self):
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(refresh, "archived", lambda *p: os.path.join(d, p[-1])),
        ):
            data = {
                "weather": {"16": {"q": 0.1}},
                "weekend": {"penalties": {"VER": 5}, "penAt": {"VER": "T"}},
                "practice": [{"name": "FP3"}],
                "bands": {},
            }
            refresh.lock_snapshot(data, {"gd": 16, "lock": "2999-01-01T00:00:00+00:00"})
            self.assertNotIn("lockSnap", data)
            later = {**data, "weather": {"16": {"q": 1}}}
            refresh.lock_snapshot(later, {"gd": 16, "lock": "2000-01-01T00:00:00+00:00"})
            snap = later["lockSnap"]
            self.assertEqual(
                (snap["weather"], snap["penalties"], snap["practice"]), ({"q": 0.1}, {"VER": 5}, [{"name": "FP3"}])
            )


class ForecastRecord(unittest.TestCase):
    def test_input_hashes_show_which_input_changed(self):
        data = {"assets": [{"id": "1"}], "odds": {"win": {"NOR": 0.3}}, "generated": "x"}
        a = refresh.input_hashes(data)
        b = refresh.input_hashes({**data, "odds": {"win": {"NOR": 0.31}}, "generated": "y"})
        self.assertEqual(set(a), set(refresh.RECORD_INPUTS))
        self.assertEqual([k for k in a if a[k] != b[k]], ["odds"])

    def test_partial_kalshi_book_keeps_room_for_missing_drivers(self):
        import extras

        full = extras._norm({t: 0.2 for t in "ABCDEFGHIJ"}, 3, field=10)
        self.assertAlmostEqual(sum(full.values()), 3, places=3)
        part = extras._norm({t: 0.2 for t in "ABCDEF"}, 3, field=10)
        self.assertLess(sum(part.values()), 3)  # the 4 missing drivers keep a share
        self.assertAlmostEqual(part["A"], 3 * 0.2 / (1.2 + 4 * 0.1), places=3)


class Config(unittest.TestCase):
    def test_jolpica_map_covers_old_and_new_names(self):
        self.assertEqual(refresh.JOLPICA_TEAM["sauber"], "Audi")
        self.assertEqual(refresh.JOLPICA_TEAM["rb"], "Racing Bulls")


class RefreshPlan(unittest.TestCase):
    # a weekend like Baku's: qualifying Fri 12:00-13:00 UTC (the lock), race Sat 11:00-13:00, practice before
    DATA = {
        "next": 15,
        "schedule": [
            {
                "gd": 15,
                "lock": "2026-09-25T12:00:00+00:00",
                "certified": False,
                "sessions": [
                    {"type": "Qualifying", "start": "2026-09-25T12:00:00+00:00", "end": "2026-09-25T13:00:00+00:00"},
                    {"type": "Race", "start": "2026-09-26T11:00:00+00:00", "end": "2026-09-26T13:00:00+00:00"},
                ],
            }
        ],
        "practice": [{"name": "Practice 3", "start": "2026-09-25T08:30:00+00:00", "done": False}],
    }

    def plan(self, now, data=None):
        return {p["at"]: p["why"] for p in refresh.refresh_plan(data or self.DATA, now)["plan"]}

    def test_session_driven_times(self):
        from datetime import datetime, timezone

        p = self.plan(datetime(2026, 9, 24, 12, tzinfo=timezone.utc))
        self.assertIn("after Practice 3", p["2026-09-25T09:55+00:00"])
        self.assertIn("before lock", p["2026-09-25T11:00+00:00"])
        self.assertIn("before lock", p["2026-09-25T11:40+00:00"])
        self.assertIn("after qualifying", p["2026-09-25T13:20+00:00"])
        self.assertIn("line-ups", p["2026-09-25T15:30+00:00"])
        self.assertIn("after the race", p["2026-09-26T13:20+00:00"])
        self.assertIn("certified", p["2026-09-26T16:30+00:00"])
        self.assertIn("daily", p["2026-09-24T06:17+00:00"])
        self.assertEqual(list(p), sorted(p))

    def test_a_certified_finale_leaves_a_daily_off_season_cadence(self):
        from copy import deepcopy
        from datetime import datetime, timezone

        d = deepcopy(self.DATA)
        d["next"] = None
        d["schedule"][0]["certified"] = True
        p = self.plan(datetime(2026, 9, 28, 12, tzinfo=timezone.utc), d)
        self.assertFalse([w for w in p.values() if "certified" in w or "after the race" in w])
        self.assertIn("off-season", p["2026-09-28T06:17+00:00"])

    def test_an_uncertified_finale_is_polled_only_inside_the_window(self):
        from copy import deepcopy
        from datetime import datetime, timezone

        d = deepcopy(self.DATA)
        d["next"] = None
        # 4 h after the 13:00 end: still inside the certification window
        p = self.plan(datetime(2026, 9, 26, 17, tzinfo=timezone.utc), d)
        self.assertTrue([w for w in p.values() if "certified" in w])
        # the window is 12 h of slots, and the plan only keeps the last 12 h, so a day later it has stopped
        p = self.plan(datetime(2026, 9, 27, 14, tzinfo=timezone.utc), d)
        self.assertFalse([w for w in p.values() if "certified" in w])
        self.assertIn("off-season", p["2026-09-27T06:17+00:00"])

    def test_off_season_fallback_cron_skips_a_fresh_build(self):
        from datetime import datetime, timezone

        prev = {"next": None, "done": [23], "generated": "2026-12-07T06:20+00:00"}
        noon = datetime(2026, 12, 7, 12, 47, tzinfo=timezone.utc)
        self.assertTrue(refresh.fallback_not_needed(prev, noon, "schedule"))
        self.assertFalse(refresh.fallback_not_needed(prev, noon, "workflow_dispatch"))
        self.assertFalse(refresh.fallback_not_needed(prev, noon, "push"))
        self.assertFalse(refresh.fallback_not_needed({**prev, "next": 23}, noon, "schedule"))
        self.assertFalse(refresh.fallback_not_needed({**prev, "done": []}, noon, "schedule"))
        # a day later the cron is the fallback again, in case the daily run never happened
        later = datetime(2026, 12, 8, 6, 47, tzinfo=timezone.utc)
        self.assertFalse(refresh.fallback_not_needed(prev, later, "schedule"))
        self.assertFalse(refresh.fallback_not_needed({"done": [23]}, noon, "schedule"))

    def test_certified_race_stops_polling_and_old_entries_drop(self):
        from copy import deepcopy
        from datetime import datetime, timezone

        d = deepcopy(self.DATA)
        d["schedule"][0]["certified"] = True
        p = self.plan(datetime(2026, 9, 26, 18, tzinfo=timezone.utc), d)
        self.assertFalse([w for w in p.values() if "certified" in w])
        self.assertNotIn("2026-09-25T13:20+00:00", p)  # more than 12 h ago


class Health(unittest.TestCase):
    # one finished round (race Sat 11:00-13:00 UTC) and the next one
    def data(self, **kw):
        d = {
            "done": [15],
            "next": 16,
            "schedule": [
                {
                    "gd": 15,
                    "name": "Azerbaijan Grand Prix",
                    "lock": "2026-09-25T12:00:00+00:00",
                    "raceStart": "2026-09-26T11:00:00+00:00",
                    "certified": True,
                    "sessions": [
                        {
                            "type": "Qualifying",
                            "start": "2026-09-25T12:00:00+00:00",
                            "end": "2026-09-25T13:00:00+00:00",
                        },
                        {"type": "Race", "start": "2026-09-26T11:00:00+00:00", "end": "2026-09-26T13:00:00+00:00"},
                    ],
                },
                {
                    "gd": 16,
                    "name": "Bahrain Grand Prix",
                    "lock": "2026-10-03T08:00:00+00:00",
                    "raceStart": "2026-10-04T07:00:00+00:00",
                    "sessions": [
                        {
                            "type": "Qualifying",
                            "start": "2026-10-03T16:00:00+08:00",
                            "end": "2026-10-03T17:00:00+08:00",
                        },
                        {"type": "Race", "start": "2026-10-04T07:00:00+00:00", "end": "2026-10-04T09:00:00+00:00"},
                    ],
                },
            ],
            "results": {"race": {"15": [{"tla": "RUS", "grid": 1}]}, "quali": {"15": []}},
            "raceInfo": {"15": {}},
            "weather": {"16": {"ens": {"q": 0.1, "r": 0.1, "qr": 0.02, "n": 51}}},
            "projHist": {"15": {}},
            "elite": {"history": [{"gd": 15, "est": False}]},
            "evNames": [{"s": "R", "n": "Race Position", "c": "R POS"}],
            "assets": [{"id": "1", "kind": "D", "name": "A", "team": "T", "price": 10, "active": True}],
        }
        d.update(kw)
        return d

    def at(self, s):
        from datetime import datetime

        return datetime.fromisoformat(s)

    def ids(self, data, now):
        return {i: lv for i, lv, _ in health.problems(data, self.at(now))}

    def test_a_clean_weekend_has_no_problems(self):
        self.assertEqual(self.ids(self.data(), "2026-09-28T12:00:00+00:00"), {})

    def test_a_jolpica_outage_is_reported_when_the_build_used_the_cache(self):
        got = self.ids(self.data(jolpicaStale=True), "2026-09-28T12:00:00+00:00")
        self.assertEqual(got, {"jolpica:stale": "warn"})

    def test_the_automatic_data_of_batches_3_and_4_is_watched(self):
        # a race block without the lap model a day after the race; a forecast without the ensemble
        d = self.data(raceInfo={"15": {"race": {"pace": {}}}}, weather={"16": {"q": 0.2}})
        self.assertEqual(self.ids(d, "2026-09-28T12:00:00+00:00"), {"laps:15": "warn", "ensemble:16": "warn"})
        ok = {"race": {"pace": {}, "paceCtx": {}, "retirements": {}}}
        self.assertEqual(self.ids(self.data(raceInfo={"15": ok}), "2026-09-28T12:00:00+00:00"), {})

    def test_unread_fia_technical_documents(self):
        d = self.data(fiaRead={"gd": 15, "kinds": ["tyres"]})
        self.assertEqual(self.ids(d, "2026-09-27T12:00:00+00:00"), {})  # 1 day after: still being read
        self.assertEqual(self.ids(d, "2026-09-28T12:00:00+00:00"), {"fia:15": "warn"})
        d = self.data(fiaRead={"gd": 15, "kinds": ["parcFerme", "puUsed", "upgrades"]})
        self.assertEqual(self.ids(d, "2026-09-28T12:00:00+00:00"), {})

    def test_missing_results_uncertified_points_and_unknown_events(self):
        d = self.data(
            results={"race": {}, "quali": {"15": []}}, evNames=[{"s": "R", "n": "Pit lane bonus", "c": "R OTH"}]
        )
        d["schedule"][0]["certified"] = False
        # 1 h after the race: too early for any of them
        self.assertEqual(self.ids(d, "2026-09-26T14:00:00+00:00"), {"event:R:Pit lane bonus": "warn"})
        got = self.ids(d, "2026-09-27T02:00:00+00:00")
        self.assertEqual(got["results:15"], "error")
        self.assertEqual(got["certified:15"], "warn")

    def test_no_projection_frozen_at_lock_and_the_stand_in_grid(self):
        d = self.data(projHist={"15": {}})
        d["results"]["race"]["15"] = [{"tla": "RUS", "grid": 1, "gridFromQuali": True}]
        got = self.ids(d, "2026-10-03T10:00:00+00:00")
        self.assertEqual(got["projection:16"], "error")
        self.assertEqual(got["grid:15"], "warn")

    def test_notices_for_cards_and_schedule_changes(self):
        prev = self.data()
        now = self.data(
            assets=[
                {"id": "1", "kind": "D", "name": "A", "team": "U", "price": 10, "active": False},
                {"id": "2", "kind": "D", "name": "B", "team": "T", "price": 5, "active": True},
            ]
        )
        # the same moment written with another offset is not a change; a real move is
        now["schedule"][1]["sessions"][0]["start"] = "2026-10-03T08:00:00+00:00"
        now["schedule"][1]["sessions"][1]["start"] = "2026-10-04T08:00:00+00:00"
        msgs = " | ".join(m for _, m in health.notices(now, prev))
        self.assertIn("New card: B (T)", msgs)
        self.assertIn("A (U) is now inactive", msgs)
        self.assertIn("A moved from T to U", msgs)
        self.assertIn("Race moved from", msgs)
        self.assertNotIn("Qualifying moved", msgs)
        self.assertEqual(health.notices(now, None), [])

    def test_first_seen_is_kept_and_notices_expire(self):
        prev = self.data()
        now = self.data(
            assets=prev["assets"] + [{"id": "2", "kind": "D", "name": "B", "team": "T", "price": 5, "active": True}]
        )
        now["schedule"][0]["certified"] = False
        h, log = health.check(now, prev, {}, self.at("2026-09-27T02:00:00+00:00"))
        self.assertEqual([i["level"] for i in h["items"]], ["warn", "notice"])
        h, log = health.check(now, now, log, self.at("2026-09-28T02:00:00+00:00"))
        self.assertEqual(h["items"][0]["since"], "2026-09-27T02:00+00:00")  # still the first time it was seen
        self.assertEqual(h["items"][1]["level"], "notice")
        h, log = health.check(now, now, log, self.at("2026-10-01T02:00:00+00:00"))
        self.assertEqual([i["level"] for i in h["items"]], ["warn"])  # the notice is 4 days old: gone


class HealthIssue(unittest.TestCase):
    ITEMS = [
        {"id": "results:15", "level": "error", "msg": "R15: no race results.", "since": "2026-09-26T16:00+00:00"},
        {"id": "card:new:9", "level": "notice", "msg": "New card: B (T), $5m.", "since": "2026-09-26T17:00+00:00"},
    ]

    def test_render_lists_both_kinds_and_marks_the_ids(self):
        title, body = health_issue.render(self.ITEMS)
        self.assertEqual(title, "Data health: 1 problem, 1 notice")
        self.assertIn("**Problems**", body)
        self.assertIn("**Notices**", body)
        self.assertIn("(since 2026-09-26 16:00 UTC)", body)
        self.assertEqual(health_issue.listed(body), ["card:new:9", "results:15"])
        self.assertEqual(health_issue.listed("no marker"), [])

    def test_change_note_names_what_is_new(self):
        note = health_issue.change_note(self.ITEMS, ["results:15", "old:1"])
        self.assertIn("New card: B", note)
        self.assertNotIn("no race results", note)
        self.assertIn("Cleared: 1 item.", note)


class Practice(unittest.TestCase):
    def test_open_stint_counts_as_a_long_run(self):
        laps = [
            {"driver_number": 1, "lap_number": n, "lap_duration": 90 + 0.01 * n, "is_pit_out_lap": n == 1}
            for n in range(1, 12)
        ]
        stints = [
            {
                "driver_number": 1,
                "stint_number": 1,
                "lap_start": 1,
                "lap_end": None,
                "compound": "MEDIUM",
                "tyre_age_at_start": 0,
            }
        ]
        res = practice.analyse_session(laps, stints, [{"driver_number": 1, "name_acronym": "AAA"}])
        self.assertIsNotNone(res["AAA"]["r"], "the stint without a lap_end still gives a long-run pace")
        self.assertGreater(res["AAA"]["rl"], 0)

    def test_reference_lap_is_the_median_of_the_ten_fastest_best_laps(self):
        laps = [{"driver_number": d, "lap_duration": 80 + d, "is_pit_out_lap": False} for d in range(1, 16)]
        laps += [{"driver_number": 1, "lap_duration": 70, "is_pit_out_lap": True}]  # out-lap: not a lap time
        laps += [{"driver_number": 2, "lap_duration": None, "is_pit_out_lap": False}]
        self.assertEqual(practice.ref_lap(laps), 85.5)  # drivers 1-10: 81..90
        self.assertIsNone(practice.ref_lap(laps[:4]))  # too few drivers to say


class Minisectors(unittest.TestCase):
    def test_ideal_lap_takes_each_minisectors_best(self):
        import numpy as np

        # two 60 s laps: one 2 s faster in the first half, the other 2 s faster in the second half
        x = np.linspace(0, 1, 1001)
        a = np.where(x < 0.5, x * 56, 28 + (x - 0.5) * 64)
        b = np.where(x < 0.5, x * 64, 32 + (x - 0.5) * 56)
        self.assertAlmostEqual(telemetry.ideal_lap([(a, 60.0), (b, 60.0)], mini=2), 56.0, places=6)
        self.assertAlmostEqual(telemetry.ideal_lap([(a, 60.0)], mini=2), 60.0, places=6)

    def test_a_stalled_trace_is_rejected(self):
        import numpy as np

        t = np.arange(0, 60, 0.25)
        v = np.full(len(t), 200.0)  # the same speed for a minute: a frozen feed
        self.assertTrue(telemetry.stalled(t, v))
        self.assertFalse(telemetry.stalled(t, 200 + 50 * np.sin(t)))


class LapRefs(unittest.TestCase):
    def test_a_round_gets_its_fastest_practice_session(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(refresh, "ARCHIVE", d):
            os.makedirs(os.path.join(d, "practice"))
            sessions = [{"done": True, "ref": 90.5}, {"done": True, "ref": 89.9}, {"done": False, "ref": 80}]
            with open(os.path.join(d, "practice", "gd03.json"), "w", encoding="utf-8") as f:
                json.dump(sessions, f)
            ts = refresh.add_lap_refs({"3": {"ovt": 4}, "4": {"ovt": 5}})
        self.assertEqual(ts, {"3": {"ovt": 4, "lap": 89.9}, "4": {"ovt": 5}})


class Passes(unittest.TestCase):
    """telemetry.count_passes: race-order changes between timing lines, pit stops and lapping excluded."""

    @staticmethod
    def lap(n, t_end, lap_time=90.0, pit_in=0, pit_out=0):
        # sectors at 1/3 and 2/3 of the lap
        row = dict.fromkeys(telemetry.COLS)
        row.update(lap=n, t1=t_end - 2 * lap_time / 3, t2=t_end - lap_time / 3, t3=t_end, pitIn=pit_in, pitOut=pit_out)
        return [row[c] for c in telemetry.COLS]

    def test_a_pass_mid_lap_counts_once(self):
        # B starts behind A, is ahead from lap 2's second line on
        laps = {
            "AAA": [self.lap(1, 100), self.lap(2, 190)],
            "BBB": [self.lap(1, 101), self.lap(2, 189, lap_time=88)],
        }
        # lap 2 lines: A 130/160/190, B 130.33/159.67/189 -> B ahead at line 2
        self.assertEqual(telemetry.count_passes(laps, {"AAA": 1, "BBB": 2}), {"AAA": 0, "BBB": 1})

    def test_swap_inside_a_lap_is_missed_by_lap_end_sampling_only(self):
        # B passes A in sector 2 of lap 2 and A passes back in sector 3: two passes, same order at the line
        a = [self.lap(1, 100), [2, None, 130, 160, 190] + [None] * 12]
        b = [self.lap(1, 101), [2, None, 131, 159, 191] + [None] * 12]
        full = telemetry.count_passes({"AAA": a, "BBB": b}, {"AAA": 1, "BBB": 2})
        end = telemetry.count_passes({"AAA": a, "BBB": b}, {"AAA": 1, "BBB": 2}, lines=(3,))
        self.assertEqual(full, {"AAA": 1, "BBB": 1})
        self.assertEqual(end, {"AAA": 0, "BBB": 0})

    def test_places_lost_in_the_pits_are_not_passes(self):
        laps = {
            "AAA": [self.lap(1, 100), self.lap(2, 190, pit_in=1), self.lap(3, 305, lap_time=115, pit_out=1)],
            "BBB": [self.lap(1, 101), self.lap(2, 191), self.lap(3, 281)],
        }
        self.assertEqual(telemetry.count_passes(laps, {"AAA": 1, "BBB": 2}), {"AAA": 0, "BBB": 0})

    def test_lapping_a_backmarker_is_not_a_pass(self):
        # A laps B during lap 2 (B is a lap down: B's lap n ends 60 s after A's)
        laps = {
            "AAA": [self.lap(n, 90 * n) for n in range(1, 4)],
            "BBB": [self.lap(n, 90 * n + 60 * n) for n in range(1, 3)],
        }
        self.assertEqual(telemetry.count_passes(laps, {"AAA": 1, "BBB": 2}), {"AAA": 0, "BBB": 0})


@unittest.skipUnless(os.path.exists(os.path.join(ROOT, "cache", "data.json")), "no cache/data.json")
class PageBuild(unittest.TestCase):
    def build(self, data):
        with tempfile.TemporaryDirectory() as out:
            refresh.build_page(data, out)
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                return f.read()

    def data(self):
        with open(os.path.join(ROOT, "cache", "data.json"), encoding="utf-8") as f:
            d = json.load(f)
        d["cfg"] = refresh.CFG
        return d

    def test_page_is_self_contained(self):
        html = self.build(self.data())
        self.assertNotIn('<script src="', html)
        self.assertNotIn('<link rel="stylesheet" href="web/', html)
        self.assertIsNone(refresh.DATA_MARK.search(html))
        block = re.search(r'<script type="application/json" id="pw-data">\s*(.*?)\s*</script>', html, re.S).group(1)
        self.assertTrue(block.startswith("{"))
        self.assertNotIn("<", block)  # every "<" escaped, so the data can't end its block

    def test_lab_data_leaves_the_page_and_merges_back(self):
        """The Sim lab's data (Model health, the challengers' inputs) goes to lab-<hash>.json, not into the page
        everyone downloads; merged back (as web/js/lab.js mergeLab does) it's the original data."""
        d = self.data()
        d["modelHealth"] = {"accuracy": {"rounds": [1]}}
        d["skills"] = {"drivers": {"AAA": {"wetQ": 0.5, "nWetQ": 12}}}
        gd = next(iter(d["raceInfo"]))
        d["raceInfo"][gd]["race"] = {**d["raceInfo"][gd]["race"], "pacePool": {"AAA": 1.0}, "scLaps": [[3, 5]]}
        d["priors"]["races"][0] = {**d["priors"]["races"][0], "scLaps": [[1, 4]], "lapsRun": 50}
        page, lab = refresh.lab_split(d)
        self.assertNotIn("modelHealth", page)
        self.assertNotIn("skills", page)
        self.assertNotIn("pacePool", page["raceInfo"][gd]["race"])
        self.assertNotIn("scLaps", page["priors"]["races"][0])
        merged = json.loads(json.dumps(page))
        for k in refresh.LAB_KEYS:  # as mergeLab: modelHealth, skills, wxLock
            if k in lab:
                merged[k] = lab[k]
        for g, blocks in lab["raceInfo"].items():
            for s, f in blocks.items():
                merged["raceInfo"][g][s].update(f)
        for i, f in lab["priorRows"].items():
            merged["priors"]["races"][int(i)].update(f)
        self.assertEqual(merged, json.loads(json.dumps(d)))
        # the build writes it next to index.html and names it in the page
        with tempfile.TemporaryDirectory() as out:
            refresh.build_page(d, out)
            files = [f for f in os.listdir(out) if f.startswith("lab-")]
            self.assertEqual(len(files), 1)
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                self.assertIn(f'"labFile":"{files[0]}"', f.read().replace(" ", ""))

    def test_content_policy_allows_exactly_the_page_scripts(self):
        html = self.build(self.data())
        policy = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)
        allowed = re.search(r"script-src ([^;]+)", policy).group(1).split()
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        digest = lambda s: "'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'"
        self.assertEqual(sorted(allowed), sorted(digest(s) for s in scripts))
        self.assertNotIn("unsafe-inline", re.search(r"script-src[^;]+", policy).group(0))
        # Supabase and this site itself (the build's sims, presim-*.bin), nothing else
        self.assertRegex(policy, r"connect-src 'self' https://[^ ;]+;")

    def test_season_over_builds(self):
        d = self.data()
        d["schedule"] = [g for g in d["schedule"] if g["gd"] in d["done"]]
        d["next"] = None
        self.assertIn('"next":null', self.build(d))


if __name__ == "__main__":
    unittest.main()


class LapModel(unittest.TestCase):
    """laps.py: canonical lap records, the contextual race pace, retirement causes (review batch 3)."""

    T0 = 1_790_000_000  # epoch seconds, a race start

    def iso(self, s):
        from datetime import datetime, timezone

        return datetime.fromtimestamp(self.T0 + s, timezone.utc).isoformat()

    def test_neutral_windows_close_on_any_end_signal_or_are_capped(self):
        import laps

        rc = [
            {"date": self.iso(100), "message": "SAFETY CAR DEPLOYED"},
            {"date": self.iso(400), "message": "SAFETY CAR IN THIS LAP"},
            {"date": self.iso(1000), "message": "VSC DEPLOYED"},
            {"date": self.iso(1100), "message": "VSC ENDING"},
            {"date": self.iso(2000), "message": "SAFETY CAR DEPLOYED"},  # never ends in the messages (Monza R13)
        ]
        w = [(a - self.T0, b - self.T0) for a, b in laps.neutral_windows(rc, 90)]
        self.assertEqual(w, [(100, 400 + 135), (1000, 1100 + 45), (2000, 2000 + 6 * 90)])

    def test_lap_records_line_up_with_fastf1_or_give_no_pace(self):
        import laps

        cols = laps.COLS
        ix = {c: i for i, c in enumerate(cols)}

        def row(n, t, cmp="I", age=5):
            r = [None] * len(cols)
            r[ix["lap"]], r[ix["time"]], r[ix["cmp"]], r[ix["age"]] = n, t, cmp, age
            return r

        times = [90 + (k * 0.37) % 2 for k in range(12)]
        ff = {
            "cols": ["lap", "lapTime", "cmp", "life"],
            "laps": {"AAA": [[n, times[n - 1], "MEDIUM", n + 2] for n in range(1, 13)]},
        }
        # OpenF1 numbers every lap one short (R1 2026) and puts the car on the wrong tyre (R5 2026)
        canon = {"cols": cols, "laps": {"AAA": [row(n - 1, times[n - 1]) for n in range(2, 13)]}, "quality": {}}
        out = laps.with_ff(canon, ff)
        self.assertEqual(out["quality"]["ff"]["shift"], 1)
        self.assertTrue(out["quality"]["ff"]["ok"])
        r = out["laps"]["AAA"][0]
        self.assertEqual((r[ix["lap"]], r[ix["cmp"]], r[ix["age"]]), (2, "M", 3))
        self.assertEqual(canon["laps"]["AAA"][0][ix["lap"]], 1)  # the input isn't changed
        # times that match under no numbering: no contextual pace
        bad = {"cols": cols, "laps": {"AAA": [row(n, 80.0 + n) for n in range(1, 13)]}, "quality": {}}
        out = laps.with_ff(bad, ff)
        self.assertFalse(out["quality"]["ff"]["ok"])
        self.assertIsNone(laps.fit_pace(out))

    def session(self, pace, n_laps=30, vary=False):
        """Synthetic race: lap time = 90 x (1 + pace %) + tyre wear - fuel burn, one stop. vary: each car stops
        on its own lap and half start on hards (what makes fuel and tyres separable in a real race)."""
        num2 = {k + 1: t for k, t in enumerate(pace)}
        laps_, stints = [], []
        for num, t in num2.items():
            stop = n_laps // 2 + (num % 7 - 3 if vary else 0)
            first, second = ("HARD", "MEDIUM") if vary and num % 2 else ("MEDIUM", "HARD")
            wear = {"MEDIUM": 0.08, "HARD": 0.04}
            clock = self.T0 + num * 0.7  # cars cross the line in order
            for n in range(1, n_laps + 1):
                cmp_, start = (first, 1) if n <= stop else (second, stop + 1)
                dur = 90 * (1 + pace[t] / 100) + wear[cmp_] * (n - start) - 2.0 * n / n_laps + (5 if n == 1 else 0)
                laps_.append(
                    {
                        "driver_number": num,
                        "lap_number": n,
                        "date_start": self.iso(clock - self.T0),
                        "lap_duration": round(dur, 3),
                        "is_pit_out_lap": n == stop + 1,
                    }
                )
                clock += dur
            stints += [
                {"driver_number": num, "stint_number": 1, "lap_start": 1, "lap_end": stop, "compound": first,
                 "tyre_age_at_start": 0},
                {"driver_number": num, "stint_number": 2, "lap_start": stop + 1, "lap_end": n_laps,
                 "compound": second, "tyre_age_at_start": 0},
            ]  # fmt: skip
        return laps_, stints, num2

    def test_canonical_records_carry_the_context(self):
        import laps

        l_, st, num2 = self.session({"AAA": 0.0, "BBB": 0.5})
        c = laps.canonical(l_, st, [], [{"date": self.iso(500), "rainfall": 1}], num2)
        ix = {k: i for i, k in enumerate(c["cols"])}
        a = c["laps"]["AAA"]
        self.assertEqual([r[ix["cmp"]] for r in a[14:17]], ["M", "H", "H"])
        self.assertEqual([r[ix["pitIn"]] for r in a[14:16]], [1, 0])
        self.assertEqual(a[15][ix["pitOut"]], 1)
        self.assertEqual(a[16][ix["age"]], 1)
        self.assertEqual(sum(r[ix["wet"]] for r in a), 1)  # the lap running at 500 s
        self.assertAlmostEqual(c["laps"]["BBB"][0][ix["gap"]], 0.7, places=2)  # BBB crosses 0.7 s after AAA
        self.assertEqual(c["quality"]["compound"], 1.0)

    def test_pace_model_recovers_the_cars_through_tyres_and_fuel(self):
        import laps

        pace = {"A%02d" % k: 0.15 * k for k in range(8)}
        l_, st, num2 = self.session(pace, vary=True)
        fit = laps.fit_pace(laps.canonical(l_, st, [], [], num2))
        for t, p in pace.items():
            self.assertAlmostEqual(fit["pace"][t], p, delta=0.02)
        self.assertLess(fit["coef"]["fuelFullRace"], -1.5)  # lighter car, faster laps

    def test_retirement_causes_by_time_of_the_incident_message(self):
        import laps

        rows = [
            {"tla": "WIN", "cls": True, "laps": 50},
            {"tla": "CRA", "cls": False, "laps": 20},
            {"tla": "ENG", "cls": False, "laps": 30},
            {"tla": "DNS", "cls": False, "laps": 0, "dns": True},
            {"tla": "DSQ", "cls": False, "laps": 50, "dsq": True},  # ran the race: not a retirement
        ]
        canon = {
            "cols": laps.COLS,
            "t0": self.iso(0),
            "laps": {"CRA": [[20, 1800.0, 90.0] + [None] * 12], "ENG": [[30, 2700.0, 90.0] + [None] * 12]},
        }
        rc = [
            # noted two minutes after CRA stopped, with the leader already laps further on
            {"date": self.iso(2010), "lap_number": 24, "message": "INCIDENT INVOLVING CARS 7 (CRA) AND 9 (XXX) NOTED"},
            {"date": self.iso(2790), "lap_number": 31, "message": "INCIDENT INVOLVING CAR 8 (ENG) - TRACK LIMITS"},
        ]
        got = laps.retirements(rows, rc, {"CRA": 7, "ENG": 8, "DNS": 5}, canon)
        self.assertEqual({t: v["cause"] for t, v in got.items()}, {"CRA": "incident", "ENG": "other", "DNS": "dns"})
        self.assertEqual(got["CRA"]["share"], 0.4)


class Collect(unittest.TestCase):
    """collect.py: data kept as it happens (review batch 4)."""

    G = {
        "gd": 16,
        "lat": 1.0,
        "lon": 2.0,
        "sessions": [
            {"type": "Qualifying", "start": "2026-10-03T08:00:00+00:00"},
            {"type": "Race", "start": "2026-10-04T07:00:00+00:00"},
        ],
    }

    def test_ensemble_wet_shares_per_session_and_together(self):
        import collect

        times = [f"2026-10-03T{h:02d}:00" for h in range(24)] + [f"2026-10-04T{h:02d}:00" for h in range(24)]
        hourly = {"time": times}
        # 4 members: wet in qualifying (07-09 h on the 3rd) / the race (06-09 h on the 4th): [Q, R] = TT, TF, FT, FF
        for m, (q, r) in enumerate([(1, 1), (1, 0), (0, 1), (0, 0)]):
            hourly[f"precipitation_member{m:02d}"] = [
                (0.6 if (d == 3 and 7 <= h <= 9 and q) or (d == 4 and 6 <= h <= 9 and r) else 0)
                for d in (3, 4)
                for h in range(24)
            ]
        e = collect.ensemble_sessions({"hourly": hourly}, self.G)
        self.assertEqual(e["p"], {"Qualifying": 0.5, "Race": 0.5})
        self.assertEqual(e["pQR"], 0.25)
        self.assertEqual(e["n"], 4)

    def test_vintages_are_kept_only_when_they_change(self):
        import collect

        store = {}
        read = lambda p: json.loads(json.dumps(store[p]))  # noqa: E731
        write = lambda p, obj, **kw: store.__setitem__(p, obj)  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            arch = lambda *parts: os.path.join(d, *parts)  # noqa: E731
            real_exists = os.path.exists
            with mock.patch("os.path.exists", lambda p: p in store or real_exists(p)):
                f = {
                    "hourly": {"time": ["2026-10-03T08:00"], "precipitation_probability": [40], "precipitation": [0.1]}
                }
                from datetime import datetime, timezone

                now = datetime(2026, 9, 28, tzinfo=timezone.utc)
                self.assertTrue(collect.weather_vintage(arch, read, write, self.G, f, None, now))
                self.assertFalse(collect.weather_vintage(arch, read, write, self.G, f, None, now))
                f["hourly"]["precipitation_probability"] = [55]
                self.assertTrue(collect.weather_vintage(arch, read, write, self.G, f, None, now))
                self.assertEqual(len(store[arch("weather", "gd16.json")]["vintages"]), 2)

    def test_fia_rows_parse_with_utc_times(self):
        import collect

        html = (
            '<li class="document-row key-58"><a href="/system/files/decision-document/'
            '2026_azerbaijan_grand_prix_-_final_starting_grid.pdf" download><div class="file-type"></div>'
            '<div class="title"> Doc 58 - Final Starting Grid </div><div class="published"> Published on '
            '<span class="date-display-single">26.09.26 12:00</span> CET </div></a></li>'
        )
        [r] = collect.parse_fia(html)
        self.assertEqual(r["event"], "2026_azerbaijan_grand_prix")
        self.assertEqual(r["doc"], 58)
        self.assertEqual(r["published"], "2026-09-26T10:00+00:00")  # Paris summer time


class Skills(unittest.TestCase):
    """The skill challengers' input (skills.py): past seasons' observations plus the running season's rounds."""

    def test_wet_share_counts_drivers_on_intermediates_or_wets(self):
        import extras

        st = [
            {"driver_number": 1, "compound": "SOFT"},
            {"driver_number": 1, "compound": "INTERMEDIATE"},
            {"driver_number": 4, "compound": "SOFT"},
            {"driver_number": 16, "compound": "WET"},
            {"driver_number": 63, "compound": None},
        ]
        self.assertEqual(extras.wet_share(st), 0.67)
        self.assertIsNone(extras.wet_share([]))

    def season(self):
        """Six rounds, three drivers: AAA qualifies 5th in the dry and 2nd in the wet round 6, BBB the other way;
        round 5's weather isn't known. Sprints in rounds 2 and 4: CCC finishes ahead of his Grand Prix level."""
        rows = lambda a, b, c: [  # noqa: E731
            {"tla": "AAA", "team": "T1", "pos": a},
            {"tla": "BBB", "team": "T2", "pos": b},
            {"tla": "CCC", "team": "T3", "pos": c},
        ]
        quali = {g: rows(5, 2, 9) for g in (1, 2, 3, 4, 5)}
        quali[6] = rows(2, 5, 9)
        race = {g: [{**r, "grid": r["pos"], "cls": True} for r in rows(5, 2, 9)] for g in (1, 2, 3, 4, 5, 6)}
        sprint = {g: [{**r, "grid": r["pos"], "cls": True} for r in rows(5, 2, 6)] for g in (2, 4)}
        for g in sprint:
            sprint[g][2]["grid"] = 9
        wet = {1: False, 2: False, 3: False, 4: False, 5: None, 6: True}
        return {"quali": quali, "race": race, "sprint": sprint}, wet

    def test_season_points_take_the_drivers_own_level(self):
        import skills

        results, wet = self.season()
        pts = skills.season_points(2026, results, wet)
        self.assertEqual(sorted(pts["wetQ"]), [[2026, 6, "AAA", 5, 2], [2026, 6, "BBB", 2, 5], [2026, 6, "CCC", 9, 9]])
        self.assertEqual(len(pts["sprGrid"]), 6)
        self.assertIn([2026, 502, "CCC", 9, 6], pts["sprFin"])
        # a round whose weather isn't known is neither wet nor part of the dry level
        wet[5] = True
        self.assertEqual(len(skills.season_points(2026, results, wet)["wetQ"]), 6)
        # no dry level without MIN_BASE dry sessions
        self.assertEqual(skills.season_points(2026, results, dict.fromkeys(range(1, 7)))["wetQ"], [])

    def test_build_adds_the_season_and_keeps_past_seasons_apart(self):
        import skills

        # past seasons: "a" is two places better than his level in every wet qualifying, "b" two worse, "c" as his level
        past = [[y, r, d, 8, 8 - e] for y in (2023, 2024, 2025) for r in (1, 2, 3, 4) for d, e in (("a", 2), ("b", -2))]
        past += [[y, r, "c", 8, 8 + (1 if r % 2 else -1)] for y in (2023, 2024, 2025) for r in (1, 2, 3, 4)]
        base = {"seasons": [2023, 2025], "codes": {"a": "AAA", "b": "BBB", "c": "CCC"}, "wetQ": past}
        alone = skills.build(base)
        self.assertEqual(alone["drivers"], alone["base"])
        self.assertGreater(alone["drivers"]["AAA"]["wetQ"], 1)
        self.assertLess(alone["drivers"]["BBB"]["wetQ"], -1)
        self.assertEqual(alone["drivers"]["AAA"]["nWetQ"], 12)
        results, wet = self.season()
        both = skills.build(base, skills.season_points(2026, results, wet))
        self.assertEqual(both["base"], alone["base"])
        self.assertEqual(both["drivers"]["AAA"]["nWetQ"], 13)  # his TLA is his past seasons' id
        self.assertEqual(both["seasons"], [2023, 2026])
        self.assertGreater(both["added"], 0)
        self.assertIn("sprR", both["drivers"]["CCC"])  # the sprints are this season's only
        # a driver new this season gets his own entry
        results["quali"] = {
            g: rows + [{"tla": "NEW", "team": "T4", "pos": 12 if g < 6 else 3}] for g, rows in results["quali"].items()
        }
        self.assertEqual(skills.build(base, skills.season_points(2026, results, wet))["drivers"]["NEW"]["nWetQ"], 1)

    def test_a_folded_season_is_not_added_twice(self):
        import skills

        past = [[y, r, d, 8, 8 - e] for y in (2024, 2025, 2026) for r in (1, 2, 3, 4) for d, e in (("a", 2), ("b", -2))]
        base = {"seasons": [2024, 2026], "codes": {"a": "AAA", "b": "BBB"}, "wetQ": past}
        results, wet = self.season()
        got = skills.build(base, skills.season_points(2026, results, wet), 2026)
        self.assertEqual(got["added"], 0)
        self.assertEqual(got["drivers"]["AAA"]["nWetQ"], 12)  # the file's own 2026 rows, once
        self.assertEqual(got["base"]["AAA"]["nWetQ"], 8)  # the walk-forward's: the seasons before 2026
        # the next season: everything in the file is past
        nxt = skills.build(base, None, 2027)
        self.assertEqual(nxt["base"], nxt["drivers"])
        self.assertEqual(nxt["base"]["AAA"]["nWetQ"], 12)


class Fold(unittest.TestCase):
    """fold.py: which season is folded over."""

    def test_the_running_season_only_once_it_is_over(self):
        import fold

        s = fold.SEASON
        self.assertEqual(fold.through(None), s - 1)  # no build data: the season before
        self.assertEqual(fold.through({"season": s, "next": 16, "done": [1, 2]}), s - 1)
        self.assertEqual(fold.through({"season": s, "next": None, "done": [1, 2]}), s)
        self.assertEqual(fold.through({"season": s, "next": None, "done": []}), s - 1)  # not started
        self.assertEqual(fold.through({"season": s - 1, "next": None, "done": [1]}), s - 1)  # another season's data


class Scorecard(unittest.TestCase):
    """backtest/scorecard.py: the 2x plan's scorecard (docs/plans/2x-predictions.md)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(ROOT, "backtest"))
        import scorecard

        cls.sc = scorecard

    def test_crps_of_a_sample_is_exact(self):
        import random

        rnd = random.Random(3)
        s = [rnd.gauss(10, 8) for _ in range(40)]
        for y in (-25, 4.5, 10, 31):
            brute = sum(abs(a - y) for a in s) / len(s) - sum(abs(a - b) for a in s for b in s) / (2 * len(s) ** 2)
            self.assertAlmostEqual(self.sc.crps_sample(s, y), brute, places=9)

    def test_carried_budget_is_the_bank_plus_the_team_at_new_prices(self):
        drv = [(f"d{i}", "D") for i in range(6)]
        con = [("c0", "C"), ("c1", "C"), ("c2", "C")]
        price = {1: dict.fromkeys([i for i, _ in drv + con], 10.0), 2: dict.fromkeys([i for i, _ in drv + con], 10.0)}
        price[2].update(d0=14.0, d1=13.0, c0=12.0)  # the first team's assets rose; d5 isn't listed in round 2
        cands = {g: [(i, k, price[g][i]) for i, k in drv + con if not (g == 2 and i == "d5")] for g in (1, 2)}
        vals = {1: {"d0": 9, "d1": 8, "d2": 7, "d3": 6, "d4": 5, "d5": 1, "c0": 9, "c1": 8, "c2": 1}}
        vals[2] = {**vals[1], "c2": 20}
        actual = dict.fromkeys(price[1], 1)
        picks = {g: (cands[g], vals[g], actual) for g in (1, 2)}
        pts, budgets = self.sc.carried_teams([1, 2], picks, lambda i, g: price[g].get(i, price[1][i]), cap=75)
        # round 1: 7 x $10m from $75m leaves $5m; round 2: d0-d4 + c0, c1 resold at the new prices
        self.assertEqual(budgets, [75, 84.0])  # $5m bank + 14 + 13 + 30 + 12 + 10
        self.assertEqual(pts, [8, 8])  # 7 assets + the boost, 1 point each

    def test_fresh_team_is_the_best_within_the_cap(self):
        import itertools
        import random

        rnd = random.Random(7)
        cands = [(f"d{i}", "D", round(rnd.uniform(4, 30), 1)) for i in range(9)]
        cands += [(f"c{i}", "C", round(rnd.uniform(6, 30), 1)) for i in range(5)]
        vals = {c[0]: rnd.uniform(-5, 60) for c in cands}
        drv = [c for c in cands if c[1] == "D"]
        con = [c for c in cands if c[1] == "C"]
        best = max(
            (sum(vals[c[0]] for c in ds + cs) + max(vals[d[0]] for d in ds), ds, cs)
            for ds in itertools.combinations(drv, 5)
            for cs in itertools.combinations(con, 2)
            if sum(c[2] for c in ds + cs) <= 100
        )
        ds, cs, boost = self.sc.pick_team(cands, vals)
        self.assertEqual(set(ds), {d[0] for d in best[1]})
        self.assertEqual(set(cs), {c[0] for c in best[2]})
        self.assertEqual(boost, max(ds, key=lambda d: vals[d]))
