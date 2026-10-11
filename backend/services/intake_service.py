"""Shared immutable saved-meal accounting for analytics and planning."""
from datetime import datetime
from zoneinfo import ZoneInfo
from services.food_service import NUTRIENTS,aggregate_nutrition

def meal_coverage(meal):
    stored=meal.get('nutrition_coverage')
    if stored:return stored
    items=meal.get('items',[])
    if items and all('nutrition' in x for x in items):
        _,coverage=aggregate_nutrition([x['nutrition'] for x in items]);return coverage
    return {n:{'complete':meal.get('nutrition',{}).get(n) is not None} for n in NUTRIENTS}

def intake(meals):
    # SQL normally returns unique IDs; protect downstream callers from duplicate rows.
    unique={m.get('id',('row',i)):m for i,m in enumerate(meals)};records=list(unique.values())
    totals,coverage=aggregate_nutrition([m.get('nutrition',{}) for m in records])
    for n in NUTRIENTS:coverage[n]['complete']=coverage[n]['complete'] and all(meal_coverage(m)[n]['complete'] for m in records)
    missing=[n for n in NUTRIENTS if not coverage[n]['complete']]
    return {'nutrition':totals,'nutrition_coverage':coverage,'calories_complete':coverage['calories']['complete'],'nutrition_complete':not any(n in missing for n in NUTRIENTS if n!='caffeine'),'missing_nutrients':missing,'meal_count':len(records)}

def local_date(timestamp,timezone):
    parsed=datetime.fromisoformat(timestamp)
    if parsed.tzinfo is not None:parsed=parsed.astimezone(ZoneInfo(timezone))
    return parsed.date().isoformat()

def daily_intake(meals,profile,date=None):
    timezone=profile.get('timezone','Asia/Kolkata');today=date or datetime.now(ZoneInfo(timezone)).date().isoformat()
    selected=[m for m in meals if local_date(m['created_at'],timezone)==today]
    return {**intake(selected),'date':today,'meals':selected}
