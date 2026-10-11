# BioFit local Ollama upgrade — 11 October 2026

The current food-identification implementation uses only local Ollama, default qwen2.5vl:3b. This supersedes all historical cloud-provider setup below. No API keys are required. Images/PDFs/text are validated, sent directly to loopback Ollama, and predictions matched against existing catalogue foods and varieties. Users review uncertain alternatives and portions before adding. Nutrition comes from the selected database record, not model-invented nutrient values. All other features and database records were preserved; the installed application was updated in /Users/nisha/Downloads/BioFit with a pre-upgrade backup.

Validation: 69 backend regression tests, 18 focused upload checks, 15 frontend tests and the production build passed. Database preservation comparison passed for all tables. The model downloaded successfully (3.2 GB) and real tags/show checks confirmed vision capability. A genuine apple-photo inference was attempted through both the command-line checker and browser. Ollama 0.35.1 failed to initialize Metal/allocate a GPU buffer in this execution session. No food prediction was fabricated; real recognition accuracy remains unverified. BioFit showed a clear recoverable error and manual selection remained available. Native Terminal access was blocked by the computer-use tool, so restarting Ollama outside this execution session must be done by the user. See UPLOAD-ANALYSIS.md for exact commands, runtime troubleshooting and the real-image test script.

Dependency added: PyMuPDF>=1.26,<2 for local PDF rendering; no Ollama SDK required. Configurable BIOFIT_VISION_MODEL, BIOFIT_OLLAMA_URL (loopback only), BIOFIT_OLLAMA_TIMEOUT and optional BIOFIT_OLLAMA_NUM_GPU. Run Ollama with OLLAMA_NO_CLOUD=1. Models are downloaded separately and not included in the ZIP.

## Earlier feature history

# BioFit final update — 10 October 2026

The user's latest visual instructions supersede the earlier request for food photographs. Add Food is now text-only, with category tabs, the reference category sidebar, expandable variety tables and + Add buttons. All food thumbnails are removed from selection and meal suggestions. The rest of the existing application retains its appearance. The reference layout uses BioFit's existing dark purple surfaces, pink/coral buttons and theme tokens.

Meal Analysis has a gradient calorie ring, six nutrient bars, a per-food calorie table, gradient total row and Recalculate control. Exercise Recommendations has four dynamically chosen cards, duration/energy estimates, exercise-only preview photographs, a guide/video control and workout logging. The recommendation amounts are calculated rather than copied from the reference's example numbers. Optional photo upload and barcode lookup remain under More ways to add food.

## Data and calculation repairs

Previously, imported reference nutrition was disconnected from named foods, missing values could become zeros, parent IDs produced duplicate family cards, recommendation ranking was too fixed, and saved intake was calculated inconsistently across screens. The update adds source-backed exact nutrition matching, reviewed candidate selection, null-aware nutrient coverage, canonical identities, global family IDs, shared date/user-specific saved-intake accounting, and dynamic exercise scoring. Historical saved nutrient snapshots remain unchanged.

Source data: USDA FoodData Central SR Legacy (2018) and FNDDS Survey (October 2024), CC0/public-domain source data. The local reference has 13,224 entries, including Churros FDC 2708070 at 419 kcal per 100 g. Optional live USDA lookup uses a backend-only USDA_API_KEY; no key is configured in this release. Local lookup works without that key. Open Food Facts barcode records preserve missing label nutrients.

The stored catalogue grew from 10,896 to 16,355 records, including historical IDs; 16,253 are active canonical foods and 102 are retained aliases. Alias records preserve historical references and are excluded from normal browsing. The Biryani table contains 49 varieties across associated categories. One family header is rendered in the combined Rice & Biryani navigation. Missing nutrition is unavailable; partial sums are labelled as subtotals. Quantities scale once using the food's declared weight/portion.

## Files changed

UI: frontend/src/components/MealBuilder.jsx, meal-builder.css, foodModel.js, VideoModal.jsx, Charts.jsx, frontend/src/App.jsx, frontend/tests/components.test.js, and the rebuilt frontend/dist bundle.

