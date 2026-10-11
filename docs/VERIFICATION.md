# Verification — 8 October 2026

## Automated

- 14 backend integration/security tests passed against temporary SQLite databases.
- Production Vite build passed. The app and Recharts are separate chunks.
- Dependency audit reported zero known npm vulnerabilities at installation time.
- Python syntax compilation passed.

Tests cover registration/login, profile validation, calorie/MET calculations, durable saves across app instances, user isolation, child-record cascades, food parsing/gram conversion, bad quantities and images, registration auto sign-in, CSRF, settings, allergen filtering, API errors, water and workout logging.

## Browser walkthrough

Completed using the app UI in an isolated, clearly labelled `demo@example.test` account:

1. Register and enter the authenticated dashboard automatically.
2. Sign in.
3. Save a 60 kg, moderately active profile.
4. Analyze `2 idlis with sambar`.
5. Verify 256 kcal, 10 g protein, 46 g carbs, 3.8 g fat, 6 g fiber, 4.4 g sugar, 720 mg sodium.
6. Save the meal; success state and history row both appeared.
7. View walking calculation: 3 MET × 60 kg × 22/60 hours = 66 kcal.
8. Open Watch Exercise in an in-app modal, allow video loading, press Play.
9. YouTube elapsed time advanced to 41 seconds (31:31 total). Captions were visible. The app URL remained `127.0.0.1:5001/#Add%20Food`.
10. Close the modal, add 500 ml water and verify the database-backed success result.
11. Verify meal history, analytics (256 kcal and 500 ml), personalized four-slot suggestions and estimated 0.3 kg CO₂e footprint.
12. Reload and verify the same saved meal and hydration totals.

Responsive checks confirmed a 1440 px desktop layout and a 390 px mobile layout with no horizontal document overflow. The mobile hamburger menu and suggested-meal prefill were exercised.

Screenshots are in `docs/screenshots/`. Preview test records are not part of the source archive.

## Honest boundaries

- No trained image classifier is bundled. The tested fallback validates the photo, then requests manual catalogue selection. It does not pretend to recognize food.
- Food composition, calorie targets, hydration goals, recommendation ranking and CO₂e values are approximate demonstration heuristics. They have not undergone clinical or lifecycle validation.
- YouTube availability is controlled by the publisher. One walking video was played end to end through the requested start/play/close flow; the entire duration and every catalogue video were not watched.
- The app is local, production-style code; no public deployment or formal security audit was performed.
- A real mail service, YouTube Data API and PDF reports are intentionally not dependencies. No independent password-reset mail service is configured; exports are JSON.
