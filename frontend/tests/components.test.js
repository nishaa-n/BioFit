import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createRequire} from 'node:module';
import {buildSync} from 'esbuild';
import {JSDOM} from 'jsdom';
import React,{act} from 'react';
import {createRoot} from 'react-dom/client';
import {mealTotals} from '../src/components/foodModel.js';
const require=createRequire(import.meta.url);
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'biofit-component-tests-'));
const componentPath=new URL('../src/components/MealBuilder.jsx',import.meta.url).pathname;
const outfile=path.join(dir,'MealBuilder.cjs');
buildSync({entryPoints:[componentPath],outfile,bundle:true,format:'cjs',platform:'node',loader:{'.css':'empty'},external:['react','react-dom','react-dom/client']});
// Temporary bundles resolve the project's installed React, not a second copy.
const Module=require('node:module');
const savedResolve=Module._resolveFilename;
const resolved=Object.fromEntries(['react','react-dom','react-dom/client'].map(name=>[name,require.resolve(name)]));
Module._resolveFilename=function(request,parent,...rest){if(request==='react'||request==='react-dom'||request==='react-dom/client')return resolved[request];return savedResolve.call(this,request,parent,...rest)};
const MealBuilder=require(outfile).default;
Module._resolveFilename=savedResolve;
const rows=JSON.parse(fs.readFileSync(new URL('../../data/catalogue.json',import.meta.url)));
const images=JSON.parse(fs.readFileSync(new URL('../../data/food_images.json',import.meta.url)));
const catalog=rows.map(f=>({...f,image:images.foods[f.id]?.path||null,main_food_image:images.main_foods[f.main_food_id]?.path||null}));
const food=name=>catalog.find(f=>f.name===name);
const byName=name=>[...document.querySelectorAll('button')].find(e=>e.getAttribute('aria-label')===name||e.textContent.trim()===name);
let root,dom,savedMeals;
async function render(remote=false,defaultRecommendations=[]){dom=new JSDOM('<div id="root"></div>',{url:'http://localhost'});globalThis.window=dom.window;globalThis.document=dom.window.document;globalThis.HTMLElement=dom.window.HTMLElement;globalThis.Event=dom.window.Event;globalThis.IS_REACT_ACT_ENVIRONMENT=true;savedMeals=[];
 globalThis.fetch=async(url,options)=>{const input=options?.body instanceof FormData?null:options?.body?JSON.parse(options.body):{};let data;
 if(url==='/api/foods/hierarchy')data=JSON.parse(fs.readFileSync(new URL('../../data/food_hierarchy.json',import.meta.url)));
 else if(url.startsWith('/api/foods?')){const params=new URL(url,'http://localhost').searchParams;const q=params.get('q')?.toLowerCase();const rows=catalog.filter(f=>(!q||f.name.toLowerCase().includes(q))&&(!params.get('main_food_id')||f.main_food_id===params.get('main_food_id')));data={foods:rows.slice(0,24),total:rows.length,page:1,page_size:24,has_more:rows.length>24};}
 else if(url==='/api/food/analyze')data={items:input.items,nutrition:mealTotals(input.items,catalog),recommendations:[{id:1,name:'Walking',minutes:20,calories:70}]};
 else if(url==='/api/meals'){savedMeals.push(input);data={id:1}}
 else if(url==='/api/food/upload-status')data={configured:false,provider:'ollama',model:'qwen2.5vl:3b',message:'Local Ollama is unavailable. Start ollama serve.',setup_commands:['ollama serve','ollama pull qwen2.5vl:3b']};

 else throw new Error('Unexpected test API '+url);
 return {ok:true,json:async()=>data};};
 root=createRoot(document.getElementById('root'));await act(async()=>root.render(React.createElement(MealBuilder,{catalog:remote?catalog.slice(0,24):catalog,remote,defaultRecommendations,run:fn=>fn(),refresh:async()=>{},notify:()=>{},onVideo:()=>{},onLog:()=>{}})));
}
async function click(name){const button=byName(name);assert(button,'Missing control: '+name);await act(async()=>button.dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true})));}
async function settle(){await act(async()=>new Promise(resolve=>setTimeout(resolve,320)))}
async function cleanup(){await act(async()=>root.unmount());dom.window.close();}
test('Remote food tables load records absent from the first catalogue page',async()=>{await render(true);try{await click('South Indian');await click('Idli');await settle();await click('Add Rava Idli');await settle();assert.equal(document.querySelectorAll('.am-meal-table tbody tr').length,1);assert.equal(document.querySelector('.am-calorie-ring strong').textContent,'72');assert.equal(document.querySelectorAll('.add-meal-reference img').length,0);}finally{await cleanup()}});
test('Reference layout adds multiple foods, changes categories and saves the correct total',async()=>{await render();try{await click('South Indian');await click('Add Masala Dosa');await click('Idli');await click('Add Plain Idli');await click('Fruits');await click('Add Cavendish Banana');await settle();assert.equal(document.querySelectorAll('.am-meal-table tbody tr').length,3);assert.equal(document.querySelector('.am-calorie-ring strong').textContent,'488');assert(document.querySelector('.am-exercises').textContent.includes('Walking'));await click('Add to My Meal');assert.equal(savedMeals.length,1);assert.equal(mealTotals(savedMeals[0].items,catalog).calories,488);assert.equal(document.querySelectorAll('.add-meal-reference img').length,0);}finally{await cleanup()}});
test('Text-only rows retain portion editing, removal and clear all',async()=>{await render();try{await click('South Indian');await click('Idli');await click('Add Rava Idli');await click('Edit Rava Idli');assert(document.querySelector('.am-portion').textContent.includes('Rava Idli'));await click('Increase quantity');await click('Update Food');await settle();assert.equal(document.querySelector('.am-calorie-ring strong').textContent,'144');await click('Remove Rava Idli');assert.equal(document.querySelector('.am-calorie-ring strong').textContent,'0');await click('Add Rava Idli');await click('Clear All');assert.equal(document.querySelector('.am-calorie-ring strong').textContent,'0');assert.equal(document.querySelectorAll('.add-meal-reference img').length,0);}finally{await cleanup()}});
test('Unavailable local vision shows setup and allows manual food selection without invented results',async()=>{await render();try{await click('Analyze photo / file');assert(document.querySelector('.am-upload-status').textContent.includes('ollama serve'));assert(byName('Identify Foods & Calculate').disabled);assert(!document.querySelector('.am-upload-consent'));assert.equal(document.querySelectorAll('.mb-scan-item').length,0);await click('South Indian');await click('Add Masala Dosa');await settle();assert(document.querySelector('.am-meal-table').textContent.includes('Masala Dosa'));await click('Check connection');assert(document.querySelector('.am-upload-status').textContent.includes('qwen2.5vl:3b'));}finally{await cleanup()}});
test('Exercise cards stay visible before food is added, with photos only in exercise previews',async()=>{await render(false,[{id:1,name:'Walking',minutes:10,calories:35,weight:70,image:'/exercise-images/walking.jpg',videos:[]}]);try{assert(document.querySelector('.am-exercise-card').textContent.includes('Walking'));assert.equal(document.querySelectorAll('.am-exercise-preview img').length,1);assert.equal(document.querySelectorAll('.am-family img,.am-meal-table img').length,0);assert.equal(document.querySelector('.am-calorie-ring strong').textContent,'0');}finally{await cleanup()}});
process.on('exit',()=>fs.rmSync(dir,{recursive:true,force:true}));
