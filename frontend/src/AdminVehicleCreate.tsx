import React,{useState} from 'react';
import {Plus} from 'lucide-react';
import {VehicleForm} from './CustomerForms';

export function AdminVehicleCreate({customers,onSave}:{customers:any[];onSave:(body:any)=>Promise<void>}){
 const [open,O]=useState(false),[busy,B]=useState(false),[created,C]=useState(false);
 return <article className="panel customer-vehicle-create"><div className="panel-head"><div><h3>Fahrzeug hinzufügen</h3><p className="muted">Neues Fahrzeug anlegen und einem Kunden zuordnen.</p></div><button disabled={busy||!customers.length} aria-expanded={open} aria-controls="admin-vehicle-create-form" onClick={()=>{O(!open);C(false)}}><Plus size={17}/>Neues Fahrzeug anlegen</button></div>
 {!customers.length&&<p className="notice" role="status">Lege zuerst unter „Kunden &amp; CRM“ einen Kunden an.</p>}
 {open&&<div id="admin-vehicle-create-form"><VehicleForm customers={customers} onSave={async body=>{B(true);try{await onSave(body);O(false);C(true)}finally{B(false)}}}/><button type="button" className="secondary" disabled={busy} onClick={()=>O(false)}>Abbrechen</button></div>}
 {created&&<p role="status">Fahrzeug angelegt. Es wird in der Fahrzeugtabelle angezeigt.</p>}
 </article>
}
