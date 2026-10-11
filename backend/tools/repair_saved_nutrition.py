"""Backfill only absent saved-item nutrients; retain the original values and record IDs."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from database import get_db
from services.food_service import analyze_items,aggregate_nutrition,NUTRIENTS

def repair():
 db=get_db();updated=[];errors=[]
 for row in db.execute('SELECT meal_id,data FROM nutrition_records').fetchall():
  snapshot=json.loads(row['data']);items=snapshot.get('items',[]);changes=[]
  for item in items:
   missing=[n for n in NUTRIENTS if item.get('nutrition',{}).get(n) is None]
   if not missing:continue
   try:current=analyze_items([{'food_id':item['food_id'],'quantity':item['quantity'],'unit':item['unit']}])['items'][0]
   except (ValueError,KeyError) as e:errors.append({'meal_id':row['meal_id'],'food_id':item.get('food_id'),'reason':str(e)});continue
   for n in missing:
    value=current['nutrition'].get(n)
    if value is not None:
     item.setdefault('nutrition',{})[n]=value;changes.append({'food_id':item['food_id'],'nutrient':n,'added_value':value})
     if n in current.get('estimated_nutrients',[]):item.setdefault('estimated_nutrients',[]).append(n)
   if changes:item['nutrition_gap_source']=current.get('nutrition_estimate') or current.get('nutrition_source')
   item['nutrition_coverage']={n:item.get('nutrition',{}).get(n) is not None for n in NUTRIENTS}
   item['missing_nutrients']=[n for n in NUTRIENTS if item.get('nutrition',{}).get(n) is None]
  if changes:
   before=snapshot.get('nutrition',{}).copy();totals,coverage=aggregate_nutrition([i.get('nutrition',{}) for i in items])
   changed_fields={x['nutrient'] for x in changes}
   snapshot['nutrition']={**before,**{n:totals[n] for n in changed_fields}}
   snapshot['nutrition_coverage']=coverage;snapshot['calories_complete']=coverage['calories']['complete'];snapshot['missing_nutrients']=[n for n in NUTRIENTS if not coverage[n]['complete']]
   snapshot['nutrition_complete']=all(coverage[n]['complete'] for n in NUTRIENTS if n!='caffeine')
   snapshot['nutrition_gap_repair']={'method':'Added missing fields from current reference/estimated catalogue; existing item nutrient values preserved.','previous_totals':before,'added_fields':changes}
   db.execute('UPDATE nutrition_records SET data=? WHERE meal_id=?',(json.dumps(snapshot),row['meal_id']));updated.append(row['meal_id'])
 db.commit();return {'saved_meals_backfilled':updated,'errors':errors}
if __name__=='__main__':
 app=create_app()
 with app.app_context():print(json.dumps(repair(),indent=2))
