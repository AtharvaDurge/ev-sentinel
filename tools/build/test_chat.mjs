/* No dependencies: real archived data + deterministic route doubles + file:// Chromium. */
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import os from 'node:os';
const root=path.resolve(import.meta.dirname,'../..'),read=f=>fs.readFileSync(path.join(root,f),'utf8');
const result={passed:[],failed:[],skipped:[],limitations:[]};
const test=async(name,fn)=>{try{await fn();result.passed.push(name);console.log('PASS',name);}catch(e){if(e.skip){result.skipped.push({name,reason:e.message});console.log('BLOCKED',name,e.message);return;}result.failed.push({name,error:e.stack});console.error('FAIL',name,e.message);}};
await test('actual HTML includes assistant controls, panel and local assets',async()=>{
 const html=read('app/index.html');
 assert.match(html,/<button\b[^>]*\bid="assistant-toggle"[^>]*>Assistant<\/button>/);
 assert.match(html,/<aside\b[^>]*\bid="assistant-panel"[^>]*\bhidden/);
 assert.match(html,/href="css\/chat\.css"/);
 assert.match(html,/src="js\/chat\.js"/);
 assert.ok(html.indexOf('src="js/app.js"')<html.indexOf('src="js/chat.js"'));
 assert.equal((html.match(/id="assistant-toggle"/g)||[]).length,1);
 assert.equal((html.match(/id="assistant-panel"/g)||[]).length,1);
});
const box={window:{},document:{getElementById:()=>null}};vm.createContext(box);
for(const f of ['meta.js','evidence.js'])vm.runInContext(read('app/data/generated/'+f),box);
vm.runInContext(read('app/js/chat.js'),box);
const M=box.window.EV_META,Z=M.zones,scale=M.occupancy_scale,N=Z.length;
function day(date,h){
 const w={window:{EV_DAY:{}}};vm.createContext(w);vm.runInContext(read(`app/data/generated/days/${date}_h${h}.js`),w);
 const d=w.window.EV_DAY[`${date}_h${h}`];
 for(const [kind,fields] of [['u16',d.u16],['u8',d.u8]])for(const [name,b64]of Object.entries(fields)){
   const b=Buffer.from(b64,'base64');d[name]=kind==='u16'?Array.from({length:b.length/2},(_,i)=>b.readUInt16LE(i*2)):[...b];
 }
 return d;
}
function harness(date='2022-11-05',h=1,hour=8,mode='driver') {
 const s={date,h,hour,mode,data:day(date,h),point:[Z[0].longitude,Z[0].latitude],pointEdge:null,departureMode:'either',radius:15,zone:null,reveal:false,compareMode:false,route:null};
 let actualReads=[],routeCalls=[],selectionToken=0,driveCount=0,is3d=false;
 const hav=(a,b)=>{const r=Math.PI/180;return 12742*Math.asin(Math.sqrt(Math.sin((b[1]-a[1])*r/2)**2+Math.cos(a[1]*r)*Math.cos(b[1]*r)*Math.sin((b[0]-a[0])*r/2)**2));};
 const A={state:s,Z,D:M.dates,ix:(i,t=s.hour)=>t*N+i,value:(i,t=s.hour)=>s.data.prediction[t*N+i],free:(i,t=s.hour)=>Z[i].ports*(1-s.data.prediction[t*N+i]/scale),
 actual:(i,t=s.hour)=>{actualReads.push(t);assert.ok(s.mode==='operator'?t<=s.hour:s.reveal,'Forbidden actual access');return s.data.actual[t*N+i];},busyWords:p=>p>=8000?'Nearly full':p>=5000?'Busy':p>=2000?'Moderate':'Quiet',hav,
 mapRenderer:{project:(...p)=>p,meta:{}},loadDay:async(date,h)=>day(date,h),evidenceData:async()=>box.window.EV_EVIDENCE,
 getRouting:async()=>({route:async(start,end)=>{routeCalls.push(end);return {ok:true,coverageComplete:true,points:[start,end]};}}),
 is3d:()=>is3d,switch3d:async()=>{is3d=true;},startDrive:()=>driveCount++};
 A.nearbyZones=(origin,radius,sort='distance')=>Z.map((z,i)=>({i,dist:hav(origin,[z.longitude,z.latitude])})).filter(r=>r.dist<=radius).sort((a,b)=>a.dist-b.dist||a.i-b.i);
 A.selectZone=async i=>{const token=++selectionToken;s.zone=i;s.route={zone:i,loading:true};const g=await A.getRouting();const r=await g.route(s.point,[Z[i].longitude,Z[i].latitude],{});if(token===selectionToken)s.route={...r,zone:i,km:r.ok?hav(s.point,[Z[i].longitude,Z[i].latitude]):undefined};};
 box.window.EV_MAP={unproject:(_, ...p)=>p};
 const engine=box.window.EV_CHAT_ENGINE.create(A);
 return {A,s,engine,get actualReads(){return actualReads;},get routeCalls(){return routeCalls;},get drives(){return driveCount;}};
}
const pct=n=>(n/100).toFixed(2)+'%';
for(const [date,t]of [['2022-11-05',8],['2022-12-09',12],['2023-02-02',23]])for(const h of M.horizons)for(const mode of ['driver','operator'])await test(`data ${date} ${t}:00 h${h} ${mode}`,async()=>{
 const {A,s,engine}=harness(date,h,t,mode);
 const r=await engine.choose(mode==='driver'?'quietest':'brief');assert.ok(r);assert.ok(r.context.includes(date)&&r.context.includes(`${h}-hour`));
 if(mode==='driver'){
   const candidates=A.nearbyZones(s.point,s.radius).filter(r=>A.free(r.i)>=1).sort((a,b)=>A.value(a.i)-A.value(b.i)||a.dist-b.dist);
   assert.equal(r.selected,candidates[0].i);assert.ok(r.cards[0].text.includes(pct(A.value(r.selected))));
   assert.ok(r.cards[0].text.includes(pct(s.data.lower[A.ix(r.selected)])));assert.ok(r.cards[0].text.includes(pct(s.data.upper[A.ix(r.selected)])));
   assert.ok(r.cards[0].text.includes(Math.round(A.free(r.selected)).toLocaleString('en-US')));
 }else{
   const weighted=Z.reduce((n,z,i)=>n+z.ports*A.value(i),0)/Z.reduce((n,z)=>n+z.ports,0);
   assert.equal(r.weighted,weighted);assert.equal(r.above,Z.filter((z,i)=>A.value(i)>8000).length);
   assert.equal(r.change,weighted-Z.reduce((n,z,i)=>n+z.ports*A.value(i,t-1),0)/Z.reduce((n,z)=>n+z.ports,0));
   const pressure=Z.map((z,i)=>i).sort((a,b)=>A.value(b)*Z[b].ports-A.value(a)*Z[a].ports||a-b).slice(0,3);
   assert.deepEqual(r.cards.filter(c=>c.title.startsWith('Pressured')).map(c=>c.i),pressure);
 }
 const detail=await engine.choose('details',2);assert.ok(detail.cards[0].text.includes(pct(A.value(2))));
 const reliability=await engine.choose('reliability');
 const m=box.window.EV_EVIDENCE.metrics.find(r=>r.horizon===h&&r.model==='ML'&&r.sample==='clean'&&r.segment==='overall');
 assert.ok(reliability.text.includes(m.mae_pp.toFixed(3)));assert.ok(reliability.text.includes('weaker near full capacity'));
});
await test('unsupported questions and unknown zone in both modes',async()=>{
 for(const mode of ['driver','operator']){const{engine}=harness(undefined,1,8,mode);
 for(const q of ['price of zone 102','charger speed','plug type','queue length','reservations','live status','revenue','fault causes','chargers in Mumbai','what is the weather','live availability of zone 102','how much does it cost','closest zone in London','quietest zone in Pune','is zone 102 working'])assert.match((await engine.answer(q)).text,/cannot answer/,q);
 assert.match((await engine.answer('details of zone 999999')).text,/not in the loaded/);
 }
});
await test('driver never reads hidden actuals; revealed driver reads selected hour only',async()=>{
 const h=harness();for(const q of ['recommend','details zone 102','compare zone 102 and 104','best hour zone 102','closest','how reliable'])await h.engine.answer(q);
 assert.equal(h.actualReads.length,0);h.s.reveal=true;assert.match((await h.engine.answer('details zone 102')).cards[0].text,/Recorded occupancy/);assert.ok(h.actualReads.every(t=>t===h.s.hour));
});
await test('operator reveal state does not authorize driver actuals',async()=>{
 const h=harness();h.s.reveal=true;h.A.driverActualAllowed=()=>false;await h.engine.answer('details zone 102');assert.equal(h.actualReads.length,0);
});
await test('operator error ranking never reads future actuals',async()=>{
 const {engine,A,s}=harness('2022-12-09',24,12,'operator');const r=await engine.answer('where was the forecast most wrong so far');
 const errors=Z.map((z,i)=>({i,mae:Array.from({length:s.hour+1},(_,t)=>Math.abs(A.value(i,t)-A.actual(i,t))/100).reduce((a,b)=>a+b,0)/(s.hour+1)})).sort((a,b)=>b.mae-a.mae||a.i-b.i).slice(0,3);
 for(let j=0;j<3;j++){assert.equal(r.errors[j].i,errors[j].i);assert.ok(Math.abs(r.errors[j].mae-errors[j].mae)<1e-12);}
});
await test('operator midnight uses preceding replay hour',async()=>{
 const{engine,A,s}=harness('2023-01-01',1,0,'operator'),r=await engine.answer('what changed since last hour'),prev=day('2022-12-31',1);
 const total=Z.reduce((s,z)=>s+z.ports,0),before=Z.reduce((s,z,i)=>s+prev.prediction[A.ix(i,23)]*z.ports,0)/total;
 assert.equal(r.change,r.weighted-before);assert.ok(r.text.includes('2022-12-31 23:00'));
 const first=harness(M.dates[0],1,0,'operator');assert.match((await first.engine.answer('briefing')).text,/unavailable/);
});
await test('recommendation routing shortlist and shortest road path',async()=>{
 const h=harness(),{A,s,engine}=h;
 const candidates=A.nearbyZones(s.point,s.radius).filter(r=>A.free(r.i)>=1&&s.data.upper[A.ix(r.i)]<8000&&!s.data.low_confidence_asof[A.ix(r.i)]).slice(0,5);
 let j=0;A.getRouting=async()=>({route:async(start,end)=>{const via=[end[0]+(5-j++)*.01,end[1]];return {ok:true,coverageComplete:true,points:[start,via,end]};}});
 const r=await engine.answer('recommend a zone');assert.deepEqual(Array.from(r.checked),Array.from(candidates,c=>c.i));
 const distances=candidates.map((c,j)=>{const start=s.point,end=[Z[c.i].longitude,Z[c.i].latitude],via=[end[0]+(5-j)*.01,end[1]];return{i:c.i,d:A.hav(start,via)+A.hav(via,end)};}).sort((a,b)=>a.d-b.d);
 assert.equal(r.selected,distances[0].i);
 const closest=await engine.answer('closest zone');assert.ok(closest.text.includes('Road routes checked:'));
});
await test('compromise, no car, empty radius and no successful routes',async()=>{
 const{engine,A,s}=harness();s.point=null;assert.match((await engine.answer('recommend')).text,/Click a mapped road/);
 s.point=[0,0];assert.match((await engine.answer('recommend')).text,/No zones/);
 s.point=[Z[0].longitude,Z[0].latitude];s.data.low_confidence_asof.fill(1);
 const r=await engine.answer('recommend');assert.match(r.text,/Compromise/);assert.equal(r.checked.length,1);
 A.getRouting=async()=>({route:async()=>({ok:false})});assert.match((await engine.answer('recommend')).text,/No usable road route/);
});
await test('best archived hour, comparison and later pressure',async()=>{
 const{engine,A,s}=harness();const best=await engine.answer('best hour for zone '+Z[0].id);assert.equal(best.bestHour,Array.from({length:24},(_,t)=>A.value(0,t)).indexOf(Math.min(...Array.from({length:24},(_,t)=>A.value(0,t)))));assert.match(best.text,/after the fact/);
 assert.equal((await engine.answer(`compare zone ${Z[0].id} and ${Z[1].id}`)).cards.length,2);
 s.mode='operator';const r=await engine.answer('which zones pass 80% later');assert.match(r.text,/Archived forecasts/);
 for(const row of r.later){assert.ok(row.t>s.hour);assert.ok(A.value(row.i,row.t)>8000);}
});
await test('navigation success, failure, pending car and rapid different-zone clicks',async()=>{
 const h=harness(),{engine,A,s}=h;
 s.point=null;const p=await engine.navigate(2);assert.ok(p.pending);assert.equal(engine.pending,2);assert.equal(s.zone,null);
 s.point=[Z[0].longitude,Z[0].latitude];let r=await engine.navigate(2);assert.equal(s.zone,2);assert.ok(r.ok&&r.drive);assert.equal(h.drives,0);
 r=await engine.navigate(2,true);assert.ok(r.ok);assert.equal(h.drives,1);
 A.getRouting=async()=>({route:async()=>({ok:false})});r=await engine.navigate(3);assert.equal(r.ok,false);assert.equal(h.drives,1);
 let release;const first=new Promise(resolve=>release=resolve);let calls=0;
 A.getRouting=async()=>({route:async(start,end)=>{if(++calls===1)await first;return {ok:true,coverageComplete:true,points:[start,end]};}});
 const a=engine.navigate(4);await new Promise(r=>setImmediate(r));const b=engine.navigate(5);await b;release();const stale=await a;assert.ok(stale.stale);assert.equal(s.zone,5);assert.equal(s.route.zone,5);assert.equal(h.drives,2);
});
await test('Navigate uses native selection and route tokens; failures never drive',async()=>{
 const h=harness(),{A,s,engine}=h,app=read('app/js/app.js');let drawer=false,fits=0;
 A.mapRenderer.focusRoute=()=>fits++;
 const native={state:s,Z,coord:Z.map(z=>[z.longitude,z.latitude]),mapRenderer:A.mapRenderer,EV_MAP:box.window.EV_MAP,window:{},routeToken:0,driverReveal:false,
   getRouting:()=>A.getRouting(),hav:A.hav,showMap(){},drawDrawer(){},openZone(){drawer=true;},renderNearby(){}};
 vm.createContext(native);vm.runInContext(app.slice(app.indexOf('async function requestRoute(i)'),app.indexOf('function pulse()')),native);
 A.selectZone=i=>native.selectZone(i);
 await engine.navigate(3,true);assert.equal(s.zone,3);assert.equal(s.route.zone,3);assert.equal(drawer,true);assert.equal(fits,1);assert.equal(h.drives,1);
 A.getRouting=async()=>({route:async()=>({ok:false,reason:'Disconnected mapped roads.'})});
 const fail=await engine.navigate(4,true);assert.equal(fail.ok,false);assert.equal(s.route.ok,false);assert.equal(h.drives,1);
 let release;const first=new Promise(r=>release=r);let calls=0;
 A.getRouting=async()=>({route:async(start,end)=>{if(++calls===1)await first;return {ok:true,coverageComplete:true,points:[start,end]};}});
 const one=engine.navigate(5,true);await new Promise(r=>setImmediate(r));const two=engine.navigate(6,true);await two;release();assert.ok((await one).stale);assert.equal(s.zone,6);assert.equal(s.route.zone,6);assert.equal(h.drives,2);
 // Changing the selected replay hour must not launch an obsolete navigation result.
 let releaseAgain;A.getRouting=()=>new Promise(r=>releaseAgain=r);const old=engine.navigate(7,true);s.hour++;releaseAgain({route:async(start,end)=>({ok:true,coverageComplete:true,points:[start,end]})});assert.ok((await old).stale);assert.equal(h.drives,2);
});

