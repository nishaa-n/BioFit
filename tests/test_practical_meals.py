from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from test_app import app,client,register,mutate
from database import get_db

def test_practical_portions_and_today_accounting(client):
 register(client)
 empty=client.get('/api/suggestions').json
 assert len(empty['plans'])==4 and empty['logged_calories']==0
 assert all(p['instructions'] and p['title'] and all(i['unit']=='g' and i['quantity']>0 for i in p['items']) for p in empty['plans'])
 mutate(client,'/api/meals',{'items':[{'food_id':13,'quantity':250,'unit':'g'},{'food_id':6,'quantity':350,'unit':'g'}],'meal_type':'Lunch'})
 after=client.get('/api/suggestions').json
 assert after['remaining_calories']<empty['remaining_calories']
 assert after['remaining_nutrients']['protein']<empty['remaining_nutrients']['protein']
 assert next(x for x in after['plans'] if x['slot']=='Lunch')['timing']=='Tomorrow'
 assert all(x['plan_date']==after['date'] for x in after['plans'] if x['for_next_meal'])
 for plan in after['plans']:
  result=mutate(client,'/api/food/analyze',{'items':[{'food_id':x['food_id'],'quantity':x['quantity'],'unit':x['unit']} for x in plan['items']]})
  assert result.json['nutrition']==plan['nutrition']

def test_practical_vegan_and_over_target(client):
 register(client)
 mutate(client,'/api/profile',{'diet':'Vegan','allergies':'soy','restrictions':'gluten'},'PUT')
 result=client.get('/api/suggestions').json
 assert result['plans']
 assert all(x['food_id'] not in [7,9,11,13,14,15,27,31] for p in result['plans'] for x in p['items'])
 assert mutate(client,'/api/meals',{'items':[{'food_id':6,'quantity':2000,'unit':'g'}],'meal_type':'Lunch'}).status_code==201
 result=client.get('/api/suggestions').json
 assert result['remaining_calories']<0
 assert all(p['timing']=='Tomorrow' and p['nutrition']['calories']>100 for p in result['plans'])
 assert 'skipping' in result['reason']

def test_refresh_variations_change_meals_and_preserve_intake_filters(client):
 register(client)
 mutate(client,'/api/profile',{'diet':'Vegan','allergies':'soy','restrictions':'gluten'},'PUT')
 first=client.get('/api/suggestions').json
 next_set=client.get('/api/suggestions?variation=1').json
 assert first['variation']==0 and next_set['variation']==1
 assert first['logged_calories']==next_set['logged_calories']
 assert first['remaining_calories']==next_set['remaining_calories']
 assert [p['title'] for p in first['plans']]!=[p['title'] for p in next_set['plans']]
 assert all(i['food_id'] not in [7,9,11,13,14,15,27,31] for p in next_set['plans'] for i in p['items'])
 assert client.get('/api/suggestions?variation=-1').status_code==400
 assert client.get('/api/suggestions?variation=invalid').status_code==400

def test_two_hour_water_reminder_claim_reset_and_disable(app,client):
 import time
 register(client)
 initial=client.get('/api/water/reminder').json
 assert initial['enabled'] and not initial['due'] and initial['interval_minutes']==120
 assert 7190<initial['next_due']-time.time()<=7200
 with app.app_context():
  db=get_db()
  with db:db.execute('UPDATE water_reminders SET next_due=?',(time.time()-1,))
 assert client.get('/api/water/reminder').json['due']
 assert mutate(client,'/api/water/reminder').json['reminded']
 assert not mutate(client,'/api/water/reminder').json['reminded']
 assert mutate(client,'/api/water',{'amount':250}).status_code==200
 assert not client.get('/api/water/reminder').json['due']
 mutate(client,'/api/settings',{'water_reminders':False},'PUT')
 assert not client.get('/api/water/reminder').json['enabled']
 assert mutate(client,'/api/settings',{'water_reminders':'false'},'PUT').status_code==400
