"""Explicit ID-based catalogue metadata; no food-name image guessing."""
import json, math, re
from functools import lru_cache
from pathlib import Path
DATA=Path(__file__).resolve().parents[2]/'data'

def read_json(name, default):
    path=DATA/name
    return json.loads(path.read_text()) if path.exists() else default

def validate_food(food):
    required=('id','name','category','family','category_id','main_food_id','variety_id','unit','grams','calories','protein','carbs','fat','co2e','aliases','diet','allergens')
    if any(key not in food for key in required): raise ValueError('Food record is missing required fields.')
    if isinstance(food['id'],bool) or not isinstance(food['id'],int): raise ValueError('Food ID must be an integer.')
    for key in ('grams','calories','protein','carbs','fat'):
        value=food[key]
        if value is None and food.get('nutrition_status')=='missing': continue
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0: raise ValueError('Invalid food nutrient value.')
    if not food['grams']>0: raise ValueError('Serving weight must be positive.')
    return food

def seed_foods():
    records=read_json('catalogue.json',[])+read_json('usda_catalogue.json',[])+read_json('usda_survey_catalogue.json',[])+read_json('custom_foods.json',[])
    from services.canonical_catalogue import canonicalize
    from services.nutrition_service import link_records
    from services.nutrition_estimates import apply_estimates
    records=canonicalize(apply_estimates(link_records(records)))
    seen=set();varieties=set();parents={};categories={}
    for record in records:
        validate_food(record)
        if record['id'] in seen: raise ValueError('Duplicate stable food ID in catalogue.')
        seen.add(record['id'])
        if record['variety_id'] in varieties: raise ValueError('Duplicate variety ID in catalogue.')
        varieties.add(record['variety_id'])
        parent=record['family']
        if parents.setdefault(record['main_food_id'],parent)!=parent: raise ValueError('A canonical main food ID cannot represent multiple family names.')
        if categories.setdefault(record['category_id'],record['category'])!=record['category']: raise ValueError('A category ID cannot represent multiple category names.')
    return records

def enrich(food,manifest=None):
    for key in food.get('missing_nutrients',[]):
        food[key]=None;food[key+'_per_100g']=None
    # Unknown retained user rows are shown with their own IDs and no invented image.
    food.setdefault('category','Other Foods');food.setdefault('family',food['name'])
    food.setdefault('category_id','retained_category_'+food['category'])
    food.setdefault('main_food_id','retained_main_'+str(food['id']))
    food.setdefault('variety_id','food_'+str(food['id']))
    food.setdefault('canonical_id',food['id'])
    food.setdefault('nutrition_status','estimated')
    food.setdefault('country',None);food.setdefault('cuisine',food['category']);food.setdefault('ingredients',[])
    food.setdefault('preparation_state','As described; not independently verified')
    food.setdefault('preparation_method',None);food.setdefault('verification_status','Source status is shown separately for nutrition and photography')
    food.setdefault('nutrition_source',{'provider':'BioFit retained record','kind':'estimate'})
    food['supported_units']=list(dict.fromkeys(['g','serving',*food.get('portion_units',{}),*([food['unit']] if food['unit'] not in ('ml','litre','tablespoon','teaspoon') else [])]))
    food.setdefault('serving_unit',food['unit']);food.setdefault('serving_weight_g',food['grams'])
    for key in ('calories','protein','carbs','fat','saturated_fat','fiber','sugar','sodium'):
        food.setdefault(key+'_per_100g',round(food[key]*100/food['grams'],4) if food.get(key) is not None else None)
    food['associated_category_ids']=[x[0] for x in associations(food)]
    food.setdefault('missing_nutrients',[])
    for key in ('calories','protein','carbs','fat','saturated_fat','fiber','sugar','sodium'):
        if food.get(key) is None and key not in food['missing_nutrients']: food['missing_nutrients'].append(key)
    manifest=manifest if manifest is not None else read_json('food_images.json',{'foods':{}})
    image=manifest.get('foods',{}).get(str(food['id'])) or manifest.get('foods',{}).get(str(food.get('canonical_id',food['id'])))
    food['image']=image.get('path') if image else None
    food['image_attribution']=image
    food['image_status']='licensed local photograph' if image else 'photograph unavailable'
    food['image_alternatives']=[entry['path'] for entry in image.get('alternatives',[]) if isinstance(entry,dict) and entry.get('path','').startswith('/food-images/')] if image else []
    main=manifest.get('main_foods',{}).get(food['main_food_id'])
    food['main_food_image']=main.get('path') if main else None
    food['main_food_image_attribution']=main
    return food

def hierarchy(records):
    # One parent per category/family pair, regardless of source or legacy IDs.
    categories={};main={};manifest=read_json('food_images.json',{})
    for f in records:
        if f['id']!=f.get('canonical_id',f['id']):continue
        for category_id,name in associations(f):
            categories.setdefault(category_id,{'id':category_id,'name':name})
            key=(category_id,f['main_food_id'])
            entry=main.setdefault(key,{'id':f['main_food_id'],'category_id':category_id,'name':f['family'],'image':None,'image_attribution':None,'variety_count':0})
            entry['variety_count']+=1
            # A generic family photograph is not assigned to individual varieties.
    return {'categories':sorted(categories.values(),key=lambda x:x['name'].casefold()),'main_foods':sorted(main.values(),key=lambda x:(x['category_id'],x['name'].casefold()))}


def associations(food):
    result=[(food['category_id'],food['category'])]
    for name in food.get('category_associations',[]):
        category_id=category_ids().get(name.casefold(),'master_'+re.sub(r'[^a-z0-9]+','_',name.lower()).strip('_'))
        if category_id not in {x[0] for x in result}: result.append((category_id,name))
    return result

@lru_cache(maxsize=1)
def category_ids():
    result={}
    for food in read_json('catalogue.json',[])+read_json('usda_catalogue.json',[])+read_json('usda_survey_catalogue.json',[]):
        result.setdefault(food['category'].casefold(),food['category_id'])
    return result
