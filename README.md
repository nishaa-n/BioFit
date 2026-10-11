> **Current release:** Add Food now uses text-only category navigation and expandable variety tables in the existing BioFit dark theme. Food thumbnails are removed. Nutrition and data-integrity improvements are documented in [FINAL-DELIVERY.md](docs/FINAL-DELIVERY.md). Start with [START-HERE.md](START-HERE.md). Older release descriptions below are retained for context.

# BioFit

**Track Smarter. Live Healthier.**

A locally runnable React + Flask + SQLite application connecting food logging, nutrition estimates, movement, hydration, dietary patterns and environmental awareness. The redesigned BioFit UI uses a premium dark, pink/coral/violet glass visual system. No API keys, paid services or cloud database are needed.

## Overview and problem statement

Meal logs, water tracking and exercise tools are often disconnected. This project puts them in one user-specific record, so a saved meal updates the dashboard, nutrition charts, suggestions and estimated footprint. It is designed for an engineering demonstration and as a maintainable full-stack starting point.

## Quick start

Requirements: Python **3.11+**, Node **20.19+ or 22.12+**, npm, and internet access for the first dependency installation. YouTube playback needs internet; all core calculations and tracking run locally after installation.

macOS / Linux:

```bash
cd BioFit
./start.sh
```

Windows PowerShell:

```powershell
cd BioFit
.\start.ps1
```

Open **http://127.0.0.1:5001**. Create an account to enter the dashboard automatically. Complete your profile, then open **Add Food** and enter **2 idlis with sambar**.

The Mac/Linux launcher builds React and runs a loopback-only Waitress server. Windows launcher starts the local Flask development server. To avoid reinstalling on subsequent runs after setup:

```bash
source .venv/bin/activate
cd backend
waitress-serve --host=127.0.0.1 --port=5001 --call app:create_app
```

## Manual installation and development

```bash
python3 -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
python backend/app.py
```

For frontend hot reload, keep the Flask server on port 5001 and run in another terminal:

```bash
cd frontend
npm run dev
```

Open Vite's printed local address (normally port 5173). Vite proxies `/api` to Flask; no permissive CORS configuration is needed. To test the production bundle, use port 5001 after `npm run build`.

## Features

- Registration, hashed passwords, session login/logout, CSRF protection and automatic session sign-in after registration.
- Saved adult profile: age, gender, height, weight, activity, goal, intensity, diet, allergies, restrictions and timezone.
- A global, extensible food catalogue covering South Asian, East Asian, Japanese, Korean, Thai, Vietnamese, Middle Eastern, European, African, Latin American, Mexican and North American varieties. Entries include category → food family → named variety, nutrition, allergens, serving unit, carbon and water-footprint estimates.
- Multi-food text parsing, catalogue selection and editable portions. Unknown text is rejected instead of silently ignored.
- Free local Ollama multi-food image identification with **manual correction fallback**, predicted categories, model-reported certainty and database variety alternatives. Images are not saved. Download a local vision model separately; missing services/models show setup instructions without guessed detections.
- Transactional meal storage, details, search, date/calorie filters and deletion.
- 18 exercises; meal/profile-aware MET recommendations, calculation explanations, workout logging and history.
- In-app, privacy-enhanced YouTube player with playback errors, alternate videos where available, and written instructions when a catalogue entry has no video. No app button opens YouTube externally.
- Stored hydration logs, daily adaptive goal, quick/custom amounts and deletion.
- Recharts calorie, macronutrient, water, exercise and footprint graphs using saved records, plus weekly logging consistency.
- Statistical dietary observations, frequency counts and four next-day suggestion slots. Suggestions respect the local allergen taxonomy; unknown allergy/restriction terms stop suggestion generation for review.
- Approximate meal/day/7-day/30-day CO₂e, plus lower-carbon ideas.
- Data-based dismissible notifications; persistent light/dark, metric/imperial and video privacy preferences.
- JSON data export and password-confirmed permanent account deletion.
- Responsive sidebar/hamburger, loading/error/empty states and local-only sample account support.

