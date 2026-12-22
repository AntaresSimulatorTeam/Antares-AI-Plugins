# Versions and pins (snapshot 2026-11-25)

This file holds every fact in this skill that ages quickly: release numbers, pins, version-specific changes to the
contracts, roadmap delivery status and known lags. Other reference files point here instead of naming versions, so a
refresh only touches this file.

Read on 2026-11-25 from each repo's **remote default branch**, plus release branches where stated. Re-check with the
status script (SKILL.md Step 0) and the file named in the last column; repo files win on conflict. The antares_craft
rows were refreshed on 2026-12-17; rows marked (2026-12-22) on that date.

## Releases and work in progress

| Repo (default branch) | Last release | Default branch / in progress | Check in |
|---|---|---|---|
| GEMS (`main`) | language + docs v0.6.0 (2026-10-28) | v0.6.1 has a `COMPATIBILITY.md` row (Antares 10.2.0, GemsPy 0.3.0) but no release-notes entry yet. Since v0.6.0: `time-dependent` / `scenario-dependent` optional and `true` by default; heuristic `inputs`/`outputs` entries must set `type`; hybrid study e2e test fixed; legacy-to-GEMS tutorial | `doc/home/release-notes.md`, `COMPATIBILITY.md` |
| GEMS libraries | basic_models_library 1.1.0 (2026-11-03: `area-connection` on the `flow` port, for hybrid), antares_legacy_models 2.4.0 (spillage and unsupplied-energy bounds in `area-connection`; needs GemsPy >= 0.3.0; the converter's `main` is at 2.6.0, see its row), pypsa_models 2.0.1, andromede_models 1.0.0 | The library table of `COMPATIBILITY.md` still says basic 1.0.1 | `libraries/CHANGELOG-*.md`, `version` in each `.yml` |
| GemsPy (`main`) | v0.4.0 (2026-11-20), v0.3.0 (2026-10-29) | (2026-12-22) `Unreleased`, breaking: time shifts, time indices and time-sum bounds accept only numbers, parameters and simple functions; `drop` out-of-bounds mode skips the constraint instead of wrapping; `parse_yaml_system` raises `ValueError`. Also sequential-block fixes and taxonomy `display-priority` | `docs/CHANGELOG.md` |
| GEMS-ViewsBuilder (`main`) | v0.1.1 (2026-10-30) | `main` already pins `gemspy==0.4.0`; (2026-12-22) unreleased on `main`: view files named `<view_id>--<pattern_id>.parquet`, no timestamp (#243), polars 2.2; `docs/CHANGELOG.md` is still a stub, the root `CHANGELOG.md` is kept | `CHANGELOG.md`, `pyproject.toml`, git log |
| Antares_Simulator (`develop`) | 10.2.1 (2026-11-25), 10.2.0 (2026-10-02); 9.3.13 (2026-11-17, maintenance) | (2026-12-22) **10.3.0-rc5** (tag 2026-12-18; rc4 2026-11-18), branch `release/10.3.x` | 10.3 notes: `docs/developer-guide/CHANGELOG.md` **on `release/10.3.x`** (the `develop` copy has no 10.3 section yet); `docs/reference/migration-guides.md` |
| antares-xpansion (`develop`) | 1.9.0 (2026-06-29) | **1.10.0-rc2** (2026-11-18, branch `release/1.10.x`): robust resume, skeleton subproblem mode, micro-iterations config file, Simulator 10.2.0. `develop` CMake and changelog still read 1.8.0 | `docs/overview/CHANGELOG.md` on the release branch |
| antares_craft (`main`) | v0.21.0 (2026-12-10) | GEMS output reading (#462-#464): an output with a `views/` folder is read as `GemsOutput` (`get_views()`); legacy reading moves to `AntaresOutput` | `docs/CHANGELOG.md`, git log |
| AntaREST (`dev`) | v2.37.0 (changelog dated 2026-11-25) | - | `docs/CHANGELOG.md` |
| antares-launcher (`main`) | v1.6.0 (2026-07-28) | one commit since (job ID in the `squeue` format) | `CHANGES.md` |
| antares-doc (`master`) | not released; last change 2026-11-04 | release notes reach Antares Web v2.36 (none for Simulator 10.2, Xpansion 1.9 / 1.10, Web 2.37); the Xpansion changelog link points to `docs/changelog/CHANGELOG.md` (actual: `docs/overview/CHANGELOG.md`); the roadmap page (2026-06-04) still lists reserves and Parquet outputs as in progress | `docs/overview/changelogs.md` |
| antares-datamanager-front / back (`develop`), generator (`main`) | 1.5.0 (`1.5.0-release` tags 2026-11-06 to 2026-11-12; older tags read 1.13.0, 1.14.0) | branches read `1.5.0-rc` | `package.json`, `pom.xml`, `pyproject.toml` |
| AntaresLegacyModels-to-GEMS-Converter (`main`) | v0.5.2 (2026-11-18) | (2026-12-22) `main`: antares_legacy_models **2.6.0** (`thermal_must_run` model; `price` mapped in the `flow` port's `area-connection`, so hybrid GEMS components see the area price), digest view configs (#185), antares_legacy_investment_candidates 1.0.0. GEMS still ships 2.4.0 | `src/antares_gems_converter/libs/*/CHANGELOG-*.md` |
| PyPSA-to-GEMS-Converter (`main`) | v0.0.2 (2026-09-18) | - | - |

## Pins to check when sequencing a release

| Pin | File | Value | Gap |
|---|---|---|---|
| Simulator used by GEMS e2e tests | `GEMS/dependencies.json` | 10.2.0 | 10.3 in release candidate |
| Language <-> interpreters | `GEMS/COMPATIBILITY.md` | v0.6.1 <-> Antares 10.2.0, GemsPy 0.3.0 | GemsPy 0.4.0 released |
| GemsPy used by GEMS | `GEMS/pyproject.toml` | `gemspy==0.3.0` | 0.4.0 |
| GemsPy used by ViewsBuilder | `GEMS-ViewsBuilder/pyproject.toml` | `gemspy==0.4.0` | ahead of GEMS |
| GemsPy used by the legacy converter | `AntaresLegacyModels-to-GEMS-Converter/pyproject.toml` | `gemspy==0.3.0` | 0.4.0 |
| Simulator used by the legacy converter | `AntaresLegacyModels-to-GEMS-Converter/dependencies.json` | 10.2.1 (2026-12-22) | 10.3 in release candidate |
| Craft used by the legacy converter | `AntaresLegacyModels-to-GEMS-Converter/pyproject.toml` | `antares_craft==0.21.0` (2026-12-22) | none |
| Simulator used by Xpansion | `antares-xpansion/antares-version.json` (develop and `release/1.10.x`) | 10.2.0; or-tools-rte 9.13-rte1.3 | 10.3 in release candidate |
| Launcher used by Web | `AntaREST/pyproject.toml` | `antares-launcher==1.6.0` | none |
| Study versions in Web | `AntaREST/antarest/study/model.py` | new studies default to 10.2; 10.3 is declared (ramp parameters require 10.3) | 10.3 not released |
| Web version in craft CI | `antares_craft/.github/workflows/coverage.yml` | v2.37.0 | none (Web at 2.37.0) |
| Craft used by datamanager-generator | `antares-datamanager-generator/requirements.txt` | `antares-craft~=0.20.1` | 0.21.0 released |
| antares-study-version | AntaREST and craft `pyproject.toml`; generator `requirements.txt` | 1.0.21; generator 1.0.20 | generator one patch behind |
| antares-timeseries-generation | generator `requirements.txt` | 0.1.9 | - |

A non-empty "Gap" is the drift between producer and consumer. A Simulator minor (such as 10.3) changes several
contracts at once (next section), so each consumer pinned on the previous one needs an explicit bump plan.

## Version-specific contract changes

Feature deliveries (reserves, thermal ramping, Parquet) are in the roadmap status table below.

| Version | Change | Contracts / consumers |
|---|---|---|
| Simulator 10.3 (rc) | Hydro leeway removed from the study format | C1: Web, craft, datamanager, migration guide |
| Simulator 10.3 (rc) | Simulation tables move to `simulation-tables/` | C4: ViewsBuilder, readers |
| Simulator 10.3 (rc) | Year, week and day 0-based in optimisation problem file names | C6: Xpansion `lp_namer` (`MpsTxtWriter.cpp`) |
| Simulator 10.3 (rc) | `system-for-views.yml` in `views/input/` of the output; legacy component ids lose `_node` / `_link`, spaces become underscores | C12, C4, converter view configs |
| Simulator 10.3 (rc) | `sum(x)` over a block of a time-constant `x` is scaled by the horizon | GemsPy parity to verify |
| Simulator 10.3 (rc5) | Library fields read only by ViewsBuilder (`version`, `taxonomy`, `taxonomy-category`, `properties`) are ignored (#4111): hybrid studies use the unmodified library | C2, C3 |
| Simulator 10.3 (rc5) | Legacy short-term storages carry `technology` instead of `group` in `system-for-views.yml` (#4057) | C12: ViewsBuilder |
| Simulator 10.3 (rc5) | The solver writes the five legacy view configs in `views/input/`, derived from the output settings (districts, geographic and thematic trimming) (#4040) | C12, C13: ViewsBuilder, Web |
| Simulator 10.3 (rc5) | Simulation tables: block 0 is the first simulated week, `absolute_time_index` the hour of the year (#4109) | C4: ViewsBuilder calendar, readers |
| ViewsBuilder `main` | View files without timestamp, `<view_id>--<pattern_id>.parquet` (#243): a second run in the same folder overwrites the first | C13: Web, craft `GemsOutput` |
| Web 2.36-2.37 | GEMS storage, API and hybrid launch; 2.37 reads ViewsBuilder views | C2, C3, C13 |
| craft 0.18 | API mode needs Web 2.36+; studies created through craft are stored in Web's database, so R scripts may not read them | C7, C1: datamanager-generator (API mode), R users |
| craft `main` | `Output` split into `AntaresOutput` (legacy outputs) and `GemsOutput` (views); the legacy methods leave the base class | C5, C13, C9: user output scripts |

## User-facing roadmap delivery status

antares-doc `overview/roadmap.md` (page unchanged since 2026-06-04) lists these as "working on"; status found in the
repos on 2026-11-25:

| Item | Status in the repos |
|---|---|
| Reserves model (FCR, aFFR, mFRR, RR) | Shipped in Simulator 10.2 and Web (craft supports 10.2 except reserves); scenarised reserve needs in 10.3 (rc): candidate to move to "delivered" |
| **GEMS models in hybrid studies, usable with Craft and Web** | Web: storage, API and hybrid launch (2.36-2.37). Craft: GEMS output views on `main`; GEMS inputs not started |
| Investment on objects (not only links) | No release yet; the legacy converter added an investment-candidates GEMS library (to verify the link) |
| Thermal ramp parameters | Simulator 10.3 (rc); Web gates ramp settings on study version 10.3 |
| New open-source solver to replace Sirius | Not traced in this snapshot (to verify) |
| Parquet outputs | Done for modeler and legacy simulation tables in Simulator 10.2; still listed |
