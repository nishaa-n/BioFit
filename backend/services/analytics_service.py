import json
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from database import get_db
from services.food_service import NUTRIENTS
from services.intake_service import daily_intake,intake,local_date
from recommendation.engine import calorie_goal,hydration

def now(p):return datetime.now(ZoneInfo(p.get('timezone','Asia/Kolkata'))).isoformat(timespec='seconds')
def day(p):return now(p)[:10]
def meal_rows(uid):
    rows=get_db().execute('SELECT m.*,n.data,e.co2e FROM meals m JOIN nutrition_records n ON n.meal_id=m.id LEFT JOIN environmental_records e ON e.meal_id=m.id WHERE user_id=? ORDER BY created_at DESC,id DESC',(uid,)).fetchall()
    result=[]
    for row in rows:
        meal=dict(row);meal.update(json.loads(meal.pop('data')));result.append(meal)
    return result

def overview(uid,p):
    db=get_db();today=day(p);all_meals=meal_rows(uid);tz=p.get('timezone','Asia/Kolkata')
    water=[dict(r) for r in db.execute('SELECT * FROM water_logs WHERE user_id=? ORDER BY created_at DESC,id DESC',(uid,))]
    workouts=[dict(r) for r in db.execute('SELECT * FROM exercise_records WHERE user_id=? ORDER BY created_at DESC,id DESC',(uid,))]
    days=[]
    for ago in range(29,-1,-1):
        date=(datetime.fromisoformat(today)-timedelta(days=ago)).date().isoformat();recorded=daily_intake(all_meals,p,date)
        activities=[e for e in workouts if local_date(e['created_at'],tz)==date]
        impacts=[m['co2e'] for m in recorded['meals'] if m.get('co2e') is not None]
        missing_impact=any(m.get('environmental_missing',m.get('co2e') is None) for m in recorded['meals'])
        days.append({'date':date,'label':datetime.fromisoformat(date).strftime('%a'),**recorded['nutrition'],'nutrition_coverage':recorded['nutrition_coverage'],'missing_nutrients':recorded['missing_nutrients'],'calories_complete':recorded['calories_complete'],'nutrition_complete':recorded['nutrition_complete'],'meals':recorded['meal_count'],'water':sum(w['amount'] for w in water if local_date(w['created_at'],tz)==date),'minutes':sum(e['minutes'] for e in activities),'burned':round(sum(e['calories'] for e in activities),1),'workouts':len(activities),'co2e':round(sum(impacts),3) if impacts else (0 if not recorded['meals'] else None),'environmental_missing':missing_impact})
    current=days[-1];goal=calorie_goal(p);h=hydration(p,current,current['minutes']);frequent={}
    for meal in all_meals:
        for item in meal['items']:frequent[item['name']]=frequent.get(item['name'],0)+1
    patterns=[];complete=[m for m in all_meals if intake([m])['nutrition_complete']]
    if len(complete)>=3:
        avg={k:sum(m['nutrition'][k] for m in complete)/len(complete) for k in ('calories','protein','carbs','fat','fiber')}
        if avg['carbs']*4>avg['calories']*.6:patterns.append('Carbohydrate-rich meals appear often in your complete nutrition logs.')
        if avg['protein']<15:patterns.append('Complete logged meals average less than 15 g protein. Consider adding a protein source.')
        if avg['fiber']<5:patterns.append('Complete logged meals tend to contain less than 5 g fiber.')
    if not patterns:patterns=['Log meals consistently to reveal potential dietary patterns. Missing nutrients and missing logs are not complete intake.']
    keys=['calories','protein','carbs','fat','water','minutes','burned','co2e','workouts']
    def sum_days(records,key):
        values=[d[key] for d in records if d.get(key) is not None]
        return round(sum(values),2) if values else None
    totals={k:sum_days(days,k) for k in keys};logged=sum(d['meals']>0 for d in days)
    return {'today':current,'days':days,'weekly':{k:sum_days(days[-7:],k) for k in keys},'monthly':totals,'period_coverage':{k:all(d.get('nutrition_coverage',{}).get(k,{'complete':True})['complete'] for d in days) for k in NUTRIENTS},'averages':{k:round(totals[k]/max(logged,1),1) if totals[k] is not None else None for k in ('calories','protein','carbs','fat')},'logged_days':logged,'calorie_goal':goal,'hydration':h,'weekly_progress':round(sum(d['meals']>0 for d in days[-7:])/7*100),'patterns':patterns,'frequent_foods':sorted([{'name':k,'count':v} for k,v in frequent.items()],key=lambda x:-x['count'])[:8],'meals':all_meals,'water_logs':water,'exercise_records':workouts}
