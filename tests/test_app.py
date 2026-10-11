import io, sys, json, sqlite3
from pathlib import Path
import pytest
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app import create_app

@pytest.fixture
def app(tmp_path,monkeypatch):
    monkeypatch.setenv('BIOFIT_OLLAMA_URL','http://127.0.0.1:1')
    return create_app({'TESTING':True,'DATABASE':str(tmp_path/'test.sqlite'),'SECRET_KEY':'test-only-key'})
@pytest.fixture
def client(app): return app.test_client()
def mutate(c,path,data=None,method='POST'):
    token=c.get('/api/session').json['csrf']
    return c.open(path,method=method,json=data or {},headers={'X-CSRF-Token':token})
def register(c,email='a@example.com'):
    r=mutate(c,'/api/register',{'name':'Alex','email':email,'password':'good-password-123','confirm_password':'good-password-123'})
    assert r.status_code==201,r.json
    assert r.json['user']['email']==email
    assert c.get('/api/profile').status_code==200
    return r.json['user']

def test_required_workflow_and_sql_persistence(app,client):
    register(client)
    assert mutate(client,'/api/profile',{'name':'Alex','weight':60,'height':165,'age':24,'diet':'Vegetarian','activity_level':'Moderately Active','intensity':'High'},'PUT').status_code==200
    analyzed=mutate(client,'/api/food/analyze',{'text':'2 idlis with sambar'})
    assert analyzed.status_code==200,analyzed.json
    a=analyzed.json
    assert [i['name'] for i in a['items']]==['Idli','Sambar']
    assert a['nutrition']['calories']==242.4 # USDA Idli: 128 kcal/100g × 2×40g, plus the retained 140 kcal Sambar estimate.
    assert a['nutrition']['protein']==round(sum(i['nutrition']['protein'] for i in a['items']),2)
    for e in a['recommendations']:
        assert e['calories']==round(e['met']*60*e['minutes']/60,1)
        assert 'reason' in e and 'videos' in e
    saved=mutate(client,'/api/meals',{'items':a['items'],'meal_type':'Breakfast'})
    assert saved.status_code==201
    mid=saved.json['id']
    db=sqlite3.connect(app.config['DATABASE'])
    assert db.execute('SELECT COUNT(*) FROM meals WHERE id=?',(mid,)).fetchone()[0]==1
    assert db.execute('SELECT COUNT(*) FROM meal_items WHERE meal_id=?',(mid,)).fetchone()[0]==2
    assert 'good-password' not in db.execute('SELECT password_hash FROM users').fetchone()[0]
    db.close()
    assert mutate(client,'/api/water',{'amount':500}).json['total']==500
    assert mutate(client,'/api/exercise-records',{'exercise_id':1,'minutes':20}).status_code==201
    o=client.get('/api/analytics').json
    assert o['today']['calories']==242.4 and o['today']['water']==500 and o['today']['minutes']==20
    assert client.get('/api/meals').json[0]['id']==mid
    assert client.get(f'/api/meals/{mid}').json['nutrition']['calories']==242.4
    assert client.get(f'/api/nutrition/{mid}').json['nutrition']['calories']==242.4
    assert len(client.get('/api/suggestions').json['plans'])==4
    assert client.get('/api/environmental-impact').json['today']==.3
    assert client.get('/api/exercises/1/videos').json[0]['video_id']
    assert client.get('/api/analytics').json==o
    # New application instance uses the same persistent database.
    other=create_app({'TESTING':True,'DATABASE':app.config['DATABASE'],'SECRET_KEY':'test-only-key'}).test_client()
    assert mutate(other,'/api/login',{'email':'a@example.com','password':'good-password-123'}).status_code==200
    assert other.get('/api/analytics').json['today']['calories']==242.4

def test_isolation_and_cascades(app,client):
    register(client); a=mutate(client,'/api/food/analyze',{'text':'1 egg'}).json
    mid=mutate(client,'/api/meals',{'items':a['items']}).json['id']
    mutate(client,'/api/water',{'amount':500}); wid=client.get('/api/water').json['logs'][0]['id']
    other=app.test_client();register(other,'b@example.com')
    for endpoint in [f'/api/meals/{mid}',f'/api/nutrition/{mid}']: assert other.get(endpoint).status_code==404
    assert mutate(other,f'/api/meals/{mid}',method='DELETE').status_code==404
    assert mutate(other,f'/api/water/{wid}',method='DELETE').status_code==404
    assert other.get('/api/analytics').json['today']['calories']==0
    assert mutate(client,f'/api/meals/{mid}',method='DELETE').status_code==200
    db=sqlite3.connect(app.config['DATABASE'])
    for table in ['meal_items','nutrition_records','environmental_records','recommendations']: assert db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]==0
    db.close()

