import json
from pathlib import Path
from test_app import app, client, register, mutate, unresolved_food_fixture
from database import ROOT,get_db,init_db
from services.food_service import foods,analyze_items
from services.search_service import search_foods
from services.catalogue_service import associations,hierarchy

def test_entire_manifest_imported_and_idempotent(app):
    manifest=json.loads((ROOT/'data/master-import-manifest.json').read_text())
    with app.app_context():
        db=get_db();before=db.execute('SELECT COUNT(*) FROM foods').fetchone()[0]
        for entry in manifest:
            if entry['kind']=='food':
                row=db.execute('SELECT data FROM foods WHERE id=?',(entry['food_id'],)).fetchone()
                assert row,entry
                assert json.loads(row[0])['name']==entry['canonical_name']
        init_db();assert db.execute('SELECT COUNT(*) FROM foods').fetchone()[0]==before
        assert not db.execute('PRAGMA foreign_key_check').fetchall()

def test_missing_nutrition_is_null_and_known_totals_are_partial(app):
    with app.app_context():
        records=foods();unknown=unresolved_food_fixture();banana=next(f for f in records if f['name']=='Banana')
        result=analyze_items([{'food_id':unknown['id'],'quantity':100,'unit':'g'},{'food_id':banana['id'],'quantity':100,'unit':'g'}])
        assert result['items'][0]['nutrition']['calories'] is None
        assert 'calories' in result['missing_nutrients']
        assert result['nutrition']['calories']==89
        assert analyze_items([{'food_id':banana['id'],'quantity':200,'unit':'g'}])['nutrition']['calories']==178

def test_category_associations_and_parent_filtering(app):
    with app.app_context():
        pizza=next(f for f in foods() if f['name'].lower()=='margherita pizza')
        for cid,name in associations(pizza):
            result=search_foods({'category_id':cid,'main_food_id':pizza['main_food_id'],'page_size':60})
            assert any(f['id']==pizza['id'] for f in result['foods'])
            assert all(f['main_food_id']==pizza['main_food_id'] for f in result['foods'])
        assert search_foods({'q':'Fuji'})['total']>0

def test_text_only_reference_layout_and_search_controls():
    source=(ROOT/'frontend/src/components/MealBuilder.jsx').read_text()
    assert 'FoodImage' not in source and 'am-exercise-preview' in source
    assert 'Find nutrition source' in source
    assert 'Search categories' in source and 'Quantity unit' in source
    # Exercise photography and separate photo upload remain supported.
    assert 'Exercise Recommendations' in source and 'type="file"' in source


def test_legacy_saved_meals_without_new_nutrients_load_dashboard(app,client):
    register(client)
    with app.app_context():
        banana=next(f for f in foods() if f['name']=='Banana')
    saved=mutate(client,'/api/meals',{'items':[{'food_id':banana['id'],'quantity':100,'unit':'g'}],'meal_type':'Snack'})
    assert saved.status_code==201
    with app.app_context():
        db=get_db()
        row=db.execute('SELECT data FROM nutrition_records WHERE meal_id=?',(saved.json['id'],)).fetchone()
        snapshot=json.loads(row[0]);snapshot['nutrition'].pop('saturated_fat',None)
        db.execute('UPDATE nutrition_records SET data=? WHERE meal_id=?',(json.dumps(snapshot),saved.json['id']))
        db.commit()
        original=json.dumps(snapshot)
    for path in ('/api/analytics','/api/exercises/recommendations','/api/environmental-impact','/api/notifications','/api/suggestions'):
        response=client.get(path);assert response.status_code==200,(path,response.data)
    overview=client.get('/api/analytics').json
    assert overview['today']['calories']==89
    assert 'saturated_fat' in overview['today']['missing_nutrients']
    with app.app_context():
        assert get_db().execute('SELECT data FROM nutrition_records WHERE meal_id=?',(saved.json['id'],)).fetchone()[0]==original
