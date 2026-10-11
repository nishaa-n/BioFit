"""Validate local assets and generate coverage and visible attribution reports."""
import hashlib,html,json
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]

def run():
    catalog=json.loads((ROOT/'data/catalogue.json').read_text())+json.loads((ROOT/'data/usda_catalogue.json').read_text())+json.loads((ROOT/'data/usda_survey_catalogue.json').read_text())
    manifest=json.loads((ROOT/'data/food_images.json').read_text());exercises=json.loads((ROOT/'data/exercises.json').read_text());assets=json.loads((ROOT/'data/exercise_images.json').read_text())
    invalid=[];checked=set()
    def check(path,digest=None):
        local=ROOT/'frontend/public'/path.lstrip('/')
        try:
            if digest and hashlib.sha256(local.read_bytes()).hexdigest()!=digest:raise ValueError('Hash mismatch')
            if str(local) not in checked:
                with Image.open(local) as image:image.verify()
                checked.add(str(local))
        except Exception as e:invalid.append({'path':path,'error':str(e)})
    for entry in manifest['foods'].values():check(entry['path'],entry['sha256'])
    for name,entry in assets.items():check('/exercise-images/'+name,entry['sha256'])
    for e in exercises:
        if e.get('image'):check(e['image'],e.get('image_attribution',{}).get('sha256'))
    missing=[{'id':f['id'],'name':f['name']} for f in catalog if str(f['id']) not in manifest['foods']]
    report={'total_food_records':len(catalog),'named_food_records':len(json.loads((ROOT/'data/catalogue.json').read_text())),'usda_records':len(json.loads((ROOT/'data/usda_catalogue.json').read_text()))+len(json.loads((ROOT/'data/usda_survey_catalogue.json').read_text())),'food_records_with_licensed_local_images':len(catalog)-len(missing),'food_records_without_photographs':len(missing),'food_records_using_explicit_unavailable_fallback':len(missing),'exercise_records':len(exercises),'exercise_records_with_local_images':sum(bool(e.get('image')) for e in exercises),'validated_distinct_local_assets':len(checked),'invalid_local_assets':invalid,'remote_source_url_revalidation':'Not performed for every historical source URL; runtime uses locally validated files.','missing_food_images':missing}
    (ROOT/'docs/IMAGE-COVERAGE.json').write_text(json.dumps(report,indent=2)+'\n')
    def credit_page(title,entries):
        parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+html.escape(title)+'</title><style>body{font:16px system-ui;max-width:1000px;margin:auto;padding:24px;line-height:1.6}li{margin:18px 0}a{overflow-wrap:anywhere}</style><h1>'+html.escape(title)+'</h1><p>Local images retain their source licenses. Display containers may crop the visible area; files are unmodified. A missing-photo message is not an authentic photograph.</p><ul>']
        for label,entry in entries:
            source=entry.get('source_url',entry.get('source',''));license=entry.get('license','Unlicense / public domain');artist=entry.get('artist','free-exercise-db contributors')
            parts.append('<li><strong>'+html.escape(label)+'</strong> — '+html.escape(artist)+' · '+html.escape(license)+' · <a href="'+html.escape(source,quote=True)+'">Original source</a>'+(' · <a href="'+html.escape(entry['license_url'],quote=True)+'">License</a>' if entry.get('license_url') else '')+'</li>')
        parts.append('</ul></html>');return '\n'.join(parts)
    (ROOT/'frontend/public/food-image-credits.html').write_text(credit_page('BioFit food photograph credits',[(e['food_name'],e) for e in manifest['foods'].values()]))
    exercise_entries=[(e['name'],e['image_attribution']) for e in exercises if e.get('image_attribution')]
    exercise_entries.append(('Exercise demonstration dataset',{'source':'https://github.com/yuhonas/free-exercise-db','license':'Unlicense / public domain'}))
    (ROOT/'frontend/public/exercise-image-credits.html').write_text(credit_page('BioFit exercise photograph credits',exercise_entries))
    print(json.dumps({key:value for key,value in report.items() if key!='missing_food_images'}))
    if invalid:raise SystemExit(1)

if __name__=='__main__':run()
