import React,{useEffect,useRef,useState} from 'react';
import {MapPin,ArrowUpRight} from 'lucide-react';
import * as L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import type {Vehicle} from './VehicleConfiguration';
import {useRegional} from './RegionalContext';
import {formatDateTime} from './regional';
type Location={lat:number|null;lng:number|null;available:boolean;valid:boolean;at:string|null;source:string};
type Position={vehicle_id:string;location:Location|null;error?:string|null};

function MiniMap({location,name}:{location:Location;name:string}){
 const ref=useRef<HTMLDivElement>(null),[visible,V]=useState(false),[tileError,E]=useState(false);
 useEffect(()=>{if(!ref.current)return;const observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){V(true);observer.disconnect()}},{rootMargin:'100px'});observer.observe(ref.current);return()=>observer.disconnect()},[]);
 useEffect(()=>{
  if(!visible||!ref.current||location.lat===null||location.lng===null)return;
  E(false);const map=L.map(ref.current,{scrollWheelZoom:false,keyboard:false,zoomControl:true}).setView([location.lat,location.lng],13);
  map.attributionControl.setPrefix(false);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,referrerPolicy:'strict-origin',attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>'}).on('tileerror',()=>E(true)).addTo(map);
  L.circleMarker([location.lat,location.lng],{radius:9,color:'#79520f',weight:3,fillColor:'#c28a24',fillOpacity:location.valid ? .9 : .45,dashArray:location.valid?undefined:'3,3'}).addTo(map);
  const resize=new ResizeObserver(()=>map.invalidateSize());resize.observe(ref.current);
  return()=>{resize.disconnect();map.remove()};
 },[visible,location.lat,location.lng,location.valid]);
 return <div className="mini-map-frame"><div ref={ref} className="vehicle-mini-map" role="group" aria-label={`Positionskarte für ${name}`}/>{tileError&&<p className="map-tile-error">Einige Kartenkacheln konnten nicht geladen werden. Die Koordinaten bleiben verfügbar.</p>}</div>
}
export function VehiclePosition({vehicle,reload,loadPositions,summary}:{vehicle:Vehicle;reload:number;loadPositions:()=>Promise<{positions:Position[]}>;summary?:any}){
 const region=useRegional();
 const [record,P]=useState<Position|null>(null),[error,E]=useState(''),[busy,B]=useState(true);
 useEffect(()=>{
  let active=true;
  async function load(){try{const data=await loadPositions();if(active){P(data.positions.find(p=>p.vehicle_id===vehicle.id)||{vehicle_id:vehicle.id,location:null});E('')}}catch(e:any){if(active)E(e.message)}finally{if(active)B(false)}}
  if(!vehicle.tracking_enabled){P(null);B(false);return()=>{active=false}}
  B(true);load();const timer=setInterval(load,60000);return()=>{active=false;clearInterval(timer)};
 },[vehicle.id,vehicle.tracking_enabled,reload,loadPositions]);
 if(!vehicle.tracking_enabled)return null;
 const selected=record?.vehicle_id===vehicle.id?record:null,location=selected?.location,available=location?.available&&location.lat!==null&&location.lng!==null;
 const num=(v:any,unit:string,digits=1)=>typeof v==='number'&&Number.isFinite(v)?`${v.toLocaleString(region.locale,{maximumFractionDigits:digits})} ${unit}`:'—';
 const details=[['Adresse',summary?.address||'—'],['Position',available?`${location!.lat!.toFixed(6)}, ${location!.lng!.toFixed(6)}`:'—'],['Höhe',num(summary?.altitude_m,'m')],['Winkel',num(summary?.angle_deg,'°')],['Nächste Zone',summary?.nearest_zone?`${summary.nearest_zone.name} (${num(summary.nearest_zone.distance_km,'km',2)})`:'Keine Zone freigegeben/verfügbar'],['Nächster Ort',summary?.nearest_marker?`${summary.nearest_marker.name} (${num(summary.nearest_marker.distance_km,'km',2)})`:'Kein Ort freigegeben/verfügbar']];
 return <article className="panel overview-position-panel" aria-label={`Position von ${vehicle.name}`}><span className="eyebrow">STANDORT</span><h3>Letzte Position</h3>{error&&<p className="notice error" role="alert">{error}</p>}
   {available?<><MiniMap location={location!} name={vehicle.name}/><div className="position-caption"><MapPin size={17}/><strong>{location!.valid?'Letzte bestätigte Position':'Letzte gemeldete Position'}</strong></div>{!location!.valid&&<p className="position-warning">GPS-Fix nicht bestätigt – keine aktuelle Ortung.</p>}<p className="muted small position-time">Datensatz: {formatDateTime(location!.at,region)}</p><a className="map-external-link" target="_blank" rel="noopener noreferrer" href={`https://www.openstreetmap.org/?mlat=${location!.lat}&mlon=${location!.lng}#map=16/${location!.lat}/${location!.lng}`}>Größere Karte öffnen<ArrowUpRight size={15}/></a></>:<div className="map-placeholder"><MapPin size={27}/><p>{busy?'Position wird geladen …':error||selected?.error?'Position derzeit nicht abrufbar':'Keine Positionsdaten verfügbar'}</p></div>}
   <dl className="location-details">{details.map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>{summary?.context_error&&<p className="muted small">Adresse oder Ortsangaben derzeit nicht vollständig abrufbar.</p>}
  </article>
}
