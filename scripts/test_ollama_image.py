"""Run real local inference and portion calculation without modifying BioFit records."""
import argparse,io,json,os,sqlite3,sys,tempfile,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'backend'))
from werkzeug.datastructures import FileStorage
from app import create_app
from services.upload_analysis import status,analyze_upload,AnalysisUnavailable
from services.food_service import foods,analyze_items

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('image',type=Path);args=parser.parse_args()
    if not args.image.is_file():parser.error('The image file does not exist.')
    if args.image.stat().st_size>8*1024*1024:parser.error('Use a file below 8 MB.')
    health=status();print(json.dumps(health,indent=2))
    if not health['configured']:return 1
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='biofit-live-vision-') as directory:
        db=Path(directory)/'check.sqlite3'
        with sqlite3.connect(root/'database/fitness.sqlite3') as source,sqlite3.connect(db) as target:source.backup(target)
        app=create_app({'DATABASE':str(db),'SECRET_KEY':'temporary-local-vision-check'})
        with app.app_context():
            with args.image.open('rb') as stream:
                result=analyze_upload(FileStorage(stream=stream,filename=args.image.name),foods())
            result['elapsed_seconds']=round(time.monotonic()-started,2)
            result['foods']=[{'id':f['id'],'name':f['name'],'category':f.get('category'),'diet':f.get('diet')} for f in result['foods']]
            for detection in result['detected']:
                detection.pop('nutrition',None)
                detection['review_portion_nutrition']=analyze_items([{'food_id':detection['food_id'],'quantity':detection['estimated_quantity'],'unit':detection['estimated_unit']}])['nutrition']
            print(json.dumps(result,indent=2));return 0

if __name__=='__main__':
    try:sys.exit(main())
    except (AnalysisUnavailable,ValueError,OSError) as e:print('Analysis unavailable:',e,file=sys.stderr);sys.exit(1)
