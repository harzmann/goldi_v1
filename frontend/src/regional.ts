export type Regional={country:string;locale:string;timezone:string};
export const DEFAULT_REGIONAL:Regional={country:'DE',locale:'de-DE',timezone:'Europe/Berlin'};
export const COUNTRIES:Record<string,[string,string,string]>={DE:['Deutschland','de-DE','Europe/Berlin'],AT:['Österreich','de-AT','Europe/Vienna'],CH:['Schweiz','de-CH','Europe/Zurich'],FR:['Frankreich','fr-FR','Europe/Paris'],NL:['Niederlande','nl-NL','Europe/Amsterdam'],BE:['Belgien','fr-BE','Europe/Brussels'],GB:['Großbritannien','en-GB','Europe/London'],US:['USA','en-US','America/New_York'],PL:['Polen','pl-PL','Europe/Warsaw'],ES:['Spanien','es-ES','Europe/Madrid'],IT:['Italien','it-IT','Europe/Rome']};
export function instant(value:any):Date|null{
 if(!value)return null;let date:Date;
 if(value instanceof Date)date=value;
 else if(typeof value==='string'){
  let iso=value.trim().replace(/^(\d{4}-\d{2}-\d{2})\s/,'$1T');
  if(/^\d{4}-\d{2}-\d{2}$/.test(iso))iso+='T00:00:00Z';
  else if(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(iso)&&!/(Z|[+-]\d{2}:?\d{2})$/i.test(iso))iso+='Z';
  date=new Date(iso);
 }else return null;
 return Number.isFinite(date.getTime())?date:null;
}
export function formatDateTime(value:any,region:Regional=DEFAULT_REGIONAL,short=false){
 const date=instant(value);if(!date)return '—';
 const options:Intl.DateTimeFormatOptions={timeZone:region.timezone,calendar:'gregory',year:short?undefined:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:short?undefined:'2-digit',timeZoneName:'short'};
 try{return new Intl.DateTimeFormat(region.locale,options).format(date)}catch{return new Intl.DateTimeFormat(DEFAULT_REGIONAL.locale,{...options,timeZone:DEFAULT_REGIONAL.timezone}).format(date)}
}
function inputFormatter(region:Regional){return new Intl.DateTimeFormat(region.locale,{timeZone:region.timezone,calendar:'gregory',numberingSystem:'latn',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})}
export function localInput(value:any,region:Regional=DEFAULT_REGIONAL){const date=instant(value);return date?inputFormatter(region).format(date):''}
export function parseLocalInput(value:string,region:Regional=DEFAULT_REGIONAL){
 if(/\b(am|pm)\b/i.test(value))throw Error('Die Uhrzeit in der 24-Stunden-Schreibweise eingeben.');
 const order=inputFormatter(region).formatToParts(new Date('2026-11-22T13:45:00Z')).filter(p=>['year','month','day','hour','minute'].includes(p.type)).map(p=>p.type),numbers=value.match(/\d+/g)||[];
 if(numbers.length!==order.length)throw Error('Datum und Uhrzeit im angezeigten Landesformat eingeben.');
 const parts=Object.fromEntries(order.map((key,i)=>[key,Number(numbers[i])])),{year,month,day,hour,minute}=parts,date=new Date(Date.UTC(year,month-1,day,hour,minute));
 if(year<1900||year>9999||date.getUTCFullYear()!==year||date.getUTCMonth()!==month-1||date.getUTCDate()!==day||date.getUTCHours()!==hour||date.getUTCMinutes()!==minute)throw Error('Ungültiges Datum oder Uhrzeit.');
 return `${String(year).padStart(4,'0')}-${String(month).padStart(2,'0')}-${String(day).padStart(2,'0')}T${String(hour).padStart(2,'0')}:${String(minute).padStart(2,'0')}`;
}
export function nextCleanup(){const now=new Date();return new Date(Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate()+1))}