## Architecture and structure

```text
React components → same-origin REST API → service/recommendation engines → SQLite
                                            ↓
                                  JSON food/exercise catalogues
```

```text
backend/
  app.py                         App factory, authenticated REST routes, validation
  database.py                    Schema, foreign keys, catalogue initialization
  seed_demo.py                   Optional isolated demo account
  services/food_service.py        Food parsing and backend nutrition math
  services/analytics_service.py   Stored-data aggregation and dietary observations
  recommendation/engine.py       MET, hydration, calorie and meal suggestion engines
  ml/food_recognition.py          Compatibility wrapper for local Ollama vision
frontend/
  src/App.jsx                    Connected page components and state
  src/api.js                     Same-origin API + CSRF client
  src/components/Charts.jsx      Recharts data visualizations
  src/components/VideoModal.jsx  YouTube IFrame API, privacy and fallbacks
  src/styles.css                 Responsive light/dark visual system
  vite.config.js                 Development proxy and production chunking
  package-lock.json              Reproducible frontend dependency versions
data/
  foods.json
  exercises.json
  exercise_videos.json
  environmental_data.json
database/                        Runtime SQLite database and session key (ignored)
uploads/                         Reserved; current uploads are not retained
tests/test_app.py                Integration, isolation, calculation and error tests
docs/screenshots/                Browser verification screenshots
start.sh / start.ps1             Local setup and launch
```

Routes are grouped by function within one Flask app factory rather than empty blueprint placeholder modules. The engines are independent modules with small inputs and JSON-compatible outputs, so future model-based ranking can replace them without changing the frontend contract.

## Database setup and persistence

The first server startup initializes `database/fitness.sqlite3` automatically. It creates:

`users`, `user_profiles`, `foods`, `meals`, `meal_items`, `nutrition_records`, `water_logs`, `exercise_records`, `exercise_videos`, `recommendations`, `notifications`, `environmental_records`, `settings`.

User data is linked through foreign keys. Reads and writes enforce the signed-in user. Meal deletion cascades to its items/nutrition/recommendation/environment snapshots; account deletion cascades to owned records. Meal nutrition is snapshotted so later catalogue changes do not rewrite history. SQLite uses WAL mode. Back up the database with SQLite's backup API or stop the server before copying all database files.

Catalogue JSON is loaded on startup. Restart the backend after editing catalogue files; use new numeric food IDs for new foods. Keep existing food IDs stable. Historical recommendation snapshots retain their original video metadata.

## How the calculations work

Nutrition per item = catalogue serving nutrition × quantity. With grams, multiplier = grams / catalogue serving grams. All totals are recalculated on the backend when a meal is saved; the server does not trust client-provided calorie totals.

The example correctly yields **256 kcal = 2 × 58 kcal idli + 140 kcal sambar**. It also yields 10 g protein, 46 g carbohydrate, 3.8 g fat, 6 g fiber, 4.4 g sugar and 720 mg estimated sodium. Recipe values can differ substantially from these approximate examples.

Exercise energy follows the requested formula:

```text
kcal = MET × weight_kg × minutes / 60
uncapped minutes = target_kcal / (MET × weight_kg) × 60
```

The planning target is a bounded fraction of logged meal calories, adjusted by goal. Intensity is filtered by preference and activity level. Recent activity or richer meals shifts suggestions to shorter, gentle sessions; session duration is capped. Food is not something users need to compensate for with exercise. These heuristic suggestions are transparent and **not a trained ML model**.

The daily energy estimate uses a Mifflin-style adult equation and activity factor, a small goal adjustment, and planning bounds. For undisclosed gender, the equation averages its two sex constants. This is a rough planning choice, not a validated personalized prescription. Hydration uses weight, activity, sodium, logged exercise and meal energy with capped adjustments; caffeine can add an informational nudge. The app is for adults and general awareness, not clinical use.

