import React,{useState,useEffect} from 'react';
import {imageSource} from './foodModel';
export default function FoodImage({food,alt,className=''}){
 const primary=imageSource(food),placeholder='/food-images/placeholder.svg';
 const alternatives=(food?.image_alternatives||[]).filter(x=>typeof x==='string'&&x.startsWith('/food-images/'));
 const sources=[primary,...alternatives].filter(x=>x!==placeholder);
 const [attempt,setAttempt]=useState(0),[retry,setRetry]=useState(0);
 useEffect(()=>setAttempt(0),[primary]);
 const src=sources[attempt]||placeholder,unavailable=src===placeholder;
 return <><img key={primary+':'+retry} className={className} src={src} alt={unavailable?`Photo unavailable for ${alt||food?.name||'this food'}`:alt||food?.name||'Food photograph'} loading="lazy" decoding="async" onError={()=>setAttempt(a=>a+1)} title={food?.image_attribution?.artist?`${food.image_attribution.artist} · ${food.image_attribution.license}`:undefined}/>{unavailable&&sources.length>0&&<span role="button" tabIndex={0} className="image-retry" aria-label={'Retry photograph for '+(alt||food?.name)} onClick={e=>{e.stopPropagation();setAttempt(0);setRetry(n=>n+1)}} onKeyDown={e=>{if(e.key==='Enter'){e.stopPropagation();setAttempt(0);setRetry(n=>n+1)}}}>Retry photo</span>}</>;
}
