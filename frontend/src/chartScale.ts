export type YScale={lower:number;upper:number;step:number;ticks:number[];format:(value:number)=>string};
export function makeYScale(values:number[]):YScale|null{
 const finite=values.filter(Number.isFinite);if(!finite.length)return null;
 const low=finite.reduce((a,b)=>Math.min(a,b)),high=finite.reduce((a,b)=>Math.max(a,b));
 const span=high-low;if(!Number.isFinite(span))return null;
 const pad=span?span*.08:Math.max(Math.abs(low)*.05,1);
 const bottom=low-pad,top=high+pad,raw=(top-bottom)/4;
 if(!Number.isFinite(raw)||raw<=0)return null;
 const magnitude=10**Math.floor(Math.log10(raw));
 const factor=raw/magnitude,step=([1,2,2.5,5,10].find(n=>n>=factor)||10)*magnitude;
 const lower=Math.floor(bottom/step)*step,upper=Math.ceil(top/step)*step;
 if(!Number.isFinite(lower)||!Number.isFinite(upper)||upper<=lower)return null;
 const count=Math.round((upper-lower)/step);
 if(count<1||count>10)return null;
 const ticks=Array.from({length:count+1},(_,i)=>Number((lower+i*step).toPrecision(14)));
 const precision=Math.min(20,Math.max(0,Math.ceil(-Math.log10(step))+1));
 const scientific=Math.max(Math.abs(lower),Math.abs(upper))<.00001;
 const number=new Intl.NumberFormat('de-DE',scientific?{notation:'scientific',maximumSignificantDigits:10}:{maximumFractionDigits:precision,useGrouping:false});
 return {lower,upper,step,ticks,format:value=>number.format(Object.is(value,-0)?0:value)};
}