Nutrition and CO₂e catalogue entries are **illustrative hand-curated estimates**, not a certified composition database or lifecycle assessment. Tea and coffee entries mean unsweetened drinks; biryani includes animal ingredients; recipes and labels must be checked for allergens. Broader scientific data sources for future catalogue replacement include [USDA FoodData Central](https://fdc.nal.usda.gov/), [ICMR-NIN](https://www.nin.res.in/) and [Our World in Data's food impact dataset](https://ourworldindata.org/environmental-impacts-of-food). No claim is made that each bundled value was independently verified against these sources.

Analytics labels “last 7 days” and “last 30 days” are rolling windows. Zero means no records logged, not proof of no consumption. Average intake excludes entirely unlogged days. Weekly consistency is the percentage of the last seven days containing a meal entry. Charts retain stored log dates; changing a profile timezone applies to new records, not historical dates.

## YouTube configuration

The default needs **no YouTube Data API key**. `data/exercise_videos.json` maps exercise keys to video IDs/titles/duration labels. Entries include videos by [Walk at Home](https://www.youtube.com/watch?v=enYITYwvPAQ), [GCN](https://www.youtube.com/watch?v=4Hl1WAGKjMc), [Body Project](https://www.youtube.com/watch?v=gC_L9qAHVJ8) and [Yoga With Adriene](https://www.youtube.com/watch?v=v7AYKMP6rOE).

The app loads the YouTube IFrame API only after video consent and embeds `youtube-nocookie.com`. Player errors show a fallback; where another video exists, “Try another video” switches it inside the modal. Exercises with no video show their written instructions. The iframe sandbox permits scripts, same-origin and presentation but not top navigation or popups. Closing the modal destroys the player.

YouTube can change availability or embedding permissions. Replace an unavailable ID in the catalogue and restart the server. Playback also requires browser/network access to YouTube. There is no offline video bundle and no optional Data API integration in this version; no key is read or exposed.

## Optional demo data

On a fresh installation:

```bash
source .venv/bin/activate
python backend/seed_demo.py
```

This creates **only** `demo@example.test`, with password `Demo-Fitness-2026` (override using `DEMO_PASSWORD`). The header explicitly labels this account **DEMO ACCOUNT**. It never adds sample records to real users and refuses to modify an existing demo account. Remove the demo account through Settings if desired, then seed again. Do not use this known password on a publicly exposed server.

The working preview may already contain a small demo account used for browser verification. The source ZIP excludes runtime databases, secrets and dependencies, so fresh installs start empty.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | Generated local `database/.session-key` | Flask session signing; keep stable and private |
| `DATABASE_PATH` | `database/fitness.sqlite3` | Absolute path for a different SQLite database |
| `PORT` | `5001` | Local Flask/launcher port |
| `COOKIE_SECURE` | unset | Set `1` only when served over HTTPS |
| `DEMO_PASSWORD` | `Demo-Fitness-2026` | Optional demo seed password |

No secret or API key is bundled. The generated session key is ignored by Git and excluded from the archive. Development binds to loopback. Public deployment requires HTTPS, secure cookies, shared rate limiting across workers, operational backups, monitoring and a reviewed deployment configuration; this project is production-style, not a claim of production certification.

## REST API reference

JSON endpoints use session cookies. First call `GET /api/session` for the CSRF token, then send it as `X-CSRF-Token` on every POST/PUT/DELETE, including login and registration. Tokens rotate on login/reset/logout. All data endpoints require login.

| Method | Endpoint | Payload / result |
|---|---|---|
| GET | `/api/session` | User or null and CSRF token |
| POST | `/api/register` | `name,email,password,confirm_password`; authenticated user and CSRF token |
| POST | `/api/login` | `email,password`; user and rotated CSRF |
| POST | `/api/logout` | Clear current session |
| GET / PUT | `/api/profile` | Read/update profile; canonical cm/kg |
| GET / PUT | `/api/settings` | `theme,units,notifications,video_consent` |
| GET | `/api/foods` | Local catalogue with serving values |
| POST | `/api/food/analyze` | `text` OR `items:[{food_id,quantity,unit}]` |
| POST | `/api/food/upload` | Multipart `image`, maximum 8 MB / 20 MP |
| GET / POST | `/api/meals` | List or save backend-recalculated `items,meal_type` |
| GET / DELETE | `/api/meals/<id>` | Owner-scoped details or deletion |
| GET | `/api/nutrition/<meal_id>` | Saved nutrient/item snapshot |
| GET | `/api/exercises` | Catalogue; optional `category` query |
| GET | `/api/exercises/recommendations` | Personalized daily recommendations |
| GET | `/api/exercises/<id>` | Exercise description |
| GET | `/api/exercises/<id>/videos` | Local video entries |
| POST | `/api/exercise-records` | `exercise_id,minutes`; server-calculated kcal |
| DELETE | `/api/exercise-records/<id>` | Remove owned workout |
| GET / POST | `/api/water` | Daily totals/logs or add `{amount:500}` in ml |
| DELETE | `/api/water/<id>` | Remove owned water log |
| GET | `/api/analytics` | Daily/rolling aggregates, patterns, history |
| GET | `/api/suggestions` | Four personalized next-day meal slots |
| GET | `/api/environmental-impact` | Meal/daily/weekly/monthly estimates |
| GET | `/api/notifications` | Data-based undismissed notifications |
| DELETE | `/api/notifications/<id>` | Dismiss owned notification |
| GET | `/api/export` | Profile, settings and fitness records as JSON |
| DELETE | `/api/account` | `{password}`; permanently remove owned data |

Meal list queries: `food`, `date=YYYY-MM-DD`, `min_calories`, `max_calories`. Record IDs from another account return 404. Validation errors use `{error:"message"}` with 400; unauthenticated 401; invalid CSRF 403; duplicates 409; oversized uploads 413; too many auth attempts 429.

## Testing

```bash
source .venv/bin/activate
pytest tests -q
cd frontend && npm run build
```

The automated suite covers the exact example meal, SQLite persistence across app instances, nutrient and MET math, water/workouts, suggestions/footprint, ownership isolation, cascading deletion, invalid food/portions/images, CSRF, session handling, settings and allergy restrictions.

Browser verification on 8 October 2026 covered registration, login, profile save, example text analysis, meal saving, calculation details, modal opening, actual YouTube playback with elapsed time advancing inside the app, close, +500 ml water, history, analytics, suggestions, footprint and refresh persistence. See `docs/VERIFICATION.md` for final evidence and limitations.

## Troubleshooting

- **Blank UI / build not found:** run `npm ci && npm run build` inside `frontend`, then refresh port 5001.
- **Cannot connect:** start Flask/Waitress; port 5001 must be free. macOS sometimes occupies port 5000, so this project uses 5001.
- **Vite API errors:** backend must run on port 5001 or update `vite.config.js`.
- **CSRF expired:** refresh. Avoid switching accounts between tabs during a mutation.
- **Password resets:** no independent email or SMS reset service is configured. The retired recovery-code flow has been removed.
- **Image not identified:** expected without a trained classifier. Select foods/quantities manually; the image itself is not stored.
- **Unknown food:** check catalogue spelling or use Build a meal. Unrecognized parts of a sentence are not discarded.
- **No meal suggestions:** check Profile for unknown allergy terms or restrictive filters. Recipes may have additional ingredients outside this simplified catalogue.
- **Video unavailable:** try the alternate catalogue video, check internet access, or use the written instructions. External videos can become unavailable.
- **Large bundle:** Recharts is separated from the application chunk; the build is self-contained except embedded video assets.
- **Dependency install fails:** use supported Python/Node versions and internet access; retry `npm ci` after resolving network/native execution restrictions.


## Food photo and file analysis

Add Food includes a visible **Analyze photo / file** panel using free local Ollama vision. Default model: `qwen2.5vl:3b`; default service: `http://127.0.0.1:11434`. No API key or paid/cloud service is used. Review predicted foods, alternatives and estimated portions before adding. See [Mac M2 installation, commands and live tests](docs/UPLOAD-ANALYSIS.md). If Ollama or its model is unavailable, setup instructions and manual catalogue entry remain available.
