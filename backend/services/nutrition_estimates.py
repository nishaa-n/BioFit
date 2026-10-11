"""Apply explicitly labelled reference estimates without replacing measured values."""
import json,os
from pathlib import Path
from functools import lru_cache
DATA=Path(__file__).resolve().parents[2]/'data'
@lru_cache(maxsize=1)
def estimates():
 path=DATA/'nutrition_estimates.json'
 return json.loads(path.read_text()).get('foods',{}) if path.exists() else {}
def apply_estimates(records):
 if os.environ.get("BIOFIT_ESTIMATE_AUDIT")=="1":return records
 for food in records:
  estimate=estimates().get(str(food['id']))
  if not estimate:continue
  gaps=set(food.get('missing_nutrients',[]));applied=[];original=food.get('nutrition_status')
  for nutrient,value in estimate['nutrients_per_100g'].items():
   if food.get(nutrient) is None or nutrient in gaps:
    food[nutrient+'_per_100g']=value;food[nutrient]=round(value*food['grams']/100,4);applied.append(nutrient)
  if not applied:continue
  food['estimated_nutrients']=applied
  food['nutrition_estimate']={k:v for k,v in estimate.items() if k!='nutrients_per_100g'}
  food['missing_nutrients']=[n for n in food.get('missing_nutrients',[]) if food.get(n) is None]
  if original=='missing':
   food['nutrition_status']='estimated';food['nutrition_source']={'provider':'BioFit reference estimate','kind':'estimate','method':estimate['method'],'url':estimate.get('source_url'),'description':estimate.get('reference_description','Assumed cooked-weight recipe')}
  food['nutrition_verification']='contains representative estimates; not fully measured for this food'
 return records
