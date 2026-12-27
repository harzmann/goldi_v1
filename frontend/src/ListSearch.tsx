import React from 'react';
const normalize=(value:unknown)=>String(value??'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase('de-DE').replace(/[:-]/g,'');
export function matchesSearch(query:string,...values:unknown[]){const text=normalize(values.join(' '));return normalize(query).trim().split(/\s+/).every(term=>text.includes(term))}
export function ListSearch({label,value,onChange,count,total,noun,filtered=false}:{label:string;value:string;onChange:(value:string)=>void;count:number;total:number;noun:string;filtered?:boolean}){
 return <div className="list-search"><label>{label}<input type="search" value={value} maxLength={160} placeholder="Bezeichnung, Quelle, Gerät oder MAC-Adresse" onChange={e=>onChange(e.target.value)}/></label><p className="muted small" role="status">{count} von {total} {noun}{count===0&&(value.trim()||filtered)?' · Keine Treffer':''}</p></div>
}
