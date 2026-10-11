# Start BioFit

Read docs/FINAL-DELIVERY.md for this release's changes, validation, nutrition coverage and limitations. The earlier README and implementation report describe the supplied application's previous release.

1. Install Python 3 and Node.js/npm.
2. Open a terminal in this BioFit folder.
3. Run `chmod +x start.sh && ./start.sh` on macOS/Linux; use `start.ps1` on Windows.
4. Open http://127.0.0.1:5001.

The first startup requires internet to install Python and frontend dependencies. The populated SQLite database preserves the supplied accounts and meal history. Keep a backup before replacing a database in another installation.

Add Food uses text-only expandable variety tables, category tabs and a category sidebar, with Your Meal and nutrition totals on the right. It uses the same dark purple and pink theme as the existing app. Optional photo upload is tucked under More ways to add food and requires manual confirmation. Missing nutritional values are explicitly unavailable; partial meal sums are labelled incomplete.

Actual catalogue counts are in docs/MASTER-VALIDATION.json. Re-run the idempotent migration and report with `.venv/bin/python backend/tools/validate_master.py`.

The managed catalogue now has complete displayed nutrition fields. Gap-filled values are explicitly labelled estimates with reviewable reference/recipe assumptions. Exercise cards are also available before selecting foods and for incomplete custom entries.
