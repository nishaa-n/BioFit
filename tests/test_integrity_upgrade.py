import json,hashlib
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from collections import Counter
from test_app import app,client,register,mutate,unresolved_food_fixture
from database import ROOT,get_db,init_db
from services.food_service import foods,analyze_items,aggregate_nutrition
from services.catalogue_service import hierarchy
from services.intake_service import daily_intake
from services.canonical_catalogue import canonicalize
from recommendation.engine import recommend,calorie_goal
from app import DEFAULT_PROFILE

def test_exact_churros_link_and_saturated_fat_scaling(app):
    with app.app_context():
        churros=next(f for f in foods() if f['name'].casefold()=='churros' and f['id']==f['canonical_id'])
        assert churros['nutrition_status']=='verified'
        assert churros['nutrition_source']['fdc_id']==2708070
        assert churros['calories']==419 and churros['saturated_fat'] is not None
        one=analyze_items([{'food_id':churros['id'],'quantity':1,'unit':'serving'}])
        two=analyze_items([{'food_id':churros['id'],'quantity':2,'unit':'serving'}])
        assert all(abs(two['nutrition'][n]-one['nutrition'][n]*2)<.03 for n in ['calories','protein','carbs','fat','saturated_fat','fiber','sugar','sodium'])
        assert one['items'][0]['nutrition_source']['provider']=='USDA FoodData Central'

def test_unknown_values_subtotals_and_no_calorie_recommendations(app,client):
    register(client)
    with app.app_context():
        unknown=unresolved_food_fixture();banana=next(f for f in foods() if f['name']=='Banana')
        unknown_id=unknown['id'];banana_id=banana['id']
    payload={'items':[{'food_id':unknown_id,'quantity':1,'unit':'serving'}]}
    a=mutate(client,'/api/food/analyze',payload).json
    assert a['nutrition']['calories'] is None and a['nutrition']['protein'] is None
    assert a['recommendations'] and all(e['planning_basis']=='general activity only' for e in a['recommendations']) and not a['calories_complete']
    payload['items'].append({'food_id':banana_id,'quantity':100,'unit':'g'})
    mixed=mutate(client,'/api/food/analyze',payload).json
    assert mixed['nutrition']['calories']==89 and not mixed['calories_complete']
    assert mixed['recommendations'] and all(e['whole_meal_calories'] is None for e in mixed['recommendations'])
    saved=mutate(client,'/api/meals',{**payload,'meal_type':'Dinner'});assert saved.status_code==201
    day=client.get('/api/analytics').json['today'];suggestions=client.get('/api/suggestions').json
    assert day['calories']==89 and not day['calories_complete']
    assert suggestions['remaining_calories'] is None and not suggestions['intake_complete']
    assert client.get('/api/notifications').status_code==200
    assert client.get('/api/environmental-impact').status_code==200

def test_no_duplicate_parent_cards_and_biryani_expansion(app):
    with app.app_context():
        records=foods();h=hierarchy(records)
        keys=[(m['category_id'],m['name'].casefold()) for m in h['main_foods']]
        assert len(keys)==len(set(keys))
        pizza_category=next(c['id'] for c in h['categories'] if c['name'].casefold()=='pizza and pasta')
        assert len([m for m in h['main_foods'] if m['category_id']==pizza_category and m['name']=='Pizza'])==1
        biryani=[f for f in records if f['family']=='Biryani' and f['id']==f['canonical_id']]
        names={f['name'].casefold() for f in biryani}
        assert len(biryani)>=40
        for expected in ['donne biryani','bengaluru biryani','kacchi biryani','pakki biryani','mushroom biryani','soya biryani']:assert expected in names
        db=get_db();before=db.execute('SELECT COUNT(*) FROM canonical_foods').fetchone()[0];init_db()
        assert db.execute('SELECT COUNT(*) FROM canonical_foods').fetchone()[0]==before
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        assert db.execute('SELECT COUNT(*) FROM canonical_foods').fetchone()[0]<db.execute('SELECT COUNT(*) FROM foods').fetchone()[0]

def test_raw_cooked_and_different_profiles_never_collapsed():
    def row(fid,state,value):return {'id':fid,'name':'Rice','category':'Rice','family':'Rice','food_type':'ingredient','preparation_state':state,'ingredients':[],'nutrition_status':'verified','calories':value,'calories_per_100g':value}
    result=canonicalize([row(1,'raw',360),row(2,'cooked',130),row(3,'cooked',140)])
    assert len({f['canonical_id'] for f in result})==3

def test_saved_date_accounting_deduplicates_and_converts_timezones():
    p={**DEFAULT_PROFILE,'timezone':'Asia/Kolkata'}
    meal={'id':1,'created_at':'2026-10-09T20:00:00+00:00','nutrition':{'calories':1000,'protein':30},'items':[]}
    day=daily_intake([meal,meal],p,'2026-10-10')
    assert day['nutrition']['calories']==1000 and day['meal_count']==1
    assert daily_intake([meal],p,'2026-10-09')['nutrition']['calories']==0