Backend: backend/app.py, database.py, services/catalogue_service.py, canonical_catalogue.py, nutrition_service.py, food_service.py, intake_service.py, analytics_service.py, external_foods.py, recommendation/engine.py, tools/import_usda.py, import_usda_catalogue.py, audit_assets.py, validate_master.py.

Data: catalogue.json, usda_catalogue.json, usda_survey_catalogue.json, nutrition_reference.json, food_hierarchy.json, food_categories.json, food_images.json (retained source metadata, not displayed as food thumbnails), exercise_videos.json, data/sources/nutrition-upgrade-report.json. Tests and release documentation updated; VIDEO-VALIDATION.json records provider checks.

## Backup and migration

Before installation, the Downloads/BioFit database and source were backed up to backups/before-text-only-update-2026-10-10/. The migration adds canonical_foods, food_nutrition_links and catalogue_migrations; rebuilds catalogue search/category indices; and permits unavailable environmental values. It is idempotent. Existing database and session key were retained, rather than replaced.

The latest installation retains its account and three saved meals. Accounts, profiles, settings, meal identities/items, water, exercise and environmental records were preserved. Missing saved nutrient fields were backfilled with an audit trail; existing known nutrient values were preserved. Browser validation accounts and meals exist only in the isolated test database and are excluded from delivery.

## Validation

- Full backend regression suite: 44 passed.
- Updated frontend suite: 15 passed (remote catalogue, text-only selection, multiple foods, portion editing, removal, clear all, saving and optional scanner).
- Production React build: passed.
- Updated UI source assertion: tested separately after exercise card changes.
- Browser: verified no food images; expandable Biryani/Rice tables; adding Chicken Biryani at 480 kcal; two servings at 960 kcal; saving 960 kcal to Meal History; Churros at 419 kcal and two servings at 838 kcal; dark theme; calorie ring, nutrient bars and dynamically selected exercise cards. Tested narrow and desktop layouts.
- Six configured YouTube source identifiers returned successful provider metadata during validation. Stretching no longer receives unrelated yoga links.

## Remaining limits

Not every regional recipe has verified composition. Original recipe estimates remain marked estimated. Catalogue gaps now use explicitly labelled reference or cooked-recipe estimates; these are not food-specific verified measurements. Source matching is intentionally conservative; candidate recipes require review. Source-specific preparation and portion differences matter. Exercise calories are approximate MET calculations, and unavailable video mappings fall back to the exercise guide. Food-image metadata remains for the separate upload feature and historical compatibility, but no food images appear in the selector, meal rows or meal-suggestion cards.

## Run

From the BioFit folder on macOS: ./start.sh, then open http://127.0.0.1:5001. The first dependency setup needs internet. For an already installed copy: source .venv/bin/activate; cd backend; waitress-serve --host=127.0.0.1 --port=5001 --call app:create_app. Stop an existing server before starting another on the same port. Refresh the browser to load the new compiled UI.


## Nutrition coverage and recommendation repair (latest update)

All 16,355 managed food records now have numeric calories, protein, carbohydrates, fat, saturated fat, fiber, sugar and sodium. An audit found 5,675 records with fields that needed completion, including missing caffeine and minor nutrients in some otherwise sourced records. Existing known values were retained. Every completed field is listed in estimated_nutrients, with method, assumptions and reference provenance in nutrition_estimate. Tables label estimates; food details expose the assumed ingredients or reference food. This is complete numerical coverage, not a claim that every regional recipe has been measured.

The estimate audit contains 5,314 closest-name reference analogues, 182 curated representative recipe analogues, 148 category reference analogues and 31 explicit cooked-weight Biryani recipe models. All Biryani recipe ingredient weights sum to 100 g. Caffeine gaps use an explicitly documented assumption. A serving remains the record's declared gram weight; users can log grams or adjust quantity. No generic global fallback was used for unresolved cuisine-only records: these received curated representative food-type references.

