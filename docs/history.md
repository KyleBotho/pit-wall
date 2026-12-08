# Fantasy Pit Wall: build history and decisions

Moved out of CLAUDE.md on 2026-09-26 so the handover stays short. Everything here is finished unless marked
`[ ]`; open items are listed in docs/open-items.md. Entries are kept as written at the time (dates,
commit hashes and backtest numbers are as of then).

## Recently finished (from CLAUDE.md's Open items)
- [x] 2026-12-08, run 629 fetched R23 and built the page (off-season daily plan) but the tests stopped the deploy.
      The price rule was 729/759: the last round's listed price is that round's own price once there is no next
      race (all 37 cards), so it is not a change. Leaving it out: 724/726, the same two R8 misses as before
      (Gasly, Lawson). The presim checks need a coming race; they skip when the season is over.
- [x] 2026-12-07, refresh failed on every run after the Abu Dhabi finale (workflow runs 602-627). Jolpica's
      Cloudflare answers the shared browser User-Agent with a 403 challenge page ("Just a moment...") and serves the
      JSON to a plain identifying agent. Confirmed the same day: `api.jolpi.ca/ergast/f1/2026/results.json` returns
      the full season (506 rows, R23 Abu Dhabi, grids filled) with `FantasyPitWall/1.0`, and fantasy's R23
      MatchStatus is 4 (certified). The 30-minute dispatches were the pre-race plan's certification window (every
      30 min from 3.5 h to 12 h after the race); each run died on the 403 before it could see the certification and
      publish a quieter plan. The window itself ended 03:00 UTC on 7 Dec; the daily entry and the 6-hourly cron
      then kept failing on the same 403. Fix: Jolpica requests use the identifying agent (other feeds keep the
      browser one); a Jolpica refusal uses the last saved pages and health warns `jolpica:stale`, and still stops
      the build when nothing is saved; a certified finale (or one past the 12 h window) plans one daily check; the
      6-hourly cron skips off-season while the cached build is under 20 h old. In-season polling is unchanged.
      No Supabase change: the deployed function already follows the plan the next successful build publishes.
- [x] 2026-10-12, why Monza (R13) and Sepang (R16) were missed. Level: neither is forecastable from pre-lock data
      (straights share of the practice lap, speed + straights -0.056 +/- 0.043 vs the speed rule; Sepang a damp race,
      3.4 stops a driver, two safety cars; rain 2023-2025 no effect, -0.02 +/- 0.12). Fixable: cars starting 6+ slots
      behind their pace (19 cases) finished 1.6 places better and made 40% more overtakes than projected (Antonelli,
      30-place penalty known at lock: projected 5.8 overtakes / P8.7, won with 26). New options SIM.tauK (concave grid
      cost) and MODEL.ovForm "gained"; challengers ovgain and gridk from the next lock (numbers in their why).
- [x] 2026-10-12, stats team second run (user: the 4 follow-ups + "what would have been the optimal strategy this
      season?"): A-tier budget targets, expected-value chips, the naive player, the meta builds as structures, and
      hindsight (`oracle:`, the real next three races + the best chip calendar by exact search). Best playable: budget
      to 3.5A + chips early 4640 (top 100 4859); the model beats the season-average player by +112 with budget
      building (4597 vs 4485) but not on points only (4274 vs 4358). Hindsight: 5985, a path like the meta's (1D2C,
      Limitless R4, 2D1C, 1D2C with Hadjar R7-R10, 2D2C from R11); the meta build in hindsight 5878, fixed 1D2C 5733,
      2D1C 5593. Weekly from now on (fit.yml `stats` job), shown in Model health. Details: docs/plans/stats-team.md.
