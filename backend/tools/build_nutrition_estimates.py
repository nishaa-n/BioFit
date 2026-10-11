"""Build auditable reference estimates for catalogue gaps; never label them measured."""
import json,re,sys,math,os
from collections import defaultdict,Counter
from functools import lru_cache
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from services.catalogue_service import seed_foods
from services.nutrition_service import references,NUTRIENTS
from services.canonical_catalogue import normalize
ROOT=Path(__file__).resolve().parents[2]
os.environ["BIOFIT_ESTIMATE_AUDIT"]="1"
rows=seed_foods();refs=references();byid={r['fdc_id']:r for r in refs}
# Only references that actually supply all displayed nutrients may supply a proxy.
DISPLAY=list(NUTRIENTS[:-1]);complete=[r for r in refs if all(r['nutrients_per_100g'].get(n) is not None for n in DISPLAY)]
@lru_cache(maxsize=40000)
def words(s):return frozenset(normalize(s).split())-{'and','with','of','the','food','foods','prepared','includes'}
idx=defaultdict(set)
for i,r in enumerate(complete):
 for w in words(r['description']):idx[w].add(i)
categoryrefs=defaultdict(list)
for f in rows:
 rid=f.get('nutrition_source',{}).get('fdc_id');r=byid.get(rid)
 if r and all(r['nutrients_per_100g'].get(n) is not None for n in DISPLAY):categoryrefs[f['category']].append(r)
# Explicit representative references for broad groups, used only when no name match exists.
def find(query):
 matches=[r for r in complete if query in r['description'].lower()]
 if not matches:raise ValueError(query)
 return min(matches,key=lambda r:(len(r['description']),-r['fdc_id']))
base_queries=[('fruit','apples, raw, with skin'),('vegetab','vegetables, mixed, cooked'),('beverage','beverages, fruit juice drink'),('drink','beverages, fruit juice drink'),('dessert','cake, chocolate'),('sweet','candies, milk chocolate'),('fish','fish, tilapia, cooked'),('seafood','fish, tilapia, cooked'),('meat','beef, ground, 85% lean meat'),('non vegetarian','chicken, broilers or fryers, meat and skin, cooked'),('poultry','chicken, broilers or fryers, meat and skin, cooked'),('snack','snacks, potato chips'),('bread','bread, white'),('grain','rice, white, long-grain, regular, enriched, cooked'),('rice','rice, white, long-grain, regular, enriched, cooked'),('dairy','milk, whole'),('egg','egg, whole, cooked, hard-boiled'),('nut','nuts, almonds'),('seed','seeds, sunflower seed kernels'),('legume','lentils, mature seeds, cooked'),('oil','oil, olive'),('fat','oil, olive'),('spice','spices, pepper, black'),('soup','soup, vegetable'),('salad','salad, vegetable')]
# Biryani recipes are cooked-weight assumptions, not regional measured profiles.
recipe_sources={'rice':168878,'chicken':171477,'oil':171413,'onion':170000,'yogurt':170886,'egg':173424,'mushroom':169252,'lentil':172421}
for key,query in [('lamb','lamb, chop'),('fish','fish, tilapia, cooked'),('cheese','cheese, cottage'),('salt','salt, table'),('tomato','tomatoes, red, ripe, raw')]:recipe_sources[key]=find(query)['fdc_id']
def biryani(f):
 name=normalize(f['name']);protein='chicken'
 for token,kind in [('vegetable','lentil'),('veg','lentil'),('mushroom','mushroom'),('egg','egg'),('mutton','lamb'),('lamb','lamb'),('fish','fish'),('prawn','fish'),('paneer','cheese'),('soya','lentil')]:
  if token in name:protein=kind;break
 oil=5 if any(w in name for w in ['mughlai','bombay','mutton','dum','kacchi']) else 3
 mix=[('rice',62), (protein,20),('onion',7),('yogurt',4),('tomato',7-oil-.5),('oil',oil),('salt',.5)]
 result={n:round(sum((byid[recipe_sources[k]]['nutrients_per_100g'].get(n) or 0)*g/100 for k,g in mix),4) for n in NUTRIENTS}
 return result,{'method':'assumed cooked-weight recipe','confidence':'representative estimate','assumptions':'100 g assumed cooked biryani mixture; ingredient proportions are a BioFit model, not a measured regional recipe. Select grams or adjust the serving for your actual meal.','ingredients':[{'ingredient':k,'grams':g,'fdc_id':recipe_sources[k],'source_url':byid[recipe_sources[k]]['source']['url']} for k,g in mix]}
