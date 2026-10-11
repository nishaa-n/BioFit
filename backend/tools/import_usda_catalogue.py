"""Import USDA's full SR Legacy release without changing existing BioFit IDs."""
import hashlib,io,json,re,urllib.request,zipfile
from pathlib import Path
from import_usda import nutrient_values
ROOT=Path(__file__).resolve().parents[2]
URL='https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_json_2018-04.zip'

def run():
    with urllib.request.urlopen(urllib.request.Request(URL,headers={'User-Agent':'BioFit/2.0'}),timeout=90) as response:raw=response.read()
    archive=zipfile.ZipFile(io.BytesIO(raw));filename=next(n for n in archive.namelist() if n.endswith('.json'))
    source=json.loads(archive.read(filename));sources=source['SRLegacyFoods']
    records=[];skipped=[]
    for original in sources:
        try:values=nutrient_values(original)
        except ValueError:skipped.append(original['fdcId']);continue
        name=original['description'];category=original.get('foodCategory',{}).get('description','USDA Ingredients')
        family=name.split(',')[0].strip();category_id='usda_category_'+re.sub(r'[^a-z0-9]+','_',category.lower()).strip('_')
        main_id=category_id+'_'+re.sub(r'[^a-z0-9]+','_',family.lower()).strip('_')+'_'+hashlib.sha256(family.encode()).hexdigest()[:8]
        state=next((state for state in ('raw','cooked','dried','frozen','canned','roasted','fried') if re.search(r'\b'+state+r'\b',name.lower())),'as described')
        food_id=1000000+original['fdcId']
        record={'id':food_id,'canonical_id':food_id,'name':name,'aliases':[],'category':category,'family':family,'variety':name,'category_id':category_id,'main_food_id':main_id,'variety_id':'food_'+str(food_id),'subcategory':category,'region':'USDA reference','country':'United States','cuisine':'Reference ingredients and preparations','ingredients':[],'preparation_state':state,'preparation_method':state,'image':None,'unit':'serving','grams':100,'serving_unit':'serving','serving_weight_g':100,'diet':'unknown','allergens':[],'dietary_status':'unverified; not eligible for allergy-aware suggestions','co2e':0,'environmental_status':'missing','nutrition_status':'verified','nutrition_source':{'provider':'USDA FoodData Central','fdc_id':original['fdcId'],'description':name,'data_type':'SR Legacy','license':'CC0 1.0','url':'https://fdc.nal.usda.gov/food-details/'+str(original['fdcId'])+'/nutrients','serving_basis':'100 g; not an assumed typical portion'},'verification_status':'source-matched nutrition; photograph and dietary attributes unverified','missing_nutrients':[k for k in ('saturated_fat','fiber','sugar','sodium','caffeine') if k not in values]}
        for key in ('calories','protein','carbs','fat','fiber','sugar','sodium','caffeine','saturated_fat'):record[key]=values.get(key);record[key+'_per_100g']=values.get(key)
        records.append(record)
    (ROOT/'data/usda_catalogue.json').write_text(json.dumps(records,ensure_ascii=False,separators=(',',':'))+'\n')
    report={'provider':'USDA FoodData Central','url':URL,'license':'CC0 1.0','source_records':len(sources),'imported_records':len(records),'skipped_incomplete_major_nutrients':skipped,'default_serving_g':100,'images':'Not provided by USDA; no photograph claims are made.'}
    (ROOT/'data/sources/usda-import-report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':run()
