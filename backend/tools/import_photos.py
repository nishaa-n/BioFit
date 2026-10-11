"""Explicit food/exercise-ID photo assignments with Commons licensing metadata.

Source pages were selected for the named dishes; filenames are never guessed at runtime.
"""
import hashlib,html,io,json,re,time,urllib.request,urllib.parse
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
FOODS={1020:'File:Jeera-rice.JPG',1022:'File:Chicken Biryani.jpg',1023:'File:Vegetable Biryani IMG 001.jpg',1024:'File:Egg Biryani in a restaurant.jpg',2077:'File:Mutton biryani.JPG',2079:'File:Prawn Biryani.jpg',2080:'File:Chicken Hyderabadi Biryani.JPG',2081:'File:Lallaji ki Biryani, Lucknow.jpg',2082:'File:Chicken Biryani - Kolkata 2015-10-10 5334.JPG',2085:'File:Thalassery biryani -1.jpg',2086:'File:Kozhikode Biryani.jpg',2087:'File:Sindhi biryani.jpg'}
EXERCISES={1:'File:Walkingexercise.jpg',2:'File:Woman walking in exercise clothing on Como lakefront.jpg',5:'File:Cycling Amsterdam 03.jpg',7:'File:U.S. Navy retired Parachute Rigger 3rd Class Michael Johnson works out with the freestyle stroke during Wounded Warriors swim practice at Scott Pool 121114-F-ZB240-0745.jpg',8:'File:Participants of a Crossfit Undisclosed workout perform jumping jacks at Al Udeid Air Base in Qatar Jan. 8, 2014 140108-F-AM664-001.jpg',15:'File:Virabhadrasana III from back.jpg',17:'File:Flickr - Official U.S. Navy Imagery - Seabees participate in a Zumba dance-exercise session as part of Sexual Assault Awareness Month..jpg'}

def request(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BioFit/2.0 (local educational fitness catalogue)'}),timeout=30) as r:return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429,503) or attempt==2:raise
            time.sleep(10*(attempt+1))
def clean(value):return html.unescape(re.sub('<[^>]+>','',value))
def run():
    cache=ROOT/'data/sources/commons-import-metadata.json'
    if cache.exists():data=json.loads(cache.read_text())
    else:
        params={'action':'query','format':'json','titles':'|'.join([*FOODS.values(),*EXERCISES.values()]),'prop':'imageinfo','iiprop':'url|extmetadata|size','iiurlwidth':1000}
        data=json.loads(request('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params)));cache.write_text(json.dumps(data,indent=2)+'\n')
    pages={page['title']:page for page in data['query']['pages'].values()}
    missing=[title for title in [*FOODS.values(),*EXERCISES.values()] if title not in pages]
    if missing:
        params={'action':'query','format':'json','titles':'|'.join(missing),'prop':'imageinfo','iiprop':'url|extmetadata|size','iiurlwidth':1000}
        extra=json.loads(request('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params)))
        data['query']['pages'].update(extra['query']['pages']);pages.update({page['title']:page for page in extra['query']['pages'].values()});cache.write_text(json.dumps(data,indent=2)+'\n')
    manifest=json.loads((ROOT/'data/food_images.json').read_text());catalog={f['id']:f for f in json.loads((ROOT/'data/catalogue.json').read_text())}
    exercise_list=json.loads((ROOT/'data/exercises.json').read_text());exercises={e['id']:e for e in exercise_list};failures=[]
    for kind,mapping in [('food',FOODS),('exercise',EXERCISES)]:
        for food_id,title in mapping.items():
            try:
                page=pages.get(title);info=page['imageinfo'][0];meta=info['extmetadata'];license=clean(meta.get('LicenseShortName',{}).get('value',''))
                if not license.startswith(('CC BY','CC0','Public domain')):raise ValueError('Unapproved or missing license '+license)
                url=info.get('thumburl') or info['url'];raw=request(url)
                with Image.open(io.BytesIO(raw)) as image:
                    if min(image.size)<220 or max(image.size)<600:raise ValueError('Image resolution is insufficient')
                    image.verify()
                digest=hashlib.sha256(raw).hexdigest();name='commons-'+digest[:16]+'.jpg';directory='food-images' if kind=='food' else 'exercise-images'
                path='/'+directory+'/'+name;(ROOT/'frontend/public'/directory/name).write_bytes(raw)
                record={'path':path,'source_url':info['descriptionurl'],'download_url':url,'artist':clean(meta.get('Artist',{}).get('value','Unknown')),'license':license,'license_url':meta.get('LicenseUrl',{}).get('value',''),'description':clean(meta.get('ImageDescription',{}).get('value',title)),'sha256':digest,'modifications':'Unmodified source thumbnail; displayed with CSS object-fit.'}
                if kind=='food':
                    record['food_name']=catalog[food_id]['name'];manifest['foods'][str(food_id)]=record
                    manifest['main_foods'].setdefault(catalog[food_id]['main_food_id'],record)
                else:exercises[food_id]['image']=path;exercises[food_id]['images']=[path];exercises[food_id]['image_attribution']=record
                print(kind,food_id,path,license,flush=True)
            except Exception as e:failures.append({'kind':kind,'id':food_id,'title':title,'error':str(e)});print('Unavailable',kind,food_id,str(e),flush=True)
    lookup={e.get('source_id'):e for e in exercise_list if e.get('source_id')}
    for eid,source in [(13,'Mountain_Climbers'),(14,'Walking_Treadmill')]:
        if source in lookup:
            exercises[eid]['image']=lookup[source]['image'];exercises[eid]['image_caption']='Example movement: '+lookup[source]['name'];exercises[eid]['instructions']=lookup[source]['instructions']
    (ROOT/'data/food_images.json').write_text(json.dumps(manifest,indent=2)+'\n');(ROOT/'data/exercises.json').write_text(json.dumps(exercise_list,indent=2)+'\n')
    (ROOT/'data/sources/photo-import-report.json').write_text(json.dumps({'failures':failures},indent=2)+'\n')
    print('Failures:',len(failures))

if __name__=='__main__':run()