def choose(f):
 for query,names in json.loads((ROOT/'data/recipe_reference_groups.json').read_text()).items():
  if normalize(f['name']) in {normalize(name) for name in names}:
   query_tokens=words(query);possibilities=[r for r in complete if query_tokens.issubset(words(r['description']))]
   if possibilities:return min(possibilities,key=lambda r:(r['source'].get('data_type')!='Survey (FNDDS)',len(r['description']))),'curated representative recipe analogue'
 tokens=words(f['name']);family=words(f.get('family',''));pool=set().union(*(idx[w] for w in tokens|family)) if tokens|family else set()
 # Compare preparation explicitly; an estimated analogue is not an exact food match.
 def score(r):
  rw=words(r['description']);value=len(tokens&rw)*4+len(family&rw)*2-len(rw-tokens)*.04
  for state in ['raw','cooked','dried','fried','sweetened','unsweetened']:
   if state in tokens and state not in rw:value-=8
  return value
 if pool:
  candidate=max((complete[i] for i in pool),key=lambda r:(score(r),-len(r['description'])))
  if score(candidate)>0:return candidate,'closest named reference analogue'
 cat=f['category'];pool=categoryrefs.get(cat,[])
 if pool:return min(pool,key=lambda r:len(r['description'])),'category reference analogue'
 for token,query in base_queries:
  if token in normalize(cat):
   try:return find(query),'broad category reference analogue'
   except ValueError:continue
 # Cuisine-only categories contain recipes with no ingredient descriptions. Explicitly low-confidence.
 return None,'recipe required'
estimates={};methods=Counter();remaining=[]
for f in rows:
 missing=[n for n in NUTRIENTS if f.get(n) is None or n in f.get('missing_nutrients',[])]
 if not missing:continue
 if 'biryani' in normalize(f['name']) and f.get('calories') is None:
  values,meta=biryani(f)
 else:
  r,method=choose(f)
  if r is None:
   remaining.append({'id':f['id'],'name':f['name'],'category':f['category'],'reason':'No defensible food-specific reference or recipe'});continue
  values=r['nutrients_per_100g'];meta={'method':method,'confidence':'low' if method in ('broad category reference analogue','unresolved dish reference assumption') else 'reference estimate','reference_description':r['description'],'fdc_id':r['fdc_id'],'source_url':r['source']['url'],'assumptions':'Missing fields use a comparable reference food per 100 g. This is an estimate, not verified composition for this variety. Existing supplied values are preserved.'}
 estimated={n:values.get(n) for n in missing}
 if estimated.get('caffeine') is None:estimated['caffeine']=0;meta['caffeine_assumption']='No caffeine specified in the selected reference; assumed caffeine-free, not a laboratory measurement.'
 if any(v is None for v in estimated.values()):remaining.append({'id':f['id'],'name':f['name']});continue
 estimates[str(f['id'])]={'nutrients_per_100g':estimated,**meta};methods[meta['method']]+=1
(ROOT/'data/nutrition_estimates.json').write_text(json.dumps({'version':1,'methodology_url':'https://www.ars.usda.gov/ARSUserFiles/80400525/Articles/jfca10_102-114.pdf','notice':'Estimates are representative assumptions. Exact preparation, ingredients, brands and portion weights can differ.','foods':estimates},separators=(',',':')))
report={'catalogue_records_audited':len(rows),'records_with_gap_estimates':len(estimates),'methods':dict(methods),'remaining_missing':remaining,'verified_values_overwritten':0}
(ROOT/'docs/NUTRITION-COVERAGE-UPGRADE.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

