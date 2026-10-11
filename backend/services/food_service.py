import json,re,math
from database import get_db,ROOT
from services.catalogue_service import enrich,read_json
NUTRIENTS=['calories','protein','carbs','fat','saturated_fat','fiber','sugar','sodium','caffeine']
ENV=json.loads((ROOT/'data/environmental_data.json').read_text())['foods']

def foods():
    manifest=read_json('food_images.json',{})
    return [enrich(json.loads(r['data']),manifest) for r in get_db().execute('SELECT data FROM foods ORDER BY id')]

def number(value,name,low,high):
    if isinstance(value,bool):raise ValueError(f'{name} must be a number.')
    try:result=float(value)
    except (ValueError,TypeError):raise ValueError(f'{name} must be a number.')
    if not math.isfinite(result) or not low<=result<=high:raise ValueError(f'{name} must be between {low} and {high}.')
    return result

def aggregate_nutrition(snapshots):
    """Null when no value exists; subtotal plus coverage when some items are missing."""
    totals={};coverage={}
    for key in NUTRIENTS:
        known=[s.get(key) for s in snapshots if isinstance(s.get(key),(int,float)) and not isinstance(s.get(key),bool)]
        totals[key]=round(sum(known),2) if known else (0 if not snapshots else None)
        coverage[key]={'known_items':len(known),'total_items':len(snapshots),'complete':len(known)==len(snapshots)}
    return totals,coverage

def portion_multiplier(food,quantity,unit):
    weights={'g':1,'ounce':28.349523125,'pound':453.59237}
    declared=food.get('portion_units',{})
    if unit in weights:return quantity*weights[unit]/food['grams']
    if unit=='serving':return quantity
    if unit in declared:return quantity*declared[unit]/food['grams']
    if unit==food['unit'] and unit not in ('ml','litre','tablespoon','teaspoon'):
        return quantity # A declared count/cup uses this food's stored portion weight.
    if unit=='ml' and food.get('density_g_per_ml') is not None:return quantity*food['density_g_per_ml']/food['grams']
    raise ValueError(f"Choose grams, servings or a source-defined portion for {food['name']}.")

def analyze_items(items):
    if not isinstance(items,list) or not items:raise ValueError('Add at least one food to your meal.')
    if len(items)>100:raise ValueError('A meal can contain up to 100 food items.')
    ids=[x.get('food_id') for x in items if isinstance(x,dict) and isinstance(x.get('food_id'),int) and not isinstance(x.get('food_id'),bool)]
    manifest=read_json('food_images.json',{})
    rows=get_db().execute('SELECT data FROM foods WHERE id IN ('+','.join('?' for _ in ids)+')',ids).fetchall() if ids else []
    catalog={f['id']:f for f in [enrich(json.loads(row['data']),manifest) for row in rows]};output=[]
    for item in items:
        if not isinstance(item,dict):raise ValueError('Invalid food item.')
        food_id=item.get('food_id')
        if isinstance(food_id,bool) or not isinstance(food_id,int):raise ValueError('Choose a valid food ID.')
        food=catalog.get(food_id)
        if not food:raise ValueError('Unknown food. Choose an item from the food catalogue.')
        quantity=number(item.get('quantity',1),'Quantity',.01,2000);unit=item.get('unit','serving')
        multiplier=portion_multiplier(food,quantity,unit)
        if multiplier>30:raise ValueError('Please log no more than 30 servings per food.')
        values={n:round(food[n]*multiplier,2) if food.get(n) is not None else None for n in NUTRIENTS}
        missing=[n for n,v in values.items() if v is None]
        impact=ENV.get(food['name'],food.get('co2e'))
        if food.get('environmental_status')=='missing':impact=None
        output.append({'food_id':food['id'],'canonical_food_id':food.get('canonical_id',food['id']),'name':food['name'],'quantity':quantity,'unit':unit,'multiplier':multiplier,'nutrition':values,'nutrition_coverage':{n:v is not None for n,v in values.items()},'co2e':round(impact*multiplier,3) if impact is not None else None,'image':food['image'],'image_attribution':food.get('image_attribution'),'main_food_id':food['main_food_id'],'variety_id':food['variety_id'],'nutrition_status':food['nutrition_status'],'nutrition_source':food['nutrition_source'],'estimated_nutrients':food.get('estimated_nutrients',[]),'nutrition_estimate':food.get('nutrition_estimate'),'serving_weight_g':food['grams'],'selected_weight_g':round(food['grams']*multiplier,2),'preparation_state':food.get('preparation_state','As described'),'missing_nutrients':missing,'environmental_status':food.get('environmental_status','estimated')})
    total,coverage=aggregate_nutrition([i['nutrition'] for i in output]);impacts=[i['co2e'] for i in output if i['co2e'] is not None]
    return {'name':' + '.join(f"{x['quantity']:g} {x['name']}" for x in output),'items':output,'nutrition':total,'nutrition_coverage':coverage,'nutrition_complete':all(coverage[n]['complete'] for n in NUTRIENTS if n!='caffeine'),'calories_complete':coverage['calories']['complete'],'co2e':round(sum(impacts),3) if impacts else None,'environmental_missing':len(impacts)!=len(output),'missing_nutrients':sorted({n for i in output for n in i['missing_nutrients']}),'method':'Backend quantity-adjusted source snapshots. Missing values are unavailable; partial values are subtotals.'}

def analyze_text(text):
    if not isinstance(text,str) or not text.strip():raise ValueError('Enter a meal, for example: 2 idlis with sambar.')
    if len(text)>500:raise ValueError('Please keep meal descriptions below 500 characters.')
    source=text.lower().strip();matches=[];candidates=[]
    for food in foods():
        if food['id']!=food.get('canonical_id',food['id']):continue
        for alias in [food['name'].lower(),*[a.lower() for a in food['aliases']]]:
            if alias:candidates.append((alias,food))
    for alias,food in sorted(candidates,key=lambda x:-len(x[0])):
        pattern=r'(?<![\w])(?:(\d+(?:\.\d+)?)\s*(g|grams?|cups?|pieces?|servings?|bowls?|plates?|slices?|tablespoons?|teaspoons?|ml|litres?|ounces?|pounds?)?\s*(?:of\s+)?)?'+re.escape(alias)+r'(?:s)?\b'
        for m in list(re.finditer(pattern,source)):
            q=float(m.group(1) or 1);raw=m.group(2) or 'serving';unit='g' if raw.startswith('g') else raw.rstrip('s')
            matches.append((m.start(),{'food_id':food['id'],'quantity':q,'unit':unit}));source=source[:m.start()]+' '*len(m.group())+source[m.end():]
    remainder=re.sub(r'\b(with|and|a|an|of|some)\b|[+,;&.]',' ',source).strip()
    if remainder or not matches:raise ValueError(f'Unrecognized food or quantity: {remainder or text}. Use the catalogue below to select foods and portions.')
    return analyze_items([x[1] for x in sorted(matches,key=lambda x:x[0])])
