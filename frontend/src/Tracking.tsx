import React,{useEffect,useRef,useState} from 'react';
import * as L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {useRegional} from './RegionalContext';
import {formatDateTime,localInput,parseLocalInput} from './regional';
type Point={at:string;lat:number;lng:number;speed:number|null;source:string;source_name?:string;gps_valid:boolean|null};

function RouteMap({segments}:{segments:Point[][]}){
 const region=useRegional();
 const ref=useRef<HTMLDivElement>(null),[error,E]=useState(false);
 useEffect(()=>{
  if(!ref.current)return;E(false);
  const map=L.map(ref.current,{scrollWheelZoom:false}).setView([51,10],5);map.attributionControl.setPrefix(false);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>'}).on('tileerror',()=>E(true)).addTo(map);
  const all=segments.flat();
  for(const segment of segments.filter(s=>s.length>1)){
   L.polyline(segment.map(p=>[p.lat,p.lng] as L.LatLngTuple),{color:'#8a5c14',weight:4,opacity:.85}).addTo(map);
  }
  for(const [index,p] of all.entries()){
   const first=index===0,last=index===all.length-1;
   if(all.length>1500&&!first&&!last)continue;
   const node=document.createElement('span');node.textContent=`${first?'Start · ':last?'Ende · ':''}${formatDateTime(p.at,region)} · ${p.speed??'–'} km/h · ${p.source_name||(p.source==='gps'?'GPS-Server.net':'Teltonika direkt')}${p.gps_valid===null?' · Positionsqualität unbekannt':''}`;
   L.circleMarker([p.lat,p.lng],{radius:first||last?7:3,color:last?'#8a391c':'#5c441a',fillColor:first?'#b9d1a1':last?'#e4ad7a':'#d7b05b',fillOpacity:1,weight:2}).bindPopup(node).addTo(map);
  }
  if(all.length)map.fitBounds(L.latLngBounds(all.map(p=>[p.lat,p.lng] as L.LatLngTuple)),{padding:[30,30],maxZoom:15});
  const observer=new ResizeObserver(()=>map.invalidateSize());observer.observe(ref.current);
  return()=>{observer.disconnect();map.remove()};
 },[segments,region.locale,region.timezone]);
 return <><div className="tracking-map" ref={ref} aria-label="Karte mit Streckenverlauf" role="group"/>{error&&<p className="notice">Kartenkacheln teilweise nicht erreichbar.</p>}</>
}
export function Tracking({vehicleId,reload,api}:{vehicleId:string;reload:number;api:(path:string,method?:string,body?:unknown)=>Promise<any>}){
 const region=useRegional(),initial=()=>({start:new Date(Date.now()-86400000).toISOString(),end:new Date().toISOString()});
 const [range,R]=useState(initial),[start,S]=useState(()=>localInput(range.start,region)),[end,E]=useState(()=>localInput(range.end,region)),[data,D]=useState<any>(null),[error,Error]=useState(''),[busy,B]=useState(false),[folds,F]=useState({start:'',end:''}),[needed,N]=useState({start:false,end:false});
 useEffect(()=>{S(localInput(range.start,region));E(localInput(range.end,region))},[region.locale,region.timezone]);
 useEffect(()=>{
  if(!vehicleId)return;let active=true;B(true);D(null);Error('');
  api(`/vehicles/${vehicleId}/tracking?start=${encodeURIComponent(range.start)}&end=${encodeURIComponent(range.end)}`).then(d=>{if(active)D(d)}).catch(e=>{if(active)Error(e.message)}).finally(()=>{if(active)B(false)});
  return()=>{active=false};
 },[vehicleId,range,reload]);
 return <article className="panel tracking-panel"><div className="panel-head"><div><span className="eyebrow">DEINE STRECKE</span><h3>Tracking</h3></div><span className="badge light">{region.timezone}</span></div><p className="muted small">Zeitraum im Landesformat · Eingabe mit 24-Stunden-Uhrzeit. Beispiel: {localInput('2026-11-22T13:45:00Z',region)}</p><form className="tracking-filter" onSubmit={async e=>{e.preventDefault();B(true);Error('');try{const converted=await api(`/vehicles/${vehicleId}/tracking-range`,'POST',{start:parseLocalInput(start,region),end:parseLocalInput(end,region),start_fold:folds.start===''?null:Number(folds.start),end_fold:folds.end===''?null:Number(folds.end)});R(converted);N({start:false,end:false})}catch(e:any){Error(e.message);if(e.message.includes('zweimal'))N(n=>({...n,start:n.start||e.message.includes('Beginn'),end:n.end||e.message.includes('Ende')}))}finally{B(false)}}}>
 <label>Von · Ortszeit<input aria-label="Tracking von" lang={region.locale} value={start} onChange={e=>{S(e.target.value);F({...folds,start:''});N({...needed,start:false})}} required/></label><label>Bis · Ortszeit<input aria-label="Tracking bis" lang={region.locale} value={end} onChange={e=>{E(e.target.value);F({...folds,end:''});N({...needed,end:false})}} required/></label>
 {(['start','end'] as const).map(key=>needed[key]&&<label key={key}>Zeitumstellung · {key==='start'?'Beginn':'Ende'}<select aria-label={`Zeitumstellung ${key==='start'?'Beginn':'Ende'}`} value={folds[key]} required onChange={e=>F({...folds,[key]:e.target.value})}><option value="">Vorkommen wählen</option><option value="0">Erstes Vorkommen · vor Zurückstellen</option><option value="1">Zweites Vorkommen · nach Zurückstellen</option></select></label>)}
 <button disabled={busy||!vehicleId}>Verlauf anzeigen</button></form><div className="tracking-presets">{[[1,'24 Stunden'],[7,'7 Tage'],[30,'30 Tage'],[90,'90 Tage']].map(([days,title])=><button type="button" className="secondary" key={days} onClick={()=>{const e=new Date().toISOString(),s=new Date(Date.now()-Number(days)*86400000).toISOString();S(localInput(s,region));E(localInput(e,region));F({start:'',end:''});N({start:false,end:false});R({start:s,end:e})}}>{title}</button>)}</div>{busy&&<p role="status">Positionsdaten werden geladen …</p>}{error&&<p className="notice error" role="alert">{error}</p>}{data&&<><div className="tracking-stats"><span><strong>{data.points.toLocaleString('de-DE')}</strong> Positionen</span><span><strong>{data.distance_km.toLocaleString('de-DE')} km</strong> verbundene Teilstrecken · näherungsweise</span><span>GPS-Cache: {data.coverage.completed_days} / {data.coverage.expected_days} Tage geprüft</span></div><RouteMap segments={data.segments}/>{!data.points&&<p className="notice">Keine darstellbaren Positionen im Zeitraum vorhanden.</p>}{data.coverage.completed_days<data.coverage.expected_days&&<p className="notice" role="status">Der GPS-Cache ist für diesen Zeitraum noch unvollständig. Der Hintergrundimport ergänzt die verfügbaren Daten.</p>}<p className="muted small">Lücken über 30 Minuten, ungültige Positionen und unplausible Sprünge unterbrechen die Linie. {data.unconfirmed_points>0?`${data.unconfirmed_points} Positionen ohne bestätigte GPS-Qualität. `:''}Einzelne Punkte zeigen Zeit und Geschwindigkeit beim Antippen. GPS-Cache {data.retention.gps_cache_days} Tage · Teltonika-Rohdaten {data.retention.teltonika_raw_days} Tage.</p></>}</article>
}
