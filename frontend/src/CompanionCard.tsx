import React,{useEffect,useState} from 'react';
import {photoUrl} from './VehiclePhoto';
import {useRegional} from './RegionalContext';
import {formatDateTime} from './regional';
const num=(n:any,unit='',digits=1)=>typeof n==='number'&&Number.isFinite(n)?`${n.toLocaleString('de-DE',{maximumFractionDigits:digits})}${unit?' '+unit:''}`:'—';
const age=(seconds:number|null)=>seconds===null?'Zeit unbekannt':seconds<60?`${seconds} s`:seconds<3600?`${Math.floor(seconds/60)} min`:seconds<86400?`${Math.floor(seconds/3600)} h ${Math.floor(seconds%3600/60)} min`:`${Math.floor(seconds/86400)} Tage ${Math.floor(seconds%86400/3600)} h`;
export function CompanionCard({vehicle,summary,provider}:{vehicle:any;summary:any;provider:any}){
 const region=useRegional();
 const [failed,F]=useState(false);useEffect(()=>F(false),[vehicle.image_version]);
 const entries=[['Kennzeichen',summary?.plate||'—'],['Fahrgestell-Nr.',vehicle.vin||summary?.vin||'—'],['IMEI',summary?.tracker_imei||vehicle.imei],['Kilometerzähler',num(summary?.odometer_km,'km')],['Status',summary?`${summary.online?'Online':'Offline'} · ${age(summary.age_seconds)} seit Empfang`:'Keine Tracker-Daten'],['Geschwindigkeit',num(summary?.speed_kmh,'km/h')],['Zeit (Position)',formatDateTime(summary?.position_at,region)],['Zeit (Server)',formatDateTime(summary?.server_at,region)]];
 const sensorEntries=(summary?.sensors||[]).map((s:any)=>[s.label,s.quality==='valid'&&typeof s.value==='number'?(s.kind==='binary'?(s.value===1?s.on_label:s.off_label):num(s.value,s.unit)):(s.quality==='stale'?'Messwert veraltet':'Noch kein Messwert'),s.id,s.source]);
 return <article className="hero dashboard-hero companion-card"><div className="companion-main"><span className="eyebrow">DEIN BEGLEITER</span><h2>{vehicle.name}</h2><p>{provider?.at?`Letzter Tracker-Datensatz: ${formatDateTime(provider.at,region)}`:'Noch keine Tracker-Daten'}</p><dl className="companion-details">{[...entries,...sensorEntries].map(([key,value,identifier,source])=><div key={identifier||key}><dt><span>{key}</span>{source&&<small style={{display:'block'}}>{source}</small>}</dt><dd>{value}</dd></div>)}</dl></div><div className="companion-visual">{vehicle.image_version&&!failed?<img src={photoUrl(vehicle)} alt={`Fahrzeug ${vehicle.name}`} onError={()=>F(true)}/>:<div className="camper" aria-hidden="true"><div className="camper-roof"/><div className="camper-body"><div className="camper-window"/><div className="camper-door"/><div className="camper-stripe"/></div><div className="wheel one"/><div className="wheel two"/></div>}</div></article>
}