await test('stale recommendation is discarded after replay changes',async()=>{
 const{engine,A,s}=harness();let release;A.getRouting=()=>new Promise(r=>release=r);const pending=engine.answer('recommend');s.hour++;release({route:async()=>({ok:false})});assert.equal(await pending,null);
});
await test('fixed catalogs offer only nine Driver and eight Operator questions',async()=>{
 const catalog=box.window.EV_CHAT_ENGINE.questions;
 assert.equal(catalog.driver.length,9);assert.equal(catalog.operator.length,8);
 for(const mode of ['driver','operator']) {
  const {engine}=harness('2022-11-05',1,8,mode);
  assert.equal(new Set(catalog[mode].map(q=>q.id)).size,catalog[mode].length);
  for(const q of catalog[mode]) {
   const r=await engine.choose(q.id,0,1);assert.ok(r,q.id);assert.ok(r.context.includes('2022-11-05'));
   assert.ok(!r.text.includes('cannot answer'),q.id);
  }
  for(const id of ['hi','whatever','<img src=x onerror=alert(1)>'])assert.equal(await engine.choose(id),null);
  assert.equal(await engine.choose(mode==='driver'?'brief':'recommend'),null);
  assert.equal(await engine.choose('details',-1),null);assert.equal(await engine.choose('details',Z.length),null);
 }
 const {engine}=harness();assert.equal(await engine.choose('compare',0,0),null);assert.equal(await engine.choose('compare',0,null),null);
});
await test('free text cannot be guessed into an unrelated answer',async()=>{
 for(const mode of ['driver','operator']){
  const {engine}=harness('2022-11-05',1,8,mode);
  for(const text of ['hi','hello','recommend a price','zone 102 revenue','I am happy compare','12345','best pizza','what happened to my car']){
   const r=await engine.answer(text);assert.match(r.text,/cannot answer/,text);assert.equal(r.cards,undefined);
  }
 }
 assert.doesNotMatch(read('app/js/chat.js'),/<input\b|<textarea\b|id="assistant-form"/);
 assert.match(read('app/js/chat.js'),/id="assistant-clear"/);
 assert.match(read('app/js/chat.js'),/id="assistant-question"/);
});
await test('reset cancels pending answers, car targets and automatic driving',async()=>{
 const h=harness(),{engine,A,s}=h;let release;
 A.evidenceData=()=>new Promise(r=>release=r);
 const old=engine.choose('reliability');engine.reset();release(box.window.EV_EVIDENCE);assert.equal(await old,null);
 s.point=null;await engine.navigate(2);assert.equal(engine.pending,2);engine.reset();assert.equal(engine.pending,null);
 s.point=[Z[0].longitude,Z[0].latitude];A.getRouting=()=>new Promise(r=>release=r);
 const route=engine.navigate(3,true),selected=s.zone,existing=s.route;
 engine.reset();assert.equal(s.zone,selected);assert.equal(s.route,existing);
 release({route:async(start,end)=>({ok:true,coverageComplete:true,points:[start,end]})});
 assert.ok((await route).stale);assert.equal(h.drives,0);assert.equal(engine.recommendation,null);
});

