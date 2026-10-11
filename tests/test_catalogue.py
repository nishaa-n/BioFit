import io,json,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
from test_app import app,client,register,mutate
from database import ROOT,get_db,init_db
from services.food_service import foods,analyze_items
from services.catalogue_service import hierarchy
from tools.import_usda import apply_source

def test_all_delivered_food_ids_survive_migration(app):
    expected=json.loads((ROOT/'tests/fixtures/legacy-food-ids.json').read_text())
    with app.app_context():
        actual={str(f['id']):f['name'] for f in foods()}
        assert all(actual.get(key)==name for key,name in expected.items())
        before=get_db().execute('SELECT COUNT(*) FROM foods').fetchone()[0]
        init_db();init_db()
        assert get_db().execute('SELECT COUNT(*) FROM foods').fetchone()[0]==before

def test_hierarchy_records_have_explicit_consistent_parents(app):
    with app.app_context():
        records=foods();h=hierarchy(records);parents={(m['id'],m['category_id']):m for m in h['main_foods']};categories={c['id'] for c in h['categories']}
        assert len({f['variety_id'] for f in records})==len(records)
        for f in records:
            if f['id']!=f.get('canonical_id',f['id']):continue
            assert f['category_id'] in categories
            assert (f['main_food_id'],f['category_id']) in parents
            assert parents[(f['main_food_id'],f['category_id'])]['name']==f['family']
        fruit=[f for f in records if f['category']=='Fruits']
        assert not {'Fruit','Citrus'} & {f['family'] for f in fruit}
        for name,family in [('Cavendish Banana','Banana'),('Fuji Apple','Apple'),('Masala Dosa','Dosa'),('Rava Idli','Idli')]:
            assert next(f for f in records if f['name']==name)['family']==family

def test_every_image_is_local_licensed_decodable_and_correctly_assigned(client):
    manifest=json.loads((ROOT/'data/food_images.json').read_text())
    records={f['id']:f for f in json.loads((ROOT/'data/catalogue.json').read_text())}
    for key,image in manifest['foods'].items():
        assert records[int(key)]['name']==image['food_name']
        assert image['license'].startswith(('CC BY','Public domain','CC0'))
        path=ROOT/'frontend/public'/image['path'].lstrip('/')
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest()==image['sha256']
        with Image.open(path) as photo:photo.verify()
        response=client.get(image['path'])
        assert response.status_code==200 and response.content_type.startswith('image/')
        assert 'max-age' in response.headers['Cache-Control']
    assert client.get('/food-images/missing.jpg').status_code==404
    response=client.get('/food-images/placeholder.svg')
    assert response.status_code==200 and b'Photo unavailable' in response.data

def test_verified_nutrition_is_not_inherited_by_unsupported_cultivars(app):
    with app.app_context():
        catalog=foods();banana=next(f for f in catalog if f['name']=='Banana');cavendish=next(f for f in catalog if f['name']=='Cavendish Banana')
        assert banana['nutrition_status']=='verified' and banana['nutrition_source']['fdc_id']==173944
        assert cavendish['nutrition_status']=='estimated'
        result=analyze_items([{'food_id':banana['id'],'quantity':100,'unit':'g'}])
        assert result['nutrition']['calories']==89
        assert result['items'][0]['nutrition_source']['provider']=='USDA FoodData Central'
        assert result['items'][0]['image']==banana['image']

def test_usda_import_rejects_a_mismatched_record(app):
    source=json.loads((ROOT/'data/sources/usda-fruits.json').read_text())[0]
    with app.app_context():
        food=next(f for f in foods() if f['name']=='Banana')
        try:apply_source(food,source,'Wrong preparation');assert False
        except ValueError:pass

def test_existing_users_and_saved_nutrition_survive_catalogue_update(app,client):
    register(client);catalog=client.get('/api/foods').json
    # The API returns the existing list; identify by immutable food ID.
    if isinstance(catalog,dict):catalog=catalog.get('foods',[])
    banana=next(f for f in catalog if f['name']=='Banana')
    analyzed=mutate(client,'/api/food/analyze',{'items':[{'food_id':banana['id'],'quantity':100,'unit':'g'}]}).json
    saved=mutate(client,'/api/meals',{'items':analyzed['items'],'meal_type':'Snack'}).json
    before=client.get('/api/meals/'+str(saved['id'])).json
    with app.app_context():
        db=get_db();count=db.execute('SELECT COUNT(*) FROM users').fetchone()[0];init_db();db.commit()
        assert db.execute('SELECT COUNT(*) FROM users').fetchone()[0]==count
    after=client.get('/api/meals/'+str(saved['id'])).json
    assert before==after

def test_unavailable_vision_never_uses_colour_or_filename_guesses(client):
    register(client)
    image=Image.new('RGB',(320,240),'red');raw=io.BytesIO();image.save(raw,'PNG');content=raw.getvalue()
    token=client.get('/api/session').json['csrf'];before=client.get('/api/analytics').json['meals']
    for name in ('masala_dosa_banana.png','irrelevant_filename.png'):
        response=client.post('/api/food/upload',data={'image':(io.BytesIO(content),name)},headers={'X-CSRF-Token':token})
        assert response.status_code==503 and 'detected' not in response.json
    assert client.get('/api/analytics').json['meals']==before
