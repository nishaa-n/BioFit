"""Optional server-only providers, persisted cache and explicit source errors."""
import json,os,re,time,urllib.request,urllib.parse,urllib.error
from database import get_db

def fetch_json(provider,key,url):
    db=get_db();row=db.execute('SELECT data,expires_at FROM external_food_cache WHERE provider=? AND cache_key=?',(provider,key)).fetchone()
    if row and row['expires_at']>time.time():return json.loads(row['data']),True
    try:
        request=urllib.request.Request(url,headers={'User-Agent':'BioFit/2.0 (local food tracker; read-only nutrition lookup)'})
        with urllib.request.urlopen(request,timeout=12) as response: data=json.load(response)
    except (urllib.error.URLError,TimeoutError,OSError,ValueError):
        if row:return json.loads(row['data']),True
        raise ValueError(provider+' is unavailable or rate-limited. Local food search still works; retry later.')
    with db:db.execute('INSERT INTO external_food_cache VALUES (?,?,?,?) ON CONFLICT(provider,cache_key) DO UPDATE SET data=excluded.data,expires_at=excluded.expires_at',(provider,key,json.dumps(data),time.time()+86400))
    return data,False

def barcode_product(code):
    if not re.fullmatch(r'\d{8,14}',code):raise ValueError('Enter an 8–14 digit product barcode.')
    data,cached=fetch_json('Open Food Facts',code,'https://world.openfoodfacts.org/api/v2/product/'+code+'.json')
    if data.get('status')!=1:raise ValueError('Product barcode was not found. Use local food search instead.')
    product=data['product'];n=product.get('nutriments',{});keys={'calories':'energy-kcal','protein':'proteins','carbs':'carbohydrates','fat':'fat','saturated_fat':'saturated-fat','fiber':'fiber','sugar':'sugars','sodium':'sodium'}
    nutrition={key:n.get(field+'_100g') for key,field in keys.items()}
    if nutrition['sodium'] is not None:nutrition['sodium']*=1000
    return {'name':product.get('product_name') or product.get('generic_name') or code,'barcode':code,'nutrition_per_100g':nutrition,'ingredients':product.get('ingredients_text','Not provided'),'allergens':product.get('allergens_tags',[]),'image':product.get('image_front_url'),'nutrition_status':'label-sourced; community maintained','source':{'provider':'Open Food Facts','url':product.get('url') or 'https://world.openfoodfacts.org/product/'+code,'license':'Database ODbL; contents DbCL; images CC BY-SA'},'cached':cached,'missing_nutrients':[k for k,v in nutrition.items() if v is None]}

def usda_search(query):
    key=os.environ.get('USDA_API_KEY')
    if not key:return {'foods':[],'available':False,'message':'Set USDA_API_KEY on the backend to enable live USDA searches. The full bundled SR Legacy catalogue remains available offline.'}
    if not isinstance(query,str) or not 2<=len(query.strip())<=200:raise ValueError('Enter a search of 2–200 characters.')
    params=urllib.parse.urlencode({'api_key':key,'query':query.strip(),'pageSize':20})
    data,cached=fetch_json('USDA FoodData Central',query.strip().lower(),'https://api.nal.usda.gov/fdc/v1/foods/search?'+params)
    return {'foods':data.get('foods',[]),'available':True,'cached':cached,'source':'https://fdc.nal.usda.gov/','message':'Source records retain their original serving and nutrient metadata.'}

def import_product(code):
    product=barcode_product(code);nutrition=product['nutrition_per_100g']
    if all(v is None for v in nutrition.values()):raise ValueError('This label has no nutrition data.')
    food_id=200000000000000+int(code)
    record={'id':food_id,'canonical_id':food_id,'name':product['name'],'unit':'serving','grams':100,'serving_unit':'serving','serving_weight_g':100,'category':'Packaged Foods','category_id':'packaged_foods','family':product['name'],'main_food_id':'barcode_'+code,'variety_id':'barcode_'+code,'aliases':[code],'region':'International','country':'Label dependent','ingredients':product['ingredients'],'preparation_state':'as sold','nutrition_status':'label-sourced','nutrition_source':product['source'],'diet':'unknown','dietary_status':'unverified; not eligible for allergy-aware suggestions','allergens':[x.removeprefix('en:') for x in product['allergens']],'co2e':0,'environmental_status':'missing','image':None,'source_image_url':product['image'],'missing_nutrients':product['missing_nutrients']}
    for key in ('calories','protein','carbs','fat','fiber','sugar','sodium','caffeine','saturated_fat'):record[key]=nutrition.get(key);record[key+'_per_100g']=nutrition.get(key)
    from services.canonical_catalogue import canonicalize
    record['barcode']=code
    record=canonicalize([record])[0]
    db=get_db()
    with db:
        db.execute('INSERT INTO foods VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',(food_id,json.dumps(record)))
        db.execute('INSERT OR REPLACE INTO canonical_foods VALUES (?,?)',(food_id,record['canonical_key']))
        db.execute('INSERT OR REPLACE INTO food_category_links VALUES (?,?,?,?)',(food_id,record['category_id'],record['category'],record['main_food_id']))
        db.execute('DELETE FROM food_search WHERE rowid=?',(food_id,))
        db.execute('INSERT INTO food_search(rowid,name,terms,category_id,main_food_id) VALUES (?,?,?,?,?)',(food_id,record['name'],code+' '+record['ingredients'],record['category_id'],record['main_food_id']))
    return record
