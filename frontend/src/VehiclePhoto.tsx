import React,{useState} from 'react';
const base=import.meta.env.BASE_URL.replace(/\/$/,'');
export const photoUrl=(vehicle:any)=>`${base}/api/vehicles/${vehicle.id}/image?v=${vehicle.image_version}`;
async function encode(file:File){
 if(!['image/jpeg','image/png','image/webp'].includes(file.type)||file.size>20_000_000)throw Error('Bitte JPG, PNG oder WebP bis 20 MB auswählen.');
 const url=URL.createObjectURL(file);
 try{const img=new Image();img.src=url;await img.decode();const ratio=Math.min(1,1280/Math.max(img.naturalWidth,img.naturalHeight)),canvas=document.createElement('canvas');canvas.width=Math.round(img.naturalWidth*ratio);canvas.height=Math.round(img.naturalHeight*ratio);const context=canvas.getContext('2d')!;context.fillStyle='#fff';context.fillRect(0,0,canvas.width,canvas.height);context.drawImage(img,0,0,canvas.width,canvas.height);return canvas.toDataURL('image/jpeg',.84).split(',')[1]}finally{URL.revokeObjectURL(url)}
}
export function VehiclePhoto({vehicle,api,onChanged}:{vehicle:any;api:(p:string,m?:string,b?:unknown)=>Promise<any>;onChanged:(v:any)=>void}){
 const [busy,B]=useState(false),[error,E]=useState('');
 return <section className="vehicle-photo-config"><h3>Dein Fahrzeugbild</h3>{vehicle.image_version&&<img src={photoUrl(vehicle)} alt={`Bild von ${vehicle.name}`} className="vehicle-photo-preview"/>}<label>Eigenes Bild auswählen<input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={async e=>{const file=e.target.files?.[0];if(!file)return;B(true);E('');try{onChanged(await api(`/vehicles/${vehicle.id}/image`,'PUT',{data_b64:await encode(file)}))}catch(e:any){E(e.message)}finally{B(false);e.target.value=''}}}/></label><p className="muted small">Das Bild wird verkleinert und ohne Kamera-Metadaten gespeichert. Ohne eigenes Bild erscheint das Piktogramm.</p>{vehicle.image_version&&<button type="button" className="secondary" disabled={busy} onClick={async()=>{B(true);E('');try{onChanged(await api(`/vehicles/${vehicle.id}/image`,'DELETE'))}catch(e:any){E(e.message)}finally{B(false)}}}>Bild entfernen</button>}{error&&<p className="notice error" role="alert">{error}</p>}</section>
}
