import React,{useEffect,useState} from 'react';
import {useRegional} from './RegionalContext';
import {formatDateTime,nextCleanup} from './regional';
export const retentionDefaults={gps_cache_days:90,teltonika_raw_days:365,sensor_days:365};
export type Retention=Record<keyof typeof retentionDefaults,number|null>;
export const retentionTitles={gps_cache_days:'GPS-Server-Cache',teltonika_raw_days:'Teltonika-Rohdaten',sensor_days:'Sensordaten'};
export function RetentionFields({values,onChange,inherited}:{values:Retention;onChange:(v:Retention)=>void;inherited?:Retention}){
 const region=useRegional();
 return <fieldset className="retention-fields"><legend>Aufbewahrung in UTC-Kalendertagen</legend><p className="muted small">1 bis 365 Tage einschließlich heute. Nächste geplante Bereinigung: {formatDateTime(nextCleanup(),region)}. Danach bleibt nur die aktuelle bereinigte Datenbanksicherung.</p>{(Object.keys(retentionDefaults) as (keyof Retention)[]).map(k=><label key={k}>{retentionTitles[k]}<input type="number" min="1" max="365" step="1" required={!inherited} value={values[k]??''} placeholder={inherited?`Kundenstandard: ${inherited[k]} Tage`:''} onChange={e=>onChange({...values,[k]:e.target.value===''?null:Number(e.target.value)})}/>{inherited&&<small className="muted">Leer = Kundenstandard ({inherited[k]} Tage)</small>}</label>)}</fieldset>
}
export function CustomerRetention({api,onSave}:{api:(path:string,method?:string,body?:unknown)=>Promise<any>;onSave:()=>void}){
 const [values,V]=useState<Retention|null>(null),[message,M]=useState(''),[busy,B]=useState(false);
 useEffect(()=>{api('/customer/retention').then(V).catch(e=>M(e.message))},[]);
 return <details className="panel customer-retention"><summary>Aufbewahrungsregeln für deinen Kundenbestand</summary>{values&&<form onSubmit={async e=>{e.preventDefault();B(true);try{V(await api('/customer/retention','PUT',values));M('Kundenstandard gespeichert.');onSave()}catch(e:any){M(e.message)}finally{B(false)}}}><RetentionFields values={values} onChange={V}/><button disabled={busy}>Kundenstandard speichern</button></form>}{message&&<p role="status">{message}</p>}</details>
}
