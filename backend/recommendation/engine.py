"""Deterministic local engines. Replace ranking without changing API contracts."""
import json, math
from datetime import datetime
from zoneinfo import ZoneInfo
from database import ROOT, get_db
from services.food_service import foods, analyze_items
EXERCISES=json.loads((ROOT/'data/exercises.json').read_text())
ACTIVITY={'Sedentary':1.2,'Lightly Active':1.375,'Moderately Active':1.55,'Very Active':1.725}

def calorie_goal(p):
    # General adult planning estimate, not a prescribed calorie deficit.
    base=10*p['weight']+6.25*p['height']-5*p['age']+({'Male':5,'Female':-161}.get(p['gender'],-78))
    return round(max(1500,min(4000,base*ACTIVITY[p['activity_level']]+{'Weight Loss':-250,'Muscle Gain':250}.get(p['fitness_goal'],0)))/50)*50

def videos(e):
    key=e['name'].lower().replace(' ','_')
    return [json.loads(r['data']) for r in get_db().execute('SELECT data FROM exercise_videos WHERE exercise_key=?',(key,))]

def recommend(p,nutrition=None,active_minutes=0,intake_basis='meal',daily_context=None,completed_ids=None):
    n=nutrition or {};calories=n.get('calories');coverage=n.get('nutrition_coverage',{})
    complete=calories is not None and n.get('calories_complete',coverage.get('calories',{}).get('complete',True))
    if p.get('exercise_limitations','').strip():return []
    max_level={'Low':0,'Moderate':1,'High':2}[p['intensity']];recovery=active_minutes>=45
    if p['activity_level']=='Sedentary' or recovery:max_level=0
    allowed=[e for e in EXERCISES if {'Low':0,'Moderate':1,'High':2}[e['intensity']]<=max_level and e.get('difficulty','Beginner')=='Beginner' and e.get('met',0)>0]
    preference=p.get('exercise_preference','Any');equipment=p.get('exercise_equipment','Any')
    if preference!='Any':allowed=[e for e in allowed if e['category']==preference or (preference=='Cardio' and e['category'] in ('Walking','Cycling','Running','Low Impact','Cardio','Swimming','Dancing'))]
    if equipment=='None':allowed=[e for e in allowed if e.get('equipment','body only')=='body only']
    daily=daily_context or {};daily_calories=daily.get('calories') if daily.get('calories_complete',True) else None;target_daily=calorie_goal(p)
    demand=(calories/target_daily if complete else 0)+(daily_calories/target_daily*.25 if daily_calories is not None else 0)
    desired_met=min(6,max(2,3+demand*4-(1 if recovery else 0)))
    protein_ratio=(n.get('protein') or 0)*4/calories if complete and calories else 0
    carb_ratio=(n.get('carbs') or 0)*4/calories if complete and calories else 0
    completed=set(completed_ids or [])
    def rank(e):
        strength=e['category']=='Strength';score=abs(e['met']-desired_met)
        if e['id'] in completed:score+=4
        if p['fitness_goal']=='Muscle Gain' and strength:score-=1.8
        elif protein_ratio>.2 and strength:score-=.6
        if carb_ratio>.6 and not strength:score-=.7
        return score,e['id']
    ordered=sorted(allowed,key=rank);chosen=[];category_counts={}
    for e in ordered:
        if category_counts.get(e['category'],0)>=2:continue
        chosen.append(e);category_counts[e['category']]=category_counts.get(e['category'],0)+1
        if len(chosen)>=12:break
    out=[]
    # Optional time planning uses meal relevance, daily intake and completed activity;
    # it does not prescribe burning off a meal or an energy-equivalent session.
    cap=15 if recovery else 20 if p['activity_level']=='Sedentary' else 40
    fraction={'Weight Loss':.25,'Muscle Gain':.18}.get(p['fitness_goal'],.2)
    planned_energy=min(250,max(30,(calories or 0)*fraction+(daily_calories or 0)*.025-active_minutes*1.2)) if complete else None
    for e in chosen:
        rate=e['met']*p['weight']/60
        exact=planned_energy/rate if planned_energy is not None else 10
        duration=max(5,min(cap,math.ceil(exact)))
        if e['category']=='Strength':duration=min(duration,15)
        reason=f"Optional movement matched to your {p['intensity'].lower()} intensity, {p['activity_level'].lower()} activity and {p['fitness_goal'].lower()} goal."
        if recovery:reason+=' Completed activity favors a shorter, gentle session.'
        if e['id'] in completed:reason+=' This activity was already logged today.'
        if not complete:reason+=' Nutrition is incomplete; this is general activity planning, independent of meal calories.'
        elif carb_ratio>.6 and e['category']!='Strength':reason+=' Steady movement fits this recorded meal composition.'
        out.append({**e,'minutes':duration,'calories':round(rate*duration,1),'calories_per_minute':round(rate,2),'target_calories':round(planned_energy,1) if planned_energy is not None else None,'uncapped_minutes':round(exact,1),'whole_meal_calories':round(calories,2) if complete and intake_basis=='meal' else None,'whole_meal_minutes':None,'weight':p['weight'],'reason':reason,'videos':videos(e),'planning_basis':'meal and user profile' if complete else 'general activity only','nutrition_complete':complete,'logged_daily_calories':daily_calories,'active_minutes':active_minutes,'assumptions':{'method':'MET × body weight (kg) × duration (hours)','met':e['met'],'weight_kg':p['weight'],'duration_minutes':duration,'met_status':e.get('met_status','MET estimate'),'approximate':True},'meal_composition':{k:n.get(k) for k in ('calories','protein','carbs','fat')}})
    return out

