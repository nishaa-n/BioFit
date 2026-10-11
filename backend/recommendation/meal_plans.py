"""Practical, portioned meal combinations; ranked against today's saved intake."""
from datetime import date,timedelta
from services.intake_service import daily_intake
from services.food_service import analyze_items

# Explicit combinations prevent arbitrary database products from becoming meals.
# Grams are cooked/as-described weights from the selected catalogue record.
RECIPES={
 'Breakfast':[
 ('Idli with sambar and fruit',[(1,120),(5,200),(26,130)],'Warm the idli and sambar. Serve the orange separately.'),
 ('Oatmeal, milk and banana',[(30,234),(27,180),(24,100)],'Serve cooked oatmeal with milk and sliced banana.'),
 ('Vegetable upma with dal',[(18,180),(10,150),(25,100)],'Serve warm upma with a small bowl of dal and fresh apple.'),
 ('Egg, chapati and fruit',[(14,100),(7,80),(26,130)],'Serve cooked eggs with chapatis and an orange.')],
 'Lunch':[
 ('Dal, rice and vegetables',[(10,200),(6,158),(16,180),(23,100)],'Serve one bowl of dal with cooked rice, vegetable curry and fresh salad.'),
 ('Chicken, chapati and vegetables',[(13,150),(7,80),(16,180),(23,100)],'Serve cooked chicken with chapatis, vegetable curry and salad.'),
 ('Rajma rice bowl',[(21,200),(6,158),(16,150),(23,100)],'Serve warm rajma over cooked rice, with vegetables and salad.'),
 ('Tofu and quinoa bowl',[(31,150),(34,185),(16,180)],'Serve cooked tofu with quinoa and warm vegetables.')],
 'Snack':[
 ('Apple and curd',[(25,180),(11,150)],'Serve fresh apple with a small bowl of plain curd.'),
 ('Banana and milk',[(24,100),(27,180)],'Have a small banana and a glass of milk.'),
 ('Orange and chickpeas',[(26,130),(22,80)],'Serve an orange with a small portion of cooked chickpeas.'),
 ('Chickpea salad and fruit',[(22,80),(23,100),(26,130)],'Combine cooked chickpeas with the salad; have the orange alongside.')],
 'Dinner':[
 ('Chapati, dal and vegetables',[(7,80),(10,200),(16,180),(23,100)],'Serve chapatis with dal, vegetable curry and salad.'),
 ('Fish, rice and vegetables',[(15,150),(6,158),(16,180),(23,100)],'Serve cooked fish with rice, vegetable curry and salad.'),
 ('Tofu, chapati and vegetables',[(31,150),(7,80),(16,180)],'Serve cooked tofu with chapatis and vegetable curry.'),
 ('Paneer, chapati and vegetables',[(9,100),(7,80),(16,180)],'Serve warmed paneer with chapatis and vegetable curry.')]
}

