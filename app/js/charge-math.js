'use strict';
(() => {
const DEFAULTS={target:80,capacity:50,range:350,speed:30,power:60}, RESERVE=5, LIMIT=12;
function validate(p){
 return Number.isFinite(p.current)&&p.current>=0&&p.current<=100&&Number.isFinite(p.target)&&p.target>=0&&p.target<=100&&['capacity','range','speed','power'].every(k=>Number.isFinite(p[k])&&p[k]>0);
}
function estimate(p,km,price,free,busy){
 if(!validate(p)||!Number.isFinite(km)||km<0)return null;
 const arrival=p.current-km/p.range*100,energy=p.capacity*Math.max(0,p.target-arrival)/100,travel=km/p.speed*60,charge=energy/p.power*60;
 return {km,arrival,energy,travel,charge,total:travel+charge,price:Number.isFinite(price)&&price>=0?price:null,cost:Number.isFinite(price)&&price>=0?energy*price:null,free,busy,reachable:arrival>=RESERVE-1e-9};
}
function rank(rows){
 const reachable=rows.filter(r=>r.reachable),cmp=(a,b)=>a.km-b.km||a.i-b.i;
 const sorted=xs=>xs.slice().sort(cmp);
 const nearest=sorted(reachable)[0]||null;
 const cheapest=reachable.filter(r=>r.cost!==null).sort((a,b)=>a.cost-b.cost||cmp(a,b))[0]||null;
 const quietest=reachable.filter(r=>Number.isFinite(r.busy)).sort((a,b)=>a.busy-b.busy||b.free-a.free||cmp(a,b))[0]||null;
 const options={nearest,cheapest,quietest};
 const eligible=Object.entries(options).filter(([,r])=>r);
 const withPorts=eligible.filter(([,r])=>r.free>=1);
 const recommended=(withPorts.length?withPorts:eligible).sort((a,b)=>a[1].total-b[1].total||cmp(a[1],b[1]))[0]?.[0]||null;
 return {options,recommended,reachable,hasFree:reachable.some(r=>r.free>=1)};
}
function decodeTariffs(d,zones,dates){
 if(!d||d.version!==1||d.encoding!=='float64-le-base64'||d.zone_ids.length!==zones.length||d.zone_ids.some((v,i)=>String(v)!==String(zones[i].id))||d.dates.length!==dates.length||d.dates.some((v,i)=>v!==dates[i]))throw Error('Price file does not match replay zones or dates.');
 const binary=atob(d.values), bytes=new Uint8Array(binary.length);
 for(let i=0;i<binary.length;i++)bytes[i]=binary.charCodeAt(i);
 if(bytes.length!==dates.length*24*zones.length*8)throw Error('Invalid price file length.');
 const view=new DataView(bytes.buffer), dateIndex=new Map(dates.map((v,i)=>[v,i]));
 return (date,hour,i)=>{
   if(!dateIndex.has(date)||!Number.isInteger(hour)||hour<0||hour>23||!Number.isInteger(i)||i<0||i>=zones.length)return null;
   const price=view.getFloat64(((dateIndex.get(date)*24+hour)*zones.length+i)*8,true);
   return Number.isFinite(price)&&price>=0?price:null;
 };
}
window.EV_CHARGE={DEFAULTS,RESERVE,LIMIT,validate,estimate,rank,decodeTariffs};
})();
