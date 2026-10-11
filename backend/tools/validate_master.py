"""Idempotent startup migration and validation against the delivered import manifest.
Run from BioFit: python backend/tools/validate_master.py
"""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from database import get_db,ROOT
from services.catalogue_service import associations
app=create_app()
with app.app_context():
    db=get_db();rows=[json.loads(x[0]) for x in db.execute('SELECT data FROM foods')]
    byid={f['id']:f for f in rows};manifest=json.loads((ROOT/'data/master-import-manifest.json').read_text())
    named=[x for x in manifest if x['kind']=='food'];missing=[x for x in named if x['food_id'] not in byid]
    report={
        'total_stored_foods':len(rows),
        'active_canonical_foods':db.execute('SELECT COUNT(*) FROM canonical_foods').fetchone()[0],
        'archived_alias_records':sum(f['id']!=f.get('canonical_id',f['id']) for f in rows),
        'total_unique_food_categories':db.execute('SELECT COUNT(DISTINCT category_id) FROM food_category_links').fetchone()[0],
        'total_main_foods':len({f['main_food_id'] for f in rows}),
        'total_specific_varieties':len({f['variety_id'] for f in rows}),
        'total_aliases':sum(len(f.get('aliases',[])) for f in rows),
        'total_nutrition_records':sum(f.get('nutrition_status')!='missing' for f in rows),
        'verified_nutrition_records':sum(f.get('nutrition_status')=='verified' for f in rows),
        'records_awaiting_nutrition':sum(f.get('nutrition_status')=='missing' for f in rows),
        'legacy_estimated_records':sum(f.get('nutrition_status')=='estimated' for f in rows),
        'supplied_named_entries_accounted_for':len(named)-len(missing),
        'supplied_named_entries':len(named),
        'repeated_named_entries_linked_to_canonical_records':len(named)-len({x['food_id'] for x in named}),
        'preparation_or_product_metadata_groups':sum(x['kind']=='metadata' for x in manifest),
        'invalid_food_to_variety_relationships':sum(not f.get('main_food_id') or not f.get('category_id') for f in rows),
        'foreign_key_errors':[list(x) for x in db.execute('PRAGMA foreign_key_check')],
        'missing_import_entries':missing,
        'limitations':['Legacy estimated recipe nutrition is retained from the supplied app; independently quantified recipe provenance is not available for every legacy record.','Unsourced new foods have null nutrition and unknown dietary classification.','Preparation/product metadata groups are preserved in the manifest; arbitrary preparation combinations are not generated.','Cultivar and species aliases require continued expert curation.']}
    path=ROOT/'docs/MASTER-VALIDATION.json';path.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    if missing or report['foreign_key_errors']:raise SystemExit(1)