def hydration(p,n,minutes):
    base=p['weight']*30
    activity={'Sedentary':0,'Lightly Active':150,'Moderately Active':300,'Very Active':450}[p['activity_level']]
    additional=min(300,max(0,(n.get('sodium') or 0)-1800)*.15)+min(500,minutes*8)
    if (n.get('calories') or 0)>2500: additional+=100
    goal=round(min(4000,max(1500,base+activity+additional))/50)*50
    note='A flexible estimate based on weight, activity and logged meals. Follow thirst and your own care guidance.'
    if (n.get('caffeine') or 0)>200: note+=' You logged several caffeinated drinks; consider water for your next drink.'
    return {'goal':goal,'additional':round(additional),'note':note}

def suggestions(p,meals,variation=0):
    preference=p['diet']; excluded=[s.strip().lower() for s in (p['allergies']+','+p['restrictions']).split(',') if s.strip()]
    known={term for f in foods() for term in [f['name'].lower(),*f['allergens']]}
    unknown=[x for x in excluded if x not in known and x not in ['low sodium','low sugar','low fat']]
    if unknown: return {'plans':[],'reason':'Please review these unrecognized allergy/restriction terms before generating suggestions: '+', '.join(unknown)+'. Use specific foods or allergens such as milk, gluten, soy, egg or peanut.','target':calorie_goal(p)}
    allowed=[]
    for f in foods():
        if f.get('nutrition_status')=='missing' or f.get('dietary_status','').startswith('unverified'): continue
        if preference=='Vegan' and f['diet']!='vegan': continue
        if preference=='Vegetarian' and f['diet'] not in ['vegan','vegetarian']: continue
        if preference=='Eggetarian' and f['diet']=='non-vegetarian': continue
        terms=[f['name'].lower(),f.get('family','').lower(),*[a.lower() for a in f.get('aliases',[])],*[a.lower() for a in f['allergens']]]
        ingredients=str(f.get('ingredients','')).lower()
        if any(x in terms or x in ingredients.split(',') for x in excluded): continue
        if 'low sodium' in excluded and (f.get('sodium') is None or f['sodium']>300): continue
        if 'low sugar' in excluded and (f.get('sugar') is None or f['sugar']>10): continue
        if 'low fat' in excluded and (f.get('fat') is None or f['fat']>10): continue
        allowed.append(f)
    from recommendation.meal_plans import practical_plans
    return practical_plans(p,meals,allowed,calorie_goal(p),variation)
