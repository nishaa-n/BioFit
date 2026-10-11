import React,{useEffect,useRef,useState} from 'react';
import {X,PlayCircle,ShieldCheck} from 'lucide-react';
let youtubeReady;
function loadPlayer(){
 if(window.YT?.Player) return Promise.resolve(window.YT);
 if(!youtubeReady) youtubeReady=new Promise((resolve,reject)=>{
  window.onYouTubeIframeAPIReady=()=>resolve(window.YT);
  const script=document.createElement('script');script.src='https://www.youtube.com/iframe_api';script.onerror=()=>{youtubeReady=null;reject(new Error('Video service could not be reached.'));};document.head.appendChild(script);
 });
 return youtubeReady;
}
export default function VideoModal({exercise,onClose,consent,onConsent}){
 const [index,setIndex]=useState(0),[error,setError]=useState(''),[ready,setReady]=useState(false);
 useEffect(()=>{setIndex(0);setError('');setReady(false)},[exercise.id]);
 const host=useRef(null),dialog=useRef(null),player=useRef(null); const video=exercise.videos?.[index];
 useEffect(()=>{const previous=document.activeElement;dialog.current?.focus();const handler=e=>{if(e.key==='Escape')onClose();if(e.key==='Tab'){const nodes=dialog.current.querySelectorAll('button,iframe');const first=nodes[0],last=nodes[nodes.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus();}}};document.addEventListener('keydown',handler);return()=>{document.removeEventListener('keydown',handler);previous?.focus();};},[]);
 useEffect(()=>{
  if(!video||!consent)return;
  let cancelled=false;setReady(false);setError('');const timer=setTimeout(()=>setError('The player could not connect. Check your internet connection or try another video.'),15000);
  loadPlayer().then(YT=>{if(cancelled)return;host.current.innerHTML='';const mount=document.createElement('div');host.current.appendChild(mount);player.current=new YT.Player(mount,{host:'https://www.youtube-nocookie.com',videoId:video.video_id,playerVars:{origin:window.location.origin,playsinline:1,rel:0},events:{onReady:()=>{clearTimeout(timer);setReady(true);setError('');player.current?.getIframe()?.setAttribute('sandbox','allow-scripts allow-same-origin allow-presentation');},onError:()=>{clearTimeout(timer);setError('Exercise video currently unavailable. Try another video or follow the instructions below.');}}});}).catch(e=>{clearTimeout(timer);setError(e.message);});
  return()=>{cancelled=true;clearTimeout(timer);player.current?.destroy();player.current=null;};
 },[video,consent]);
 return <div className="overlay" onClick={onClose}><section ref={dialog} tabIndex={-1} role="dialog" aria-modal="true" aria-label={`${exercise.name} video`} className="modal video-modal" onClick={e=>e.stopPropagation()}><div className="section-head"><div><span className="eyebrow">MOVE WITH CONFIDENCE</span><h2>{exercise.name}</h2></div><button className="icon-button" onClick={onClose} aria-label="Close video"><X/></button></div>{!video?<div className="empty"><PlayCircle size={40}/><h3>Exercise video currently unavailable.</h3><p>Follow the exercise instructions below.</p></div>:!consent?<div className="empty"><ShieldCheck size={40}/><h3>A little privacy check</h3><p>Playing a video connects to YouTube. Allow embedded videos to watch here.</p><button className="primary" onClick={onConsent}>Allow & load video</button></div>:<><div ref={host} className="video-frame"/>{!ready&&!error&&<p role="status">Connecting to the embedded player…</p>}{error&&<p className="notice">{error}</p>}<h3>{video.title}</h3>{exercise.videos.length>1&&<button className="secondary" onClick={()=>setIndex((index+1)%exercise.videos.length)}>Try another video</button>}</>}<div className="metrics-strip"><span>{exercise.minutes||20} min planned</span><span>{exercise.intensity} intensity</span><span>MET {exercise.met}</span></div><p>{exercise.description}</p><ol>{(exercise.instructions||[]).map((step,i)=><li key={i}>{step}</li>)}</ol><p>{exercise.safety}</p><button className="secondary" onClick={onClose}>Close Video</button></section></div>
}
