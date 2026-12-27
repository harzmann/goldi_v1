// Measure rendered foreground/background colours, including transparent ancestors.
module.exports=async function checkContrast(page,label){
 const result=await page.evaluate(()=>{
  const rgba=value=>{const parts=value.match(/[\d.]+/g)||[];return parts.length>=3?[+parts[0],+parts[1],+parts[2],parts.length>3?+parts[3]:1]:[0,0,0,0]};
  const over=(fg,bg)=>fg.slice(0,3).map((v,i)=>v*fg[3]+bg[i]*(1-fg[3]));
  const light=rgb=>rgb.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
  const ratio=(a,b)=>{const x=light(a),y=light(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
  let checked=0,min=Infinity;const issues=[];
  for(const el of document.querySelectorAll('body *')){
   const style=getComputedStyle(el),rect=el.getBoundingClientRect();
   if(!rect.width||!rect.height||style.visibility!=='visible'||style.display==='none')continue;
   const input=el.matches('input:not([type=file]),textarea');
   if(!input&&![...el.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()))continue;
   if(el.tagName==='OPTION'||el.tagName==='SCRIPT'||el.tagName==='STYLE')continue;
   const chain=[];for(let p=el;p;p=p.parentElement)chain.unshift(p);
   let bg=[255,255,255];for(const p of chain)bg=over(rgba(getComputedStyle(p).backgroundColor),bg);
   const placeholder=input&&!el.value&&el.getAttribute('placeholder');
   const colour=placeholder?getComputedStyle(el,'::placeholder').color:el.tagName.toLowerCase()==='text'?style.fill:style.color;
   const fg=over(rgba(colour),bg),value=ratio(fg,bg);
   const large=parseFloat(style.fontSize)>=24||(parseFloat(style.fontSize)>=18.66&&parseInt(style.fontWeight)>=700);
   const required=large?3:4.5;checked++;min=Math.min(min,value);
   if(value+.005<required)issues.push({element:el.tagName,text:(input?el.getAttribute('aria-label')||el.name||'Input':el.textContent).trim().slice(0,70),ratio:+value.toFixed(2),required,foreground:colour,background:bg});
  }
  return {checked,min:+min.toFixed(2),issues};
 });
 if(result.issues.length)throw Error(label+' contrast: '+JSON.stringify(result.issues));
 console.log(label+': '+result.checked+' text elements checked; minimum contrast '+result.min+':1');return result;
};
