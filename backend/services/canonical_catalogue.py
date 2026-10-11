"""Canonical identities and parent families; source rows remain addressable for history."""
import hashlib,json,re,unicodedata
from collections import defaultdict

def normalize(value):
    value=unicodedata.normalize('NFKD',str(value)).casefold()
    value=''.join(c for c in value if not unicodedata.combining(c))
    return ' '.join(re.sub(r'[^a-z0-9]+',' ',value).split())

FAMILY_ALIASES={'apples':'Apple','mangoes':'Mango','bananas and plantains':'Banana','avocados':'Avocado','pears':'Pear','peaches and nectarines':'Peach','plums':'Plum','cherries':'Cherry','strawberries':'Strawberry','mutton goat and lamb':'Mutton, goat and lamb','beef and buffalo':'Beef and buffalo','individual fish species':'Fish','pizza varieties':'Pizza','pizza styles':'Pizza','pasta shapes':'Pasta','pasta preparations':'Pasta'}
SHAPES={'spaghetti','penne','fusilli','farfalle','rigatoni','macaroni','linguine','fettuccine','tagliatelle','pappardelle','ravioli','tortellini','lasagna','cannelloni','gnocchi','orecchiette','orzo'}
def family_name(food):
    name=normalize(food['name']);family=normalize(food.get('family',food['name']))
    if 'biryani' in name:return 'Biryani'
    if 'pizza' in name and not any(x in name for x in ('sauce','seasoning','topping')):return 'Pizza'
    if ('pasta' in name and 'sauce' not in name) or name.split(' ')[0] in SHAPES:return 'Pasta'
    if any(re.search(r'\b'+term+r'\b',name) for term in ('noodles','ramen','udon','soba','vermicelli')):return 'Noodles'
    for term in ('dosa','idli','uttapam','paratha','naan','kulcha','samosa'):
        if re.search(r'\b'+term+r'\b',name):return term.title()
    return FAMILY_ALIASES.get(family,food.get('family',food['name']).strip())

def canonicalize(records):
    groups=defaultdict(list);family_registry={}
    for f in records:
        # Raw/cooked, ingredients, branded IDs and cultivars remain separate.
        family=family_name(f)
        f['family']=family_registry.setdefault(normalize(family),family)
        f['main_food_id']='main_canonical_'+hashlib.sha256(normalize(f['family']).encode()).hexdigest()[:16]
        if 'canonical_name' not in f:f['canonical_name']=f['name'].strip()
        ingredients=f.get('ingredients',[])
        state=normalize(f.get('preparation_method') or f.get('preparation_state',''))
        if state in {'as named recipe not verified','as described not independently verified','as described',''}:state='unspecified'
        key=(normalize(f['canonical_name']),f.get('food_type','dish'),state,json.dumps(ingredients,sort_keys=True,ensure_ascii=False))
        if f.get('barcode'):key+=(f['barcode'],)
        # Different explicit measured source profiles cannot be silently merged.
        signature=tuple(f.get(k+'_per_100g',f.get(k)) for k in ('calories','protein','carbs','fat'))
        if f.get('nutrition_status')=='verified':key+=(signature,)
        source=f.get('nutrition_source',{})
        if source.get('provider')=='USDA FoodData Central' and normalize(source.get('description',''))==normalize(f['name']) and source.get('fdc_id'):
            key=('exact-source-reference',source['fdc_id'],normalize(f['name']))
        f['canonical_key']=hashlib.sha256(json.dumps(key,ensure_ascii=False).encode()).hexdigest()
        groups[f['canonical_key']].append(f)
    for group in groups.values():
        # Retain an existing active canonical ID where possible, otherwise use stable minimum.
        winner=min(group,key=lambda f:(f.get('food_type')=='source-reference',f.get('canonical_id',f['id'])!=f['id'],f['id']))
        aliases=set(winner.get('aliases',[]));categories=set(winner.get('category_associations',[]))
        for f in group:
            f['canonical_id']=winner['id'];aliases.update(f.get('aliases',[]));categories.add(f['category']);categories.update(f.get('category_associations',[]))
        winner['aliases']=sorted(aliases);winner['category_associations']=sorted(categories)
    return records
