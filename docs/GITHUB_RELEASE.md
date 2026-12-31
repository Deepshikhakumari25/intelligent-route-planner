# GitHub Release

| Field | Value |
|---|---|
| Repository | `intelligent-route-planner` |
| URL | https://github.com/Deepshikhakumari25/intelligent-route-planner |
| Visibility | **Public** |
| Default branch | `main` |
| Latest commit | `b37dab7` (Rename screenshot assets, embed images in README, add portfolio assets) |
| Tracked files | 81 |
| Application screenshots | 8 (`docs/screenshots/`) |
| LinkedIn PNGs | 5 × 1200×1500 (`docs/social/linkedin-*.png`) |
| Instagram PNGs | 6 × 1080×1350 (`docs/social/instagram-*.png`) |
| Publishing status | **Published and verified via GitHub API** |
| Release date | 2026-12-31 |

## Verification performed

- `gh repo view --json name,url,visibility,defaultBranchRef` → PUBLIC, `main`.
- `gh api .../contents/docs/screenshots` → all 8 PNGs present remotely.
- `gh api .../contents/docs/social` → all 11 PNGs present remotely.
- README contains 19 relative image references; all targets exist in the repo.
- Local `git ls-files` = 81 files; working tree clean; no secrets committed.
- Earlier commits preserved: `b74ac25`, `33ff8d5`, `b37dab7` — no force-push.

## Contents overview

- `backend/` — FastAPI app, graph model, algorithms, tests (37 pytest)
- `frontend/` — React + Vite + Leaflet dashboard, Playwright E2E (3 passing)
- `data/synthetic_city/` — deterministic synthetic road network
- `docs/` — architecture, algorithms, API, testing, benchmarks, roadmap,
  screenshots, social assets, this release note
- `scripts/` — city generator, benchmark, screenshot + social image tools

## Scope honesty

Synthetic road network, simulated traffic, eco-friendly score is an
estimated proxy. OSM import, live traffic, EV battery/charging, and
multimodal transit are documented future work, not implemented features.
