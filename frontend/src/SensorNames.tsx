import React,{useEffect,useState} from 'react';
export type SensorDefinition={key:string;label:string;custom_label:string;default_label:string;unit:string;parameter:string;scale:number;offset:number;invalid:number[]};
export function SensorNames({sensors,onSave}:{sensors:SensorDefinition[];onSave:(labels:Record<string,string>)=>Promise<void>}){
 const [labels,setLabels]=useState<Record<string,string>>({}),[busy,B]=useState(false),[dirty,D]=useState(false),[error,E]=useState(''),[saved,S]=useState(false);
 useEffect(()=>{setLabels(Object.fromEntries(sensors.map(s=>[s.key,s.custom_label||''])));D(false)},[sensors]);
 return <article className="panel sensor-config">
  <span className="eyebrow">FAHRZEUGKONFIGURATION</span><h3>Sensorbezeichnungen</h3>
  <p className="muted">Benenne die GPS-Server-Sensoren passend zu ihrem Einbauort. Die Bezeichnungen gelten für dieses Fahrzeug und erscheinen in Übersicht und Verlauf. Ein leeres Feld verwendet den Standardnamen.</p>
  <form onSubmit={async e=>{
   e.preventDefault();B(true);E('');S(false);
   try{await onSave(labels);D(false);S(true)}catch(e:any){E(e.message)}finally{B(false)}
  }}>
   <div className="sensor-name-grid">{sensors.map(sensor=><label key={sensor.key}>
    {sensor.default_label}<span className="muted small">{sensor.unit}</span>
    <input aria-label={`Bezeichnung für ${sensor.default_label}`} maxLength={80} placeholder={sensor.default_label} value={labels[sensor.key]||''} onChange={e=>{setLabels({...labels,[sensor.key]:e.target.value});D(true);S(false)}}/>
   </label>)}</div>
   <div className="sensor-name-actions">
    <button disabled={busy||!dirty}>{busy?'Wird gespeichert …':'Sensorbezeichnungen speichern'}</button>
    <button type="button" className="secondary" disabled={busy} onClick={()=>{setLabels(Object.fromEntries(sensors.map(s=>[s.key,''])));D(true);S(false)}}>Standardnamen einsetzen</button>
   </div>
   {error&&<div className="notice error" role="alert">{error}</div>}
   {saved&&<p className="sensor-name-saved" role="status">Sensorbezeichnungen gespeichert.</p>}
  </form>
 </article>
}
