> Historical release notes. The image scanner described below is superseded by free local Ollama vision; see [current setup](UPLOAD-ANALYSIS.md).

# Food selection and image mapping update

## Root causes and changes

The previous `picture()` helper guessed image paths from names and fell back to category photos. Fruit records used broad `Fruit` / `Citrus` groups. Selection searched the entire catalogue and implicitly chose fallback varieties. Catalogue expansion assigned IDs based on row order. Image upload replaced meal items immediately with unconfirmed colour/texture guesses.

The application now uses these maintained sources:

- `data/catalogue.json`: stable numeric food IDs, category IDs, main-food IDs, unique variety IDs, regions, aliases, per-serving and per-100-g nutrition, source/status, serving units and weights. Existing food IDs and names are preserved.
- `data/food_hierarchy.json`: explicit category and main-food identities. Varieties are filtered by both category ID and main-food ID.
- `data/food_images.json`: explicit food-ID and main-food-ID assignments to locally bundled, validated photographs with author, license, source URL and SHA-256. There are no image-name guesses or external image requests at runtime.
- `components/FoodImage.jsx`: lazy loading, asynchronous decoding, and a neutral placeholder after a missing/invalid image error.
- `components/foodModel.js`: parent transitions, portion conversion, nutrition totals and explicit repeated-add merging.

Changing category clears main food and variety. Changing main food clears variety and details. Search and edit select a single exact record. Nothing is added implicitly. Repeated Add clicks merge quantity; editing into an existing food/unit also merges rows. Nutrition and recommendations update from the current meal, and stale responses cannot enable saving another meal's results. Portions support native units, servings and grams.

## Honest coverage and sources

The bundled catalogue has 439 food records across 47 categories, with 146 main-food groups. It is expandable and is not an exhaustive worldwide database.

There are 27 licensed photograph assets and 33 food-record assignments, plus representative main-food images. Plain/base preparations may share a photograph. Cultivars and prepared foods without a checked matching photograph deliberately show **Photo unavailable**, including Kanchipuram Idli. No unrelated image is substituted. Wikimedia metadata, file decoding and content hashes were checked; photos were visually reviewed. See `FOOD-IMAGE-CREDITS.md` or the in-app **Food photograph credits and licenses** link. Two misleading Wikimedia file labels (a Pongal festival graphic and an Uttapam-labelled photo of a different dish) were rejected during review.

Six generic fruits have USDA FoodData Central records: Banana (173944), Apple (171688), Orange (169097), Mango (169910), Pineapple (169124), and Watermelon (167765). The original source responses are retained in `data/sources/usda-fruits.json`. They are labeled **USDA-sourced nutrition**. BioFit serving weights remain estimates. Unsupported cultivars and regional recipes remain **Estimated nutrition**; generic USDA fruit composition is not relabeled as verified cultivar data.

USDA source/license documentation: https://fdc.nal.usda.gov/api-guide/ . USDA data are public domain/CC0; food photographs retain their respective licenses.

## Image analysis

The existing offline scanner is preserved. It uses colour and texture and can produce several region candidates, but it is not a trained food classifier or a reliable portion estimator. Every result requires confirmation. Its displayed score is explicitly a heuristic match score, not a calibrated confidence probability. Filenames never identify foods.

Candidates show the centralized record's photo, food name, estimated quantity, nutrients and source status. Correct each candidate using the catalogue dropdown and confirm items separately. Scan results do not clear or alter the current meal. Unreliable images prompt manual catalogue selection. Uploaded images remain processed in memory, as before.

## Database migration

No destructive SQL migration or database reset is needed. At startup the existing `foods.data` JSON rows are upserted by the same stable food IDs; metadata and future-log nutrient values are updated. Existing users, meal items, nutrition snapshots and other tracking records are retained. Retained custom database food rows are not deleted.

When upgrading: stop the old app, back up your entire existing `database/` directory, copy the updated source/build files into the existing BioFit directory, retain `database/fitness.sqlite3` **and** `database/.session-key`, and restart. Do not replace an existing database with a demo database. This ZIP contains no database, session key or demo user records.

## Expanding the database

Add records with explicitly assigned unused numeric IDs in `data/custom_foods.json` (an array). Provide the same required fields as `catalogue.json`, including valid category/main-food/variety IDs, native unit and positive grams, nutrient values, diet/allergens and provenance. Existing parents can be reused. New main-food IDs must belong to the selected category. Do not derive IDs from row order or regenerate IDs when renaming labels. Add aliases/translations explicitly. Duplicate record IDs fail validation.

New photos should be added as checked local assets with explicit ID assignments in `food_images.json`, including the author, license/source URLs and a content hash. Missing matches should remain null. Retain credits and rebuild the frontend after changing assets.

For a carefully reviewed USDA import, use the provided tool. Example using the bundled source, from the BioFit directory:

```bash
.venv/bin/python backend/tools/import_usda.py --food-id 24 --fdc-id 173944 --expected-description "Bananas, raw" --source-file data/sources/usda-fruits.json
```

For new source records, omit `--source-file` and set `USDA_API_KEY` in the server environment. Keys are never included in the frontend. Select a source with the same actual preparation; the tool intentionally does not fuzzy-match foods. The exact FDC description must be supplied, and the source must provide energy, protein, carbs and fat per 100 g. Restart after importing; existing saved meal nutrition stays unchanged.

## Validation

- Production Vite build succeeds.
- 13 frontend tests pass, including rendered React component tests for category/main/variety changes, exact image assignment, actual image-error events, per-weight totals, duplicate additions, scan corrections, individual confirmations and saving.
- 21 backend tests pass, including all previous tests, stable IDs, non-destructive repeated initialization, licensed image decoding/hashes/routes/cache, missing-asset 404, source status, saved-data preservation and filename-independent multi-region scan candidates.
- Live browser: Dosa → Masala Dosa, switching to Idli, selecting Plain and Rava Idli, Fruits → Banana → Cavendish, switching to Apple → Fuji, several meal items and matching totals.
- Live upload of a licensed multi-food plate: several uncertain candidates are shown and no item is automatically added.
- Desktop at 1536 px and mobile at 390 px: no page-level horizontal overflow. Scrollable food-card rows stay within the layout.

Run frontend tests with `cd frontend && npm ci && npm test`. Run backend tests with `.venv/bin/python -m pytest tests -q` from the BioFit directory. Startup commands are in `START-HERE.md`.