def test_activity_changes_with_meal_weight_preferences_and_completed_activity(app):
    with app.app_context():
        p={**DEFAULT_PROFILE,'exercise_preference':'Cardio','exercise_equipment':'None'}
        a=recommend(p,{'calories':120,'protein':4,'carbs':20,'fat':2},daily_context={'calories':400})
        b=recommend(p,{'calories':700,'protein':40,'carbs':50,'fat':20},daily_context={'calories':1200})
        assert a and b
        assert [(r['id'],r['minutes']) for r in a]!=[(r['id'],r['minutes']) for r in b]
        assert all(r['whole_meal_calories']==700 and r['logged_daily_calories']==1200 for r in b)
        heavy=recommend({**p,'weight':100},{'calories':700,'protein':40,'carbs':50,'fat':20})
        assert heavy[0]['calories_per_minute']>b[0]['calories_per_minute']
        assert recommend({**p,'exercise_limitations':'knee pain'},{'calories':500})==[]
        assert all(e['planning_basis']=='general activity only' for e in recommend(p,{'calories':200,'calories_complete':False}))
        recovery=recommend(p,{'calories':700},active_minutes=60)
        assert all(r['minutes']<=15 for r in recovery)

def test_images_are_food_specific_licensed_and_hash_checked():
    m=json.loads((ROOT/'data/food_images.json').read_text())['foods']
    required=['Margherita Pizza','Pepperoni Pizza','Chicago deep-dish pizza','Chicken Biryani','Mutton Biryani','Masala Dosa','Jeera Rice','Butter Chicken','Fuji Apple','Chocolate fudge cake','Masala chai','churros']
    selected=[next(v for v in m.values() if v['food_name'].casefold()==name.casefold()) for name in required]
    assert len({r['path'] for r in selected})==len(selected)
    for row in selected:
        assert row['license'].startswith(('CC BY','CC0','Public domain'))
        asset=ROOT/'frontend/public'/row['path'].lstrip('/')
        assert hashlib.sha256(asset.read_bytes()).hexdigest()==row['sha256']

def test_source_links_persist_and_no_unrelated_automatic_matches(app,client):
    register(client)
    with app.app_context():food=unresolved_food_fixture('Unverified pizza fixture')
    response=client.get(f"/api/foods/{food['id']}/nutrition-candidates");assert response.status_code==200
    assert all(r['confirmation_required'] for r in response.json['local_candidates'])
    with app.app_context():
        row=json.loads(get_db().execute('SELECT data FROM foods WHERE id=?',(food['id'],)).fetchone()[0]);assert row['nutrition_status']=='missing'


def test_catalogue_display_fields_complete_and_estimate_provenance(app):
    with app.app_context():
        records=foods();active=[f for f in records if f['id']==f['canonical_id']]
        for food in active:
            for nutrient in ['calories','protein','carbs','fat','saturated_fat','fiber','sugar','sodium']:
                assert isinstance(food[nutrient],(int,float)) and food[nutrient]>=0,(food['name'],nutrient)
        for name in ['Mughlai Biryani','Awadhi Biryani','Mushroom Biryani','Donne Biryani']:
            food=next(f for f in active if f['name'].lower()==name.lower())
            assert food['nutrition_status']=='estimated'
            assert food['nutrition_estimate']['method']=='assumed cooked-weight recipe'
            assert abs(sum(i['grams'] for i in food['nutrition_estimate']['ingredients'])-100)<.001
            one=analyze_items([{'food_id':food['id'],'quantity':1,'unit':'serving'}])
            two=analyze_items([{'food_id':food['id'],'quantity':2,'unit':'serving'}])
            assert one['calories_complete'] and two['calories_complete']
            assert abs(two['nutrition']['calories']-one['nutrition']['calories']*2)<.03
            assert two['items'][0]['estimated_nutrients']
        chicken=next(f for f in active if f['name']=='Chicken Biryani')
        assert chicken['calories']==480 # Supplied values remain unchanged.

def test_saved_gap_repair_preserves_known_values_and_is_idempotent(app,client):
    register(client)
    with app.app_context():food=next(f for f in foods() if f['name']=='Awadhi Biryani')
    response=mutate(client,'/api/meals',{'items':[{'food_id':food['id'],'quantity':2,'unit':'serving'}]});assert response.status_code==201
    with app.app_context():
        db=get_db();mid=response.json['id'];snapshot=json.loads(db.execute('SELECT data FROM nutrition_records WHERE meal_id=?',(mid,)).fetchone()[0]);known=snapshot['items'][0]['nutrition']['protein'];snapshot['items'][0]['nutrition']['calories']=None;snapshot['nutrition']['calories']=None;db.execute('UPDATE nutrition_records SET data=? WHERE meal_id=?',(json.dumps(snapshot),mid));db.commit()
        from tools.repair_saved_nutrition import repair
        assert repair()['saved_meals_backfilled']==[mid]
        fixed=json.loads(db.execute('SELECT data FROM nutrition_records WHERE meal_id=?',(mid,)).fetchone()[0])
        assert fixed['items'][0]['nutrition']['protein']==known
        assert fixed['nutrition']['calories']>0 and fixed['calories_complete']
        assert repair()['saved_meals_backfilled']==[]
