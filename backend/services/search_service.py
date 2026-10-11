"""Indexed catalogue browsing with bounded responses and stable IDs."""
import json,re
from database import get_db
from services.catalogue_service import enrich,read_json

def search_foods(args):
    try:
        page=max(1,int(args.get('page',1)));size=max(1,min(60,int(args.get('page_size',24))))
    except (TypeError,ValueError): raise ValueError('Page and page size must be integers.')
    conditions=[];values=[]
    if not args.get('ids'):conditions.append('(json_extract(f.data,\'$.canonical_id\') IS NULL OR json_extract(f.data,\'$.canonical_id\')=f.id)')
    if args.get('ids'):
        try: ids=[int(x) for x in args['ids'].split(',')][:60]
        except ValueError: raise ValueError('Food IDs must be integers.')
        if ids: conditions.append('f.id IN ('+','.join('?' for _ in ids)+')');values.extend(ids)
    if args.get('diet'):
        conditions.append("json_extract(f.data,'$.diet')=?");values.append(args['diet'])
    query=str(args.get('q','')).strip()[:200]
    words=re.findall(r'\w+',query,flags=re.UNICODE)
    if words:
        conditions.append('food_search MATCH ?');values.append(' AND '.join('"'+w+'"*' for w in words))
    for key in ('category_id','main_food_id'):
        if args.get(key):
            if key=='category_id':conditions.append('EXISTS (SELECT 1 FROM food_category_links l WHERE l.food_id=f.id AND l.category_id=?)')
            else:conditions.append('s.'+key+'=?')
            values.append(args[key])
    where=' WHERE '+' AND '.join(conditions) if conditions else ''
    base=' FROM food_search s JOIN foods f ON f.id=s.rowid'
    db=get_db();total=db.execute('SELECT COUNT(*)'+base+where,values).fetchone()[0]
    rows=db.execute('SELECT f.data'+base+where+' ORDER BY f.id LIMIT ? OFFSET ?',values+[size,(page-1)*size]).fetchall()
    manifest=read_json('food_images.json',{})
    return {'foods':[enrich(json.loads(row['data']),manifest) for row in rows],'total':total,'page':page,'page_size':size,'has_more':page*size<total}
