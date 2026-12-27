import React,{useEffect,useState} from 'react';
export function CustomerAccounts({tenantId,api,reload}:{tenantId:string;api:(p:string)=>Promise<any>;reload:number}){
 const [open,O]=useState(false),[users,U]=useState<any[]>([]),[error,E]=useState('');
 useEffect(()=>{if(!open)return;let active=true;api('/admin/users?tenant_id='+encodeURIComponent(tenantId)).then(rows=>{if(active){U(rows);E('')}}).catch(e=>{if(active)E(e.message)});return()=>{active=false}},[open,reload,tenantId]);
 return <details className="customer-accounts" onToggle={e=>O(e.currentTarget.open)}><summary>Kundenzugänge anzeigen</summary>{error&&<p role="alert">{error}</p>}{users.length?users.map(u=><div key={u.id}><strong>{u.email}</strong><small>{u.active?'Aktiv':'Gesperrt'} · {u.mfa?'2FA eingerichtet':'2FA beim Erstlogin erforderlich'}</small></div>):<p className="muted small">Noch keine Kundenzugänge angelegt.</p>}</details>
}