@pytest.mark.parametrize('text',['','mysteryfood','2 idlis with pizza','-2 idlis','0 idli','999 idlis','2 cups idli','2 idlis with 0 sambar'])
def test_bad_text(client,text):
    register(client); assert mutate(client,'/api/food/analyze',{'text':text}).status_code==400

def test_portions_and_longest_match(client):
    register(client)
    assert mutate(client,'/api/food/analyze',{'text':'200 g paneer'}).json['nutrition']['calories']==530
    assert mutate(client,'/api/food/analyze',{'text':'1 masala dosa'}).json['items'][0]['name']=='Masala Dosa'
    assert mutate(client,'/api/food/analyze',{'text':'2 chapatis and 1 cup dal'}).json['nutrition']['calories']==556.0
    for q in [-1,0,True,'NaN',1e10]: assert mutate(client,'/api/food/analyze',{'items':[{'food_id':1,'quantity':q}]}).status_code==400

def test_security_sessions_settings(client):
    assert client.get('/api/profile').status_code==401
    assert client.post('/api/register',json={}).status_code==403
    register(client)
    assert mutate(client,'/api/reset-password').status_code==405
    assert mutate(client,'/api/logout').status_code==200
    assert client.get('/api/profile').status_code==401
    assert mutate(client,'/api/login',{'email':'a@example.com','password':'wrong-password'}).status_code==401
    assert mutate(client,'/api/login',{'email':'a@example.com','password':'good-password-123'}).status_code==200
    assert mutate(client,'/api/settings',{'theme':'dark','units':'Imperial','notifications':False},'PUT').json['theme']=='dark'
    assert client.get('/api/notifications').json==[]
    assert 'password' not in json.dumps(client.get('/api/export').json)

def test_images_and_allergies(client):
    register(client); token=client.get('/api/session').json['csrf']
    headers={'X-CSRF-Token':token}
    assert client.post('/api/food/upload',data={'image':(io.BytesIO(b'invalid'),'test.png')},headers=headers).status_code==400
    raw=io.BytesIO();Image.new('RGB',(20,20),'red').save(raw,'PNG');raw.seek(0)
    response=client.post('/api/food/upload',data={'image':(raw,'test.png')},headers=headers)
    assert response.status_code==503 and 'Ollama' in response.json['error']
    mutate(client,'/api/profile',{'diet':'Vegan','allergies':'soy, peanut','restrictions':'gluten'},'PUT')
    plans=client.get('/api/suggestions').json['plans']
    excluded=['Tofu','Poha','Chapati','Curd','Paneer','Chicken','Egg','Milk']
    assert all(i['name'] not in excluded for p in plans for i in p['items'])
    mutate(client,'/api/profile',{'allergies':'unknown allergen'},'PUT')
    assert client.get('/api/suggestions').json['plans']==[]

def test_unknown_routes_and_invalid_data(client):
    register(client)
    assert client.get('/api/exercises/999').status_code==404
    assert client.get('/api/missing').status_code==404
    assert mutate(client,'/api/profile',{'weight':-5},'PUT').status_code==400
    assert mutate(client,'/api/profile',{'timezone':'bad'},'PUT').status_code==400
    assert mutate(client,'/api/water',{'amount':'NaN'}).status_code==400
    assert mutate(client,'/api/meals',{'items':[]}).status_code==400


def unresolved_food_fixture(name='Unverified recipe fixture'):
    """Simulate a genuinely unsourced custom entry after managed catalogue seeding."""
    from database import get_db
    from services.food_service import foods,NUTRIENTS
    food=next(f for f in foods() if f.get('estimated_nutrients'))
    food={**food,'name':name,'aliases':[],'nutrition_status':'missing','missing_nutrients':list(NUTRIENTS),'estimated_nutrients':[]}
    for key in NUTRIENTS:food[key]=None;food[key+'_per_100g']=None
    db=get_db();db.execute('UPDATE foods SET data=? WHERE id=?',(json.dumps(food),food['id']));db.commit()
    return food
