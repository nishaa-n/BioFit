import React,{useEffect,useState} from 'react';
import {Droplets,X} from 'lucide-react';
import {api,post} from '../api';
export default function WaterReminder({enabled,onOpen}){
 const [visible,setVisible]=useState(false);
 useEffect(()=>{
  if(!enabled){setVisible(false);return;}
  let stopped=false,pending=false;
  const check=async()=>{if(pending||stopped)return;pending=true;try{
   const status=await api('/water/reminder');
   if(status.due&&!stopped){const claimed=await post('/water/reminder');if(claimed.reminded&&!stopped){setVisible(true);
    if('Notification' in window&&Notification.permission==='granted'){try{const n=new Notification('BioFit water reminder',{body:'It has been two hours. Take a water break and log your drink.',tag:'biofit-water-reminder'});n.onclick=()=>{window.focus();onOpen();n.close();};}catch{ /* In-app reminder remains available. */ }}
   }}
  }catch{ /* Retry on the next check if the local server is unavailable. */ }finally{pending=false;}};
  check();const timer=setInterval(check,60000);window.addEventListener('focus',check);
  return()=>{stopped=true;clearInterval(timer);window.removeEventListener('focus',check);};
 },[enabled]);
 if(!visible)return null;
 return <aside className="water-reminder-banner" role="status" aria-live="polite"><Droplets size={26}/><div><strong>Time for a water break</strong><p>Your two-hour reminder: drink some water when you need it.</p></div><button className="secondary" onClick={()=>{setVisible(false);onOpen();}}>Log water</button><button className="icon-button" aria-label="Dismiss water reminder" onClick={()=>setVisible(false)}><X size={18}/></button></aside>;
}
export function BrowserWaterNotifications(){
 const supported=typeof window!=='undefined'&&'Notification' in window;
 const [permission,setPermission]=useState(supported?Notification.permission:'unsupported');
 return <><button type="button" className="secondary" disabled={!supported||permission==='granted'||permission==='denied'} onClick={async()=>{try{setPermission(await Notification.requestPermission());}catch{setPermission('unsupported');}}}>{permission==='granted'?'Browser notifications enabled':'Enable browser water notifications'}</button><p className="micro-note">{permission==='denied'?'Notifications are blocked. Allow them in your browser’s site settings, or use the in-app reminders.':!supported?'Use in-app reminders in this browser.':'Reminders run while BioFit is open. Browser notifications also require permission; sleeping or closed browsers cannot deliver timed reminders.'}</p></>;
}
