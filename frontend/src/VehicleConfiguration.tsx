import React,{useEffect,useMemo,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {ArrowDownUp,ChevronLeft,ChevronRight,Search,Settings,X} from 'lucide-react';
import {RetentionFields,retentionDefaults,type Retention} from './RetentionFields';
import {SensorManagement} from './SensorManagement';
import {VehiclePhoto} from './VehiclePhoto';
import {ProviderContext} from './ProviderContext';
import type {SensorDefinition} from './SensorNames';
export type Vehicle={id:string;name:string;imei:string;source:string;provider_name:string;tenant_id:string;sensors:SensorDefinition[];tracking_enabled?:boolean;image_version?:string|null;vin?:string|null;regional?:import('./regional').Regional;retention?:{customer:Retention;override:Retention;effective:Retention}};
export const sourceName=(source:string)=>source==='gps_reference'?'GPS-Server.net':source==='hybrid'?'GPS + goldi direkt':'goldi direkt';
export type VehicleDraft={name:string;vin?:string;source:string;labels:Record<string,string>;mappings?:import('./SensorManagement').SensorMapping[];retention:Retention};

export function VehicleConfigurationGrid({vehicles,onConfigure}:{vehicles:Vehicle[];onConfigure:(id:string)=>void}){
 const [query,Q]=useState(''),[sort,S]=useState<'name'|'imei'|'source'>('name'),[descending,D]=useState(false),[page,P]=useState(0),[size,Z]=useState(10);
 const rows=useMemo(()=>{
  const search=query.trim().toLocaleLowerCase('de');
  return vehicles.filter(v=>(v.name+' '+v.imei+' '+sourceName(v.source)).toLocaleLowerCase('de').includes(search)).sort((a,b)=>{
   const av=sort==='source'?sourceName(a.source):a[sort],bv=sort==='source'?sourceName(b.source):b[sort];
   return av.localeCompare(bv,'de',{numeric:true})*(descending?-1:1);
  });
 },[vehicles,query,sort,descending]);
 const pages=Math.max(1,Math.ceil(rows.length/size)),current=Math.min(page,pages-1),visible=rows.slice(current*size,(current+1)*size);
 const order=(key:typeof sort)=>{if(sort===key)D(!descending);else{S(key);D(false)}P(0)};
 return <article className="panel fleet-grid-panel"><div className="fleet-toolbar"><div><h3>Fahrzeugkonfiguration</h3><p className="muted">Fahrzeug auswählen und über das Zahnrad rechts bearbeiten.</p></div><label className="fleet-search"><span>Fahrzeuge suchen</span><div><Search size={17} aria-hidden="true"/><input type="search" value={query} onChange={e=>{Q(e.target.value);P(0)}} placeholder="Name, IMEI oder Datenquelle"/></div></label></div>
  <div className="fleet-table-scroll"><table className="vehicle-data-grid"><caption className="sr-only">Fahrzeuge zur Konfiguration</caption><thead><tr>{([['name','Fahrzeug'],['imei','IMEI'],['source','Datenquelle']] as const).map(([key,title])=><th key={key} scope="col" aria-sort={sort===key?(descending?'descending':'ascending'):'none'}><button className="grid-sort" onClick={()=>order(key)}>{title}<ArrowDownUp size={14}/></button></th>)}<th scope="col">Sensoren</th><th scope="col" className="grid-actions">Bearbeiten</th></tr></thead><tbody>{visible.map(v=><tr key={v.id}><th scope="row">{v.name}</th><td className="imei-cell">{v.imei}</td><td>{sourceName(v.source)}</td><td>{v.sensors.length}</td><td className="grid-actions"><button className="icon-button" aria-label={`${v.name} konfigurieren`} title="Fahrzeug konfigurieren" onClick={()=>onConfigure(v.id)}><Settings size={19}/></button></td></tr>)}</tbody></table>{!visible.length&&<p className="empty">Keine passenden Fahrzeuge gefunden.</p>}</div>
  <div className="grid-pagination"><span>{rows.length?current*size+1:0}–{Math.min((current+1)*size,rows.length)} von {rows.length} Fahrzeugen</span><label>Zeilen pro Seite<select value={size} onChange={e=>{Z(Number(e.target.value));P(0)}}><option value={10}>10</option><option value={25}>25</option><option value={50}>50</option></select></label><div><button className="icon-button" aria-label="Vorherige Seite" disabled={current===0} onClick={()=>P(current-1)}><ChevronLeft size={18}/></button><span>Seite {current+1} von {pages}</span><button className="icon-button" aria-label="Nächste Seite" disabled={current+1>=pages} onClick={()=>P(current+1)}><ChevronRight size={18}/></button></div></div>
 </article>
}

const draft=(v:Vehicle):VehicleDraft=>({name:v.name,vin:v.vin||'',source:v.source,labels:Object.fromEntries(v.sensors.map(s=>[s.key,s.custom_label||''])),retention:v.retention?.override||{gps_cache_days:null,teltonika_raw_days:null,sensor_days:null}});
export function VehicleConfigurationDrawer({vehicle,admin,onClose,onSave,api,onVehicleUpdated}:{vehicle:Vehicle;admin:boolean;onClose:()=>void;onSave:(id:string,data:VehicleDraft)=>Promise<Vehicle>;api:(p:string,m?:string,b?:unknown)=>Promise<any>;onVehicleUpdated:(v:Vehicle)=>void}){
 const ref=useRef<HTMLDialogElement>(null),[values,V]=useState(()=>draft(vehicle)),[baseline,B]=useState(()=>JSON.stringify(draft(vehicle))),[busy,Busy]=useState(false),[error,E]=useState(''),[saved,S]=useState(false);
 const dirty=JSON.stringify(values)!==baseline;
 useEffect(()=>{const dialog=ref.current!,previous=document.activeElement as HTMLElement,overflow=document.body.style.overflow;document.body.style.overflow='hidden';dialog.showModal();return()=>{dialog.close();document.body.style.overflow=overflow;previous?.focus()}},[]);
 const edit=(next:VehicleDraft)=>{V(next);S(false)};
 return createPortal(<dialog className="vehicle-drawer" ref={ref} aria-labelledby="vehicle-config-title" onClose={onClose} onCancel={e=>{if(busy)e.preventDefault()}}>
  <header className="drawer-heading"><div><span className="eyebrow">FAHRZEUGKONFIGURATION</span><h2 id="vehicle-config-title">{vehicle.name}</h2></div><button type="button" className="icon-button" aria-label="Konfiguration schließen" onClick={()=>ref.current?.close()} disabled={busy}><X size={21}/></button></header>
  <form className="drawer-form" onSubmit={async e=>{
   e.preventDefault();Busy(true);E('');S(false);
   try{const updated=await onSave(vehicle.id,values);const next=draft(updated);V(next);B(JSON.stringify(next));S(true)}catch(e:any){E(e.message)}finally{Busy(false)}
  }}>
   <div className="drawer-content"><section><h3>Fahrzeugstammdaten</h3><label>Fahrzeugname<input required maxLength={100} value={values.name} onChange={e=>edit({...values,name:e.target.value})}/></label><label>Fahrgestell-Nr.<input maxLength={32} placeholder="Optional · sonst GPS-Server-Wert" value={values.vin||''} onChange={e=>edit({...values,vin:e.target.value})}/></label><dl className="vehicle-identity"><dt>IMEI</dt><dd>{vehicle.imei}</dd></dl><p className="muted small">Datenquellen werden unter „Geräte & Module“ zugeordnet.</p></section>
   <VehiclePhoto vehicle={vehicle} api={api} onChanged={onVehicleUpdated}/>
   <p className="notice">Telematikverbindungen und ihre Sensoren werden unter „Geräte & Module → Telematik & Tracker“ verwaltet.</p>
   {admin&&<ProviderContext vehicleId={vehicle.id} api={api}/>}
   <section><h3>Aufbewahrungsregeln</h3><RetentionFields values={values.retention} inherited={vehicle.retention?.customer||retentionDefaults} onChange={retention=>edit({...values,retention})}/></section></div><div className="drawer-footer">{error&&<div className="notice error" role="alert">{error}</div>}{saved&&<p className="sensor-name-saved" role="status">Konfiguration gespeichert.</p>}<div><button disabled={busy||!dirty}>{busy?'Wird gespeichert …':'Konfiguration speichern'}</button><button type="button" className="secondary" disabled={busy} onClick={()=>ref.current?.close()}>Schließen</button></div></div>
  </form>
 </dialog>,document.body)
}
