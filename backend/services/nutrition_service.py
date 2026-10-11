"""Exact composition links, explicit candidate confirmation, and server-only provider fallback."""
import json,os,urllib.parse
from functools import lru_cache
from difflib import SequenceMatcher
from pathlib import Path
from services.canonical_catalogue import normalize
NUTRIENTS=('calories','protein','carbs','fat','saturated_fat','fiber','sugar','sodium','caffeine')
DATA=Path(__file__).resolve().parents[2]/'data'
@lru_cache(maxsize=1)
def references():return json.loads((DATA/'nutrition_reference.json').read_text())
@lru_cache(maxsize=1)
def index():
    result={}
    for r in references():
        result.setdefault(normalize(r['description']),[]).append(r)
        # Official comma-separated descriptors may be reordered, but not omitted.
        result.setdefault(' '.join(sorted(normalize(r['description']).split())),[]).append(r)
    return result

def exact_reference(food):
    names=[food.get('canonical_name',food['name']),food['name']]
    names.extend(a for a in food.get('aliases',[]) if len(normalize(a).split())>=2)
    candidates={}
    for name in names:
        key=normalize(name)
        for value in (key,' '.join(sorted(key.split()))):
            for r in index().get(value,[]):candidates[r['fdc_id']]=r
    # Different source recipes are candidates for review, never a fuzzy automatic match.
    if len(candidates)==1:return next(iter(candidates.values()))
    if candidates:
        descriptions={normalize(r['description']) for r in candidates.values()}
        if len(descriptions)==1:return max(candidates.values(),key=lambda r:r['fdc_id'])
    return None

def apply_reference(food,reference,method='exact-name match'):
    food.pop('estimated_nutrients',None);food.pop('nutrition_estimate',None)
    values=reference['nutrients_per_100g'];grams=food['grams']
    for n in NUTRIENTS:
        value=values.get(n);food[n+'_per_100g']=value;food[n]=round(value*grams/100,4) if value is not None else None
    food['missing_nutrients']=[n for n in NUTRIENTS if values.get(n) is None]
    food['nutrition_status']='verified';food['nutrition_source']={**reference['source'],'matching_method':method,'reference_recipe':True}
    food['nutrition_source_fdc_id']=reference['fdc_id'];food['source_portions']=reference.get('portions',[]);food['recipe_ingredients']=reference.get('recipe_ingredients',[])
    # Portion counts are source-defined, never guessed from cup/tablespoon names.
    food['portion_units']={'g':1,'serving':grams}
    for p in reference.get('portions',[]):
        description=p.get('description','');amount=description.split(' ',1)
        if len(amount)==2:
            try:q=float(amount[0])
            except ValueError:continue
            unit=amount[1].strip()
            if q>0 and p['grams']>0:food['portion_units'][unit]=p['grams']/q
    if food.get('unit') not in food['portion_units'] and food.get('unit') not in ('g','ml'):food['portion_units'][food['unit']]=grams
    return food

def link_records(records):
    for f in records:
        if f.get('nutrition_status') not in ('verified','label-sourced'):
            source=exact_reference(f)
            if source:apply_reference(f,source)
    return records

def resolve_food(food_id,source_fdc_id=None):
    from database import get_db
    db=get_db();row=db.execute('SELECT data FROM foods WHERE id=?',(food_id,)).fetchone()
    if not row:raise ValueError('Unknown food.')
    food=json.loads(row[0])
    if source_fdc_id is not None:
        if isinstance(source_fdc_id,bool) or not isinstance(source_fdc_id,int):raise ValueError('Choose a valid source identifier.')
        source=next((r for r in references() if r['fdc_id']==source_fdc_id),None)
        if not source:
            from services.external_foods import fetch_json
            from tools.import_usda import nutrient_values
            key=os.environ.get('USDA_API_KEY')
            if not key:raise ValueError('This source is not cached locally. Set USDA_API_KEY on the backend to retrieve it.')
            original,_=fetch_json('USDA FoodData Central','fdc:'+str(source_fdc_id),'https://api.nal.usda.gov/fdc/v1/food/'+str(source_fdc_id)+'?'+urllib.parse.urlencode({'api_key':key}))
            if original.get('dataType') not in ('SR Legacy','Foundation','Survey (FNDDS)'):raise ValueError('Select a USDA composition record with per-100-g data.')
            values=nutrient_values(original)
            source={'fdc_id':source_fdc_id,'description':original['description'],'nutrients_per_100g':{n:values.get(n) for n in NUTRIENTS},'source':{'provider':'USDA FoodData Central','fdc_id':source_fdc_id,'description':original['description'],'data_type':original['dataType'],'license':'CC0 1.0','url':'https://fdc.nal.usda.gov/food-details/'+str(source_fdc_id)+'/nutrients'},'portions':[]}
        # A manually selected source is explicit and remains labelled as a reference recipe.
        method='user-confirmed source reference'
    else:source=exact_reference(food);method='exact-name match'
    if not source and food.get('nutrition_status')=='missing' and os.environ.get('USDA_API_KEY'):
        from services.external_foods import usda_search
        live=usda_search(food['name'])
        matches=[r for r in live.get('foods',[]) if normalize(r.get('description',''))==normalize(food['name']) and r.get('dataType') in ('SR Legacy','Foundation','Survey (FNDDS)')]
        if len(matches)==1:return resolve_food(food_id,matches[0]['fdcId'])
    if source:
        apply_reference(food,source,method)
        from services.nutrition_estimates import apply_estimates
        apply_estimates([food])
        with db:
            db.execute('UPDATE foods SET data=? WHERE id=?',(json.dumps(food),food_id))
            db.execute('INSERT INTO food_nutrition_links(food_id,fdc_id,method) VALUES (?,?,?) ON CONFLICT(food_id) DO UPDATE SET fdc_id=excluded.fdc_id,method=excluded.method',(food_id,source['fdc_id'],method))
    return food

def candidates(food,limit=8):
    query=normalize(food['name']);tokens=set(query.split());scored=[]
    for r in references():
        key=normalize(r['description']);words=set(key.split());overlap=len(tokens&words)/max(1,len(tokens))
        if not overlap:continue
        score=overlap*.7+SequenceMatcher(None,query,key).ratio()*.3
        if score>=.45:scored.append((score,r))
    scored.sort(key=lambda x:(-x[0],-x[1]['fdc_id']))
    return [{**r,'match_score':round(score,3),'confirmation_required':True} for score,r in scored[:limit]]