Exercise recommendations previously returned an empty list whenever one item lacked calories. That gate has been removed. Incomplete meals receive general profile-based activities; complete meals receive meal-informed activities. The page displays profile/daily recommendations before foods are added. Incomplete calorie subtotals are not treated as complete energy intake.

Before this migration, the current source and SQLite database were backed up to backups/before-nutrition-coverage-2026-10-10/. Three saved meals had absent item fields backfilled. Existing item nutrient values were retained; totals for repaired fields were recomputed from their items. Original totals and a list of added fields are retained in nutrition_gap_repair. All 112 previously known saved-item nutrient values remained unchanged, as did accounts, profile/settings, meal IDs/names/dates/items, water logs, workouts and environmental records.

Additional files: backend/services/nutrition_estimates.py, backend/tools/build_nutrition_estimates.py, repair_saved_nutrition.py, data/nutrition_estimates.json, recipe_reference_groups.json, docs/NUTRITION-COVERAGE-UPGRADE.json. food_service.py carries estimate provenance into saved snapshots; intake_service.py checks actual values as well as stored coverage. Frontend meal rows, source detail, initial recommendations and table wrapping were updated.

Latest verification: production build passed; 15 frontend tests passed; dedicated catalogue coverage/100 g recipe/quantity test passed; dedicated saved-gap preservation/idempotence test passed. Browser verified Biryani page 3 has values for Mughlai, Awadhi, Ambur, Bhatkali, Telangana, Kacchi, Dindigul, Bombay, Mushroom, mutton and paneer varieties, and adding Awadhi Biryani displays its nutrition plus four exercise cards. Full backend regression suite: 44 passed.


## Practical meal suggestions — 11 October 2026

Replaced arbitrary database pairings with 16 explicit breakfast, lunch, snack and dinner combinations. Each card gives cooked/as-described gram weights, preparation/serving instructions, calories, protein and fiber. Ranking and portions use the user’s local-day saved calories, protein and fiber, estimated calorie target, fitness goal, dietary preference, allergies and restrictions. Protein planning uses 20% of estimated energy (25% for muscle-gain preference); fiber uses 14 g/1,000 kcal. These are general planning assumptions, not individual clinical prescriptions. Combination patterns follow everyday food-group planning: https://www.myplate.gov/eathealthy/budget/budget-weekly-meals . Nutrition is calculated from the app catalogue and may include labelled estimates.

Completed meal slots are marked Tomorrow rather than presented as replacements for saved meals. If the calorie estimate is already exceeded, tomorrow’s balanced ideas are shown with normal portions. Incomplete intake uses usual targets and makes no exact remaining-calorie claim. The interface refreshes stale local-day data after midnight or when the window regains focus. No food pictures were added. Build this meal transfers the exact food IDs, gram weights and meal type into Add Food.

Validation: 24 affected backend regression tests passed; 2 new practical-meal integration tests passed; 15 frontend tests passed; production build passed. Browser verified all four practical cards and the exact portion transfer into Add Food. Existing user database was backed up before deployment and was not mutated by this update. Prior full-backend 44-pass result belongs to the previous release.


## Refresh meal ideas

A Refresh meal ideas button requests another ranked combination set through /api/suggestions?variation=N. The local-day intake, portions, profile, dietary and allergy filters are recalculated for every request. Each meal slot cycles through its compatible curated combinations; restrictive filters may leave only one combination, which the card explicitly identifies. Loading state prevents duplicate clicks and errors retain the previous meal cards. No saved meals are changed. Verified changing meal titles in the browser; three practical-meal integration tests and 15 frontend tests passed, and production build passed.


## Two-hour water reminder

Added a persistent per-account two-hour schedule and an in-app water reminder banner with Log water and Dismiss actions. Logging a drink restarts the two-hour interval. Settings can disable reminders; the main notifications switch is also respected. Due reminders are claimed atomically, avoiding duplicate delivery across open tabs. An overdue schedule delivers once on return rather than repeating every missed interval. Checks run once per minute and on window focus. Optional browser notifications are requested only by the user’s Enable browser water notifications button. BioFit must remain open; closed browsers and sleeping computers cannot deliver timed reminders.

