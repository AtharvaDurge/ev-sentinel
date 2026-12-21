(() => {
'use strict';
const A=window.EV_APP, section=document.getElementById('start');
if(!A||!section?.classList.contains('sentinel-entry'))return;
const $=id=>document.getElementById(id),{Z,D}=A,meta=window.EV_BASEMAP;
const frame=$('entry-map-frame'),base=$('entry-geography'),overlay=$('entry-zones'),bg=base.getContext('2d'),ctx=overlay.getContext('2d'),dateInput=$('entry-date'),hourInput=$('entry-hour'),play=$('entry-play'),wave=$('entry-wave'),status=$('entry-status');
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches,fmt=x=>String(x).padStart(2,'0')+':00',maxPorts=Math.max(...Z.map(z=>z.ports));
let date=A.state.date,hour=A.state.hour,data=null,token=0,timer=null,hover=-1,pinned=-1,images=[],mapReady=false,W=0,H=0,dpr=1,pointPixels=[],geometry=null,target=[],shown=[],anim=0,first=true;
const valid=v=>Number.isFinite(v)&&v>=0&&v<=10000;
const project=(z)=>EV_MAP.project(meta,z.longitude,z.latitude);
const points=meta?.available?Z.map(project):Z.map(z=>[z.longitude,-z.latitude]);
const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]),extent=[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)];
const districts=meta?.available?(window.EV_GEOGRAPHY?.districts||[]).map(([name,lon,lat])=>({name,p:EV_MAP.project(meta,lon,lat)})):[];
const bands=['#26e0b4','#36a9ff','#ff983d','#ff507c'];
const color=v=>!valid(v)?'#71848b':bands[v>=8000?3:v>=5000?2:v>=2000?1:0];
const stateWord=v=>!valid(v)?'Unavailable':v>=8000?'Near full':v>=5000?'Busy':v>=2000?'Moderate':'Quiet';
const active=()=>!section.hidden&&!document.hidden;
$('entry-zone-count').textContent=Z.length;
dateInput.min=D[0];dateInput.max=D[D.length-1];dateInput.value=date;
hourInput.value=hour;
for(let i=0;i<24;i++){let el=document.createElement('i');wave.append(el)}
function layout(){
 const box=frame.getBoundingClientRect();if(!box.width||!box.height)return;
 W=box.width;H=box.height;dpr=Math.min(2,devicePixelRatio||1);
 for(const c of [base,overlay]){c.width=Math.round(W*dpr);c.height=Math.round(H*dpr)}
 const bounds=meta?.available?[0,0,meta.width,meta.height]:extent,
       scale=Math.min((W-22)/Math.max(.01,bounds[2]-bounds[0]),(H-16)/Math.max(.01,bounds[3]-bounds[1])),
       x=(W-(bounds[2]-bounds[0])*scale)/2-bounds[0]*scale,y=(H-(bounds[3]-bounds[1])*scale)/2-bounds[1]*scale;
 geometry={scale,x,y};pointPixels=points.map(p=>[x+p[0]*scale,y+p[1]*scale]);
 drawBase();drawMarkers();
}
function drawBase(){
 if(!geometry||!bg)return;
 const {scale,x,y}=geometry;bg.setTransform(dpr,0,0,dpr,0,0);bg.clearRect(0,0,W,H);bg.fillStyle='#142c3d';bg.fillRect(0,0,W,H);
 if(mapReady){
  for(const im of images)if(im)bg.drawImage(im,x,y,meta.width*scale,meta.height*scale);
 }else{
  // No geographic shape is invented: only real zone coordinates on a coordinate grid.
  bg.strokeStyle='#33505d';bg.lineWidth=.5;for(let i=20;i<W;i+=48){bg.beginPath();bg.moveTo(i,0);bg.lineTo(i,H);bg.stroke()}for(let i=20;i<H;i+=48){bg.beginPath();bg.moveTo(0,i);bg.lineTo(W,i);bg.stroke()}
 }
 if(mapReady){
  bg.font='600 11px Segoe UI';bg.textAlign='center';bg.textBaseline='middle';bg.lineJoin='round';const used=[];
  for(const d of districts){let px=x+d.p[0]*scale,py=y+d.p[1]*scale;let width=bg.measureText(d.name).width;
   if(px<15||py<10||px>W-15||py>H-12||(px<200&&py<90)||used.some(q=>Math.abs(px-q[0])<(q[2]+width)/2+12&&Math.abs(py-q[1])<15))continue;
   bg.strokeStyle='#11272c';bg.lineWidth=3;bg.strokeText(d.name,px,py);bg.fillStyle='#c2d2ce';bg.fillText(d.name,px,py);used.push([px,py,width])
  }
 }
}
function drawMarkers(){
 if(!ctx||!geometry)return;
 ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,W,H);
 for(let i=0;i<Z.length;i++){
  const [x,y]=pointPixels[i];if(!Number.isFinite(x+y))continue;const v=shown[i]??target[i],col=color(v),r=(2.2+3.4*Math.sqrt(Z[i].ports/maxPorts))*(W<500?.8:1);
  if(valid(v)){ctx.beginPath();ctx.arc(x,y,r+2.4,0,2*Math.PI);ctx.fillStyle=col+'27';ctx.fill()}
  ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fillStyle=col;ctx.fill();ctx.strokeStyle='#102129';ctx.lineWidth=.9;ctx.stroke();
 }
 const chosen=hover>=0?hover:pinned;
 if(chosen>=0){
  const [x,y]=pointPixels[chosen],r=2.2+3.4*Math.sqrt(Z[chosen].ports/maxPorts);
  ctx.beginPath();ctx.arc(x,y,r+6,0,Math.PI*2);ctx.strokeStyle='#e1fff1';ctx.lineWidth=1.5;ctx.stroke();
 }
}
function updateTip(){
 const i=hover>=0?hover:pinned,tip=$('entry-map-tip');if(i<0||!data||!pointPixels[i]){tip.hidden=true;return}
 const v=target[i];tip.replaceChildren();
 const name=document.createElement('strong');name.textContent='Zone '+Z[i].id;
 const line=document.createElement('span');line.textContent=valid(v)?stateWord(v)+' · '+(v/100).toFixed(2)+'% predicted':'Forecast unavailable';
 const ports=document.createElement('span');ports.textContent=valid(v)?Math.round(Z[i].ports*(1-v/10000))+' est. free ports of '+Z[i].ports:Z[i].ports+' installed ports';
 tip.append(name,line,ports);tip.hidden=false;const [x,y]=pointPixels[i];tip.style.left=Math.max(8,Math.min(W-185,x+12))+'px';tip.style.top=Math.max(8,Math.min(H-76,y-72))+'px';
}
function nearest(e){const bounds=overlay.getBoundingClientRect(),x=e.clientX-bounds.left,y=e.clientY-bounds.top;let best=-1,d=12;for(let i=0;i<pointPixels.length;i++){let t=Math.hypot(x-pointPixels[i][0],y-pointPixels[i][1]);if(t<d){d=t;best=i}}return best}
overlay.addEventListener('pointermove',e=>{if(!data)return;const i=nearest(e);if(i!==hover){hover=i;drawMarkers();updateTip()}});
overlay.addEventListener('pointerleave',()=>{hover=-1;drawMarkers();updateTip()});
overlay.addEventListener('click',e=>{if(!data)return;const i=nearest(e);pinned=i===pinned?-1:i;drawMarkers();updateTip()});
function weighted(t){if(!data)return null;let sum=0,n=0;for(let i=0;i<Z.length;i++){const v=data.prediction[t*Z.length+i];if(valid(v)){sum+=v*Z[i].ports;n+=Z[i].ports}}return n?sum/n:null}
function setHour(t,animate=true){
 hour=Math.max(0,Math.min(23,+t||0));hourInput.value=hour;$('entry-hour-label').textContent=fmt(hour);
 if(!data){$('entry-network').textContent='–';return}
 const mean=weighted(hour),old=shown.length?shown.slice():target.slice();
 $('entry-network').textContent=mean===null?'–':(mean/100).toFixed(1)+'%';
 target=Z.map((_,i)=>data.prediction[hour*Z.length+i]);
 const daily=Array.from({length:24},(_,i)=>weighted(i)??0),peak=Math.max(1,...daily);wave.title='Hourly predicted occupancy, scaled to this day’s highest forecast';for(let i=0;i<24;i++){const bar=wave.children[i];bar.style.height=Math.max(3,daily[i]/peak*100)+'%';bar.classList.toggle('elapsed',i<=hour);bar.classList.toggle('selected',i===hour)}
 status.textContent=A.dateName(date)+'  ·  '+fmt(hour)+' target  ·  Historical forecast';
 if(anim)cancelAnimationFrame(anim);
 if(!animate||reduced||!old.length){shown=target.slice();drawMarkers()}else{
  const start=performance.now();function step(now){let f=Math.min(1,(now-start)/240);shown=target.map((v,i)=>valid(v)&&valid(old[i])?old[i]+(v-old[i])*f:v);drawMarkers();if(f<1&&active())anim=requestAnimationFrame(step);else{shown=target.slice();drawMarkers();anim=0}}anim=requestAnimationFrame(step);
 }
 updateTip();
}
async function load(next){
 const id=++token;date=next;dateInput.value=date;data=null;target=[];shown=[];for(const bar of wave.children){bar.style.height='3%';bar.className=''};status.textContent='Loading archived forecast…';$('entry-network').textContent='–';drawMarkers();
 try{let d=await A.loadDay(date,1);if(id!==token)return;data=d;setHour(hour,false)}catch(e){if(id!==token)return;status.textContent='Forecast unavailable for this date.';pause()}
}
function pause(){clearInterval(timer);timer=null;play.setAttribute('aria-label','Play preview');play.firstElementChild.textContent='▶'}
function start(){if(timer||!active())return;play.setAttribute('aria-label','Pause preview');play.firstElementChild.textContent='Ⅱ';timer=setInterval(()=>{if(!active()){pause();return}if(data)setHour((hour+1)%24)},950)}
play.addEventListener('click',()=>{if(timer)pause();else start()});
hourInput.addEventListener('input',()=>{pause();setHour(hourInput.value)});
dateInput.addEventListener('change',()=>{pause();if(D.includes(dateInput.value))load(dateInput.value);else dateInput.value=date});
for(const b of section.querySelectorAll('[data-mode]'))b.addEventListener('click',()=>{pause();A.state.date=date;A.state.hour=hour;A.state.h=1},{capture:true});
$('entry-evidence').addEventListener('click',()=>{pause();A.setMode('evidence')});
const visibility=new MutationObserver(()=>{if(section.hidden){pause();if(anim)cancelAnimationFrame(anim);anim=0}else{layout();if(D.includes(A.state.date)){hour=A.state.hour;if(A.state.date!==date)load(A.state.date);else setHour(hour,false)}}});visibility.observe(section,{attributes:true,attributeFilter:['hidden']});
document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
new ResizeObserver(()=>{if(!section.hidden)layout()}).observe(frame);
if(meta?.available){const layers=meta.layer_order.filter(l=>l!=='labels');Promise.all(layers.map(layer=>new Promise(resolve=>{const img=new Image();img.onload=()=>resolve(img);img.onerror=()=>resolve(null);img.src='basemap/night_overview_'+layer+'.'+(meta.vector_extension||'png')}))).then(result=>{images=result;mapReady=!!result[0]&&!!result[1];$('entry-map-note').hidden=mapReady;drawBase()})}else $('entry-map-note').hidden=false;
layout();load(date).then(()=>{if(active()&&!reduced&&first){first=false;start()}});
window.EV_LANDING={get state(){return {date,hour,playing:!!timer,loaded:!!data,mapReady,network:weighted(hour),zones:Z.length}},pause};
})();