def practical_plans(p,meals,allowed,target,variation=0):
 daily=daily_intake(meals,p);n=daily['nutrition'];consumed=n.get('calories');complete=daily['calories_complete']
 remaining=round(target-(consumed or 0),2) if complete else None
 completed={m.get('meal_type') for m in daily['meals']};slots=[('Breakfast',.25),('Lunch',.35),('Snack',.1),('Dinner',.3)]
 next_slots=[s for s,_ in slots if s not in completed]
 tomorrow=not next_slots or (remaining is not None and remaining<=0)
 plan_date=(date.fromisoformat(daily['date'])+timedelta(days=1)).isoformat() if tomorrow else daily['date']
 protein_goal=round(target*(.25 if p['fitness_goal']=='Muscle Gain' else .20)/4)
 fiber_goal=round(target*14/1000)
 deficit={k:max(0,goal-(n.get(k) or 0)) if daily['nutrition_coverage'][k]['complete'] else None for k,goal in [('protein',protein_goal),('fiber',fiber_goal)]}
 lookup={f['id']:f for f in allowed};plans=[];used_proteins=set();fraction_left=sum(f for s,f in slots if s in next_slots) or 1
 for slot,fraction in slots:
  future=tomorrow or slot in completed
  raw=target*fraction if future or remaining is None else remaining*fraction/fraction_left
  # Offer normal portions rather than skipped meals when the estimate is exceeded.
  budget=max(150 if slot=='Snack' else 350,min(300 if slot=='Snack' else 800,raw))
  candidates=[]
  for title,parts,instruction in RECIPES[slot]:
   if not all(fid in lookup for fid,g in parts):continue
   base=analyze_items([{'food_id':fid,'quantity':g,'unit':'g'} for fid,g in parts])
   # Round to practical 10-g steps, within normal portion ranges.
   scale=max(.75,min(1.35,budget/base['nutrition']['calories']))
   items=[{'food_id':fid,'quantity':max(10,round(g*scale/10)*10),'unit':'g'} for fid,g in parts]
   meal=analyze_items(items);mn=meal['nutrition'];score=abs(mn['calories']-budget)/budget
   if not tomorrow and deficit['protein'] and deficit['protein']>protein_goal*.25:score-=min(mn['protein']/30,1)*.5
   if not tomorrow and deficit['fiber'] and deficit['fiber']>fiber_goal*.25:score-=min(mn['fiber']/10,1)*.4
   if not tomorrow and n.get('sodium',0)>target:score+=mn['sodium']/1000*.3
   recent={x['food_id'] for m in daily['meals'] for x in m.get('items',[]) if 'food_id' in x};score+=sum(fid in recent for fid,g in parts)*.05
   score+=sum(fid in used_proteins for fid,g in parts)*.3
   candidates.append((score,title,instruction,meal))
  if not candidates:continue
  ordered=sorted(candidates,key=lambda c:(c[0],c[1]))
  _,title,instruction,meal=ordered[variation%len(ordered)];mn=meal['nutrition']
  used_proteins.update(x['food_id'] for x in meal['items'] if x['food_id'] in {9,10,13,14,15,21,22,31})
  why=[]
  if not future and deficit['protein'] and deficit['protein']>protein_goal*.25:why.append(f"Adds {mn['protein']:g} g protein toward your remaining planning estimate ({deficit['protein']:g} g).")
  if not future and deficit['fiber'] and deficit['fiber']>fiber_goal*.25:why.append(f"Adds {mn['fiber']:g} g fiber from this combination.")
  why.append(f"Portioned at {mn['calories']:g} kcal for your {p['diet'].lower()} preference.")
  plans.append({'slot':slot,**meal,'title':title,'instructions':instruction,'explanation':' '.join(why),'budget':round(budget),'for_next_meal':not future,'plan_date':(date.fromisoformat(daily['date'])+timedelta(days=1)).isoformat() if future else daily['date'],'available_alternatives':len(candidates),'timing':'Tomorrow' if future else 'Today','comparison':None,'logged_meal':[]})
 plans.sort(key=lambda x:(not x['for_next_meal'],[s for s,_ in slots].index(x['slot'])))
 reason=f"Based on saved intake for {daily['date']}, your dietary preferences and your estimated daily target. "
 if tomorrow:reason+='These are balanced ideas for tomorrow; exceeding a planning estimate does not require skipping meals.'
 elif not complete:reason+='Some logged calories are missing, so portions use your usual target rather than an exact remaining allowance.'
 elif not daily['meals']:reason+='No meals logged today yet; portions follow your usual daily plan.'
 else:reason+='Upcoming meals prioritize nutrients still missing from your daily plan.'
 return {'plans':plans,'variation':variation,'target':target,'logged_calories':consumed,'remaining_calories':remaining,'intake_complete':complete,'missing_nutrients':daily['missing_nutrients'],'nutrition_coverage':daily['nutrition_coverage'],'date':daily['date'],'plan_date':plan_date,'next_meal':plans[0]['slot'] if plans else None,'reason':reason,'nutrient_targets':{'protein':protein_goal,'fiber':fiber_goal},'remaining_nutrients':deficit,'target_note':'General meal-planning estimates, adjustable portions; not a clinical prescription.','source':'https://www.myplate.gov/eathealthy/budget/budget-weekly-meals'}