await test('chat closed is inert; real chat button handlers select and retain zones',async()=>{
 const h=harness(),elements=new Map();h.s.point=null;
 class Element{
   constructor(tag='div'){this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.attrs={};this.hidden=false;this._text='';this.scrollTop=0;this.scrollHeight=0;this.value='';const classes=new Set();this.classList={add:x=>classes.add(x),remove:x=>classes.delete(x),contains:x=>classes.has(x)};}
   set innerHTML(s){this.children=[];for(const m of s.matchAll(/<([a-z]+)[^>]*\bid="([^"]+)"[^>]*>/g)){const e=new Element(m[1]);e.id=m[2];elements.set(e.id,e);this.children.push(e);}}
   get textContent(){return this._text+this.children.map(c=>c.textContent).join('');}
   set textContent(s){this._text=String(s);this.children=[];}
   append(...nodes){this.children.push(...nodes);}
   replaceChildren(...nodes){this._text='';this.children=nodes;}
   setAttribute(k,v){this.attrs[k]=v;}
 }
 for(const id of ['assistant-panel','assistant-toggle','workspace','map-stage']){const e=new Element();e.id=id;elements.set(id,e);}
 elements.get('map-stage').dataset.palette='day';
 const context={window:{EV_APP:h.A,EV_MAP:{unproject:(_, ...p)=>p}},document:{getElementById:id=>elements.get(id),createElement:tag=>new Element(tag)},MutationObserver:class{observe(){}},setTimeout,clearTimeout};
 const focus=[];h.A.closeDrawer=()=>{};h.A.mapRenderer.focusZone=i=>focus.push(i);
 vm.createContext(context);vm.runInContext(read('app/js/chat.js'),context);
 const chat=context.window.EV_CHAT,wait=()=>new Promise(r=>setTimeout(r,240));
 const before=JSON.stringify(h.s);chat.sync();assert.equal(JSON.stringify(h.s),before);assert.equal(chat.opened,false);assert.equal(h.routeCalls.length,0);
 h.s.hour=9;const changed=JSON.stringify(h.s);chat.sync();await wait();assert.equal(JSON.stringify(h.s),changed);assert.equal(h.routeCalls.length,0);
 elements.get('assistant-toggle').onclick();assert.equal(await chat.ask('hi'),false);await wait();assert.match(elements.get('assistant-current').textContent,/Click a mapped road/);
 const saved=h.s.data;h.s.data=null;chat.sync();await wait();assert.match(elements.get('assistant-current').textContent,/Waiting for/);h.s.data=saved;chat.sync();await wait();assert.match(elements.get('assistant-current').textContent,/Click a mapped road/);
 h.s.point=[Z[0].longitude,Z[0].latitude];chat.sync();await wait();
 const flatten=e=>[e,...e.children.flatMap(flatten)],buttons=()=>flatten(elements.get('assistant-current')).filter(e=>e.tagName==='BUTTON');
 const b=buttons().find(b=>b.dataset.chatZone!==undefined);assert.ok(b);const target=b.dataset.chatZone;b.onclick();await wait();assert.equal(h.s.zone,target);assert.equal(h.s.route.zone,target);
 const drive=buttons().find(b=>b.textContent==='Drive in 3D');assert.ok(drive);drive.onclick();await wait();assert.equal(h.drives,1);
 const route=h.s.route;elements.get('assistant-close').onclick();assert.equal(h.s.route,route);assert.equal(h.s.zone,target);assert.equal(chat.opened,false);
 h.s.mode='operator';chat.open();await wait();const show=buttons().find(b=>b.textContent==='Show on map');assert.ok(show);show.onclick();assert.equal(h.s.zone,show.dataset.chatZone);assert.equal(focus.at(-1),show.dataset.chatZone);
 const user='<img src=x onerror=alert(1)> price';assert.equal(await chat.ask(user),false);assert.ok(!elements.get('assistant-log').textContent.includes(user));assert.equal(flatten(elements.get('assistant-log')).filter(e=>e.tagName==='IMG').length,0);
 // Only listed selections can submit; invalid or identical zones keep the action disabled.
 assert.equal(elements.get('assistant-question').children.length,9);
 const question=elements.get('assistant-question'),zone=elements.get('assistant-zone'),run=elements.get('assistant-run');
 question.value='details';question.onchange();zone.value='';zone.onchange();assert.equal(run.disabled,true);
 zone.value='2';zone.onchange();assert.equal(run.disabled,false);await run.onclick();
 assert.ok(elements.get('assistant-log').textContent.includes('Zone '+Z[2].id));
 const selected=h.s.zone,preservedRoute=h.s.route;
 elements.get('assistant-clear').onclick();assert.equal(h.s.zone,selected);assert.equal(h.s.route,preservedRoute);
 assert.equal(elements.get('assistant-current').textContent,'');assert.equal(elements.get('assistant-log').textContent,'');
 assert.equal(question.value,'');assert.equal(run.disabled,true);assert.equal(elements.get('assistant-empty').hidden,false);
 await wait();assert.equal(elements.get('assistant-current').textContent,'');
 let finish;h.A.evidenceData=()=>new Promise(r=>finish=r);const late=chat.ask('reliability');
 elements.get('assistant-clear').onclick();finish(box.window.EV_EVIDENCE);await late;await wait();
 assert.equal(elements.get('assistant-log').textContent,'');assert.equal(elements.get('assistant-current').textContent,'');
 h.s.mode='driver';chat.sync();await wait();assert.equal(elements.get('assistant-log').textContent,'');
 assert.equal(elements.get('assistant-question').children.length,10);
 question.value='compare';question.onchange();zone.value='2';elements.get('assistant-second-zone').value='2';zone.onchange();assert.equal(run.disabled,true);
 elements.get('assistant-second-zone').value='3';elements.get('assistant-second-zone').onchange();assert.equal(run.disabled,false);
 await run.onclick();assert.ok(elements.get('assistant-log').textContent.includes('Zone '+Z[3].id));
 elements.get('assistant-clear').onclick();h.s.mode='operator';chat.sync();await wait();assert.equal(elements.get('assistant-log').textContent,'');
 chat.close();
});

await test('recommendation runs on the bundled road graph without selecting a map zone',async()=>{
 box.atob=s=>Buffer.from(s,'base64').toString('binary');
 for(const f of ['routing.js','routing-graph.js'])vm.runInContext(read('app/js/'+f),box);
 const meta=JSON.parse(read('app/basemap/basemap.json')),R=6378137,[l,b,r,t]=meta.extent_m;
 const project=(lon,lat)=>[(R*lon*Math.PI/180-l)*meta.width/(r-l),(t-R*Math.log(Math.tan(Math.PI/4+lat*Math.PI/360)))*meta.height/(t-b)];
 const unproject=(_,x,y)=>[(l+x*(r-l)/meta.width)/R*180/Math.PI,(2*Math.atan(Math.exp((t-y*(t-b)/meta.height)/R))-Math.PI/2)*180/Math.PI];
 box.window.EV_MAP.unproject=unproject;
 const graph=box.window.EV_ROUTING.create(box.window.EV_ROUTING_DATA,meta),{engine,A,s}=harness();
 // harness installs an identity unprojection for doubles; restore real map projection here.
 box.window.EV_MAP.unproject=unproject;
 const hit=graph.nearest(project(Z[0].longitude,Z[0].latitude));s.point=unproject(meta,...hit.p);s.pointEdge=hit.e;
 A.mapRenderer={meta,project};A.getRouting=async()=>graph;
 const response=await engine.answer('recommend');assert.ok(response.cards?.length);assert.ok(response.cards[0].text.includes('Road distance'));assert.equal(s.zone,null);assert.equal(s.route,null);
 const ids=Array.from(response.checked);assert.ok(ids.length<=5);
 const distances=[];for(const i of ids){const route=graph.route(project(...s.point),project(Z[i].longitude,Z[i].latitude),{startEdge:s.pointEdge,departureMode:s.departureMode});if(!route.ok||(!route.coverageComplete&&route.routeUncertain))continue;const geo=route.points.map(p=>unproject(meta,...p));distances.push({i,km:geo.slice(1).reduce((d,p,j)=>d+A.hav(geo[j],p),0)});}
 distances.sort((a,b)=>a.km-b.km||a.i-b.i);assert.equal(response.selected,distances[0].i);
});

// Browser integration uses the app's actual script-tag loader, router, UI and file:// origin.
await test('file:// browser UI and actual navigation',async()=>{
 const chrome=process.env.CHROME_EXE||(process.platform==='win32'?'C:/Program Files/Google/Chrome/Application/chrome.exe':'/usr/bin/chromium');
 if(process.env.EV_SKIP_BROWSER){const e=Error('Browser check disabled by EV_SKIP_BROWSER: '+process.env.EV_SKIP_BROWSER);e.skip=true;throw e;}
 const version=spawnSync(chrome,['--version'],{encoding:'utf8'});
 if(version.status!==0){const e=Error('Browser executable unavailable: '+(version.error?.message||version.stderr||version.stdout));e.skip=true;throw e;}
 if(!fs.existsSync(chrome))throw Error('Set CHROME_EXE to run the required browser integration check.');
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'ev-chat-')),port=9400+Math.floor(Math.random()*500);
 const proc=spawn(chrome,['--headless=new','--no-sandbox','--disable-dev-shm-usage','--use-angle=swiftshader','--enable-unsafe-swiftshader',`--remote-debugging-port=${port}`,`--user-data-dir=${profile}`,'about:blank'],{stdio:'ignore'});
 const sleep=ms=>new Promise(r=>setTimeout(r,ms));let ws;const pending=new Map();let serial=0,exceptions=[];
 const ready=async(fn,ms=120000)=>{const deadline=Date.now()+ms;while(Date.now()<deadline){try{const v=await fn();if(v)return v;}catch{}await sleep(100);}throw Error('Browser condition timed out');};
 const send=(method,params={})=>new Promise((resolve,reject)=>{const id=++serial;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));});
 const evaluate=async(expression)=>{const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value;};
 try{
   const tab=await ready(async()=>{const response=await fetch(`http://127.0.0.1:${port}/json/list`);return(await response.json()).find(t=>t.type==='page');});
   ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
   ws.onmessage=({data})=>{const m=JSON.parse(data);if(m.id){const p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result);}}else if(m.method==='Runtime.exceptionThrown')exceptions.push(m.params.exceptionDetails.text);};
   await send('Runtime.enable');await send('Page.enable');await send('Page.navigate',{url:pathToFileURL(path.join(root,'app/index.html')).href});
   await ready(()=>evaluate('!!window.EV_CHAT'));
   await evaluate("EV_APP.setMode('driver')");await ready(()=>evaluate('!!EV_APP.state.data'));
   assert.equal(await evaluate('EV_CHAT.opened'),false);
   assert.equal(await evaluate('!!EV_ROUTING_DATA'),false);
   assert.equal(await evaluate('EV_APP.state.zone'),null);
   await evaluate("EV_APP.setMoment('2022-12-09',24,12)");assert.equal(await evaluate('EV_CHAT.opened'),false);assert.equal(await evaluate('EV_APP.state.point'),null);assert.equal(await evaluate('EV_APP.state.route'),null);assert.equal(await evaluate('!!window.EV_ROUTING_DATA'),false);
   await evaluate('document.getElementById("assistant-toggle").click()');await ready(()=>evaluate('document.getElementById("assistant-current").textContent.includes("Click a mapped road")'));
   assert.equal(await evaluate('document.querySelectorAll("#assistant-panel input,#assistant-panel textarea,#assistant-form").length'),0);
   await evaluate(`document.getElementById('assistant-question').value='reliability';document.getElementById('assistant-question').dispatchEvent(new Event('change'));document.getElementById('assistant-run').click()`);
   await ready(()=>evaluate('document.getElementById("assistant-log").textContent.includes("Measured interval coverage")'));
   await evaluate('document.getElementById("assistant-clear").click()');
   assert.equal(await evaluate('document.getElementById("assistant-log").textContent'), '');
   assert.equal(await evaluate('document.getElementById("assistant-current").textContent'), '');
   await evaluate("EV_APP.setMoment('2022-11-05',1,8)");
   const realRoute=await evaluate(`(async()=>{const A=EV_APP,g=await A.getRouting(),z=A.Z[0],hit=g.nearest?g.nearest(A.mapRenderer.project(z.longitude,z.latitude)):null;
     // Async worker deliberately exposes route only; snap with the already-loaded graph in this test.
     const local=EV_ROUTING.create(EV_ROUTING_DATA,A.mapRenderer.meta),p=local.nearest(A.mapRenderer.project(z.longitude,z.latitude));
     A.state.point=EV_MAP.unproject(A.mapRenderer.meta,...p.p);A.state.pointEdge=p.e;EV_CHAT.sync();return {point:A.state.point};})()`);
   assert.ok(realRoute.point.every(Number.isFinite));
   await ready(()=>evaluate('!!document.querySelector("#assistant-current [data-chat-zone]")'));
   const target=await evaluate('Number(document.querySelector("#assistant-current [data-chat-zone]").dataset.chatZone)');
   await evaluate('document.querySelector("#assistant-current [data-chat-zone]").click()');
   await ready(()=>evaluate(`EV_APP.state.route?.zone===${target} && !EV_APP.state.route.loading`));
   assert.equal(await evaluate('EV_APP.state.zone'),target);assert.equal(await evaluate('document.getElementById("drawer").hidden'),false);assert.equal(await evaluate('EV_APP.state.route.ok'),true);
   await ready(()=>evaluate('document.getElementById("assistant-current").textContent.includes("Drive in 3D")'));
   await evaluate('Array.from(document.querySelectorAll("#assistant-current button")).find(b=>b.textContent==="Drive in 3D").click()');
   await ready(()=>evaluate('EV_3D_STATUS().active && document.getElementById("drive-3d").textContent==="Stop drive"'));
   // Closing keeps the selected zone and route object identity.
   assert.equal(await evaluate('(()=>{const r=EV_APP.state.route,z=EV_APP.state.zone;EV_CHAT.close();return EV_APP.state.route===r&&EV_APP.state.zone===z;})()'),true);
   await evaluate('EV_CHAT.open()');await evaluate("EV_APP.setMode('operator')");await ready(()=>evaluate('document.getElementById("assistant-current").textContent.includes("port-weighted")'));
   assert.equal(await evaluate('document.querySelector("#assistant-current [data-chat-zone]").textContent'),'Show on map');
   const op=await evaluate('Number(document.querySelector("#assistant-current [data-chat-zone]").dataset.chatZone)');await evaluate('document.querySelector("#assistant-current [data-chat-zone]").click()');assert.equal(await evaluate('EV_APP.state.zone'),op);
   for(const width of [1440,900,390]){
     await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<741});await sleep(150);
     assert.equal(await evaluate('(()=>{const p=document.getElementById("assistant-panel").getBoundingClientRect(),m=document.querySelector(".map-hero").getBoundingClientRect();return p.left>=m.right-1||p.top>=m.bottom-1;})()'),true,'Chat overlaps map at '+width);
     assert.equal(await evaluate('document.documentElement.scrollWidth<=innerWidth'),true,'Horizontal overflow at '+width);
   }
   assert.deepEqual(exceptions,[]);
 }finally{ws?.close();proc.kill();await sleep(250);fs.rmSync(profile,{recursive:true,force:true});}
});
fs.writeFileSync(path.join(root,'tools/build/chat_test_results.json'),JSON.stringify(result,null,2)+'\n');
console.log(`${result.passed.length} passed, ${result.failed.length} failed, ${result.skipped.length} blocked.`);
if(result.failed.length)process.exitCode=1;
