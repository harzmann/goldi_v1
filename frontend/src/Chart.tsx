import React,{useEffect,useRef,useState} from 'react';
import {makeYScale} from './chartScale';
import {useRegional} from './RegionalContext';
import {formatDateTime,instant} from './regional';
type Row={at:string;metrics?:Record<string,{value?:number|null;unit?:string}>};
const summary=(value:number)=>value.toLocaleString('de-DE',{maximumSignificantDigits:10});
function timestamp(at:string){return instant(at)?.getTime()??NaN}

export function Chart({rows,metric,unit:explicitUnit}:{rows:Row[];metric:string;unit?:string}){
 const region=useRegional();
 const ref=useRef<HTMLDivElement>(null),[width,W]=useState(640);
 useEffect(()=>{if(!ref.current)return;const observer=new ResizeObserver(([entry])=>W(Math.max(220,Math.round(entry.contentRect.width))));observer.observe(ref.current);return()=>observer.disconnect()},[]);
 const values=rows.map(r=>r.metrics?.[metric]?.value).filter((v):v is number=>typeof v==='number'&&Number.isFinite(v));
 const scale=makeYScale(values),unit=explicitUnit??rows.find(r=>r.metrics?.[metric]?.unit)?.metrics?.[metric]?.unit??'';
 if(!scale)return <div ref={ref} className="empty">Für diesen Zeitraum liegen keine darstellbaren Messwerte vor.</div>;
 const low=values.reduce((a,b)=>Math.min(a,b)),high=values.reduce((a,b)=>Math.max(a,b));
 const left=Math.max(54,...scale.ticks.map(t=>scale.format(t).length*7.3+15),unit.length*7.3+15),right=12,top=30,bottom=204,height=240;
 const plotWidth=Math.max(20,width-left-right),y=(value:number)=>bottom-(value-scale.lower)/(scale.upper-scale.lower)*(bottom-top);
 const times=rows.map(r=>timestamp(r.at)),first=times[0],last=times[times.length-1];
 const segments:string[]=[];let segment:string[]=[];
 rows.forEach((row,i)=>{
  const value=row.metrics?.[metric]?.value;
  if(typeof value==='number'&&Number.isFinite(value)){
   const fraction=Number.isFinite(times[i])&&last>first?(times[i]-first)/(last-first):i/Math.max(1,rows.length-1);
   segment.push(`${left+fraction*plotWidth},${y(value)}`);
  }else if(segment.length){segments.push(segment.join(' '));segment=[]}
 });if(segment.length)segments.push(segment.join(' '));
 const withUnit=(value:number)=>summary(value)+(unit?' '+unit:'');
 return <div ref={ref} className="chart-container"><svg className="chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Messwertverlauf${unit?' in '+unit:''}`}>
  <text className="chart-y-unit" x={left-10} y={14} textAnchor="end">{unit||'Messwert'}</text>
  {scale.ticks.map(t=><g key={t} className="chart-y-tick"><line x1={left} x2={width-right} y1={y(t)} y2={y(t)} stroke="#e8dcc4"/><text x={left-10} y={y(t)} textAnchor="end" dominantBaseline="middle">{scale.format(t)}</text></g>)}
  <line className="chart-y-axis" x1={left} x2={left} y1={top} y2={bottom} stroke="#a18b64"/>
  {segments.map((points,i)=><polyline key={i} points={points} fill="none" stroke="#976311" strokeWidth="2.5" strokeLinejoin="round"/>)}
  <text x={left} y={229}><title>{formatDateTime(rows[0]?.at,region)}</title>{formatDateTime(rows[0]?.at,region,true)}</text><text x={width-right} y={229} textAnchor="end"><title>{formatDateTime(rows[rows.length-1]?.at,region)}</title>{formatDateTime(rows[rows.length-1]?.at,region,true)}</text>
 </svg><p className="muted small chart-summary">Minimum {withUnit(low)} · Maximum {withUnit(high)} · {values.length} Messpunkte · Anzeige {region.timezone}</p></div>
}