Validation: four practical-meal/reminder integration tests passed (interval, due delivery, duplicate prevention, water-log reset, settings validation); 15 frontend tests passed; production build passed. Due-banner behavior checked in the isolated browser database. A new water_reminders table is added without replacing existing records; database/source backup exists under work/backups/before-water-reminders-2026-10-11 in the working workspace.


## Authentication alignment and session upgrade — final

The native Keep me signed in checkbox is unchecked by default, left-aligned with form fields, displayed beside its clickable label with an 8px gap and centered vertically. Both tabs have equal widths and a stable active indicator; reserved card height and responsive grid rows keep the tabs stationary when switching modes. The original promotional panel, light authentication card, branding, type and gradient button remain.

Registration reuses Flask’s signed session infrastructure, establishes the new user ID/session version, rotates CSRF, and returns the authenticated user before frontend navigation to Dashboard. New registrations use a browser-session cookie; the existing remember-me login policy is unchanged. Frontend submission guards, disabled busy controls and database email uniqueness prevent repeat account creation. Password hashing, CSRF and rate limits remain. Password mismatch and duplicate-email failures keep the signup form and entered values; successful authentication clears stale errors.

The recovery-code feature was the only existing password-reset mechanism. No independent email/SMS reset service existed. Its screens, recovery generation/verification, reset route and obsolete recovery_hash column were removed. This does not add a replacement reset service. The idempotent SQLite column migration preserves all other user fields and references. The optional demo seeder and current documentation use the new schema. Obsolete compiled frontend bundles were removed from the installed app.

Before installation, source and SQLite were backed up in Downloads/BioFit/backups/before-auth-upgrade-2026-10-11/. Hash comparisons confirm preserved account IDs/names/emails/password hashes/session versions, profiles, settings, meals, meal items, saved nutrition, water logs, workouts and environmental records. Foreign-key validation passed. Browser-only validation accounts are confined to the isolated test database and excluded from this project ZIP.

Final verification: all 51 backend tests passed, 15 frontend tests passed, production build passed. Browser checks covered label toggling, unchecked default, equal tabs, mobile widths with no horizontal overflow, unchanged tab position on switching, signup auto-login into its own empty dashboard, dashboard refresh/session retention, logout and existing-account login, mismatch validation and duplicate-email errors with form preservation. No unhandled JavaScript errors were observed; rejected validation requests return expected errors.


## Food photo and file analysis

Added a visible dark-theme upload panel above catalogue search, replacing the hidden heuristic scanner in the user interface. Supports JPG/PNG/WEBP, PDFs and UTF-8 TXT/CSV/JSON/Markdown with bounded uploads. Real OpenAI/Gemini model adapters identify foods and estimate grams. Results resolve to existing catalogue records; uncertain matches are marked for review, unknown foods are listed separately, and no guessed food is saved automatically. Confirmed foods use the existing database portion calculator and meal/exercise flow. Uploaded content is treated as data, not instructions.

Recognition requires BIOFIT_VISION_PROVIDER, BIOFIT_VISION_MODEL and the provider API key in the server environment. No real key/model was configured or used during this upgrade. Provider contracts were verified with synthetic mocked responses; live model accuracy remains unverified and automatic identification is disabled until configuration. The UI states this explicitly. See UPLOAD-ANALYSIS.md for setup, supported formats and limits. Server-side keys are never returned to the browser. Selected uploads require provider consent; photos are metadata-stripped and resized.

Verification: 62 backend suite tests passed, followed by 12 upload-specific checks including the newly added authenticated/CSRF/consent/portion-calculation endpoint check. All 15 frontend tests and the production build passed. Browser verification confirmed the visible upload control, dark styling, clear missing-configuration state and no horizontal page overflow at desktop and 390px phone width. No real user upload was transmitted externally. Existing database and session key were preserved, and source/dist backups are in backups/before-upload-analysis-2026-10-11/.
