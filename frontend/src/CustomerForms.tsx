import React,{useEffect,useState} from 'react';
import {RegionalFields,RegionalContext} from './RegionalContext';
import {DEFAULT_REGIONAL} from './regional';
import {RetentionFields,retentionDefaults} from './RetentionFields';
export const vehicleUsage=(customer:any)=>`${customer.vehicle_count??0} / ${customer.vehicle_limit??'unbegrenzt'} Fahrzeuge`;
export function CustomerForm({onSave,existing={}}:{onSave:(b:any)=>void;existing?:any}){
 const [regional,Regional]=useState(existing.regional||DEFAULT_REGIONAL);useEffect(()=>Regional(existing.regional||DEFAULT_REGIONAL),[existing.id]);
 const [retention,R]=useState(existing.retention||retentionDefaults);
 useEffect(()=>R(existing.retention||retentionDefaults),[existing.id]);
 return <RegionalContext.Provider value={regional}><form key={existing.id||'new'} onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget),limit=String(f.get('vehicle_limit')??'').trim();f.delete('vehicle_limit');onSave({...Object.fromEntries(f),vehicle_limit:limit===''?null:Number(limit),retention,regional})}}>
  <label>Firma / Kunde<input name="name" defaultValue={existing.name||''} required/></label><label>Ansprechpartner<input name="contact" defaultValue={existing.contact||''}/></label>
  <div className="form-row"><label>E-Mail<input name="email" type="email" defaultValue={existing.email||''}/></label><label>Telefon<input name="phone" defaultValue={existing.phone||''}/></label></div>
  <label>Interne Notiz<textarea name="notes" defaultValue={existing.notes||''}/></label><label>Status<select name="status" defaultValue={existing.status||'pilot'}><option value="pilot">Pilot</option><option value="active">Aktiv</option><option value="inactive">Inaktiv</option></select></label>
  <label>Maximale Fahrzeuge<input name="vehicle_limit" type="number" min="0" max="100000" step="1" defaultValue={existing.vehicle_limit??''} placeholder="Unbegrenzt"/><small className="muted">Leer = unbegrenzt · 0 = keine weiteren Fahrzeuge. Aktueller Bestand: {existing.vehicle_count??0}. Bestehende Fahrzeuge bleiben bei einer Absenkung erhalten.</small></label>
  <RegionalFields value={regional} onChange={Regional}/><RetentionFields values={retention} onChange={R}/><button>Kunden speichern</button>
 </form></RegionalContext.Provider>
}
export function VehicleForm({customers,onSave}:{customers:any[];onSave:(b:any)=>Promise<void>}){
 const [selected,S]=useState(''),[busy,B]=useState(false),[error,E]=useState(''),[message,M]=useState('');
 const customer=customers.find(c=>c.id===(selected||customers[0]?.id)),full=customer?.vehicle_limit!==null&&customer?.vehicle_limit!==undefined&&(customer.vehicle_count??0)>=customer.vehicle_limit;
 return <form onSubmit={async e=>{e.preventDefault();const form=e.currentTarget;B(true);E('');M('');try{await onSave(Object.fromEntries(new FormData(form)));form.reset();M('Fahrzeug angelegt. Es ist unter Fahrzeuge verfügbar.')}catch(e:any){E(e.message)}finally{B(false)}}}>
  <label>Kunde<select name="tenant_id" required value={customer?.id||''} onChange={e=>{S(e.target.value);E('');M('')}}>{customers.map(c=><option key={c.id} value={c.id}>{c.name} · {vehicleUsage(c)}</option>)}</select></label>
  {full&&<p className="notice" role="status">Fahrzeuglimit erreicht ({vehicleUsage(customer)}). Erhöhe zuerst das Limit beim Kunden.</p>}
  <label>Fahrzeugname<input name="name" required maxLength={100}/></label><label>Tracker-IMEI<input name="imei" pattern="[0-9]{15}" maxLength={15} required/></label>
  <label>Datenquelle<select name="source"><option value="gps_reference">GPS-Server.net Referenz</option><option value="hybrid">GPS-Server.net + goldi direkt</option><option value="direct">goldi direkt</option></select></label>
  <button disabled={busy||full||!customer}>{busy?'Wird angelegt …':'Fahrzeug anlegen'}</button>{error&&<p className="notice error" role="alert">{error}</p>}{message&&<p role="status">{message}</p>}
 </form>
}
