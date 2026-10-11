const categoryMatches=(f,id)=>f.category_id===id||(f.associated_category_ids||[]).includes(id)||(f.category_associations||[]).some(n=>'master_'+n.toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'')===id);
export const EMPTY_SELECTION={categoryId:null,mainFoodId:null,varietyId:null};
export function buildHierarchy(catalog){
 const categories=new Map(),mainFoods=new Map();
 for(const f of catalog){
  if(!f.category_id||!f.main_food_id)continue;
  categories.set(f.category_id,{id:f.category_id,name:f.category});
  mainFoods.set(f.category_id+':'+f.main_food_id,{id:f.main_food_id,categoryId:f.category_id,name:f.family,image:f.main_food_image||null,image_attribution:f.main_food_image_attribution||null});
 }
 return {categories:[...categories.values()],mainFoods:[...mainFoods.values()]};
}
export function transitionSelection(state,action,catalog){
 if(action.type==='category')return catalog.some(f=>f.category_id===action.id)?{categoryId:action.id,mainFoodId:null,varietyId:null}:EMPTY_SELECTION;
 if(action.type==='main')return catalog.some(f=>categoryMatches(f,state.categoryId)&&f.main_food_id===action.id)?{...state,mainFoodId:action.id,varietyId:null}:{...state,mainFoodId:null,varietyId:null};
 if(action.type==='variety')return catalog.some(f=>f.id===action.id&&categoryMatches(f,state.categoryId)&&f.main_food_id===state.mainFoodId)?{...state,varietyId:action.id}:{...state,varietyId:null};
 if(action.type==='food'){const f=catalog.find(f=>f.id===action.id);return f?{categoryId:f.category_id,mainFoodId:f.main_food_id,varietyId:f.id}:EMPTY_SELECTION}
 return state;
}
export function selectedFood(state,catalog){return catalog.find(f=>f.id===state.varietyId&&categoryMatches(f,state.categoryId)&&f.main_food_id===state.mainFoodId)||null}
export function visibleVarieties(state,catalog){return catalog.filter(f=>categoryMatches(f,state.categoryId)&&f.main_food_id===state.mainFoodId&&f.id===(f.canonical_id??f.id))}
export const NUTRIENTS=['calories','protein','carbs','fat','saturated_fat','fiber','sugar','sodium'];
export function multiplier(food,quantity,unit){const weights={g:1,ounce:28.349523125,pound:453.59237};if(weights[unit])return quantity*weights[unit]/food.grams;if(unit==='serving')return quantity;if(food.portion_units?.[unit])return quantity*food.portion_units[unit]/food.grams;if(unit==='ml'&&food.density_g_per_ml!=null)return quantity*food.density_g_per_ml/food.grams;return quantity;}
export function nutritionFor(food,quantity,unit){const m=multiplier(food,quantity,unit);return Object.fromEntries(NUTRIENTS.map(k=>[k,food[k]==null?null:Math.round(food[k]*m*100)/100]));}
export function mealTotals(items,catalog){const snapshots=items.map(item=>{const f=catalog.find(f=>f.id===item.food_id);return f?nutritionFor(f,item.quantity,item.unit):Object.fromEntries(NUTRIENTS.map(n=>[n,null]));});return Object.fromEntries(NUTRIENTS.map(k=>{const values=snapshots.map(n=>n[k]).filter(n=>n!=null);return [k,values.length?Math.round(values.reduce((a,b)=>a+b,0)*100)/100:items.length?null:0];}));}
export function mealCoverage(items,catalog){const snapshots=items.map(item=>{const f=catalog.find(f=>f.id===item.food_id);return f?nutritionFor(f,item.quantity,item.unit):{};});return Object.fromEntries(NUTRIENTS.map(k=>[k,{complete:snapshots.every(s=>s[k]!=null),known_items:snapshots.filter(s=>s[k]!=null).length,total_items:items.length}]));}
export function addMealItem(items,entry){const i=items.findIndex(x=>x.food_id===entry.food_id&&x.unit===entry.unit);if(i<0)return [...items,entry];return items.map((x,j)=>j===i?{...x,quantity:Math.round((Number(x.quantity)+Number(entry.quantity))*100)/100}:x)}
export function imageSource(record){return record?.image?.startsWith('/food-images/')?record.image:'/food-images/placeholder.svg'}
export function reviewCandidates(result){if(result.provider==='ollama')return result.detected||[];const byId=new Map();for(const x of [...(result.detected||[]),...(result.suggestions||[])])if(!byId.has(x.food_id))byId.set(x.food_id,x);return [...byId.values()]}
