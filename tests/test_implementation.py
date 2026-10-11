import json
from test_app import app,client,register,mutate
from database import get_db,ROOT,init_db

def test_indexed_global_search_pagination_and_state(client):
    register(client)
    first=client.get('/api/foods?page_size=12').json
    second=client.get('/api/foods?page_size=12&page=2').json
    assert first['total']>8000 and len(first['foods'])==12
    assert not {f['id'] for f in first['foods']} & {f['id'] for f in second['foods']}
    rice=client.get('/api/foods?q=rice%20raw&page_size=60').json
    assert rice['foods'] and all('raw' in f['name'].lower() for f in rice['foods'])
    cooked=client.get('/api/foods?q=rice%20cooked&page_size=60').json
    assert cooked['foods'] and all('cooked' in (f['name']+' '+f['category']+' '+f.get('preparation_state','')+' '+str(f.get('ingredients',[]))+' '+' '.join(f.get('aliases',[]))).lower() for f in cooked['foods'])
    f=first['foods'][0]
    family=client.get('/api/foods?main_food_id='+f['main_food_id']).json
    assert all(x['main_food_id']==f['main_food_id'] for x in family['foods'])
    assert client.get('/api/foods?page=invalid').status_code==400
    assert client.get('/api/foods?q=%22%20OR%20*').status_code==200

def test_today_intake_changes_meal_suggestions_and_removal_restores(client):
    register(client)
    before=client.get('/api/suggestions').json
    meal=mutate(client,'/api/meals',{'items':[{'food_id':1022,'quantity':2,'unit':'serving'}],'meal_type':'Breakfast'}).json
    after=client.get('/api/suggestions').json
    assert after['logged_calories']>before['logged_calories']
    assert after['remaining_calories']<before['remaining_calories']
    assert all(not p['logged_meal'] for p in after['plans'])
    assert all(p['explanation'] for p in after['plans'])
    assert all(p['comparison'] is None for p in after['plans'] if p['slot']!='Breakfast')
    assert all(p['comparison'] is None and p['timing']=='Tomorrow' for p in after['plans'] if p['slot']=='Breakfast')
    assert after['next_meal']=='Lunch'
    mutate(client,'/api/meals/'+str(meal['id']),method='DELETE')
    assert client.get('/api/suggestions').json==before

def test_exercise_library_images_and_detailed_instructions(client):
    register(client)
    exercises=client.get('/api/exercises').json
    assert len(exercises)>850
    imported=[e for e in exercises if e.get('source_id')]
    assert all(e['instructions'] and e['equipment'] and e['difficulty'] and e['image'] for e in imported)
    assert client.get(imported[0]['image']).status_code==200
    assert client.get('/exercise-images/not-real.jpg').status_code==404

def test_profile_exercise_preferences_and_limitations(client):
    register(client)
    mutate(client,'/api/profile',{'exercise_preference':'Strength','activity_level':'Moderately Active','fitness_goal':'Muscle Gain'},'PUT')
    result=client.get('/api/exercises/recommendations').json
    assert result and all(e['category']=='Strength' for e in result)
    mutate(client,'/api/profile',{'exercise_limitations':'Recovering from an injury'},'PUT')
    assert client.get('/api/exercises/recommendations').json==[]
    assert client.get('/api/exercises').json

def test_hierarchy_alias_and_source_image_serving(client):
    register(client)
    a=client.get('/api/foods/hierarchy');b=client.get('/api/food/hierarchy')
    assert a.status_code==200 and a.json==b.json
    food=client.get('/api/foods?q=chicken%20biryani').json['foods'][0]
    assert food['image'] and client.get(food['image']).status_code==200

def test_external_missing_credentials_and_invalid_barcodes(client,monkeypatch):
    register(client);monkeypatch.delenv('USDA_API_KEY',raising=False)
    result=client.get('/api/foods/external?q=rice').json
    assert not result['available'] and 'bundled' in result['message']
    assert client.get('/api/foods/barcode/not-a-code').status_code==400

def test_external_cache_and_product_import_stable_ids(app,client,monkeypatch):
    from services import external_foods
    register(client)
    mock={'status':1,'product':{'product_name':'Test oats','ingredients_text':'Oats','allergens_tags':['en:gluten'],'nutriments':{'energy-kcal_100g':380,'proteins_100g':13,'carbohydrates_100g':67,'fat_100g':7,'sodium_100g':.01}}}
    monkeypatch.setattr(external_foods,'fetch_json',lambda *args:(mock,False))
    a=mutate(client,'/api/foods/barcode/12345678').json
    b=mutate(client,'/api/foods/barcode/12345678').json
    assert a['id']==b['id'] and a['sodium']==10
    assert client.get('/api/foods?q=12345678').json['total']==1
    result=mutate(client,'/api/meals',{'items':[{'food_id':a['id'],'quantity':1,'unit':'serving'}]}).json
    assert result['id']
    with app.app_context():init_db()
    assert client.get('/api/foods?q=12345678').json['total']==1

def test_meal_and_daily_calories_are_distinct_and_met_updates(client):
    register(client)
    mutate(client,'/api/meals',{'items':[{'food_id':1,'quantity':2,'unit':'serving'}]})
    a=mutate(client,'/api/food/analyze',{'items':[{'food_id':1022,'quantity':1,'unit':'serving'}]}).json
    b=mutate(client,'/api/food/analyze',{'items':[{'food_id':1,'quantity':1,'unit':'serving'}]}).json
    assert a['intake_context']['logged_daily_calories']==102.4
    assert a['intake_context']['meal_calories']!=116
    assert a['recommendations'][0]['target_calories']>b['recommendations'][0]['target_calories']
