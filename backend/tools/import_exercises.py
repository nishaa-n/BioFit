"""Import the public-domain free-exercise-db into stable BioFit records.

Run from the project root: python backend/tools/import_exercises.py
Retains existing exercise IDs. Images and instructions are copied from source.
"""
import hashlib,io,json,sys,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
URL='https://codeload.github.com/yuhonas/free-exercise-db/zip/refs/heads/main'

def run():
    request=urllib.request.Request(URL,headers={'User-Agent':'BioFit/2.0 (local exercise catalogue importer)'})
    with urllib.request.urlopen(request,timeout=120) as response: raw=response.read()
    archive=zipfile.ZipFile(io.BytesIO(raw));prefix=archive.namelist()[0]
    records=json.loads(archive.read(prefix+'dist/exercises.json'))
    destination=ROOT/'frontend/public/exercise-images';destination.mkdir(exist_ok=True)
    existing=json.loads((ROOT/'data/exercises.json').read_text())
    existing=[e for e in existing if not e.get('source_id')]
    imported=[];manifest={};source_ids={x['id']:x for x in records}
    for index,record in enumerate(sorted(records,key=lambda x:x['id']),1000):
        images=[]
        for image in record.get('images',[]):
            path=prefix+'exercises/'+image
            if path not in archive.namelist():continue
            data=archive.read(path);name=hashlib.sha256(data).hexdigest()[:24]+'.jpg'
            (destination/name).write_bytes(data);images.append('/exercise-images/'+name)
            manifest[name]={'source':'https://github.com/yuhonas/free-exercise-db/blob/main/exercises/'+image,'license':'Unlicense / public domain','sha256':hashlib.sha256(data).hexdigest()}
        if not images or not record.get('instructions'):continue
        category={'strength':'Strength','stretching':'Flexibility','cardio':'Cardio','plyometrics':'HIIT','strongman':'Strength','powerlifting':'Strength','olympic weightlifting':'Strength'}.get(record['category'],'Strength')
        met={'Strength':3.5,'Flexibility':2.3,'Cardio':5,'HIIT':7}[category]
        imported.append({'id':index,'source_id':record['id'],'name':record['name'],'category':category,'met':met,'met_status':'category estimate','intensity':'High' if category=='HIIT' else 'Low' if category=='Flexibility' else 'Moderate','description':record['instructions'][0] if record['instructions'] else record['name'],'instructions':record['instructions'],'equipment':record.get('equipment') or 'body only','difficulty':record['level'].title(),'target_muscles':record['primaryMuscles'],'image':images[-1] if images else None,'images':images,'source':'https://github.com/yuhonas/free-exercise-db','safety':'Use a comfortable range of motion. Begin with light resistance and stop if movement causes pain. Ask a qualified trainer for technique guidance.','alternatives':[]})
    # Exact exercise photographs only; never assign an unrelated movement.
    matches={'Squats':'Bodyweight_Squat','Push-ups':'Pushups','Cycling':'Bicycling','Indoor Cycling':'Bicycling_Stationary','Jogging':'Jogging_Treadmill','Running':'Running_Treadmill','Jump Rope':'Rope_Jumping','Rowing':'Rowing_Stationary','Plank':'Plank','Lunges':'Bodyweight_Walking_Lunge','Stretching':'Standing_Hamstring_and_Calf_Stretch','Elliptical':'Elliptical_Trainer','Stair Climbing':'Step_Mill'}
    lookup={x['source_id']:x for x in imported}
    for e in existing:
        match=lookup.get(matches.get(e['name'],''))
        if match:
            for key in ('image','images','instructions','equipment','difficulty','target_muscles','safety','source'):e[key]=match[key]
        e.setdefault('difficulty','Beginner');e.setdefault('equipment','body only');e.setdefault('instructions',[e['description']]);e.setdefault('target_muscles',[])
        e.setdefault('met_status','existing BioFit estimate');e.setdefault('safety','Choose an intensity you can sustain comfortably; stop if you experience pain or dizziness.')
    (ROOT/'data/exercises.json').write_text(json.dumps(existing+imported,indent=2)+'\n')
    (ROOT/'data/exercise_images.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (ROOT/'docs/EXERCISE-DATA-LICENSE.txt').write_bytes(archive.read(prefix+'LICENSE.md'))
    print(json.dumps({'exercises':len(existing+imported),'imported':len(imported),'local_images':len(manifest),'missing_images':sum(not e.get('image') for e in existing+imported)}))

if __name__=='__main__':run()