- [x] 2026-10-12, 2x plan L1, the overtake level from circuit traffic (backtest/ovlevel.py, data
      backtest/ovlevel_past.json: 70 OpenF1 races 2023-2025, each race's traffic penalty from laps.py fit_pace).
      Traffic persists: a circuit's 2023 vs 2025 traffic r 0.86, its past mean vs its 2026 race traffic 0.87, and
      the past mean correlates -0.81 with the 2026 log overtake level (15 circuits, in sample; speed +0.69). But it
      carries the speed rule's information: after speed, -0.19 is left. Walk-forward R5-R17 (13 rounds),
      |forecast - actual| race overtakes a driver vs the shipped speed rule (1.90): speed + past traffic on 2026 alone
      -0.039 +/- 0.100; past traffic alone (2026) +0.110 +/- 0.192; pooled with 2023-2025 (season levels as the era
      factor) speed -0.034 +/- 0.227, traffic -0.019 +/- 0.244, both +0.064 +/- 0.242. None beats the speed rule
      beyond 2 SE: not a challenger (protocol). The big misses (R13 Monza 11.7 vs 6.9, R16 Sepang 8.4 vs 3.3) are
      explained by neither; the level's ceiling (-0.34 CRPS) stays open. Compound choice and tyre wear: ~0 correlation.
- [x] 2026-10-12, the stats team (user: "need to start from R1 Australia ... the test must choose when and where to use
      its chips and the effects must carry over ... then it can be compared to the Top 100 or Top 10"; "we can call
      this a stats team"): backtest/stats_team.js, docs/plans/stats-team.md. A season from R1 with the real rules
      (budget carried with real price changes, free transfers, -10s, six chips once each), the page's 3-race planner
      on the walk-forward forecasts, scored with hindsight.js's official-score rebuild. Kalshi odds at lock rebuilt
      for R1-R4 (backtest/odds_rounds.py --first 1; R5-R15 unchanged) so R1 isn't a flat field. Research: the real
      2026 top 100 played Limitless R3, X3 R2, No Negative R14/R5. Best of 16 strategies, budget building + chips
      early: 4597 at R17 vs the real top-100 average 4859 (-262) and top-10 4945 (-348); max points from the start
      4274; budget building +323, chips ~+250; the biggest single gap R13 Monza (-179, overtake level).
- [x] 2026-10-12, scorecard T3b (user: "use the budget increase or decrease ... carry over to the next round"):
      the fresh-team pick with the money carried, from R2 (the first round with a projection; R2-R14 rebuilt,
      R15 on frozen at lock), $100m at the start, then the bank + the last team sold at the new prices; unlimited
      transfers, no chips (the transfer rules and the comparison with real players are the season replay, plan 4.4).
      R2-R17: model 3424 vs naive 3703 (hindsight best 5183), -17.4 +/- 22.0 a round; budget at R17 $113.5m vs
      $117.7m (naive's picks follow the season average, which is what moves prices). In Model health's scorecard.
- [x] 2026-10-12, 2x plan "Now" (docs/plans/2x-predictions.md; local session, built on 680c7bd + this change).
      Step 0, the cloud session's numbers with the real engine (fresh refresh, R5-R17 certified): scorecard T1 skill
      10.2% (8.93 vs 9.944, -1.014 +/- 0.282 a round), T3 2417 vs naive 2580 vs best 3807 (2555 in the plan and in
      CI's first scorecard.json: equal-valued naive line-ups were picked by directory order, which differs between
      Linux and Windows; scorecard.py now sorts the archive listing, -12.5 +/- 13.8 a round); section 6 CRPS 8.929 (= accuracy.json 8.93), team 2417, best 3807; section 10
      (3 seeds x 3,000, R5-R17): real race pace -0.467 +/- 0.134, real overtake level -0.340 +/- 0.146, all three
      -0.672 +/- 0.264 (were -0.44 / -0.41 / -0.75 on R5-R14, within noise).
      Scorecard in the build: refresh.py model_health runs backtest/scorecard.py --json after accuracy.js ->
      history/<season>/scorecard.json -> DATA.modelHealth.scorecard (lab-only), shown first in Model health (T1-T3,
      the floor, definitions in an i popover).
      Three challengers frozen from R18 (engine CHALLENGERS; new settings off by default, the shipped default checked
      output-identical: seeded sims of 4 races + the R18 projection hash the same). Section 9, 3 seeds x 10,000,
      paired R5-R17 (13 rounds), Delta vs shipped (CRPS, MAE; < 0 better); team = fresh $100m team per round, seed 1:
      * prac60 (MODEL.practiceQ 0.6 + new MODEL.practiceQR 0.3, the short-run gap into race pace too): CRPS
        -0.000 +/- 0.042, MAE +0.012 +/- 0.070, places error -0.023 +/- 0.011, log R +0.013; team -6.6 +/- 5.8 a
        round. The race share picked in one run between two rows: practiceQ 0.6 alone was worse (CRPS +0.017 +/-
        0.008), adding 0.3 into race pace brought it back to a tie.
      * raincal (SIM.rainCal: each session kind's rain chance times (wet seen + 2) / (chances given + 2) over the
        season's finished rounds; forecasts at lock from DATA.wxLock = frozen projections' rain R15 on + weather_by_round
        runs issued before lock (R4-R5), else climatology). Found: the miss is mostly the CLIMATOLOGY (13 of 17 rounds
        had no forecast at lock): R1-R17 qualifying 0 wet of ~4.2 expected (R16/R17 forecast 82% / 86%, both dry),
        races 3 of ~5.6, sprints 2 of ~1.7. A shrink of the forecast towards the climatology (the prompt's wording)
        couldn't fix that and has 5 rounds to fit on, so it's a calibration in the large instead, walk-forward by
        construction (asOf cuts wxLock and raceInfo). CRPS -0.005 +/- 0.018, MAE -0.016 +/- 0.028, places error
        -0.010 +/- 0.003, log Q +0.008, log R +0.010; same team picks.
      * pool8 (SIM.naivePool 0.2: a fifth of the simulated weekends replaced by naive ones, mean + a drawn residual of
        the asset's kind, as scorecard.py; after the market fit): CRPS -0.008 +/- 0.049, MAE +0.046 +/- 0.087 (the
        archive's -0.08 was on frozen + rebuilt means); team +8.0 +/- 7.3 a round (the archive: +8 +/- 7).
      All ties: frozen as challengers to collect untouched rounds, the default unchanged.
      Polymarket quotes from R18 (2x plan L2): collect.polymarket, every race weekend Polymarket lists (gamma API,
      keyless: winner, podium, pole, fastest lap, constructors, practice, safety car, red flag, head-to-heads; bid,
      ask, last, price, volume, liquidity) + the next race's order-book depth (CLOB /books, batched) ->
      history/<season>/quotes/gdNN-polymarket.json, kept unless unchanged. Nothing uses them yet.
- [x] 2026-10-11, refresh runs failing mid-weekend (user: "fails whenever the data isn't released yet"). Not late
      data: refresh.py finished in every run. Three tests in tests/data.test.js assumed no session of the coming
      weekend had run, so 21 runs failed (3-4 Oct, 10-11 Oct) and the site didn't deploy from 10 Oct 08:40 UTC until
      the fix. The skill and challenger-coverage tests now run on Engine.atLock(D); the live-qualifying test skips
      until F1 Fantasy has scored qualifying. Then (user): a driver with no qualifying time (R17 Hadjar, "QF not
      classified", no "Qualifying Position" line) goes to the back of the order from the scoring lines
      (qualiOrderFromLive; disqualified too); before, the order was unknown and qualifying stayed simulated until
      OpenF1 had it. Actions storage checked the same day: every artifact already 1 day, caches ~1 MB a run plus pip
      / npm; the public repo's storage doesn't count toward the account quota, and the private repo uploads none.
- [x] 2026-10-07, lessons from an outside sim (user: F1 Fantasy Tools' new Simulation Builder tab, rhter's sim; "see
      what can be implemented and why our sims are so off"). The comparison itself, with rhter's numbers, is in the
      private repo (`research/competitors/competitors.md`); here only our own and the actual numbers. The gap was
      LEVEL, not order. Our own checks against 2026:
      Overtakes before practice: our R17 Singapore run had the flat season level (4.9 per starter, 108 race overtake
      points for the field); the speed rule takes Singapore to ~2.8 once FP1 runs. Rain does not raise overtaking on
      its own: 12 races with rain 2023-2025 vs the same circuits dry, ratio 1.00 (+/- 0.13 log).
      Pit stops: ours ~43 points per race for the field, actual R5+ 42.7 (fine). Retirements: actual 4.25 per race;
      our R17 run 4.99 (it carries the 66% race-rain forecast).
      Qualifying too mixed: walk-forward R5-R15 (as at lock) puts 6.51 top-four-team cars in the qualifying top 8 vs
      7.55 actual, too few in 9 of 11 rounds; 59% of actual qualifying positions inside our middle 50%; the race top 8
      calibrated (6.22 vs 6.18). Our model's qualifying gaps (midfield ~0.6%, backmarkers ~1.8% off the fastest) are
      well inside the actual per-session gaps (midfield ~1.0-1.6%, backmarkers ~2.2-3%). Our implied constructor Q
      bonus runs ~1 point low for the top teams (actual R5+: 9.6-10). Variants, 3 seeds: qSd 0.1 CRPS -0.010 +/-
      0.018 (6/11 rounds), qualifying log score -2.206 -> -2.168, top 8 6.86; paceShrink 1.0 +0.011 +/- 0.024, log
      score -2.157 but the race log score worse; qSd 0.14 a tie.
      Built: (1) TRACK.speedPrior: a race without practice takes its average speed from the circuit's past
      qualifying reference lap (priors.py `qref`: median of the ten fastest best Q1-Q3 laps, the faster of the
      circuit's last two seasons since a wet session runs slow, e.g. Singapore 2022) times the median ratio of this
      season's practice reference laps to those past laps (k 1.044, log sd 0.0115 over 15 rounds; lap estimates
      within ~1.5%); that sd goes into the level's uncertainty (ovSd). Walk-forward with practice withheld: CRPS
      8.844 -> 8.643 (-0.202 +/- 0.129, 5 of 11 rounds better, R5 and Madrid unchanged: too few rounds / no
      history), MAE 12.27 -> 11.86; at lock identical. Shipped (it only changes races without practice: the
      planner's view, not the frozen projection). The Circuits view says where the speed came from (`kmhFrom`).
      (2) Challenger `qtight` (SIM.qSd 0.1), scored from R17. (3) The frozen projection keeps `parts` per asset
      (engine projectionParts), so a round can be scored by category; the private repo uses it against the
      builder (`research/competitors/score.py builder <gd>`).
- [x] 2026-09-30, season fold-over button and season report (user: "a button in the admin / sim lab tab that
      triggers the fold over, include the other challengers, and a report comparing the challengers and the live
      model in the past season"). Settings > Admin > "Season fold-over and report" (the Admin panel, not the Sim
      lab: the lab is hidden once the season is over, which is when the button matters; the report also shows in
      the Sim lab's Model health). The button posts `{action: "fold"}` to the Supabase function `refresh` (admins
      only, refused while a fold-over runs), which starts `.github/workflows/fold.yml`: `fold.py` (priors.py and
      backtest/driver_skills.py --save, both `--through` the last finished season = this season once `next` is
      null, else the one before, so before the last race the files come out as they were; writes
      `history/<season>/fold.json`), then `backtest/season_report.js` -> `history/<season>/season-report.json`;
      the `save` job commits them and starts refresh.yml (a GITHUB_TOKEN push doesn't). Both reach the page as
      `DATA.modelHealth.report` / `.fold` (lab-only data; admin.js loads it for admins).
      The report, per challenger: looking back = the walk-forward run as shipped and under the challenger's
      settings, same seeds, 10,000 sims: rounds it differed at all, per-round CRPS difference with its standard
      error over rounds, MAE difference, the points of the team picked on its projections; at lock = the frozen
      rounds from accuracy.json; a verdict (at lock decides with 5+ rounds and beyond 2 SE; else looking back, said
      to be an indication; "never differed" when it came out as the live model). First run, R5-R15 (50 s): live
      CRPS 8.598; every challenger within noise (dnfcauses -0.028 +/- 0.024 the best, sctimed +0.020 +/- 0.015,
      wetskill +0.010 +/- 0.010 on 10 rounds, sprintskill +0.009 +/- 0.007 on 3); oddsq never differed (no
      spreads kept before R17). Guards against counting a folded season twice: skills.build leaves the running
      season's rounds out once the file holds them, and its `base` (and walk.js asOf's priors) stay the seasons
      before the running one. fold.py refetches the running season's Jolpica pages when it folds it (pages cached
      mid-season are incomplete). NEEDED FROM THE USER: deploy supabase/functions/refresh/index.ts again (pasted by
      hand); until then the button answers "the refresh function is an older version".
- [x] 2026-09-30, per-driver skills (user: rhter's early Sepang sim had VER at 29.7 vs our 22.1; "add a small weight
      per driver for rain from previous years", then "any other such skills?"). Why the sims differed: Open-Meteo
      gave Sepang 86% / 94% wet (qualifying / race), so nearly every simulated weekend was wet (retirements x1.4,
      noise x1.6: 462 vs 516 points for the field with rain off, 6.4 vs 4.6 expected retirements), a top eight
      within 0.24% in qualifying, and Red Bull read lower than his; his sims ran ~4 points per asset high at Baku.
      The checks (`backtest/driver_skills.py`, Jolpica 2014-2025; a skill counts as the driver's when his edge
      predicts itself across random halves of his sessions, early vs late career, and his main team vs his other
      teams; placebo = ordinary sessions labelled at random; chance = drivers shuffled within a race):
      wet qualifying vs his own dry level PASS (halves +0.33, early/late +0.27, across teams +0.25, placebo +0.06;
      with 2023 Spain, damp but run on slicks, wrongly on the list it read +0.36 / +0.31 / +0.40: one session
      moves it that much);
      wet race fail (+0.17 / -0.04 / +0.02, placebo +0.13); vs the team-mate instead of his own level the same
      picture, weaker (race + qualifying +0.33). Street circuits fail (halves +0.49 but across teams -0.01: the
      car). Lap-1 places fail as a driver skill (+0.69, gone once the car's season average is removed, +0.09: a
      team trait, a possible team-level start weight). Sprint weekends' normal sessions fail. The sprint itself:
      sprint qualifying no edge (shrink k 583), sprint finish beyond the grid slot a modest pass (halves +0.40,
      early/late +0.15, across teams +0.24, 12 drivers); FRAGILE: counting retirements as last instead of
      classified-only flips some drivers (VER +0.85 -> -0.17). Crash retirements: 2014-2022 (Jolpica statuses) a
      weak pass (halves +0.23, across teams +0.38, p 0.03-0.07), but with 2023-2025 added from Wikipedia's race
      tables (`backtest/retire_causes.py` -> `data/retire_causes.json`: all 200 non-classified cars 2023 - 2026 R15
      have a reason, 91 crash / 109 other / 18 DNS) it FAILS (halves +0.18, early/late +0.13, across teams +0.10,
      p 0.12; the control, other retirements, follows the team as it should: across teams -0.07). Not built.
      For every driver alike: rookies gain 0.07% +/- 0.08 on the team-mate in the second half of the season,
      second-year drivers 0.12% +/- 0.06 (experienced -0.03 +/- 0.04): suggestive, not built; a track new to the
      driver: nothing (qualifying 0.00% +/- 0.12).
      Built: two challengers, `wetskill` (SIM.wetSkill: a wet qualifying, main or sprint, moves each driver by his
      wet-qualifying edge) and `sprintskill` (SIM.sprintSkill: the sprint race by his sprint-finish edge beyond
      the grid), from `data/driver_skills.json` (`backtest/driver_skills.py --save`: per driver code, places,
      shrunk by k pseudo-sessions from a one-way analysis of variance: wetQ k 30.9, sprR k 17.0; 56 drivers;
      superseded the same day by the automatic build below).
      An edge in places becomes a pace step by the field's spacing and the session's noise (engine skillSteps: one
      place = 1 / the sum of the normal densities of the pace gaps to the others; a flat %/place was 0.3 places at
      the front and 1.4 in the midfield); what that leaves out is a measured scale (wet 1.15; sprint 2.1, the grid
      holds places; after it 0.9-1.1 places per place of edge at every pace rank). The shipped sim is bit-identical
      (the steps are only made when a switch is on; a dry weekend / a non-sprint weekend under a challenger is
      identical too, so it isn't evaluable then). `DATA.skills` is lab-only (LAB_KEYS). Sepang (86% wet
      qualifying), wetskill vs shipped at 40,000 sims: NOR +0.5 (edge +0.78 places, qualifies 0.4 places better),
      LEC -0.8 (edge -0.82), VER +0.2 (edge +0.41): the wet edge explains almost none of the gap to rhter.
      Backmarkers move the other way (a worse grid = more places to gain). (A first run with a flat %/place
      conversion gave NOR +1.6 / LEC -2.0: overstated, the front is packed far tighter than the average.)
      AUTOMATIC the same day (user): `skills.py` (pure, no fetching) builds DATA.skills at every refresh from
      `data/skill_points.json` (past seasons' observations [year, round, driver, his own level, result], written
      by `backtest/driver_skills.py --save` once a season; 571 wet-qualifying, 473 sprint-grid, 447 sprint-finish)
      plus the running season's finished rounds from the results refresh.py already has (R1-R15: 208 results, all
      sprints: no wet qualifying yet in 2026). Which qualifying was wet: `extras.wet_share`, the share of drivers
      who ran intermediates or wets (OpenF1 stints), kept per round as `quali.wetTyres` in
      `history/<season>/races/gdNN.json` (backfilled for archived rounds); wet from 0.5. Checked against the hand
      list on 2023-2025 (`backtest/wet_detect.py`): 69 of 70 qualifying sessions agree, and the one that didn't
      was the hand list's mistake (2023 Spain), now removed. `skills.base` = past seasons only: walk.js asOf uses
      it (a round must not see later rounds). A finished season's wet sessions come from that archive
      (driver_skills.py archived_wet), so the hand lists end at 2025. Still by hand, once a season like priors.py:
      `python backtest/skill_fetch.py` and `python backtest/driver_skills.py --save`.
- [x] 2026-09-29, retexture with the user's Pit Lane 0.2 design system (mood board + their design-system site; the
      source files are in `docs/design/`). Twelve mockup drafts with the user, then built. Full list of decisions in
      docs/ui-system.md "Retexture"; in short: 0.2 token values under the app's names, one green / red / purple
      (the old heat colours, the new accent), purple = selection (outlined toggles and pins), Incl / Excl -> Policy
      (Auto / In / Out, same state values), the race bar with a label over a 32px name and an amber data age after
      24 h, rounded Budget step tiles. Kept on purpose: name, control sizes, Inter Tight, dark only, layouts. Tried
      and rejected: 0.2's softer green / red (#8BD5AF / #FF9DAB, then #4EBC76 / #E06C6C), the driver projection
      panel (fixed or as a hover popup), the purple Best Teams row edge, a per-driver baseline.
- [x] 2026-09-28, fifth review (`docs/reviews/2026-09-27/F1-fifth-round-review.md` + evidence, 7.9/10; the
      evidence's two local paths had the Windows username, redacted to `<user>` in the committed copy). Shipped
      walk-forward 3 seeds: CRPS 8.6048 (the gain over 8.686 is the completed penalty history, not the engine). Its
      seven findings, all addressed:
      (1) Grid penalties for the next race: collect.grid_ledger gives every stewards' grid penalty its target race
      (published before its event's race -> that race; after -> the next, carried past a race the driver missed; a
      "Corrected" decision replaces the one it corrects; a this-race penalty lapses if he doesn't start), kept in
      history/<season>/penalties.json (refresh.py penalty_ledger, which also now reads the last finished event's
      decisions); the live weekend and walk.js penAt both read it. Found live: COL's 5-place penalty from Baku
      (collision, published after the race) applies to R16 and had been missed. Tests: before / after the race, a
      missed race, a correction (and a withdrawn one), sprint-only.
      (2) SC parser: a red flag now ends the running safety car (laps.sc_laps v2: [deployed, end, "in" | "red" |
      "open"]); records carry scLapsV and older ones are re-read. 4 prior races changed (Australia 2023: laps 1, 7,
      54 instead of 1, 7; São Paulo 2024 split in two) and 2026 R6 / R13 (red endings). priors.py checks race
      control's lap count against the classification (all agree within a lap).
      (3) Pooled pace revocation: laps.reconcile drops pacePool with the rest; pool_rounds writes pacePool +
      paceSePool (the pooled fit's own cluster-robust errors) + pacePoolV and removes them from a round that no longer
      qualifies; the engine ignores contextual / pooled pace of a record whose lapCheck failed and any driver without
      a standard error. Tests: valid -> invalid (Python), failed / error-less records fall back (engine).
      (4) sctimed: refitted on 2023-2025 only (24 dry SC races: -0.137 + 1.10 x onset, slope se 0.64; out of sample
      for 2026, where late SCs saw +1.35 / +1.53 / +1.67 places), the race noise normalised on its mean square (the
      conditional noise variance kept: a timing test, not a variance change), onsets from dry unflagged races, sprints
      untimed.
      (5) Lab data lifecycle: web/js/lab-data.js (idle / loading / ready / error, a failure retried, every attempt
      redraws, concurrent loads share one fetch; test); a lab run with challenger settings (racePace pool, scTimed)
      waits for the data and won't run without it; the run records the lab file it used; Retry button.
      (6) Challenger provenance: each challenger declares its input (needs: coverage n / of), the freeze records
      coverage, sameAsShipped and evaluable (engine.projectChallengers with the shipped projection, tools/freeze.js);
      backtest/accuracy.js leaves non-evaluable rounds out and counts them ("+k not evaluable" in Model health). Test:
      racepool without its input is not evaluable, qskew2 is.
      (7) Calculator wording: the headline is the top team's own Monte Carlo error (was a median over shown, starting
      and pinned teams), labelled as the sampling error of the average (not outcomes, not model uncertainty); ≈ is
      each team against #1, not a guarantee for the whole ranking.
      Three seeds, current archives over the cached data, R5-R15, vs shipped: racectx +0.0038 +/- 0.026, racepool
      (own errors) +0.0080 +/- 0.022, sctimed (repaired) +0.0037 +/- 0.013: ties. Nothing promoted.
- [x] 2026-09-28, the lab's data out of the everyday page (user: "since challengers currently have no bearing on the
      normal users, it should probably not run in their browser and only on github for now. The data can be streamed
      or triggered for user with owner/admin tag"). Checked first: no challenger ran in a browser (freeze and scoring
      are on GitHub); what visitors still downloaded for nothing was Model health (3.5 KB) and the challengers'
      inputs. refresh.py lab_split -> lab-<hash>.json (content-named, next to index.html), fetched by the Sim lab
      for owners / admins (lab.js labData / mergeLab; worker.js dataChanged re-sends the data, dropping its cached
      track models). The timed safety car's onsets are only attached to circuits with SIM.scTimed on, so shipped
      circuits and frozen records are unchanged. Test: page + lab file merge back to the original data. The lab also
      got switches for race pace (median / lap model / pooled) and the timed safety car.
- [x] 2026-09-28, the timed safety car as a challenger (user: "yes for the timed safety car as challenger"). Data:
      laps.py sc_laps (race control -> [deployed lap, in lap] per safety car) into each race record (`scLaps`,
      `lapsRun`; extras.race_info, and once for rounds archived before) and into the priors (priors.py, 70 races
      2023-2025 from the cached race control; no other priors value changed). Measured: dry races 2023-2026 by the
      last safety car: none 35 races, mean |grid - finish| 2.76; early (first third) 15, 2.77; mid 7, 3.11; late 5,
      3.63; finished under it 4, 3.55. Fit on the 31 dry SC races: excess places moved = -0.146 + 1.258 x onset share
      (slope se 0.50). Model: SIM.scTimed draws each simulated safety car's onset from circuit.scAt (the past
      seasons' and this season's finished rounds' last-SC onsets, trackModel scOnsets) and scales its effect (noise,
      grid slot cost, overtake uplift) by max(0, a + b u) normalised over those onsets (the average safety car keeps
      the fitted effect); the lap engines put it at that lap. Off = output-identical (test). Challenger `sctimed`.
      Walk-forward R5-R15 (N 3000): +0.038 +/- 0.018 vs shipped, leaning worse; it collects frozen rounds from R16.
      Also found: with every past stewards' decision now read (244, 26 with grid penalties; the user re-ran
      fia_rounds.py), the shipped walk-forward CRPS went 8.674 -> 8.586: penalties published before lock matter.
      Gap left: a decision "for the next race" sits in the previous event's index; neither penAt nor the live
      refresh looks there.
- [x] 2026-09-28, the pooled race pace as a challenger (user: "if it is deferred for lack of evidence, should it not
      then be built as a challenger so it can collect data over time?"). `racepool` = MODEL.racePace "pool":
      laps.py pool_rounds (called by extras.race_info after the FastF1 check, so every new round gets it on its own)
      writes `pacePool` into history/<season>/races/gdNN.json, round k pooled with the rounds up to k (test: a
      round's value doesn't change when later rounds come in); the engine weights it with the race-alone fit's
      paceSe, the variant the fourth review screened. R1-R15 backfilled. Walk-forward R5-R15, N 3000: shipped CRPS
      8.674, racectx 8.696, racepool 8.699; racepool - shipped +0.025 +/- 0.022, - racectx +0.003 +/- 0.017: a tie,
      as expected. Frozen and scored from R16 like the others.
- [x] 2026-09-28, fourth review (`docs/reviews/2026-09-27/F1-third-round-review.md` + evidence, 7.9/10 unchanged: no
      default predictive gain on matching inputs, CRPS 8.686 both engines; new work credited). Its five findings:
      (1) As at lock the sims still got a circuit model built from the live data (forecast.js trackFit, worker.js
      racesJob, presim.js): trackModel reads practice's reference lap for the next race's overtake level, so live
      practice leaked in (fixture: multiplier 0.6254 at lock -> 0.9344 live, reproduced exactly here). Fixed:
      Engine.forecastRaces builds the model from the data it runs unless given one; the page / worker keep one per
      variant (ctx.tm[v]); presim.js passes none. Test (presim.test.js): live practice changed after lock gives the
      same samples as at lock on the engine and the page path, and the old wiring is shown to differ. (2) The
      stochastic planner scored Autopilot as a fixed Boost (the review's fixture: 150 instead of 200). Engine.chipScore
      = one weekend's points with any chip, used by the Calculator (forecast.js teamSamples) and planStoch; a
      Limitless race is scored on the team played (step.played); planStoch also returns valueFit (every move made),
      so the plan dialog's "if every move fit" compares like for like (it showed the expected-value total, below the
      value once Autopilot counted). "What is a transfer worth?" now values plans over the same futures. Tests:
      chipScore per chip, Autopilot 200 / plain 150 / X3 250, Limitless 300. (3) Adaptive sampling: the shown
      standard error used the check run's N for the main run's estimate (now sd / √N_main); growth looked at
      `all.slice(0, 6)` (starting + pinned teams first; now the top six ranked); repeated looks at 2 SE separate
      equal means ~13%, not 5%: the check run's margin is Engine.lookZ(looks) (Bonferroni over the up-to-5 looks:
      2.58), and it grows only while that margin is wider than ±0.5 pt (TIE_TOL: a narrower tie doesn't matter to a
      pick; seen live: #1 / #2 both 165.8 stop at 10,000). mergeRuns returns the samples only. Test: lookZ keeps a
      5-look null at <= 5% (2 SE: > 10%). (4) accuracy.js's key lacked the WX_LATEST mode: walk.js CONFIG goes into
      the key and the file, and a sensitivity run writes accuracy-wxlatest.json. (5) FIA: "( PU-ANC)" (space inside
      the brackets) was missed and its table read as MGU-K: Spain car 18 MGU-K 6 (real 4, PU-ANC 6), Monaco car 11
      likewise, Monaco car 1's PU-ANC 3 missing (3 of 38 documents differ; the rest identical). Each table now needs
      its own "Previously used <element>" header and a conflicting count leaves the element unknown; real-document
      tests. Barcelona's index (the FIA's file `2026_barcelona-catalunya_grand_prix`) was never found: the aliases
      moved to config/season.json fiaNames, one resolver (collect.fia_event_path, walk.js fiaFile). Past rounds'
      stewards' decisions had never been read for grid penalties (only the coming race's), so walk.js's empty
      penalties for R1-R14 meant "not read": fia_rounds.py now reads them (collect.fia_penalties keeps what it read
      when the FIA site times out). laps.py retirements skips a DSQ row.
      Records corrected (the review's section 4): pooled race pace moved a driver by max 0.161% (R6; 0.113% R4),
      0.044% was R6's mean (laps.py hier rerun: confirmed); its screen gave CRPS -0.006 ± 0.010 pooled vs unpooled,
      so "deferred, not enough evidence", not "a duplicate". Sprint retirements: 7 unclassified of 110 entries (2
      DNS, the BOR R4 DSQ out), 5 of 108 starters; races 66 / 330 entries (7 DNS), 59 / 323 starters: different
      targets, don't mix them in a hazard; 0.4 stays (0.36 / 0.45 within noise). Causes: no AUTOMATED source; a
      small hand-checked labelled subset (team reports, FIA documents) is possible. ctxSeInflate 1.85: from odd vs
      even stints fitted together, not an untouched hold-out; per round 0.05-3.07, ~1.47 without R8: data-informed.
      Timed SC: the matching-event check showed the coverage gap was mostly the grouping; it didn't test onset,
      duration or pit timing, so deferred, not disproved.
- [x] 2026-09-28, the last two deferred items (user: "continue with the two remaining items"). (1) Stochastic planner:
      Engine.planStoch values each plan the beam search kept over the joint simulated futures (points and price
      changes from the same sample): race 1 as planned; from race 2, the planned team where its transfers fit that
      future's budget, else the team held from then on (no transfers or penalty, its best expected Boost); value =
      mean + race 1's price-value terms (e - x). Plans rank by it (the 90% afford gate goes). Test: a move that fits
      half the time (320 / 265 -> 292.5) now loses to taking the asset early at a -10 hit (295). Live R16-R18: the
      best plan holds in 36% of futures and loses 1.9 pts for it (572.0 vs 573.9 if every move fit); the old gate
      would have demoted it (afford 64%). (2) Adaptive sampling: the Calculator's independent check run (near-ties
      ≈ / ↑) grows by 10,000-weekend batches (own seeds) while a top-6 team is still within its noise of #1, up to
      50,000 (forecast.js checkSim grow, worker.js mergeRuns); seen live: a ≈ at 10,000 settled at 20,000. The main
      run is untouched (aligned futures, presim).
- [x] 2026-09-28, retirements by distance / by confirmed cause (user: "go on with retirements"): checked, not built.
      Race 66 retirements in 330 starts (20%), sprint 8 in 110 (7.3%: 0.36 x the race, SIM.sprintDnf hand-set 0.4);
      a hazard over distance (a start spike, 10 of 66 at share 0, then flat, none after 0.85: a car past 90% is
      classified) predicts ~9% (0.45 x): 0.36 / 0.40 / 0.45 can't be told apart with 8 sprint retirements, and a DNF
      scores -20 whenever it comes (the share already sets the overtakes kept). Confirmed mechanical: no public source
      (Jolpica's 2026 status is only "Retired" / "Did not start" / "Lapped" / "Disqualified"; OpenF1 names incidents,
      not failures; the FIA classification gives no causes). Fixed on the way: a disqualification (BOR R4) counted as
      a retirement in reliability, the circuit's retirement level and the retirement-share draw (results rows now
      carry `dsq`). And sim.ev (the per-sample flags added earlier today) went into the page's presim summaries as a
      JSON object: the live page grew 1.21 -> 1.57 MB for a few hours; presim.js now leaves it out and refuses any
      per-sample array in a summary.
- [x] 2026-09-28, hierarchical race pace (the user: "please start"): laps.py `hier_design` / `hier_fit` / `pool_terms`
      (fixed S / M / H layout, offsets vs M; context terms drawn to the season's value with DerSimonian-Laird tau,
      round k pooled with rounds <= k) and cluster-robust (driver-stint) standard errors. Result: races differ for
      real (fuel over a full race -0.6% .. -4.9%, tau ~0.8%) and each race already pins its context well enough:
      pooled vs alone moved driver pace by max 0.044%, mean <= 0.02% (race-to-race spread ~0.4%). So no challenger
      (it would duplicate racectx); kept as `python laps.py hier`, no archive writes. MODEL.ctxSeInflate (hand-set
      2) measured on held-out stints (`python laps.py inflate`: each driver's odd vs even stints as two terms, only
      drivers whose odd and even stints share a compound, else the compound offset soaks up the difference and the
      ratio falls to ~0.03): 1.85 over 64 driver-races in 8 rounds. Kept at 2 (marked measured). The sandwich
      estimate (median 1.03) runs low with 2-3 stints per driver and isn't used.
- [x] 2026-09-28, checked before building the "timed safety car" challenger (the group table had SC races
      under-covered, 74% / 43%): grouping by what happened splits even a perfect forecast (its range mixes SC and
      no-SC futures). The sim now marks each sample (sim.ev: bit 1 race SC, bit 2 wet race; no extra draws,
      output-identical), and walk.js scores wet / SC groups against the matching samples too ("matching" columns in
      section 6, "Matching races" in Model health). R5-R15: SC races 78% / 45%, no-SC 84% / 56% (80 / 50 honest):
      the spread was mostly the grouping. Left: a bias split (-0.7 SC vs +2.7 no-SC, 5 vs 6 rounds, weak). Event
      forecasts (section 6): race SC 56% forecast vs 45% seen, Brier 0.274 vs 0.308 for the season's rate so far
      (skill); wet race 25% vs 9%, Brier 0.160 vs 0.099 (worse than the naive rate; one wet race, at-lock forecasts
      for R4/R5 only: for the weather calibration once vintages exist). Decision: no timed-SC challenger now.
      Found on the way: 2026 race control says "VSC DEPLOYED", extras.race_info / priors.py counted only "VIRTUAL
      SAFETY CAR DEPLOYED" (every 2026 VSC read as 0; laps.py had both). Shared f1feeds.VSC_DEPLOYED / VSC_ENDING;
      R1-R15 recounted from the cached race control: VSCs in 10 of 15 races. Nothing in the model read them.
- [x] 2026-09-28, Budget view like f1fantasytools' budget builder (user sent their Required Points / Simulation Odds
      screenshots: "match what they are doing ... easy to read and needs little interpreting", split by tier): four
      tables (drivers / constructors x Tier A $18.5m+ / Tier B), a column per price step (the $3m floor / $34m cap
      add 0.0 / +0.2 only where they bite), last two rounds' points, xPts, xΔ$ next race and over the forecast.
      Switch "Required points" (Engine.priceSteps: the points this race needs per step, "≤" for the bottom one) /
      "Odds" (the simulated chance of each step); both shade each step by its chance and outline the most likely.
      Checked against their screenshot: VER ≤ -31 / -30 / -6 / 18, HUL ≤ -8 / -7 / -2 / 3, PER floor ≤ 15, MER cap
      -53, AST ≤ 62 / 63 / 68 / 73, all equal. state.priceMode (carried over seasons).
- [x] 2026-09-28, the reviews' buildable deferred items (user: "get started with the still buildable now list"):
      (1) fit log: `solve` reports the real 2-norm condition number (Jacobi eigenvalues of the symmetric normal
      matrix; was max/min pivot, e.g. [[2,1],[1,2]] 3 vs 1.33); Poisson fits note theirs and need < 1e12. Live fits:
      circuit features ~2.4, overtakes 54. (2) weekly fit: FIT_FOLDS (3) held-out folds, each a fit on the rounds
      before its test round, scored paired on it; the proposal fitted on every round (it used to leave out the newest
      3); per change, how many folds agree (Model health "Folds agree"); workflow timeout 90 -> 240 min (4 fits). A
      smoke run (N 400) already showed the point: the full fit proposed tau / flDecay, no fold did. (3) Calculator
      worker: web/js/worker.js (the lab's worker generalised: jobs lab / races / sim), compute() returns false while
      a run is out, the old forecast stays, setSimDone redraws; runs cached by simKey. Measured in the browser: a new
      market weight 1 s in the worker with the main thread blocked <= 24 ms (was the whole run); back to defaults /
      a cached setting ~0.35 s incl. the 120 ms debounce; the worker's numbers equal a direct Node run (MER 65.7, FER
      56.3, HAD 15.5 x2). (4) Sim lab price matrix / violins: already built (b1efaf4). (5) settings as values:
      MODEL / SIM / TRACK are swapped by withSettings (a changed copy), never edited; exports are read-only Proxy
      views (a frozen object can't be proxied for nested views, and would fail silently in sloppy-mode callers).
      Output-identical: 8 switch sets x (3 forecast races + R12 walk-forward) hashes and R13-R15 CRPS/MAE equal.
- [x] 2026-09-27, FIA technical documents (deferred "Data" item; user: "get cracking on the open items"): collect.py
      `fia_tech` reads each event's PU elements used / new, Car Presentation Submissions, the parc-fermé parts list
      and the Pirelli preview once each (6 PDFs a run around race weekends), keeps the text (`fia/text/`, 1.2 MB for
      R1-R15) and a parsed `tech` summary. Formats seen: PU rows with uneven spacing; new elements worded "start
      ... with a new X (ABBR):" or "is using a new X (ABBR) for the remainder"; upgrade items numbered 1..n but
      wrapped mid-line (Audi Baku 14 items); team headers like "HAAS" (first-word match); no-break spaces in the
      parc-fermé list; Belgium and Hungary published no parts list; the stewards' "Parc Ferme Issues" /
      "Changes made under Parc Ferme" decisions are not the list. Past events: the FIA's per-event pages
      (`.../season/season-2026-2072/event/<name>`; "Barcelona Grand Prix" answers 500, the FIA's name is
      "Barcelona-Catalunya Grand Prix", slug `2026_barcelona-catalunya_grand_prix`). Past event pages wrap titles in
      nested divs (parse_fia strips tags now). Check: all 22 drivers' PU counts at R2-R15, all teams mapped.
- [x] 2026-09-27, calibration by group (deferred "Evaluation" item): walk.js `groups` / `roundTags` (tags after the
      fact from raceInfo + schedule, never model inputs), section 6's "by group" table, accuracy.json
      `season.groups` + `frozenGroups`, Model health's "By group" table. Headline unchanged (CRPS 8.674, MAE 11.86).
      R5-R15: drivers CRPS 7.61 / constructors 10.80; sprint 8.49 (3 rounds) / normal 8.74; wet 7.93 (1) / dry 8.75;
      safety car 9.47, MAE 13.5, bias -0.6, 74% / 43% covered vs no safety car 8.01, 10.5, +2.6, 86% / 61%: the SC
      spread is too narrow and no-SC races run high. Not tuned on R5-R15 (third review); watch the frozen rounds.
- [x] 2026-09-27, challenger `odds8` (user, after the pros and cons of more market-fit steps): SIM.oddsIters (4) and
      SIM.oddsN (2,500) are settings now; odds8 = 8 steps on 5,000 sims, frozen at every lock and scored in Model
      health. Checked with R13-R15's books and 24 steps: the residual falls 0.55 -> 0.42 over the shipped 4 steps,
      then levels off by ~6 (R13 ~0.35, R15 ~0.27) and jitters (last steps ~0.02%). Per market (R15, 24 steps): the
      sim is short of the market on win (+0.22 log-odds) and podium (+0.35), over on top 10 (-0.07): the market
      sees more spread in a driver's results than one pace number can give. Shipped output unchanged.
- [x] 2026-09-27, third review (`docs/reviews/2026-09-27/F1-second-round-review.md` + evidence JSON; 7.8/10, up from
      7.5). Its five findings and the smaller points, the same day:
  - 1. Time of knowledge in the backtest: `weather_rounds.py` now picks, per session, the run that was issued before
    lock for the window's LAST hour (`lead`, `issuedBy`, asserted); the latest-run values (issued after lock) sit
    apart under `latest` and walk.js uses them only with WX_LATEST=1. Pre-lock forecasts exist only for R4-R5 (R15:
    the frozen record); every other round gets climatology, as the engine does without a forecast. walk.js reads
    the frozen projection's rain from its archive file (the page's projHist only has points: that fallback never
    worked). Section 6, headline: CRPS 8.674, MAE 11.864 (drivers 10.36, constructors 14.87), bias +1.12, 81% / 53%;
    with the after-lock forecasts (sensitivity): 8.722 / 11.946. R4 shows why: 80% race rain before lock, 30% in
    the latest run.
  - 2. The "at lock" view is a snapshot: refresh.py `lock_snapshot` writes the coming race's weather, practice,
    speed bands and penalties (penAt, penParts) to `history/<season>/lock/gdNN.json` every build until lock, then
    embeds it as DATA.lockSnap; Engine.atLock uses it (and the build's "lock" sims). Without one, penalties
    announced after lock are left out.
  - 3. Near ties: `Engine.pairedCompare` compares NET scores (transfer penalties out) on the independent run; ≈ =
    within 2 SE either way (a zero-noise exact tie included), ↑ = the check reverses the order. The reviewer's
    fixtures are tests.
  - 4. Partial download: the build also runs the forecast at `first` (4,000) weekends (checked to be the full run's
    prefix) and ships those summaries; while only part a is in, the page shows them, so every mean, range and chance
    describes the weekends actually loaded (test: means equal to 1e-6).
  - 5. walk.js exports `INPUTS`, the files and folders asOf reads (weather, odds, practice, projections, FIA,
    minisectors); backtest/accuracy.js hashes all of them in its cache key.
  - Smaller: an odds quote with no known time counts nothing dated as known (and refresh no longer stamps "now" on
    it; the page says "fetch time unknown" and names stale books); accumulated penalties keep each component's time
    (`penParts`, race control and stewards), and oddsKnown / atLock count each part by its own time; a market whose
    books straddle the end of qualifying fits only the later books (`sameAgeBooks`, `dropped`); withSettings accepts
    Infinity for a half-life ("no decay"), still not NaN; the planner's note says what the affordability check isn't.
  - Unchanged on purpose (the review agrees): the challengers stay off; the market fit's step count; the lap model
    stays experimental. Next: leave this version running and let frozen rounds (R16 on) judge it.
- [x] 2026-09-27, the second review's sections 4-8 (user: "tackle the open items from sections 4-8").
  - Provisional sessions (a session run but not scored): classification from OpenF1 by the FIA rule, not its
    `dnf` flag (a car with 7 of 24 laps had dnf false; one with 21 of 24 classifies): not classified = under 90% of
    the winner's laps, DSQ, DNS; qualifying "no time" = no time in any segment (a crash after setting one isn't).
    The sprint's fastest lap from OpenF1 laps (`weekend.fl.s`, refetched until settled) goes to that driver; the
    Calculator says what's actual (positions, classification, fastest lap) and what's estimated (overtakes).
  - Pit bonus edges: a team with under 3 races of bands draws from the field's (`pitPool`), and the race always has
    exactly one fastest stop, also when every band is 0 (was: none). Unchanged in normal races.
  - Solver health: `solve` reports dropped (rank-deficient) directions and a rough condition number; `ridge` and
    `poissonGlm` note themselves in a fit log (`Engine.withFitLog`); IRLS halves a step that lowers the penalised
    likelihood and says whether it converged. The frozen record keeps `fits` and Data health warns on a bad one.
    The overtake phi grid logs only the chosen phi (phi 0 makes a retired car's overtakes impossible: -inf).
    Today: 7 fits, none bad. Output unchanged.
  - Distributions: Poisson above rate 30 exact (sum of Poisson(30) chunks; the normal approximation had no skew);
    the reliability Beta's spread scales with unc like the pace draws (k = races / unc^2: no jump just above 0;
    identical at the default 1). The 0.4% logit floor documented (Kalshi's tick after de-vig; 10 of 2,500 sims).
  - Winner's curse: the Calculator's near-tie markers (≈) are judged on an independent run of the next race (other
    seeds, `checkSim`, built once after the page draws), not on the samples that picked #1.
  - Evaluation: `asOf` now has each round's rain at lock (the frozen projection's, else
    `backtest/weather_by_round.json` from Open-Meteo's previous-runs archive: older-run probabilities exist only for
    R4-R5, elsewhere the latest run, `lead` 0) and the grid penalties the stewards had published before lock.
    Section 6 with them: CRPS 8.693, MAE 11.89 (before 8.686 / 11.95: no real change). The weekly fit is nested:
    it searches on all but the last 3 rounds and scores the proposal against the shipped settings on those
    (paired, other seeds; `holdout` in fit.json, shown in Model health). Smoke run at N 300: held out +0.065 +/-
    0.092, i.e. the in-sample "gain" didn't carry.
  - FOUND: race control announced no grid penalties at all in 2026 (OpenF1, all 15 meetings), so the live sim's
    automatic penalties had no source this season. Now from the stewards' decisions: `collect.fia_penalties` reads
    each car-infringement PDF once (pypdf, in requirements.txt; "Drop of 25 grid positions ...", back of the grid /
    pit lane = 99; reprimands and sprint-only ones 0), adds them up per car and merges them into
    `weekend.penalties` with their publication time (`penAt`). Baku: #14 30, #18 20, #43 5.
  - Planner: `pricePath` keeps every sample's change per race (`steps`, int8 tenths); `planHorizon` checks each final
    plan against them (`afford`: the share of futures in which every later transfer still fits the budget) and
    ranks plans that fit in 90%+ first. The modal says so. Seen: the best fresh-$100m 3-race plan fits 54%.
  - Market quote quality: Kalshi bid-ask spreads kept per line (`odds.spread`); SIM.oddsQuality (off) divides a
    line's pull towards the market by 1 + q x spread / price. Challenger `oddsq`: judged on rounds from R17 on.
  - Performance (same Node machine): the market fit 166 -> 116 ms, a 10k-weekend race 163 -> 120 ms. Typed-array
    sorts for the quantiles (identical output), lean runs inside the market fit (no quantiles; identical), and both
    Box-Muller halves (RNG_VERSION 5: a new stream; section 6 CRPS 8.722 vs 8.693, MAE 11.93 vs 11.89, within
    one seed's noise).
  - Not done: adaptive sample counts / sequential stopping, quantile precision display, a worker for the
    Calculator's own runs (the build's presim already covers default settings), a fully stochastic transfer / chip
    policy, the hierarchical pace and survival models, and extracting PU mileage / tyre sets from FIA documents.
- [x] 2026-09-27, second independent review (`docs/reviews/2026-09-27/F1-post-upgrade-review.md` + evidence JSON;
      7.5/10, up from 7). Its seven confirmed findings fixed the same day:
  - A. Negative weather correlation: `simSample` clamped rho to >= 0, so R16's -0.21 ran as independent. Now the
    Cholesky factor of the three sessions' equicorrelation matrix for rho < 0 (valid to -0.5); rho >= 0 draws
    exactly as before. Test: the review's fixture (50% / 50%, rho -0.4) gives 18.45% together. RNG_VERSION 4.
    Checked: with rho >= 0 the forecast is sample-identical to the previous engine; only R16 changes.
  - B. Market fit diagnostics: pole was left out of the residual and the step, and "settled" was judged on the
    fit's own samples. Now `applyOdds` keeps its targets (log-odds + weight per line, pole included while
    qualifying is open); `Engine.oddsCheck(model, sim)` scores the final model on the production run:
    "matched" (within 2x the sampling noise, same weights), "moving" (the last step still moved pace) or
    "unreachable" (at rest, still off). forecastRaces attaches it to the next race's setup; the frozen record
    has it too. The fit itself is unchanged (pace identical to the previous engine on R13-R15's books). What it
    shows: at 4 steps the fit is still MOVING, 0.29-0.39 log-odds off vs noise ~0.05 (R13-R15 books), where the
    old diagnostic said "settled" for R15. More steps would move pace further towards the market, i.e. raise the
    effective market weight: a model change for a backtest, not made here.
  - C. Odds and weather freshness: `f1feeds.get_soft(meta=)` says whether an answer is fresh and when it was
    fetched (a `.at` stamp next to the cached copy, else its mtime). `odds.at` = the oldest book's fetch time
    (`asOf` per book, `stale` = books from the cache, `checked` = this attempt), so a pre-qualifying book reused
    after qualifying isn't taken as post-qualifying (`oddsKnown`). Only fresh books go into the quotes archive.
    Grid penalties now carry race control's announcement time (`weekend.penAt`): the market fit only assumes the
    penalties announced before the quote (hand-set ones always). Weather `at` = fetch time, `checked` = attempt,
    ensemble `at` too; weather vintages keep the fetch time.
  - D. Lap records vs FastF1: `laps.reconcile` (run by extras.race_info each refresh, once telemetry.py has the
    round) finds the lap-number shift that matches FastF1's lap times (R1: OpenF1's lap n is FastF1's n + 1,
    100% after the shift; the rest 97-98.5% unshifted), takes compound and tyre age from FastF1 (fixed 68 laps
    in R1, 96 in R5 (Piastri on intermediates in OpenF1's stints, mediums/softs in fact), 132 in R6, 44 in R11,
    26 in R10), refits the pace, and stores `lapCheck` in the race block. Under 90% agreement: no contextual pace
    for that race (health warns). R1-R15 reconciled; R5's broken 89.5% standard error is gone (max 0.36%).
    `paceSe` now counts under MODEL.racePace "ctx": each round weighs ctxTau^2 / (ctxTau^2 + (2 se)^2), ctxTau
    0.4% hand-set, x2 for lap errors correlated within a stint. Section 9 after the repair (3 seeds x 3,000):
    ctx vs shipped CRPS +0.026 +/- 0.027, MAE -0.011 +/- 0.045: still a tie, stays off (challenger racectx).
  - E. Team-mates' retirement chances: the sim drew one rate per team from its first driver. Now the team shares
    the lower of its drivers' mechanical rates (one Beta draw a weekend) and each driver adds what his own rate
    has on top (his incident rate under dnfModel "causes"). Order-invariant; pooled team-mates unchanged (0 on top).
    Test: 1% / 80% team-mates keep 1% / 80% in either order, with and without uncertainty.
  - F. `withSettings` checks every key and value (type of the shipped value, finite numbers) before changing
    anything; nested calls and throws put everything back (test).
  - G. One job spec: `Engine.raceSeeds(g, first)` gives the race seed and the persist seed; forecastRaces,
    project() (the frozen record) and the Sim lab use it, so the frozen record draws the page's own samples
    (test) and the lab's shipped-model run is the Calculator's.
  - Smaller: simulation-error tooltips on chances use Wilson bounds (`core.js simRange`; 0% / 100% no longer say
    +/- 0); the accuracy cache key includes `samples/` and ACC_N.
  - Not done (review sections 4-8, still open): provisional-session classification before scoring, the pit bonus
    at all-zero bands / thin histories, solver convergence flags, the Poisson normal approximation's skew,
    adaptive sample counts and independent finalist checks, nested validation, a stochastic planner, the full
    hierarchical pace model and distance-based survival, the performance items (summary sort, normals, worker
    for the Calculator), and more market-fit steps (above).
- [x] 2026-09-27, the sim by the site, not the visitor's device (user: slow phones shouldn't struggle; f1fantasytools
      publishes finished sims). `tools/presim.js` runs the default-settings forecast at build time (0.6 s here for
      10,000 weekends x 3 races; a mid-range phone was ~2-3 s, blocking the page). Shipped as two gzipped one-byte
      files so the first 4,000 weekends show fast and the full 10,000 follow (user's choice: 4,000 first, then the
      page updates itself); download 0.57 + 0.84 MB before lock, ~0.77 + 1.15 MB after (two variants; the later
      races are identical, shipped once). Checked output-identical to the browser's own run (tests/presim.test.js).
      Also that day: after lock the everyday sim is the one at lock (Engine.atLock, DATA.oddsLock) for all but
      owners/admins; My rivals and Live Scoring use the live one; the Pit Wall preset names race + stage.
- [x] 2026-09-27, review batch 4: data collection and the deferred model items (user: build them even if they
      only pay off next season; every new source must arrive on its own after a race weekend).
  - `collect.py` (run by refresh.py, fail-soft, all timestamped for honest replays): every Open-Meteo forecast
    for the coming races' session windows plus the ECMWF ensemble's rain per member per session (51 members;
    wet = 0.5 mm+) -> `history/<season>/weather/gdNN.json`, kept when it changes; every Kalshi quote (bid, ask,
    last, volume, open interest) -> `quotes/gdNN.json`; the FIA decision documents index (title, PDF, published
    in UTC, first seen; Pirelli preview, grids, penalties, PU elements) from the landing page around race weekends
    (its server takes ~30 s) -> `fia/<event>.json`. Observed session weather (OpenF1: air / track temperature,
    humidity, rain minutes) for qualifying, sprint and race in the race blocks (R1-R15 backfilled). OpenF1's
    official `starting_grid` becomes `weekend.grid.race`: the sim's race grid once published (penalties and
    pit-lane starts in; the Calculator lists it as known). health.py warns when the lap model / causes or the
    ensemble are missing.
  - Coherent weather: the weekend's wet sessions drawn from a Gaussian copula (one weekend draw, correlation rho;
    each session's chance unchanged). rho from the ensemble's joint qualifying + race wet share (`latentCorr`;
    R16 -0.21, R17 0.15), else SIM.rainCorr 0.3 (hand-set). Section 9: independent sessions +0.015 +/- 0.008
    CRPS (with climatology only). RNG_VERSION 2 then 3.
  - Pit stops: "R FP" is the team's band, "R FP2" (+5) the race's fastest stop, one team a race (checked). The
    sim now samples each team's band and gives the +5 to one team among the best bands that weekend (weighted by
    bonuses won + MODEL.pitBonusPrior 0.5): same expected total (42.0 vs 42.1 a race), no more races with none
    or several. SIM.pitBonus 1 (0 = the old lines; tie +0.002 +/- 0.010).
  - Race-wide overtaking factor (SIM.ovEnv, off; lognormal mean 1, sd = the speed fit's residual or the season's
    spread): a tie on asset CRPS (+0.002 +/- 0.014), where joint risk can't show. Challenger `ovenv`.
  - Persistent car strength: `opt.persist` gives each sample its own stream (`streamFor`, splitmix-hashed, drivers
    in TLA order) for the pace / reliability redraws, so the Calculator's three races share each sample's car and
    driver strength (test: correlation between races 0.2+ vs ~0; sample streams don't depend on N). On that,
    `Engine.pricePath`: each asset's price carried race to race per sample (the game's rule on each race's last
    three rounds). Budget shows xΔ$ over 3 races with its range; the planner's stage prices now include the
    expected change after races 2 and 3 (it assumed none after race 1).
  - Sim lab runs in a Web Worker (the page's own engine script + the lab's runJob, `worker-src blob:` in the
    CSP; falls back to running in the page); runs are plain jobs under `Engine.withSettings` (no more lab-only
    settings juggling), and the status shows setup and market-fit time apart from the sims. Checked in the
    browser: the worker starts under the CSP and runs the engine (the lab itself needs the owner's sign-in).
  - Section 6 with the new defaults: CRPS 8.686, MAE 11.947 (8.681 / 11.959 before: seed-level).
  - Not built: SC/VSC/red-flag event mechanisms (the review: only when data supports timing effects), a fully
    stochastic transfer planner (the beam search now sees expected price paths; a sampled-path planner is future
    work), explicit config objects in every engine function (withSettings scopes and restores them instead).
- [x] 2026-09-27, review batch 3: lap/stint data, contextual race pace, retirements by cause (plan 4A-4C).
  - `laps.py`: canonical lap records per race / sprint from OpenF1 (laps + stints + race control + weather: lap,
    start, time, sectors, compound, tyre age, stint, pit in / out, neutralised (SC / VSC / red windows, also the
    "VSC DEPLOYED" spelling; a window with no end message, Monza R13's lap-3 SC, capped at 6 laps), wet, gap to the
    previous car at the line, slow) with a quality summary -> `history/<season>/laps/gdNN.json` (~65 KB a round).
    Audit vs the FastF1 archive (`python laps.py audit`): ~98% of lap times and ~100% of compounds equal, except
    R1 where OpenF1's lap numbers run one behind FastF1's (flagged in quality.skips).
  - Pace model per race: Huber-weighted least squares on log lap time over clean laps: driver + compound +
    compound x tyre age + fuel (share of race) + traffic (gap < 2 s); synthetic test recovers every term when
    strategies vary (with one common strategy fuel and tyre age can't be told apart). R15: fuel + track -3.1% over
    the race, softs -0.18% vs mediums, wear 0.01-0.02%/lap, traffic +0.45%, sigma 0.38%. Kept as `paceCtx` /
    `paceSe` / `paceN` / `paceCoef` in the race block. MODEL.racePace "ctx" (default "median"): rank corr with the
    next round's pace 0.848 vs 0.827 (steadier), with the next finishing order 0.756 vs 0.764; section 9 R5-R15
    CRPS +0.020 +/- 0.034, MAE -0.015 +/- 0.050: a tie. Challenger `racectx`.
  - Retirement causes (`retirements`): race control names the car in an incident / collision from 3 min before to
    10 min after it stopped (messages lag: R15's NOR/GAS/COL collision was posted at the leader's lap 38, they
    stopped after lap 35-36; race control's lap number is the leader's), else "other" (mechanical, or a solo crash
    nobody named), "dns". R1-R15: dns 7, incident 10, other 42. MODEL.dnfModel "causes" (team mechanical rate +
    field incident rate): walk-forward log loss 0.4690 vs 0.4711 pooled (section 3); per-driver incident rates
    don't help. Challenger `dnfcauses`.
  - Automatic after every race: `extras.race_info` builds the lap records, pace model and causes for each newly
    finished round (and retries for 4 days while stints / Jolpica aren't in); refresh.yml runs `telemetry.py laps
    --max 6` after refresh.py (FastF1 lap archive of finished rounds, paced, never during a live session, a stop
    never fails the build). R1-R15 backfilled with `python laps.py backfill`. User asked for everything to arrive
    on its own after a race weekend (2026-09-27).
- [x] 2026-09-27, review batch 2: evidence (plan items B02-B04, B07, N07-N09).
  - Forecast record at lock: `project(data, {detail})` adds 19 quantiles (5-95%) and the sd per asset, and a record:
    RNG version (`Engine.RNG_VERSION`), seed, every setting (`settingsSnapshot`), the market-fit diagnostics and the
    exact simulate() inputs (model, circuit, simOpt), which rerun with the same engine give the same samples (test).
    refresh.py adds commit (GITHUB_SHA, or HEAD+dirty locally), build time, lock and sha1 per input (`input_hashes`:
    which inputs changed between two forecasts). `tools/freeze.js` runs it; in the last 6 hours before lock it also
    keeps the first 2,000 joint samples (`history/<season>/samples/`, int16 gzip base64, ~90 KB).
  - Champion/challengers: `Engine.CHALLENGERS` (qskew2: qualifying skew 2, the review's best variant; ovhl6: the
    overtake level weighted to recent rounds, new `TRACK.ovHalfLife`, section 9 `EXP=ovrecent`: half-life 6 CRPS
    -0.015 +/- 0.017, 3 +0.033, 10 -0.007, all noise) frozen at every lock in `history/<season>/challengers/` via
    `withSettings`. accuracy.js scores them per certified round against the shipped model by quantile score (2 x mean
    pinball loss over the 19 levels, ~5% above exact CRPS, the same for all) and MAE; Model health shows the mean
    difference ± SE over rounds with a verdict (too few rounds < 5, within noise < 2 SE, better / worse). Also the
    frozen forecast's exact CRPS from its samples. First scored: R16.
  - accuracy.js's cache key now covers every input the walk-forward and the frozen check read (the data less
    per-build fields, the practice / odds / minisector archives, frozen projections and challengers).
  - Market fit diagnostics (`model.oddsFit`): residual per step (weighted mean |target - simulated| log-odds), last
    pace step, sampling noise at n = 2,500 and `settled` (last residual within 2x noise or step < 0.01%). R10 / R15:
    0.32 -> 0.27 / 0.46 -> 0.33 with noise 0.18-0.19: settled. Shown in the Calculator's race inputs.
  - Simulation error in the Calculator: each team's xPts ± 95% (next race, ranked by xPts: about ±0.9 at 10,000
    weekends), and ≈ on teams whose paired gap to #1 is under 2 SE (shared assets cancel, so it's much tighter than
    ±0.9: at R16 none of the top 20). P(beat) / P(+25) and the head-to-head win chance get their ± in a tooltip.
- [x] 2026-09-27, independent review batch 1: correctness (review and plan in `docs/reviews/2026-09-27/`; user
      asked for batch 1 now and batches 2-4 after, including what only pays off next season). All confirmed in the
      code first. Backtest section 6 (R5-R15, 3,000 sims): CRPS 8.761 -> 8.681, MAE 12.125 -> 11.959, 10-90% range
      85% -> 81%, 25-75% 56% -> 52% (nominal 80/50: no longer too wide), bias +0.20 -> +1.19 (see below).
  - Retired cars keep the overtakes made before stopping (66 unclassified cars R1-R15 scored 202 overtake points;
    the rank sim gave them none). fitOvertakes adds retirees with their own intercept and exposure phi + (1 - phi) x
    share of the race run (Jolpica `laps`, now in the result rows with `dns`), phi by profile likelihood (0.35:
    early retirees often had 3-6, lap 1 counts); a non-starter has none. The sim draws each retirement's share from
    this season's retirements (`model.ovRet`). Simulated overtakes per starter at R16: 3.75 -> 4.68 vs the circuit's
    4.70. The new bias is the overtake LEVEL forecast (+0.54 per driver walk-forward; R1-R4 averaged 5.9, later
    rounds 4.3; per-round error ±2.4, so not significant over 11 rounds): the missing retiree overtakes used to
    cancel it. Not retuned; a recency-weighted level is a batch-2 challenger. Places lost stay too few (known gap).
  - Safety car: P(no SC from retirements) was (1-q)^E[N]; now E[(1-q)^N] under the actual retirement process
    (independent cars x Poisson incidents of 1-2 cars). Reviewer's fixture 48.7% -> 50.0%. `sim.scOver` counts races
    whose retirements alone exceed the circuit's rate.
  - Market: `applyOdds` simulates under the known grid penalties and, when the quote (`odds.at`) is from after
    qualifying ended, the known qualifying order (`oddsKnown`); pole and qualifying pace don't move once qualifying is
    known. Test: a fast car qualified last was made 0.74% slower to match the market; now ~0. The last calibration
    simulation (never read) is gone (~11% of the samples). Partial Kalshi books (podium with 12-18 of 22) no longer
    hand all places to the listed drivers: each missing driver counts at half the longest listed price
    (`extras._norm`); `backtest/odds_by_round.json` rebuilt from the cached candles (now includes R15).
  - Completed sessions: F1 Fantasy's scored qualifying / sprint ("Sprint Qualifying") points are locked as scored
    (`scoredSessions` from `data.live`; constructors' bonus = their total less their drivers'); the qualifying order
    comes from the scoring lines' positions when OpenF1 lags. Until scored, OpenF1's classification flags
    (`weekend.status`: dnf/dns/dsq, no time in qualifying) replace "anyone missing retired". The Calculator says
    which sessions are scored and which are provisional. walk.js drops `live` (it leaked R15's qualifying).
  - Planner: stage prices carried cumulatively (a rise after race 1 used to vanish at race 3, freeing $0.6m that
    didn't exist). Sim lab: same raceSetup options as the Calculator (`setupOpts`; it applied practice at 0.25, not
    0.5, and ignored your market weight).
  - Price rule (review C08): the average is over the races in the last three rounds; a round sat out isn't a zero
    (`Engine.priceBase`, used by Budget, the Lab and the tests). 493/495 real changes (was 422/425, and 70 more
    covered: early rounds, returning cards). Hadjar and Lawson's RB card after R15 now fit. Left: Gasly and Lawson
    after R8, opposite directions, most likely points corrected after the prices were set (unverified).
    Unexplained: Lawson's RB card fell 10.3 -> 9.7 after R14 while inactive.
  - Ties: P(beat) in the Calculator counted a tie as half; now strict like the head-to-heads, which show the tie
    chance (>= 0.5%). An edited xPts is labelled a what-if (it shifts every sample).
  - Numerical edges: `solve` leaves an unidentifiable variable at 0 (was ~1e12), `pick` never draws a zero /
    negative / NaN weight (uniform if none positive), `expectedPositions` defines ties without noise, `simulate`
    rejects N that isn't a positive integer.
- [x] 2026-09-26, autonomy steps 1-3 (user's list: "make it autonomous / easy to operate and allow it to improve
      itself"). 1: session-aware refresh (refresh.py `refresh_plan` -> build/refresh-plan.json; Supabase function
      `refresh` started by pg_cron every 5 min; Settings > Admin > Data refresh with Refresh now; refresh.yml's own
      timer is a 6-hourly fallback). Found on the way: admin.js built the function URL at load, before sync.js set
      SB_URL (circular import) -> "undefined/functions/v1/refresh", CSP-blocked; a bundle-order test guards it now.
      2: health.py (problems + 3-day notices for mid-season oddities) in Settings > Admin > Data health and a
      self-managing "Data health" GitHub issue (user chose issue + email over a mail service). 3: backtest/accuracy.js
      (frozen projection vs result and walk-forward per certified round -> history/<season>/accuracy.json, run by
      refresh.py, ~3 s, skipped when unchanged) and a weekly settings fit (.github/workflows/fit.yml, Tuesdays,
      fit.js --save -> fit.json) shown in the Sim lab's Model health panel. The fit only proposes: fitted in-sample,
      a gain under ~0.1 CRPS is noise; adopting a change stays the owner's decision (applied by hand in engine.js).
- [x] 2026-09-26, rivals checked in the browser by the user: Manage rivals, the Calculator's rival start team and
      goal, the "My rivals" tab, the ⓘ tooltips, and a tracking-league rival picked by username.
- [x] 2026-09-26, explanations into ⓘ tooltips (user: "comments like these should be hidden in small tool tips",
      showing the Calculator's note under Best Teams and the rivals head-to-head note). Moved: Best Teams' note
      (a goal with nothing to beat stays visible next to the budget), the plan-transfers note, chips-used note,
      Simulation note (active edits stay visible as a warning), League and Rivals head-to-head (your xPts moved into
      the title's small text), Rivals points race, live league standings' Boost/penalty explanation, Elite season
      (chart + table notes in one), Elite chip usage, Elite ownership (into its existing ⓘ), Hindsight season,
      Positions. Kept visible: status lines (Live scores as of…, template overlap, Hindsight model team sum,
      calendar trend) and empty states. Convention added to CLAUDE.md.
- [x] 2026-09-26, "My rivals" tab (user asked where a side-by-side view would go; agreed: a third tab in the Leagues
      group, not a pretend league, so the League views stay real leagues). rivals-view.js: your team (switch between
      your linked teams, `state.rvMe`) against the picked rivals' current line-ups on the same simulated weekends
      (P(win), expected gap, 10-90% range of the gap, "Aim to beat in the Calculator" sets goal rival), differentials,
      and the points race (Total / Relative / Race points / Rank, chips) with your teams, the picked teams and, for a
      template, the #100/#500 cut-off as a dashed line (templates have no season). League's head-to-head, ownership
      table and chart became shared functions (`h2h`, `ownTable`, `pointsRace`); League's chart now starts a late
      joiner's line at its first known round (it used to run from 0), and `chipMarks` adds chips worked out by
      tracking (rivals' chips no longer need an import). Not browser-checked in that session (no data feeds).
- [x] 2026-09-26, Rivals, first step (user's decisions: joining the tracking league never makes anyone a rival, the
      list would grow too long; rivals are only teams the user picks from the tracking league, no other users' private
      leagues (too much manual work); the League views stay limited to real leagues). `rivals.js`: "Manage rivals"
      dialog (search a username in `tracked_accounts`, tick its teams; your own teams can't be picked), opened from
      the Calculator's start-team picker, next to goal "Beat a rival" and from Settings. Picks = `state.rivals`
      `[{ak, tk}]` (schema 7; synced with the settings; carried into a new season, a team no longer in the league
      shows as such). `pullRivals` loads the picked accounts' rows; `tracking.js rivalBody/mergeRivals` merge only
      the picked teams into `LEAGUE_DATA` after your own data (which wins); `forecast.js rivalTeams()` = picked teams
      whose next line-up `Hind.track` knows (`league.js nextIds`), keyed by team key (`rivalCfg` too). The private
      leagues' members are no longer Calculator rivals (schema 7 drops old rival picks and `rivalCfg`); they stay in
      the League views, head-to-head and live standings. Not checked in a browser (no data feeds in that session).
      Same day, user's follow-up: private-league members pickable again, but only for him (the dialog lists the
      members of `league_data`'s leagues, which only `league_readers` get; pick `{lg, tk}`), and the top-100/500
      templates as picks for everyone (`{tpl}`, forecast.js `templateTeam`, shared with the template goals).
- [x] 2026-09-26, Settings > Admin (admin.js): admins = accounts in `owners` (set in SQL only; the user expects
      no other admins for now, so no appointing from the page: that would let one stolen account add more). They
      edit only the known app_config keys (RLS allowlist `app_config_admin_key`): site notice (typed by the admin,
      shown to everyone incl. signed out, closable per notice text), tracking league code and name, help contact
      (email or https link, shown in the setup). No adding or deleting settings from the page. The tracking league's
      10-team cap is only for testing; it's lifted on F1 Fantasy, no setting needed. Signing out now resets the
      browser to a new visitor's view (everything is in the account) unless it holds unsynced changes.
- [x] 2026-09-26, Team Tracking phase A (docs/team-tracking-plan.md): Supabase `tracked_accounts` (signed-in read,
      written by the private workflow), `account_links` (own row only, not unique on the account key), `app_config`
      (the join code, signed-in read). `f1feeds.account_key` / core.js `accountKey` (shared vector). Private repo:
      the `LEAGUE_IDS` entry `<id>:<Name>:track` keeps usernames + account keys in its snapshots (never in
      league_data) and uploads one row per account (per-round points only where the round before is known too, so a
      late joiner gets no lumped round; seen line-ups), changed rows only (`state/tracked.json`), earlier seasons'
      rows deleted. `Hind.track` keeps a seen line-up without that round's points (a late joiner's first snapshot) so
      the next team is still known (bank/free unknown: the page says so). Page: setup dialog opens once per tab while
      signed in without a link; linking replaces the Calculator's teams (keeping one already following a team);
      Delete puts them back to examples; the Calculator starts from "No starting team" while the active team is only
      an example. The Import-a-data-export button and `import.js` were removed at the user's request (exports still
      feed `backfill.py`). Checked in the browser with an in-memory stand-in for supabase-js: auto-open with the
      code, search "pit w" -> "Fantasy Pit Wall" + team names, link, reload doesn't ask, Change, Delete.
- [x] 2026-09-26, security review (scored 7/10; the user approved all nine fixes, in order): 1 passphrase no longer
      synced (non-extractable key per browser), PBKDF2 600k; 2 supabase-js bundled, hash-based CSP; 3 feed cache can't
      be poisoned by a block page, atomic writes; 4 live function: separate feed/stats columns, atomic claims, back-off;
      5 team keys; 6 ES modules bundled by esbuild, engine functions split into stages (output-identical), CLICK_ON
      table; 7 configs row capped at 1 MB, owners policy; 8 scope-aware renames, dead pit-wall.html, this file split
      out of CLAUDE.md; 9 actions pinned to SHAs, least-privilege jobs (refresh read-only, history the only writer).
- [x] 2026-09-26, security review items 1-4 (see git log 6e7eed6) and item 5: teams are known by a team key,
      `f1feeds.team_key` = first 16 hex of SHA-256("<F1 account guid>:<team number>") (the page's `teamTk` in
      import.js matches; tests check one vector in both). The private repo keys `rounds`/`lineups`/`rivals`/`seen` by
      it and adds `names` {key: latest name} and `v: 2`; records from before keys are placed by name when that name
      has exactly one key. Page: `teamKey(t)` (t.tk, else the name), `mkey(m)` for league members, `teamLabel(k)`;
      `state.teams[i].tk` comes from an import, `fillFromLineups`, or `adoptKeys` (unique name match on unlock), then
      follows the team through renames. Old (v1, name-keyed) sealed files still work. Checked: v1 and v2 payloads
      give identical league, tracking, hindsight, rival and decision output; a renamed team keeps its season.
- [x] 2026-09-25, from the F1 Fantasy Tools Discord findings (user's agent scraped #analyst-simulations and
      #analysis-chat, files in Downloads `F1_Fantasy_Sim_Findings_*.md`; ideas only, never rhter's sims or output):
      1. Scoring vs a team to beat on the same simulated weekends: goals rival / top-100 template / top-500 template;
         Best Teams columns P(beat), P(+25) (`GOAL_K`, the gain that moves rank), xGap (E[D]) and Gap 10–90%;
         sortable, and the ranking follows the sorted goal column (default P(beat)).
      2. Price average over the races so far (2026 rule, no "imaginary zeros"): `priceInfo` divides by 1-3, not 3.
      3. Final Fix: "Value my chips and Final Fix" (Plan & chip) shows, once qualifying is known, the best single driver
         swap on points still to be scored (total − known qualifying/sprint points; Boost stays on the slot), with the
         community's ~+20 threshold. 4. Same pop-up: X3, No Negative, Autopilot (+ how often it moves the Boost),
         Wildcard and Limitless gains for the starting team next race. 5. Chalky vs flat: the optimiser keeps 400 teams
         and the note says how many are within 5% of the best.
      Scoring details: no −5 for no qualifying time in a wet session; Driver of the Day popularity per driver
      (`dotdPopularity`: votes won vs what his finishes would earn, 2 pseudo-votes; 2026: VER ×2.2, RUS ×0.5). The
      "−20 only below 90% distance" rule is already how classification works (a car past 90% is classified).
      Gate after these: CRPS 8.854 / MAE 12.18 (unchanged within noise).


### Round tracking (2026-09-25, user asked: "what do we get from a league member's page, and can't we get the rest?")
- [x] `backfill.py` keeps every league member's per-round record (`rivals`), `leagues.py` seals `seen` line-ups and
      rivals; `Hind.track` fills the rest. Validated (`tests/hindsight.test.js`): all 6 export teams given ONLY their
      R1 record rebuild R2–R14 chips, Boost, budget, bank and transfers exactly, whichever way the feed shows a Final
      Fix round. Budget = last budget + price changes of the team held (after Limitless: the team before it; after
      Final Fix: the qualifying team). Free = 2 + one carried, none out of Wildcard/Limitless.
- Findings: (1) inactive assets (a driver's old asset after a team move, e.g. LAW 114, HAD 11032 from R12) cost −25
      each per round, −35 on a sprint weekend (`inactive_driver_penality_points`); now in `score()`. (2) F1's own
      `subsallowed` goes stale for a team that doesn't save (an idle rival shows 2 free for 11 rounds); the rule gives 3,
      which matches whenever the team is active. (3) Not detectable from scores: Autopilot (= a Boost on the top
      scorer) and a No Negative that floored nothing; they can be marked by hand. (4) Several Final Fix swaps can fit
      one score; the one that also explains the next round wins.
- Page: League "Round by round" (a card per member per round, like F1's league view), Chips left / Bank / Free
      columns without an import; `applyTracked()` updates your teams after each race (line-up, bank, free, chips) unless
      `t.asOf` (the race a team is set up for; schema 5 sets it to the next race for older saves) is later; chips F1's
      data shows are locked in the Calculator (`lockedChips`), others stay markable. Rivals as starting team get the
      same bank/free/chips.
- [x] 2026-09-26 Checked on real data after Baku: the R15 snapshots' line-ups explain R15 for all 9 league teams
      (certified points, plain Boosts, no chips, every fit `sure`), but only after a fix. The leaderboard feeds update
      once qualifying is scored (Fri 14:32 UTC at Baku) with the round's line-ups AND its qualifying points; mapping
      a feed to "the last race started" filed that Friday feed under R14, so R14 took Baku's qualifying points and
      R15 missed them (4 teams unexplained, 4 more only via spurious Final Fixes). Now a feed belongs to the last
      round LOCKED before it (`leagues.py round_locks`/`gd_at`, private repo; refresh.py `elite_snapshots` works the
      gd out again on reading, so old elite files need no rewrite). Only the Baku-weekend files moved (2 league, 1
      global); `data/elite_history.json` R14 had the Friday cut-offs (#1 4119 instead of 4077) until the private
      workflow reruns.
- [ ] Decide (user): a dedicated "Pit Wall" F1 account whose session reads every opted-in team's rounds exactly
      (discussed 2026-09-25; not built). He made the account on 2026-09-25; the private repo's daily
      `session_check.py` (workflow "Pit Wall session check") logs whether its session still works to
      `history/session-check.csv`. First run 2026-09-25: HTTP 200, team returned.
- [ ] TO DO (set 2026-09-25): around 2026-10-09 (or as soon as a check run fails) read that log in
      `../pit-wall-private` (`git pull` first). The first failing day = the session's lifetime; then decide with the
      user whether account-based tracking can run unattended or needs a manual cookie refresh every N days.

### To do (agreed 2026-09-25, in this order)
- [x] 2026-09-25 Mechanical "model team" in Hindsight (rhter's public "stats team" ranked 1,166–4,105 globally in
      2023–25; a benchmark for ours). `Hind.modelTeam(proj)`: fresh $100m pick in the first projected round, then each
      round the best team for that race alone on projected points from last round's team (2 free, one carries, 3 max,
      −10 extra; budget moves with the held team's price changes; Boost = top projected driver; no chips); scored with
      `score()`. Projections: frozen (`DATA.projHist`, R15 on) else rebuilt (`DATA.projRebuilt`,
      `history/2026/rebuilt/`, `npm run rebuild`: `asOf(r)` through today's engine, so a little flattered). Starts at R2:
      R1 had no data (every asset projects ~28). First result: 2,705 pts over R2–R14 vs a top-100 average of 3,739.
      Panel "Model team" under Season: per round line-up, transfers, free, budget, xPts, pts, your teams' official
      points, top-100 average; the gaps count only rounds both have. Test: on perfect projections it scores exactly
      what it projected, and follows the transfer rules.
- [x] 2026-09-25 Tried in the backtest (section 9, `npm run backtest 9`: paired vs the shipped model, 5 seeds x 10,000
      sims, ± = SE over the 10 rounds). None adopted; the switches stay in engine.js, off:
      - Skewed noise (`SIM.qSkew` / `rSkew`, skew-normal shape): 2-5 all tie on CRPS (±0.01) and positions. Taken
        literally, 1/t² space skews the noise by only ~0.02 at our 0.15-0.3% sd, so it's a no-op.
      - Car + driver offset (`MODEL.mate "car"`, `offPrior`, `offHalfLife`): a tie (best MAE −0.03 ± 0.02 at prior 6).
      - Fastest-lap market (`SIM.flOddsW`): the 2026 series is KXF1FASTLAP (KXF1FASTESTLAP stopped after 2025), one
        event every round; now fetched live, archived at lock, and in `odds_by_round.json` (R5-R14). Worse at every
        weight (log FL −0.04 at 25%, −0.20 at 100%; CRPS +0.03 at 100%): thin books (Gasly 25% at Spain). Re-test
        with ~20 rounds. No per-race DNF market exists (KXF1RETIRE = Verstappen retiring from F1).
- [x] 2026-09-25 One-click overtake scenarios: Low / Base / High buttons under each circuit's Overtaking slider
      (Settings > Circuits). `Engine.ovScenarios(DATA)` = the 20th / 80th percentile of each finished round's overtakes
      per starter over the season mean (2026 after R14: ×0.70 / ×1.24; the sim has no round-level overtaking shock,
      so this is the swing one weekend can land in), times the circuit's fitted value, rounded to the slider's 0.05.
      Base clears the override (`state.circuits[gd].ov`). Hidden before 4 rounds. At Baku: VER xOV 3.2 / 4.5 / 5.7.
- [x] 2026-09-25 What more budget is worth (replaces rhter's per-constructor-pair slope, ~1.2 MCL+FER to ~1.7 with
      one A-tier constructor, after the user agreed: the payoff is a step function and he's backing off budget
      building since Monza). `Engine.budgetCurve(cand, team, o)`: the best team at every budget in $0.1m steps in one
      pass (~30 ms; `teamSpace` now shared with `optimise`; tested against a brute force at each cap). Calculator >
      Price changes > "What is more budget worth?": gain per race vs your budget from −$2m to +$5m, from your team
      (free transfers, −10 extras) and with a free rebuild, against the flat xΔ$Pts rate; step chart + table with
      what the extra money buys. Baku, fresh pick: $99.8m → $101.4m = +13.3 (ANT), nothing in between.
- [x] 2026-09-25 What a transfer is worth (nobody models it): Calculator > Plan & chip > "What is a transfer worth?".
      `planHorizon` over every simulated race (3), once per number of transfers made now (`firstMaxT` caps the first
      race only; unused free ones carry, extras −10) and once with one more free transfer: spend now vs bank, whether
      a hit pays, and what an extra free transfer is worth. Beam 6, ~2 s (shows "Working it out…" first). The plans
      end at the last simulated race, so a transfer still banked then counts for nothing: banking is undervalued a
      little. Planner stages shared with the race-by-race plan (`planStages`). Example (Team 1, Baku): 3 now with a
      −10 hit beats 2 by 9.6 over R15-R17, so an extra free transfer is worth exactly the 10 it saves.
- [ ] 9. The big one, once the rest is done (user wants time spent to get it right): a lap-by-lap race model built on
      sub-lap segments (rhter's own limitation: one time per lap can't produce DRS trains), car-performance envelopes
      (g-g-V from telemetry, projected onto the next track's geometry for pre-practice pace), minisector ideal laps
      (two disjoint sets, less sensitive to one perfect sector), and an energy-deployment model (2026 overtakes come
      from charge differences on energy-starved tracks: the "yo-yo"). Data: FastF1 / OpenF1 telemetry (car_data,
      location). Judge it with the section 6 gate: it has to beat the current model, not just look more realistic.
      PLAN AGREED 2026-09-25 (design discussion with the user):
      - Ceilings (`npm run backtest 10`, the sim told the round's real answer; 3 seeds x 3,000): real race pace
        −0.44 ± 0.11 CRPS, real race overtake level −0.41 ± 0.16 (race overtakes per driver ran 1.1 Monaco … 11.7
        Monza), both + qualifying pace −0.75 ± 0.26; real qualifying pace −0.01 ± 0.13 and the real grid +0.10 ± 0.12
        (nothing). So the targets are race pace and the round's overtake level; minisectors (qualifying pace) come last.
      - 2026 has no DRS: the car within 1 s gets Overtake Mode (extra electrical deployment), which costs it charge ->
        the yo-yo (pass, clip, repassed). "Trains" in the lap model = Overtake Mode trains. Battery charge isn't in the
        public telemetry (speed/throttle/brake/gear/RPM only): energy use is inferred from clipping in the speed trace.
      - Split: `telemetry.py` (FastF1 + numpy; cache in `%LOCALAPPDATA%\pit-wall\fastf1`, never in OneDrive/the repo)
        writes small JSON (`history/2026/telemetry/`: track segments, laps/positions/speed traps, envelopes,
        minisectors). engine.js stays pure JS: `simulate()` keeps weekend draws, qualifying, DNF/rain draws and
        scoring; only its inner `race(grid, …)` gets an alternative `raceLaps()` behind `SIM.raceModel`, returning
        the finishing order + each driver's overtakes. Small parameters (pass chance vs gap and pace difference, dirty
        air, energy) are fitted on lap-pair events, walk-forward (`kernel_by_round.json`, like practice_by_round);
        section 6 only judges, never tunes.
      - Where it runs (user, 2026-09-25): at build time, NOT in the Calculator (future users must never wait). CI runs
        it when a new session lands (after each practice session before lock, and after the race for the next race)
        and ships the results; the Calculator reads them. Plus an owner-only "Sim lab" tab (shown only when signed in
        as the user; a UI gate, the data is public anyway) with panels like rhter's (built from OUR sim): asset table
        (Qpace, Rpace, DNF, FL, xOV, DotD, p25/xPts/p75, xPPM), price-step probabilities, qualifying/race position
        matrices, average position and gap to the field by lap, points-per-$m scatter, violins, team score
        distributions; a rerun button and toggles for every switch, including those kept but off by default. First
        version after stage 2; lap panels with stage 3.
        Securing it (agreed 2026-09-25): not a separate site (free Pages can't be private; a second site = second
        sign-in, UI and split backtests). Same page, three locks: (1) the tab shows only for accounts in a Supabase
        `owners` table (RLS); (2) CI writes the full Sim lab results to a Supabase table only owners can read (RLS);
        the public build keeps only what the Calculator needs; (3) Rerun = a Supabase edge function that checks the
        JWT + owners, then starts the GitHub workflow (workflow_dispatch with the toggles as inputs) with a
        fine-grained token (Actions write, this repo only) held in Supabase secrets, never in the browser.
        The code stays in this PUBLIC repo while item 9 is developed (user: no Actions limits); once everything runs
        properly, consider moving the whole thing private. Only the pipeline would move; the tab and Calculator
        keep reading Supabase.
      - Data pacing: FastF1 first (OpenF1 car_data only as a fallback), one session at a time, ~30 s apart, ≤ ~20
        sessions per sitting, stop and ask on any 403/429 or run of errors, never while a session is live. Measure one
        telemetry session's size before the bulk (estimate 50–100 MB each, 3–6 GB for the season). CI may fetch each
        weekend's practice telemetry once and archive the result (user OK'd).
      - Adoption rule (set before any results): a stage is ON only if section 9 paired (5 seeds x 10,000, R5+) gives
        ΔCRPS at least 1 SE below 0 and ΔMAE ≤ 0, log R not worse. A TIE (within noise) -> the option needing the
        least manual adjustment if things change later (user's rule, 2026-09-25: fewer hand-set values, manual steps
        and breakable feeds; refits itself from data). Log every tie decision here with where and why. Worse -> kept
        behind a switch, off. Confirm on rounds after the freeze (Baku on) that were never used for fitting.
      Stages (checkpoint at each):
      - [x] 0. Harness (2026-09-25): `walk.js` `withOracle` + per-category errors (overtakes, race places, the round's
        overtake level, sim ms); section 9 = named groups (`EXP=skew,car,fl|none`, `EXP_GRID=1` adds "CRPS, real
        grid" = the race model alone), section 10 = ceilings. Baseline 5 x 10,000: CRPS 8.831, MAE 12.179, real grid
        8.934, err OV 3.385, err places 2.364, err OV level 1.977, log Q −2.168, log R −2.387, 21 ms per 1,000 sims.
      - [x] 1. (2026-09-25) Data: laps/positions/speed traps for every 2026 session (small), then telemetry; track segments per
        circuit; 2025 qualifying geometry for the remaining circuits. Check: passes counted from laps match the
        official overtake lines per driver-race (else the pass model can't be fitted). In progress 2026-09-25:
        `telemetry.py` (laps / measure / passes; stops if a session is live). Race + sprint laps R1–R14 archived
        (`history/2026/telemetry/laps/gdNN.json`, 1.5 MB; 19 sessions, ~7 MB download each, no blocks).
        `telemetry.py passes`: passes = race-order changes between timing-line crossings (3 per lap), pit-lane
        intervals excluded, lapping not counted (tested). vs the official overtake lines: races r 0.85 per
        driver-race, 1227 counted vs 1472 official; sprints r 0.91, 280 vs 317. Lap-end positions only: r 0.82,
        1010 (so sub-lap sampling matters). Too few where the yo-yo swaps happen between lines (Monza 163 vs 258,
        65 of them with the cars < 0.3 s apart); too many where F1 evidently skips passes under SC/VSC or on slow /
        retiring cars (Monaco 51 vs 24, Madrid 47 vs 33, Canada, Miami). Conclusion: good enough per driver, but
        timing lines miss ~20% of passes, so passes must be counted along the lap from race telemetry (position
        data), and race telemetry is needed in stage 1, not only in 3b.
        TIE DECISION 1 (2026-09-25, pass counting): filtering out passes under SC/VSC and on cars >15% slower or
        retiring within 2 laps took r 0.863 -> 0.883 but made the total worse (1507 -> 1289 vs 1789 official,
        mean |round total error| 23 -> 27): a tie. Kept NO filters (the rule: two hand-set thresholds to maintain
        vs none). Revisit once passes come from telemetry.
        Telemetry sizes (measured): qualifying ~50 MB, race ~80-180 MB, sprint ~50 MB; ~6-10 s each. Race + sprint
        telemetry R1-R14 cached (19 sessions, 1.9 GB in %LOCALAPPDATA%\pit-wall\fastf1; `laps --telemetry`).
        Passes from position telemetry TRIED AND DROPPED (2026-09-25, not a tie: worse on most tracks). The public
        feed repeats its last sample ~40-44% of the time (car and position data), releases backlogs late (GAS
        frozen ~3 s at Roggia every lap, then catches up), and traced lap shapes are unreliable per track
        (Hungary lap 3.65 km vs ~4.38 real; speed-integrated lap length 3.95-4.40 km on similar laps). With stalls
        masked (+4 s) and a 40 m hysteresis Monza gave 242 vs 258 official (r 0.90), but across all 19 sessions
        it over-counted badly (Suzuka crossover, Hungary geometry, ...); fixing it needs per-track patches. Decision:
        passes from the timing lines (exact timing loops, r 0.85) with the LEVEL anchored to the official overtake
        lines (what fantasy scores); telemetry only for one stall-free lap per session (shape, energy, envelopes).
        Early read for stage 2 (race telemetry, in-sample, n=14): a track's full-throttle share (>= 98% throttle)
        ranks with its race overtakes per driver at Spearman +0.60, the share of full-throttle time > 200 km/h
        spent decelerating ("super-clipping") at +0.53 (circuit history: −0.2..0.2). Monza 48.7% full throttle ->
        11.7 overtakes; Monaco 19.9% -> 1.1; Hungary (22%, 4.6) the outlier.
        Done: lap records for all 70 sessions R1-R14 (FP/SQ/S/Q/R, 3.4 MB); race, sprint and qualifying telemetry
        cached (33 sessions, 2.6 GB). Still to fetch: practice telemetry (for stage 2's index at lock; after Baku)
        and Baku itself. Track segments moved to stage 2, where the energy index first uses them.
      - [x] 2. (2026-09-25) Track index -> the round's overtake level (`circuit.ov`), walk-forward. ADOPTED, but the
        winning index is the track's AVERAGE SPEED, not a telemetry energy measure. Per-session features from the
        cached telemetry (scratch script, not kept; stall-free laps only): full-throttle share, "super-clipping",
        braking zones, longest full-throttle run, top speed, lap length, average speed. Correlation with log race
        overtakes per starter (R1-R14, qualifying laps): average speed r 0.75, full throttle 0.62, full throttle /
        braking zones 0.61, clipping 0.40. Single-feature fits, |error| of the round level per driver: flat 1.81 LOO /
        2.10 walk-forward; average speed 1.50 / 1.83; full throttle 1.77 / 2.16; braking zones 1.74 / 2.17; the
        hand-set power/street/fast tags 1.77-1.98 / 2.02-3.16. So no telemetry is needed: speed = circuit length
        (`config/season.json` circuits.km, official figures; telemetry laps measure ~1% shorter, checked on all 14)
        / the practice reference lap (`practice.py ref_lap`: median of the 10 fastest drivers' best clean laps; a
        weekend takes its fastest session's). `engine.js` TRACK.speed: log overtakes per starter regressed on the
        standardised speed over this season's rounds (ridge 2, needs 5 rounds), applied only to the NEXT race once
        its practice has run (sprint weekends: FP1 only, as at lock); later races keep the flat level.
        Past rounds' laps: `trackStats[gd].lap` from `history/2026/practice/gdNN.json` (R1-R14 backfilled from
        `practice_by_round.json`, which now carries `ref`). Settings > Circuits shows the speed and the multiplier.
        Evidence: section 2 LOO overtakes better than flat 11% (ridge 0) / 14% (2) / 17% (5). Section 9 paired
        (5 x 10,000, R5-R14) ridge 2: CRPS −0.214 ± 0.122, MAE −0.342 ± 0.195, real grid −0.227 ± 0.119, err OV
        −0.349 ± 0.172, err OV level −0.311 ± 0.304, log Q −0.002, log R −0.003 (noise: Q doesn't depend on it).
        Mean level (speedVar 1) −0.195 / −0.410; ridge 5 −0.187 ± 0.099 / −0.250. Passes the adoption rule; ridge 2
        (best CRPS). Section 6 after: CRPS 8.62, MAE 11.84 (was 8.85 / 12.17); "without practice" is now 8.84, i.e.
        practice's value is mostly this input. About half the ceiling (−0.41) captured.
        TO CHECK (first round never used for fitting): Baku R15 forecast 206.6 km/h -> ×0.70 = 3.3 race overtakes
        per starter (season 4.78). Baku is slow on average but has a 2 km flat-out run, a likely miss; compare after
        the race, and each round's forecast vs actual as they come. Telemetry energy features may still help as a
        second feature once ~20 rounds exist (full throttle / braking zones were next best).
      - [x] 3a + 3b (2026-09-25): BUILT, NOT ADOPTED (switch `SIM.raceModel`, default "rank"; "laps" = 3a,
        "segments" = 3b). Both tie on points and are worse on positions and per-driver detail, so both stay off.
        3a `raceLaps()`: grid start (SIM.lapStart 0.25 s/slot), lap time + race-long offset + 0.40 s noise
        (measured), one stop in the middle half (pit loss 23 s, measured median; stops reorder without passes),
        retirement on a random lap (its passes still count), SC bunches the field and freezes passing 3 laps. Order
        changes on track only by passes: logit theta + kappa x 1.67 x pace advantage (s/lap) − 2.63 x gap − 4.23 x
        min(gap, 0.5) + driver skill (+1 on lap 1), measured on 5,657 lap-end pairs (R1-R14, round level free;
        through R6 1.37 / −2.42, stable). A failed pass = held behind. Calibrated per simulate call from pilot races
        with the main loop's weekend draws: theta so passes per starter = the circuit's level (stage 2), kappa so
        the grid-finish rank correlation = circuit.grid (SIM.lapGrid). Data found: lap 1 = 35% of lap-end passes;
        P(pass by the next lap) within 0.5 s: 9% slower car ... 78% > 1 s/lap faster.
        3b `raceSegs()`: three timing segments a lap; segment pass curve [1.15, −5.21 gap, −0.41 below 0.3 s,
        −0.30 if just passed by that car] from 14,486 segment pairs (stable R8-R14). NO yo-yo at timing-line
        resolution (a just-passed car re-passes LESS at equal gap and pace); the yo-yo is BETWEEN the lines:
        official − line-counted overtakes per driver-race = 0.04 + 0.144 x segments within 0.3 s of another car
        (r(official, lines) 0.846 -> 0.864 with it). So each segment a pair runs < 0.3 s apart, both get a
        pass-and-repass with chance 0.144 (SIM.yoyo); held-up gaps = 0.25 + exponential(0.45) s (measured quantiles
        0.36 / 0.71 / 1.26 s).
        Section 5 (neutral track, actual): overtakes rank 4.05 / laps 4.75 / segments 4.89 (4.78); places lost
        −0.22 / −0.55 / −0.53 (−0.56); places gained 1.55 / 1.86 / 1.85 (1.61). The known gaps close, but gains run
        high. Section 9 paired (5 x 10,000, R5-R14, vs shipped): laps (one-way calibration) CRPS −0.011 ± 0.091,
        MAE +0.044, real grid +0.092, err OV +0.190 ± 0.149, err places +0.061 ± 0.030, log R −0.019; laps
        (two-way) −0.009 ± 0.100, +0.023, +0.118, +0.181, +0.064 ± 0.031, −0.017; laps order + regression
        overtakes (`SIM.lapOv` "regression") +0.095 ± 0.045 (worse), MAE +0.114, err OV +0.079, places +0.065;
        segments −0.008 ± 0.103, MAE −0.006, real grid +0.099, err OV +0.168 ± 0.160, places +0.056 ± 0.032, OV
        level +0.223, log R −0.015. Runtime 1.0 / 2.3 s per 10,000 races (rank 0.2 s).
        Reading: the lap races' finishing ORDER is the problem (worse places and log R even with regression
        overtakes); movement from the grid is too spread out (gains 1.85 vs 1.61 at a matched rank correlation).
        Ideas not tried: fit lapStart / lap1 / followMin to places gained & lost (section 5 targets, not the gate);
        tyre strategy offsets; fit the kernel on model pace rather than realised laps; stage 4 (race pace) is the
        bigger ceiling (−0.44) and may matter more than the race mechanics.
      - [x] 4. (2026-09-25) STOPPED AT THE FEASIBILITY CHECK: no signal, so no engine work. Simplified envelope =
        time lost per speed band (<140 / 140-200 / 200-260 / >260 km/h, by the fastest lap's speed at each point of
        the distance-normalised lap) on each team's best stall-free qualifying lap vs the session's fastest (scratch
        script, not kept; 12 rounds usable, China/Japan too stalled). Band time shares look right (Monaco 42% < 140,
        Monza 53% > 260). Walk-forward R4+ (95 team-rounds): predicted team swing at the track (track band mix x the
        team's band profile relative to its overall gap over earlier rounds) vs actual: qualifying r 0.03, race pace
        r 0.10. Split-half stability of team band profiles across teams: fast corners 200-260 km/h 0.77, slow 0.09,
        140-200 −0.16, straights −0.28 (2026 straight-line speed follows each track's energy budget, not the car).
        Fast-corner band alone: qualifying r 0.17, race r 0.01. Race pace (the −0.44 ceiling) shows nothing; like
        the hand-set track tags before (~0%), track-type fit doesn't predict team pace in 2026. The ceiling looks
        like weekend-specific variation. Re-test with ~20 rounds (fast-corner band for qualifying only).
        2026-09-26, user asked for 4 and 5 built anyway and all of 2-5 run together: stage 4 now exists as a switch,
        off (MODEL.bandQ / bandR = weight on the shift (%) = (next track's practice fast-corner share − the average
        of earlier rounds' practice shares) x the team's fast-corner loss relative to its gap (qualifying, earlier
        rounds, shrunk bandShrink 3), from bandMin 3 rounds with practice shares; `bandShift`). Data:
        `telemetry.py bands` -> `history/2026/telemetry/bands/gdNN.json` (Q: shares + per-team loss per band; FP:
        the fastest practice lap's shares), embedded as DATA.bands; walk.js gives round r only earlier rounds + its
        own FP. Shifts are small (0-0.15% of a lap, midfield/back only).
      - [x] 5. (2026-09-26) Built for the backtest only (not in the live pipeline): `telemetry.py minisectors` ->
        `history/2026/telemetry/minisectors/gdNN.json`: per practice session and driver, push laps (104%, no
        in/out laps, stall-free) split into two disjoint sets (odd/even), each set's ideal lap over 24 equal-
        distance minisectors, averaged; % off the session's best. walk.js `practiceMini` swaps it in for the
        short-run gap (evaluate option `practiceMini`). vs the lap-based gap: r 0.80 over 298 driver-sessions.
        Practice telemetry fetched 2026-09-26 for this: FP2/FP3 of the normal weekends R6-R14 and FP1 of the
        sprints R5/R9/R12 (17 sessions, 51-105 MB each, no blocks); R1-R4 and normal-weekend FP1 not fetched.
        ALL OF 2-5 TOGETHER (section 9 group `combo`, 5 x 10,000, R5-R14, vs shipped, which includes 2):
        without 2 +0.214 ± 0.122 CRPS (so stage 2 = −0.214); +3 −0.008 ± 0.103 (places +0.056); +4 −0.007 ±
        0.010; +5 −0.029 ± 0.032 (log Q −0.057, places +0.094); 2+3+4+5 −0.010 ± 0.117, MAE +0.092, places
        +0.191 ± 0.052, log Q −0.059. Parts 3+4+5 sum to −0.044; together −0.010: NO synergy, the combination is
        worse on places and qualifying positions. Stage 2 carries all the gain. 4 and 5 stay off (5 isn't wired
        into refresh.py / practice.py at all; it would need practice telemetry in CI).
      - [x] 6. (2026-09-25) Sim lab tab built (`web/js/lab.js`, view "lab", rail button `#labNav`). DESIGN CHANGE vs
        the plan above: runs happen IN THE BROWSER on demand, not in CI. The plan assumed the lap model would take
        minutes; it takes 1-3 s per 10,000 races (segments 2.9 s at Baku), so there is no GitHub token, edge function
        or results table: fewer secrets and moving parts (the least-upkeep rule). Lock (1) stays: the tab shows only
        for accounts in the Supabase `owners` table (RLS: each user reads only their own row; `supabase/setup.sql`,
        plus an `insert ... where email = ...` the user runs once), or on localhost with `?lab=1`. Everything shown
        comes from the public build anyway. Since every shipped switch keeps the fast rank model, the Calculator
        needs no build-time runs; add a CI run only if a slow model is ever adopted.
        Controls: race (next 3), weekends (2k-20k), "compare with the shipped model" (same seed), Rerun, Reset;
        20 switches from SIM / TRACK / MODEL incl. ones kept off (race model rank/laps/segments, lapOv, lapGrid,
        yoyo, ovModel, pitStops, incident, TRACK.speed + ridge, teamPace, oddsW, flOddsW, practiceQ/R, mate, qSd,
        rSd, qSkew, rSkew, unc); shipped value on hover, changed ones highlighted. Switches are applied to Engine.* for
        the run only (`withLab`) and restored, so no other view changes; settings in localStorage `pitwall.lab` (not
        synced). Panels: asset table (Q/R pace, DNF, FL, DotD, xOV, p25/xPts/p75, xPPM, P(rise)/P(drop), Δ vs
        shipped), qualifying/race position matrices with average position, points-vs-price scatter, the starting
        team's points distribution (shipped model dashed), per-asset points histograms, and (2026-09-26) average
        position / gap to the leader by lap (lap races only: `simulate(..., { trace: true })` returns
        `sim.laps` {n, pos, gap, run} from raceLaps/raceSegs; your starting team bold). Price-step matrix and violins:
        built in b1efaf4 (this "not yet" was stale until 2026-09-28).
- [ ] After each round: `npm run backtest 6 7` (the gate + frozen projection vs result). After a few more rounds,
      `npm run fit` again; with ~20 rounds the ±0.1 differences may become readable. `python backtest/odds_rounds.py`
      is only needed for rounds before the live odds archive (history/2026/odds, from R15).
Private league IDs are never written into this public repo: anyone holding one can read that league's feed,
manager names included. They live in the `LEAGUE_IDS` secret (and, after 0b, the private repo).

R. Code review (2026-09-24, user asked for a critique then "implement all"): split app.html into `web/`, extracted
   `hindsight.js`, `f1feeds.py`, `config/`, tests + CI gate, backtests, lint/format/types. Bugs fixed: page crashed
   once no race was left (now a season-over mode: forecast views hidden, Hindsight/Stats/League/Elite/Live work);
   sync silently dropped unsent edits when the account had also changed (now asks); defaults shared by reference;
   rivals identified by name only (now league + name); Live function could overwrite fresh scoring lines; X3 and
   Autopilot were applied to every race of a 2-3 race horizon (X3 3-race total was ~108 pts too high); a new season
   wiped saved settings (now carried over, teams fresh); Projections' pace-nudge buttons were hidden after any view
   switch (`data-v` clash); an open practice stint was dropped.
   - [x] Supabase `smooth-action` redeployed by the user 2026-09-24 (lost-update fix, generated event tables);
         checked: answers for gd 15 with all 35 assets. Scoring lines appear from Baku FP/quali on.
   - [x] 2026-09-24, user approved: practice short-run weight 0.3 -> 0.5, track team-pace shift off, DNF no
         recency with shrink k=16 (was half-life 6 / k=4). See Model decisions. Worth re-running `npm run backtest`
         after a few more rounds (practice needs `python backtest/practice_rounds.py` first).
0. [x] 2026-09-24: tested and pushed the Elite view, sealed private leagues and the Actions bump (checkout@v7,
   setup-python@v7, cache@v6, upload-pages-artifact@v5, deploy-pages@v5). Checked: tags resolve; global feed
   aggregates; a 403 league comes through as `pending`; seal.js -> page `unseal` round-trip under WebCrypto (wrong key
   rejected, no user_name/guid/social_id in the payload); first render with no `DATA.elite`, no `leagueSealed`, no
   `top100`; unlock form, league picker, pending league and auto-unlock on reload in a browser; Import `ovPts`/`ovRank`
   feeding Elite. F1's `FeedTime` is US text (`9/17/2026 1:59:44 PM`); `feed_time()` now converts it to ISO because
   Firefox/Safari can't parse the original.
0b. [x] 2026-09-24: private/public split built. The private repo fetches and seals; this repo's `refresh.py` only
     embeds `data/league.sealed.json`, and the `LEAGUE_*` env is gone from `refresh.yml`. Tested locally end to end
     (seal, skip when unchanged, FORCE reseal, snapshot, embed, page decrypt). If `LEAGUE_KEY`/`LEAGUE_IDS` were ever
     added as secrets on the PUBLIC repo, delete them there. After changing `LEAGUE_KEY`: run the private workflow
     with **force**.
0c. [x] 2026-09-24: League points race from the sealed round table (backfill R1–R14 + snapshots); Elite "Season vs
     the elite" (gap-to-#100 or total chart, round scores vs top-10/100 averages). R1–R14 cut-offs are an estimate
     from today's top 100 (`est: true`); real ones from R15 via `elite_history.json`. R14 estimate = real, exactly.
0d. [x] 2026-09-24: season archive (`history/2026/`, see Files) committed by the public workflow.
0e. [x] 2026-09-24: Hindsight view: best team per past round (budget $100m / your budget / no cap) and, per own team,
     the best move from its actual starting line-up with its budget, free transfers (−10 extra) and chip. Scoring
     rebuilds F1's official round score exactly for 39/42 team-rounds (R1–R14); the misses are No Negative and Final
     Fix rounds, which aren't modelled and are flagged. Gotchas found: R1's `gd_initial_team` is a draft (treat R1 as
     a fresh pick); Limitless rounds have an empty start line-up; the latest round's budget is only in
     `team_info.maxTeambal`. Invariant worth re-checking after changes: best reachable >= official, except those chips.
1. [x] `data/elite_top100.json` built from the R14 top-100 CSV (100 teams, all names matched). Re-run
   `python elite_import.py "<Downloads>/f1_global_top100_lineups.csv"` after a fresh export and commit the JSON.
2. Leaderboard feeds (public, no login): global top 500 `feeds/leaderboard/public/global/list_1_0_1.json`;
   private league `feeds/leaderboard/privateleague/list_1_{leagueId}_0_1.json` (403 until first published). Rows:
   `cur_rank, cur_points, team_name (URL-encoded), team_no, user_team` (7 PlayerIds) plus `user_name, user_guid,
   social_id` (personal: never publish). Boost and chips are NOT in these feeds; that's what the top-100 CSV adds.
- [x] (done 2026-09-26, private repo `research/rhter-comparisons.md`) TO DO after the Baku race (set 2026-09-26, user's ask): score rhter's post-FP3 sims AND ours against the actual
      result. His numbers + ours (same state: post-FP3, qualifying held back, 20,000 sims, commit 0ac57e8) are in the
      PRIVATE clone `../pit-wall-private/research/rhter-r15-baku-post-fp3.md` (his output stays out of this public
      repo; calibration only). Fill in the actual table there, then compare: xPts MAE / rank corr, race overtakes per
      driver (his ~5.2 vs our ~2.8: the stage 2 speed level x0.70 on its first unseen round), Hadjar / Red Bull (his
      FP3 ideal lap has RED 2nd; ours HAD ~P9), retirement rates, win / pole shares. Keep doing it for rounds he posts.
- [x] 2026-09-26 After Baku: projections vs results (backtest 7, certified points: R15 MAE 14.8, rank corr 0.57;
      section 6 R5-R15 CRPS 8.76, MAE 12.13, with Baku practice in `backtest/practice_by_round.json`). Practice
      weights with R15 (section 4, R4-R15): short-run 0.5 vs 0.6 tie (quali MAE 1.849 / 1.842), long-run 0 still
      best, pull cap 0.8% ties: unchanged. The rhter comparison is in the private repo only
      (`research/rhter-comparisons.md`). A projected-vs-actual view across rounds could go in Hindsight once a few
      frozen rounds exist.
- [x] Final Fix (2026-09-24): the outgoing driver keeps the sessions before the swap (`ff.cat`, R = before the
      race; order Sprint, Qualifying, Race), the incoming one scores from it on, and the slot keeps its Boost.
      The swap lasts ONE race (found 2026-09-25): MaxPeet's R7 start line-up and R7 budget follow the R6
      qualifying team, not the swapped one (`fillFromLineups` assumed it stayed; fixed).
      Reproduces MaxPeet R6 (203) exactly; with it all 42 team-rounds R1–R14 match official scores. `backfill.py`
      stores the qualifying line-up as `ids` plus `ff: {out, in, cat}` (the export lists 8 ids). Hindsight finds the
      best single swap on top of a team (`hdFF`, within budget) and has an FF chip option. Only one example seen:
      sprint-weekend Final Fix (cat S?) is an assumption. Not offered in the Calculator (a forward FF is a
      post-qualifying decision).

### Feature plan from the f1fantasytools spec review (2026-09-24)
Spec: `Downloads/f1-fantasy-tools-feature-spec.md` (an agent's walk-through of their site). Its R14 Hindsight fixture
(254 pts at $126m) matches our optimiser exactly. Its No Negative rule is WRONG: NN floors every negative scoring
EVENT at 0 (drivers and constructors; the transfer penalty still applies). That reproduces official scores exactly.
User-approved order: 1–5, then the rest.
1. [x] No Negative in Hindsight: all assets' scoring events archived; `hist[].nn` = event-floored points, `hist[].ev` =
   [event index, points, frequency] rows (names/codes in `DATA.evNames`), `hist[].own` = ownership that round.
2. [x] Projections columns: DNF/FL/xOV/DotD were already there; added xNeg (all) and Pit xPts (constructors).
3. [x] Fuller Hindsight: top 10 teams, chip picker for the best team (x3/NN/LL), Incl/Excl, Δ$ column, copy as text.
   Plus the **team-level filter builder** (user asked for it): rules of property + min/max, applied inside the
   optimiser (additive per-asset attributes), for Hindsight and the Calculator's Best Teams.
4. [x] Decision impact per round (their Team Analyzer): transfer impact (IN − OUT − penalty, and Δ$), x2 change
   impact, chip impact (x3 = base(x3) + base(x2); NN = floored − raw; WC = penalties avoided; LL = vs the start
   team), and a season transfer summary (good/bad transfers). F1 records 0 transfers on Wildcard rounds: count
   line-up changes there. With NN modelled, best reachable >= official holds for every team-round except Final Fix.
5. [x] Statistics view: asset × round table (points, price, Δ$, pts/$m, ownership), scoring-category filter,
   AVG column/row, heatmap, own-team highlight, cell click -> that round's scoring lines.
6. [x] Elite ownership ± per round: every build saves `history/2026/elite/<feedTime>_<hash>.json` when the top-500
   line-ups change (`firstSeen` = when we first saw it); the page shows ± vs the previous round's snapshot (from R15).
   [x] 2026-09-26 Answered with the Baku times: the line-ups change with the first feed after the lock, i.e. once
   qualifying is scored (global feed 14:32 UTC Friday, ~1.1 picks per top-500 team changed, cut-offs up by the
   qualifying points; league feeds 16:45: the one team that transferred shows its new line-up), and NOT after the
   race (league line-ups identical Friday -> Saturday; top-500 ownership moved only by rank shuffles). The feed
   never updated between R14 and the Baku lock. So rivals' picks are visible from Friday evening, and the ± (from
   R15) compares a round's line-ups with the previous round's, as on their site.
7. [x] League chart (Total / Relative to a chosen team / Race points / Rank, chip badges; rivals' chips need an
   import, which now keeps each chip's round as `chipGd`): "relative to you" and race-points modes, chip markers.
8. [x] Direct xPts override per asset (alongside pace nudges).
9. [x] Calculator rework to match f1fantasytools' Team Calculator (user's screenshots, 2026-09-24; he likes its
   layout and settings pane). Layout: Best Teams (wide, left) | Settings (middle) | Drivers + Constructors (right).
   - Best Teams is one table: sections **Current Team** (always on top, for quick comparison), **Pinned Teams** (↺
     clears them) and **Best Teams**. Columns: # | CR ×2 | x2 | DR ×4 | $ | xPts | xΔ$ (or xΔ$Pts) | xSPts | ⋯.
     Hovering a rank number turns it into a pin icon; clicking pins the team (persisted, re-scored live; a pinned
     team shows the pin icon in the ranked list too). Assets unchanged from the current team are dimmed, new ones
     bright. Header buttons: **Filters** (popover with the filter builder: Total Cost, Expected Price Change,
     Expected Points, DNF/FL/DOTD odds, xOV, negative points, pit points), **Columns** (picker), gear (view options).
     Row ⋯ menu: Pin, Show transfers (OUT → IN, choose x2), Set as current team, Save as manual team, Copy as text.
   - Settings pane: "Select a starting team" dropdown with groups My Teams T1–T3, Select a Manual Team, Rival Teams
     (league members' line-ups) + Manage Rivals; Remaining budget ($, M) & Free transfers (0/1/2/3/∞) with pin /
     edit (team picker modal) / clear buttons; **Max transfer penalty** (0 … −60, −∞) replacing Max transfers;
     "OR Maximum budget" when no starting team; chips X3 LL WC NN AP (used ones greyed); **toggle "Convert expected
     price changes (xΔ$) into expected price change points (xΔ$Pts)"** with a slider "How many points should a 1M
     budget increase earn you per future race? (over N remaining races)". Full Reset + gear.
   - xΔ$Pts on: tiles' second line shows xΔ$Pts per asset (xΔ$ × rate × remaining races) instead of xΔ$; table
     gets xΔ$Pts and xSPts (= xPts + xΔ$Pts) columns and ranks by xSPts; Drivers/Constructors tables get xΔ$Pts and
     xSPts columns. Our existing "Value of $1m" setting is this rate; make it this toggle + slider.
   - Drivers/Constructors tables: search box, Columns picker, editable xPts (ties in with item 8).
   - Later asks, done: Best Teams column headers sort AND set the optimiser's goal (`state.bsort`; $ / xPts / xΔ$ /
     xΔ$Pts / xSPts / odds; value goals use `penW: 0`). On screens ≥1281px the Calculator fits the window and each
     pane scrolls on its own (the page doesn't).
10. [x] Phone layout like f1fantasytools' mobile site (user's screenshots, 2026-09-24): top app bar with the tool
    name and a ☰ full-screen tools menu (built from the rail); the rail is hidden ≤900px; the Calculator's panes are a
    floating bottom tab bar (icon, label on the active one); Best Teams rows fit a 375px phone (constructors stacked,
    drivers 2×2, xPts + xΔ$ (or xSPts + xPts) stacked in `td.mv`, ⋯ under the rank; desktop-only cells carry
    `data-vc`). Elite "Chip usage by round" grid (top-100 export) with T1/T2/T3 outlines of your chip rounds.
    Calculator on a phone is a full-screen app: the panes form a horizontal scroll-snap strip (swipe between Best
    Teams / Settings+Simulation / Drivers / Constructors; tabs follow via a debounced scroll listener, tapping a tab
    scrolls there), each pane scrolls vertically, and the tab bar is docked in normal flow at the bottom (nothing
    under it). The header's team switch is hidden there (Settings has the picker).
11. [x] 2026-09-24: Live Scoring view (`view-live`, `renderLive`). `DATA.live` = the weekend whose lock has passed
    most recently (`live_gd`: the next round from qualifying on, else the last finished one): per asset `pts`,
    session points `sess` (player feed `SessionWisePoints`), scoring lines `ev` (playerstats), `act` (active that
    round: Lawson has two assets, Racing Bulls 114 / Red Bull 116). Your teams' totals use the export line-up for
    that round if there is one, else the current team (Boost ×2, x3, No Negative floors lines; penalties and other
    chips not counted); xPts = the frozen projection, "To go" mid-weekend, Δ once it's over. Tested on R14 (real) and
    a simulated Baku Friday. [x] 2026-09-26 checked against real Baku qualifying (after the fact, from the Friday
    league snapshots): the feed's round points = each line-up's qualifying points with its Boost, exactly, for all 6
    teams with a known R14 total. It also showed a bug, fixed with the gameday mapping: the page took
    "before" = the feed total, which already held qualifying, and added the live qualifying points again. Now
    before = feed total − the round so far (`m.hist`), and the feed's round points replace the live score only once
    the weekend is over and the league data is from after the race (`renderLiveLeague`).
    Playerstats caching changed with it: `ps_<id>_<live_gd>_<fingerprint of the live weekend's points>`, so they're
    refetched whenever anything is scored (before, a round's lines froze at race start, missing the race until the
    next round). If lines don't add up to the feed total (playerstats lagging), the file is dropped and refetched.
    Live feed (2026-09-24): Supabase Edge Function "live" (`supabase/functions/live/index.ts`, deployed from the
    dashboard editor with Verify JWT OFF; public, read-only). Its URL slug is `smooth-action` (the editor's random
    first name; renaming in the dashboard doesn't change the slug): `GET /functions/v1/smooth-action?gd=N` fetches F1's player feed
    at most once a minute (cache table `live_cache`, service role only; SQL in setup.sql) and, in the background,
    playerstats only for assets whose points changed (1.5 s apart). Since 2026-09-26: the feed (`body`) and scoring
    lines (`stats`, merged by `live_stats_merge`) are separate columns so the two writers can't undo each other;
    both refreshes are claimed with conditional updates; lagging lines back off 1, 2, 4... up to 30 min; a
    non-404 failure stops the run and keeps `stats_busy` for 3 min. The page calls it on opening Live Scoring and
    every minute while that view is open (`pullLive`, gameday = latest lock passed), and falls back to the build's
    `DATA.live` if it fails. Tested under Node with a mocked table against real R14 feeds (33 assets' lines in
    ~63 s, cache hit within a minute, no refetch when nothing changed). GitHub's cron still skips runs (one
    scheduled run in 4 h on 2026-09-24), but Live Scoring no longer depends on it.
    Deployed and checked 2026-09-24: 35 assets, all 33 scoring-line sets within ~1 min, none lagging, cache hits.
    To redeploy: paste index.ts into the smooth-action function in the dashboard editor (or `supabase functions
    deploy smooth-action` with the CLI) and keep Verify JWT off.
    League live standings (2026-09-24, `renderLiveLeague`): per league (unlocked or imported; picker `state.lvLg`),
    season points before the round + the round so far = live total and rank change. Your teams score as in the
    cards; rivals from their league-feed line-up, Boost from an import only if it covers the round (`state.league.round
    >= gd`), else guessed = their highest-projected driver (shown "2×?"). Official round points from the round
    table (`m.hist`) replace the estimate once they exist (before = feed total − that round). Warns when the line-ups
    are older than the round's lock. Tested with a fake league (R14 final + simulated Baku Friday); not yet on the
    real leagues (needs the passphrase).
- [x] Header cleanup (2026-09-24, user's ask): the header's team buttons and Import are gone (sign-in sync made
    them redundant). Import = any `[data-import]` button (Account & data in the Settings view, bottom of the rail; League empty state)
    opening the hidden `#importFile`. The Calculator picks the team in Settings; Hindsight's budget has one button
    per team (`state.hdCap` = "100" | "team:i" | "none"); Elite has its own team
    picker at the top (`state.elT`, `elTeam()`) for the template, ownership and chip grid. League follows `state.active`.
- [x] Practice archive (2026-09-24): OpenF1 refuses everything, past sessions included, while any F1 session is live,
    and the CI runs during Baku FP1/FP2 had no cached copy, so the site had NO practice for Baku. Now each analysed
    session is saved in `history/2026/practice/gdNN.json` and reused when OpenF1 is closed; one failing session no
    longer drops the others (`practice.py`). FP2 moved Baku projections by at most ±1.3 (mostly undoing FP1's
    shifts: ANT back up, VRB/LAW down).
12. [x] 2026-09-24 built, and the user signed in on the live site. "Unable to exchange external code" = the Client secret
    in Supabase's Google provider doesn't match the Client ID: add a new secret in Google Cloud and paste both again
    (Google shows a secret only once). Confirmed the same day: his phone picked up teams + leagues. Supabase project
    `tfljgylwpkpammzsapin` (URL + publishable key are public, in web/js/sync.js and refresh.yml); SQL in
    `supabase/setup.sql` (table, RLS, grants, server-set `updated_at`, `ping()`). Google provider on, Email off,
    sign-ups on (the Google test-user list is the gate). Page: `syncState` + `syncInit/pull/push/applyRemote` after `save()`;
    synced = all of `state` except `NOSYNC` (view, pane, showN); `pitwall.sync` = {uid, at, dirty}. Since 2026-09-26
    (security review) the account never holds the league passphrase: each browser keeps a non-extractable PBKDF2
    key made from it in IndexedDB (`keyGet/keyPut/keyDel`, `unlock`, `unlockSaved`), so a new browser asks once.
    Old plain-text copies (localStorage `pitwall.lk`, an account row's `lk`) are used once, then deleted/overwritten.
    Rules: a row changed since this browser's mark wins if this browser has nothing unsent; unsent local edits are
    pushed if the row didn't change; if both changed, or a browser with its own teams has no mark, it asks which to
    keep (nothing syncs until it chooses). Before 2026-09-24 the both-changed case silently dropped the local edits. Re-pulls on tab focus. `fillFromLineups`
    fills an all-example browser from the sealed export line-ups after unlock. Tested against a mocked table
    (first sign-in, debounced push, other-device pull, ask-on-conflict, sign-out flush, Final Fix line-up fill).
    Keep-alive: refresh.yml calls `rpc/ping`; still to confirm Supabase counts that as activity.
    Original plan (agreed 2026-09-24): sign in with Google so a new browser shows your teams and leagues.
    Goal: open the site anywhere, sign in once, see teams, settings and leagues with no Import.
    - Supabase only (free tier): Supabase Auth with the Google provider + one table `configs(user_id uuid pk ->
      auth.users, data jsonb, updated_at timestamptz)` with RLS `auth.uid() = user_id` for select/insert/update.
      `data` = teams, drafts, pins, filters, xo, adj, marks, calculator settings, and the user's `LEAGUE_KEY`.
      No Cloudflare, no passkeys, no client-side vault: RLS is enough for this data (decided with the user).
      E2E encryption can be layered on later without changing the UX.
    - Site stays on GitHub Pages; league data stays sealed in the build. After sign-in the page reads the row,
      restores settings and calls tryUnseal(LEAGUE_KEY). Saves are debounced (~2 s) upserts; latest write wins.
      First sign-in on a browser offers to upload its current local settings. Missing teams fall back to the
      sealed export line-ups (`lineups`).
    - Keep-alive: free projects pause after ~1 week idle; have refresh.yml make a tiny anon request each run
      (verify that counts as activity).
    - Page: supabase-js bundled from npm with the page modules (was jsdelivr until 2026-09-26);
      the page ships a hash-based CSP (`refresh.content_policy`); "Sign in with Google" in the ☰ menu and Settings; "Synced n min ago";
      sign out (clears the local session and the stored key).
    - User setup (once): Supabase project (send URL + anon key; both public); Google Cloud consent screen in
      TESTING mode with his email as test user + web OAuth client; paste client id/secret into Supabase's Google
      provider; Site URL / redirect = https://kylebotho.github.io/pit-wall/; run the SQL Claude provides.
    - Multi-user later (designed for it now): rows are per user already. Add users as Google test users (≤100)
      or publish the consent screen (basic scopes need no verification); optional `allowed_emails` table checked
      in RLS. Their teams/settings work at once (they Import their own export once). Their LEAGUES need new work:
      store league IDs per user and have the private workflow fetch + seal per user with each user's key
      (F1 feeds have no CORS, so fetching stays server-side).
- [x] 2026-09-24 UI/UX review (user asked for a score + tab merges): the Calendar and Model views moved into
    Settings (Account & data | Model settings | How it works, then a "Circuits" section; hidden once the season is
    over). Saved `view` "cal"/"model" maps to "settings" in `normalise`. Same day, all approved: the rail is 6 items.
    `GROUPS` (main.js) = one rail button per group with sub-tabs (`#subTabs`): Projections (assets, prices, grid,
    practice), Leagues (league, elite), Season (hind, stats); a group button reopens `state.sub[group]`. Compare is a
    Best Teams | Compare switch in the Calculator's left pane (`state.bmode`; saved view "compare" -> calc + cmp);
    manual teams are edited in the team-editor pop-up (`openTeamEditor(i)`, `editTarget`/`editing()` in calc.js;
    `openTeamEditor(null)` = the starting team). Best Teams and Compare each sit in a `div[data-bm]`; on screens
    >=1281px Best Teams passes the height to its table (own scroll bar) and Compare scrolls whole.
    Desktop rail (>=901px) opens on hover into a labelled menu over the page, like f1fantasytools' (user's screenshot):
    logo + name on top, account row `#railAcct` (filled by `renderSync`) at the bottom. Keyboard focus keeps it open via
    `.rail:has(:focus-visible)`, not `:focus-within` (a clicked item would hold it open).
- [x] 2026-09-24 Simulation presets (user's f1fantasytools screenshots): the Calculator's Simulation panel picks
    `state.simPreset` = "sim" (our Monte Carlo) | "classic" | "weighted" (`simDecay`) | "form" (`simWin`) | "ppm".
    `Engine.presetWeights` + `Engine.pastPoints` (tested): per-round weighted average of each asset's scoring lines
    (rounds it didn't race don't count), sprint ("S …") lines averaged over sprint rounds and added on sprint weekends,
    categories in `simOff` left out; PPM = price x points per $1m of its kind and tier (under / from $18.5m).
    `compute()` sets `proj[k].mean` from it and shifts the simulated distribution to match (like xPts edits, which
    still apply on top). Per-round weights by hand in `simW` (cleared when the preset/decay/window changes);
    `simSprint` {gd, v} runs the next race as a sprint weekend or not (the sim too). rhter's sims are NOT offered
    (calibration only, never in the product).
- [x] 2026-09-24 Best Teams sort bug: ranking by xΔ$ looked up `fprop(id).xd`, but fprop calls it `d`, so every
    asset scored 0 and the list was 60 arbitrary teams sorted afterwards. Fixed; every sortable column now matches a
    brute force over all legal teams in both directions (checked in the browser). xPts / xSPts rank highest first
    only: minimising gave the Boost to the worst driver and counted penalties the wrong way.
- [x] 2026-09-24 Settings | Simulation divider (wide screens, `#setSplit`): drag, arrow keys, double-click resets.
    The position lives in `setSplit` (calc.js) only, NOT in `state`: the user wants a reload to reset it. Also fixed:
    `applyRemote` now keeps every `NOSYNC` key (before, only view and pane survived a sync from another device).
- [x] 2026-09-24 UI polish from the second review (7.5/10): how-to paragraphs moved into ⓘ popovers
    (`details.info` next to a title; outside click / Escape closes; fixed-position inside the Calculator, a sheet on
    phones); status lines stay visible. Plain wording (league passphrase, no GitHub/Claude for Chrome), sign-in +
    import prompts where only example teams exist (`[data-needsync]` = hidden unless sign-in works). Calculator
    settings show either budget+transfers (a team) or Maximum budget (no team); labelled Keep all / Edit / Clear.
    Statistics categories in a dropdown like Simulation's. Header labelled "Next race". Live panels sit side by side
    at content width (`.lvgrid`), roomier heat tables, Settings stacks Account + Model left. Type: tables/notes 14px
    (13px in the Calculator), `--dim` #8b8b94. Drivers with two assets show the team (`DUP_TLA`, all name cells use
    `who()`).
- [x] 2026-09-24 Calculator Settings in collapsible sections (`details.grp`: Starting team / Plan & chip / Price changes),
    each summarised in its header while closed; open state in `state.calcGrp` (per device, not synced). Table
    alignment: `alignTable` (core.js) classes every column from its cells (text left, numbers right, controls and mini
    charts centred, number boxes right; the header follows), re-run by a MutationObserver in main.js whenever a table
    changes, so new tables need no alignment CSS. Found with it: tables with class "stat" also matched the tile rule
    `.stat` (display:flex), so Live/Statistics/league headers didn't line up with their columns; that rule is now
    `.stat:not(table)`. Checked in the browser: 16 tables, every header over its column, one alignment per column.
- [x] 2026-09-24 Last polish (review 8.5/10): `lineChart` (league.js) draws at the box's real width (text 12px;
    before, a 640-unit SVG stretched to ~1300px doubled every label), redrawn by a ResizeObserver; Elite cut-off tiers
    get neutral steps (#1 lightest .. #500 darkest). Global cut-offs: one sign-in/import row until a team has points.
    Heat keys (`heatKey()` in forecast.js; `#…Key` under Points, Budget, Positions (purple ramp), Live, Statistics),
    hidden when heatmap colours are off. `recompute()` shows the header's "Updating…" tag and dims visible tables
    (`busy()`, at least 30 ms so it paints before the synchronous work).
Not doing (agreed): paywall/subscriber data, suggestions box, curve styles, view toggles, "+" search, analyst
presets/scenario versions, light theme, log rank scale, treemaps/gauges.
