import React,{useEffect,useState} from 'react';
import {Plus} from 'lucide-react';
import {vehicleUsage} from './CustomerForms';
type Quota={vehicle_count:number;vehicle_limit:number|null;can_create:boolean;remaining:number|null};
export function CustomerVehicleCreate({api,reload,onCreated}:{api:(path:string,method?:string,body?:unknown)=>Promise<any>;reload:number;onCreated:(id:string)=>Promise<void>}){
 const [quota,Q]=useState<Quota|null>(null),[open,O]=useState(false),[busy,B]=useState(false),[error,E]=useState(''),[message,M]=useState('');
 useEffect(()=>{let active=true;api('/customer/vehicle-quota').then(q=>{if(active){Q(q);E('')}}).catch(e=>{if(active)E(e.message)});return()=>{active=false}},[reload]);
 return <article className="panel customer-vehicle-create"><div className="panel-head"><div><h3>Dein Fahrzeugbestand</h3><p className="muted">{quota?vehicleUsage(quota):'Kontingent wird geladen …'}</p></div><button disabled={busy||!quota?.can_create} onClick={()=>{O(!open);M('');E('')}} aria-expanded={open} aria-controls="customer-vehicle-create-form"><Plus size={17}/>Neues Fahrzeug anlegen</button></div>
  {quota&&!quota.can_create&&<p className="notice" role="status">Dein Fahrzeuglimit ist erreicht. Bitte wende dich für eine Erhöhung an die Administration.</p>}
  {open&&<form id="customer-vehicle-create-form" onSubmit={async e=>{e.preventDefault();const form=e.currentTarget,fields=new FormData(form);B(true);E('');M('');try{const result=await api('/vehicles','POST',{name:fields.get('name'),imei:fields.get('imei')});form.reset();O(false);M('Fahrzeug angelegt. Es wird in deiner Fahrzeugtabelle angezeigt.');await onCreated(result.id)}catch(e:any){E(e.message)}finally{try{Q(await api('/customer/vehicle-quota'))}catch{}B(false)}}}>
   <div className="form-row"><label>Fahrzeugname<input name="name" required maxLength={100}/></label><label>Tracker-IMEI<input name="imei" pattern="[0-9]{15}" maxLength={15} required inputMode="numeric"/></label></div>
   <p className="muted small">Die Zuordnung zu deinem Kundenkonto erfolgt automatisch. Die Datenquelle und den Zugang zu GPS-Server.net richtet deine Administration ein.</p>
   <div className="tracking-presets"><button disabled={busy||!quota?.can_create}>{busy?'Wird angelegt …':'Fahrzeug anlegen'}</button><button type="button" className="secondary" disabled={busy} onClick={()=>O(false)}>Abbrechen</button></div>
  </form>}{error&&<p className="notice error" role="alert">{error}</p>}{message&&<p role="status">{message}</p>}
 </article>
}
