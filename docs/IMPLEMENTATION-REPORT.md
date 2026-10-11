> Historical release notes. The image scanner described below is superseded by free local Ollama vision; see [current setup](UPLOAD-ANALYSIS.md).

# BioFit implementation report — 10 October 2026

This release modifies the supplied React + Flask + SQLite application. It contains actual backend, frontend, database-index, catalogue and asset changes. It is a substantial implementation release, but does not claim complete photographic food coverage or trained food recognition.

## Problems repaired

The browser fetched the entire food catalogue on every dashboard refresh; the food picker used horizontal carousels and local-only filtering. Food recommendations chose from fixed food-name lists and ignored today's remaining intake. Exercise browsing offered 18 movements without useful photos or detailed filtering. Login styles repeatedly overrode one another, including fixed heights, absolute positions and hidden overflow.

## Changes

- Added SQLite FTS5 search with prefix terms, category/main-food filters, bounded pages, stable IDs and explicit-ID retrieval. Historical IDs and stored nutrition remain intact. Canonical duplicate records are excluded from paginated browsing, not deleted.
- Imported all 7,793 USDA SR Legacy food records directly from the official public-domain release. Together with 439 existing records there are 8,232 stored foods. Source preparation descriptions and 100 g serving weights are retained. Unverified dietary properties prevent imported ingredients from entering allergy-aware meal recommendations.
- Added optional server-side USDA live search using USDA_API_KEY and credential-free Open Food Facts barcode lookup/import. Requests have timeouts, persistent cache, stale-cache recovery and actionable failure messages. API keys never enter browser code.
- Converted the meal picker to responsive grids, debounced global search and paginated varieties. Category and main-food transitions clear dependent selections. Default serving weight is displayed; the selected-food portion dropdown was removed. Separate meal items retain their records, nutrition and photographs.
- Nutrition analysis fetches only the selected food IDs, limits meals to 100 items, rejects invalid quantities, recalculates on the server and records serving weights and source/missing-data status.
- Meal analysis separates the current meal from saved daily intake. MET duration estimates change with logged calories, weight, goal, activity, equipment and movement preference. User-entered limitations pause automatic recommendations instead of inventing suitable activities.
- Replaced fixed-name meal suggestions with deterministic ranking of the eligible catalogue based on recorded daily energy, protein, history, dietary exclusions and goal. Suggestions include original food names, explanations, displayed-serving comparisons, normal meal planning bounds, and direct meal-builder prefill.
- Imported 868 usable movements from free-exercise-db, retaining the original 18 IDs. Eight incomplete upstream records were excluded. All 886 delivered exercise records have local source photographs. Difficulty/equipment/intensity/category/muscle search filters, pagination, instructions, safety notes, alternative names and estimated energy details are exposed. MET values for imported movements are labelled category estimates.
- Added distinct licensed local photographs for additional biryani styles, jeera rice, walking, swimming, cycling, yoga and dancing; regenerated visible credit pages. Source image files are hash checked and decoded. Photos have explicit food/exercise ID assignments, no name-based runtime guessing.
- Food images support verified alternative paths, visible unavailable imagery and retry after failed loading.
- Login now uses content-aware grid/flex layout with 100dvh fallback, a centered form, readable controls and scrolling on genuinely short screens. Keep-me-signed-in controls the session lifetime.
- Production Flask serves validated public assets directly, avoiding duplicating the ~100 MB exercise image library inside frontend/dist.

## Verification actually executed

- Backend: 29 tests passed, covering original behaviour, persistence across app instances, account isolation, CSRF, image-upload checks, structured parent relationships, image checksums, indexed search/pagination, raw/cooked source records, daily-intake suggestions, record deletion/recalculation, exercise preferences/limitations, barcode import and stable IDs.
- Frontend: 14 tests passed, including rendered component transitions, independent multi-food records, missing-image errors, scan confirmation, default servings and remote hierarchy loading.
- Production frontend: npm run build completed successfully.
- Documented startup: PORT=5012 ./start.sh installed declared dependencies, built the application and started Waitress; the actual production app was opened in the Codex browser.
- Rendered login: 1366×768 and 1440×900 had document dimensions exactly matching the viewport and visible form controls. At 390×844 there was no horizontal overflow. At 1366×500 necessary scrolling was preserved.
- Browser workflow: signed into an isolated demo account, selected Masala Dosa, searched globally for Banana, added both foods, observed 455 kcal, saved to history, confirmed the saved row, searched the exercise library for bench press, checked intake-specific suggestion explanations and prefilled a suggested meal.
- Mobile meal builder: document width 390 px at viewport width 390 px; the navigation sidebar closed offscreen and normal vertical scrolling remained.
- Live Open Food Facts smoke check returned the genuine Nutella product record for barcode 3017620422003 with 539 kcal per 100 g. Deterministic import/failure tests use mocks and are distinguished from the live smoke check.
- Asset audit decoded and/or hash checked 1,767 distinct local assets with no invalid local assets.

## Exact image coverage and limitations

The authoritative coverage list is docs/IMAGE-COVERAGE.json.

- Foods with locally licensed photographs: 45 / 8,232.
- Foods without photographs: 8,187; these show explicit unavailable-photo imagery.
- Exercise records with local source photographs: 886 / 886.
- Exercise asset licensing and decoding were audited; the new original-exercise photos were visually inspected. Every imported exercise photo has not received separate manual visual review.
- Nutrition in the original 439-record recipe catalogue remains estimated unless explicitly USDA-sourced. USDA records are source-matched composition records; their 100 g weight is a reference basis, not a claim about a typical portion.
- Missing micronutrients and footprint data are not authoritative zero intake/impact. A meal lists missing nutrients; imported source ingredients do not have verified environmental-impact estimates.
- The scanner remains a colour/texture candidate generator with mandatory manual confirmation, not a trained food classifier.
- The optional USDA API requires a key. Online products may have incomplete labels or change ingredients; check the current packaging.
- Complete imagery for every food and cultivar, exhaustive cuisine coverage, trained multi-food vision, and browser zoom verification are not complete. The 125% zoom scenario is supplied as a reproducible browser check but was not verified through the local browser controls.
- Historical source URLs were not all checked online; runtime photographs use local validated files.

## Sources and licenses

USDA release: https://fdc.nal.usda.gov/download-datasets/ (SR Legacy April 2018, CC0).
Exercise source: https://github.com/yuhonas/free-exercise-db (Unlicense; full terms in docs/EXERCISE-DATA-LICENSE.txt).
Individual Wikimedia photo source, author and license metadata: data/food_images.json, data/exercises.json and the visible credit pages.
MET background: https://pacompendium.com/ . Imported individual movement values are explicitly category estimates, not claims of exact Compendium codes.
