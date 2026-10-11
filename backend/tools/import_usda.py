"""Explicit FDC-ID-to-food-ID import. No fuzzy matching or exposed API keys."""
import argparse,json,os,sys,urllib.request,urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
# FDC nutrient numbers; source amounts are per 100 g for non-branded records.
NUTRIENTS={'208':'calories','203':'protein','205':'carbs','204':'fat','291':'fiber','269':'sugar','307':'sodium','262':'caffeine','606':'saturated_fat'}
def nutrient_values(source):
    values={}
    for row in source.get('foodNutrients',[]):
        number=str(row.get('nutrient',{}).get('number',row.get('nutrientNumber','')))
        amount=row.get('amount',row.get('value'))
        if number in NUTRIENTS and isinstance(amount,(int,float)):values[NUTRIENTS[number]]=amount
    # Some Foundation datasets provide calculated energy as numbers 2047 / 2048.
    if 'calories' not in values:
        for row in source.get('foodNutrients',[]):
            if str(row.get('nutrient',{}).get('number','')) in ('2047','2048'):
                values['calories']=row['amount'];break
    if not {'calories','protein','carbs','fat'}<=values.keys():raise ValueError('Source must include energy, protein, carbohydrate and fat per 100 g.')
    return values

def apply_source(food,source,expected_description):
    if source.get('description')!=expected_description:raise ValueError('USDA description does not match the explicitly approved description.')
    if source.get('dataType') not in ('SR Legacy','Foundation','Survey (FNDDS)'):raise ValueError('Use SR Legacy, Foundation or Survey records with per-100-g nutrient values.')
    values=nutrient_values(source)
    for key,value in values.items():food[key+'_per_100g']=value;food[key]=round(value*food['grams']/100,4)
    food['nutrition_status']='verified'
    food['nutrition_source']={'provider':'USDA FoodData Central','fdc_id':source['fdcId'],'description':source['description'],'data_type':source['dataType'],'url':f"https://fdc.nal.usda.gov/food-details/{source['fdcId']}/nutrients",'license':'CC0 1.0','note':'Database-sourced composition; this serving weight is a BioFit estimate.'}
    return food

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--food-id',type=int,required=True);parser.add_argument('--fdc-id',type=int,required=True)
    parser.add_argument('--expected-description',required=True);parser.add_argument('--source-file',type=Path)
    args=parser.parse_args()
    if args.source_file:
        data=json.loads(args.source_file.read_text());source=next((x for x in data if x['fdcId']==args.fdc_id),None) if isinstance(data,list) else data
    else:
        key=os.environ.get('USDA_API_KEY')
        if not key:parser.error('Set USDA_API_KEY or provide --source-file. The key stays on the server.')
        url=f'https://api.nal.usda.gov/fdc/v1/food/{args.fdc_id}?'+urllib.parse.urlencode({'api_key':key})
        try:source=json.load(urllib.request.urlopen(url,timeout=30))
        except Exception:parser.error('USDA fetch failed; check the key, food ID and rate limit.')
    if not source or source.get('fdcId')!=args.fdc_id:parser.error('Requested FDC record is missing from the source.')
    path=ROOT/'data/catalogue.json';records=json.loads(path.read_text());food=next((x for x in records if x['id']==args.food_id),None)
    if not food:parser.error('Unknown BioFit food ID; add a stable catalogue record first.')
    apply_source(food,source,args.expected_description)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n');tmp.replace(path)
    print('Imported USDA nutrition. Restart BioFit to apply it to future meal logs. Existing meal nutrition snapshots are retained.')
if __name__=='__main__':main()
