import React,{useState} from 'react';
import {BatteryCharging} from 'lucide-react';
import {Chart} from './Chart';
import {formatDateTime,instant} from './regional';
import {useRegional} from './RegionalContext';
export function EnergyPanel({values,rows}:{values:any[];rows:any[]}){
 const region=useRegional(),[chosen,C]=useState('');const selected=values.some(v=>v.id===chosen)?chosen:values[0]?.id||'';
 const points=new Map<string,any>();for(const row of rows){const metrics=row.metrics||{};if(!row.at)continue;const existing=points.get(row.at)||{at:row.at,metrics:{}};Object.assign(existing.metrics,metrics);points.set(row.at,existing)}
 const chart=Array.from(points.values()).filter(r=>r.metrics[selected]).sort((a,b)=>(instant(a.at)?.getTime()||0)-(instant(b.at)?.getTime()||0));
 return <article className="panel energy-panel"><span className="eyebrow">ENERGIE IM FAHRZEUG</span><h3>Direkte Energiedaten</h3><p className="muted small">Victron und freigegebene Energie-Sensoren deiner Telematikverbindungen.</p>{!values.length?<p className="empty">Noch keine Energiekanäle konfiguriert.</p>:<><div className="metric-grid">{values.map(v=>{const available=typeof v.value==='number'&&Number.isFinite(v.value)&&v.quality==='valid';return <article className="metric-card" key={v.id}><div className="metric-heading"><span>{v.label}</span><BatteryCharging size={20}/></div><div className="metric-value">{available?v.value.toLocaleString(region.locale,{maximumFractionDigits:2}):'—'}<span>{v.unit}</span></div><p className="muted small">{v.source} · {available?formatDateTime(v.at,region):v.quality==='stale'?'Messwert veraltet':'Noch kein Messwert'}</p></article>})}</div><label>Energie-Messwert<select value={selected} onChange={e=>C(e.target.value)}>{values.map(v=><option key={v.id} value={v.id}>{v.label} · {v.unit}</option>)}</select></label><Chart rows={chart} metric={selected} unit={values.find(v=>v.id===selected)?.unit}/></>}</article>
}
