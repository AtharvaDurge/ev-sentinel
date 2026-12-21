import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {performance} from 'node:perf_hooks';
const root=path.resolve(import.meta.dirname,'..','..'), app=path.join(root,'app');
const mod=process.env.EV_DOM_MODULE||'C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js';
const {Window}=await import(pathToFileURL(mod).href);
const w=new Window({url:'https://offline.test/index.html',settings:{enableJavaScriptEvaluation:true,disableJavaScriptFileLoading:true,disableCSSFileLoading:true}});
const drawn=[];w.Path2D=class{constructor(d){assert.ok(d.startsWith('M'))}};
w.Image=class{set src(v){assert.ok(fs.existsSync(path.join(app,v)),v);queueMicrotask(()=>this.onload?.())}};
Object.defineProperty(w.HTMLCanvasElement.prototype,'getContext',{value:function(){return new Proxy({measureText:t=>({width:String(t).length*7}),fillText:t=>drawn.push(String(t)),strokeText:()=>{}},{get:(o,k)=>o[k]??(()=>{}),set:(o,k,v)=>(o[k]=v,true)})}});
const errors=[];w.console.error=(...args)=>errors.push(args.join(' '));
const start=performance.now();
w.document.write(fs.readFileSync(path.join(app,'index.html'),'utf8').replace(/<script[\s\S]*?<\/script>/g,'').replace(/<link[^>]*rel="stylesheet"[^>]*>/g,'<style>'+fs.readFileSync(path.join(app,'css/app.css'),'utf8')+'</style>'));
const append=w.document.head.append.bind(w.document.head);
w.document.head.append=function(el){if(el.tagName==='SCRIPT'&&el.src){const p=new URL(el.src).pathname.slice(1);try{w.eval(fs.readFileSync(path.join(app,p),'utf8'));queueMicrotask(()=>el.onload?.())}catch(e){errors.push(e.message);queueMicrotask(()=>el.onerror?.())}return}return append(el)};
w.eval('window.EV_DAY=Object.create(null);window.EV_PROFILE=Object.create(null);');for(const f of ['js/vendor/d3.min.js','data/generated/meta.js','js/basemap-manifest.js','js/world-geography.js','js/map.js','js/app.js','js/evidence.js'])w.eval(fs.readFileSync(path.join(app,f),'utf8'));
const {EV_APP:a,EV_LAB:lab,document:d}=w,initial=Math.round(performance.now()-start);const $=id=>d.getElementById(id);const fixtures=JSON.parse(fs.readFileSync(path.join(root,'tools/build/ui_samples.json'),'utf8'));$('map-stage').getBoundingClientRect=()=>({width:1150,height:650,left:0,top:0,right:1150,bottom:650});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));const ready=async fn=>{for(let i=0;i<100;i++){if(fn())return;await sleep(10)}throw Error('timeout')};
let t=performance.now();d.querySelector('[data-mode=driver]').click();await ready(()=>a.state.data);let day=Math.round(performance.now()-t);assert.equal(a.mapRenderer.zoneCount,275); assert.equal(a.mapRenderer.stats().palette,'day'); await ready(()=>a.mapRenderer.stats().layer==='day_overview');const cityStats=a.mapRenderer.stats();assert.ok(cityStats.visibleLabels>0);$('zoom-world').click();await ready(()=>a.mapRenderer.stats().layer==='world');const worldStats=a.mapRenderer.stats();assert.ok(worldStats.zoom<.01);assert.ok(worldStats.visibleLabels>0);assert.ok(drawn.includes('China')||drawn.includes('India'));$('zoom-reset').click();await ready(()=>a.mapRenderer.stats().layer==='day_overview');assert.equal(a.mapRenderer.stats().zoom,1);console.log('World and city checks passed',worldStats,cityStats);
const alignment=JSON.parse(fs.readFileSync(path.join(root,'tools/build/basemap_test_results.json'),'utf8')).zone_alignment_checks;
let maxProjectionError=0,maxRoundtripError=0;
for(const k of [1,3,8]){a.mapRenderer.debugZoom(k,41,-35);for(const z of alignment){const p=a.mapRenderer.project(z.lon,z.lat),t=a.mapRenderer.worldToScreen(...p),q=a.mapRenderer.screenToWorld(...t);maxProjectionError=Math.max(maxProjectionError,Math.hypot(p[0]-z.pixel[0],p[1]-z.pixel[1]));maxRoundtripError=Math.max(maxRoundtripError,Math.hypot(p[0]-q[0],p[1]-q[1]));}if(k>2.2)assert.equal(a.mapRenderer.stats().individualCount,275)}
assert.ok(maxProjectionError<1e-7);assert.ok(maxRoundtripError<1e-7);
a.mapRenderer.debugZoom(1);assert.ok(a.mapRenderer.stats().clusters<275);

for(const f of fixtures.samples){await a.setMoment(f.date,f.horizon,f.hour);a.selectZone(f.zone);$('reveal').click();for(const k of ['prediction','actual','lower','upper'])assert.equal(Number($('detail-'+k).dataset.bp),f[k],k+' '+f.date);assert.equal(!!$('confidence-warning'),!!f.low_confidence_asof)}
let f=fixtures.saturated;await a.setMoment(f.date,f.horizon,f.hour);a.selectZone(f.zone);$('reveal').click();assert.ok($('confidence-warning'));assert.equal(Number($('detail-actual').dataset.bp),10000);
$('operator-mode').click();assert.equal(a.mapRenderer.stats().palette,'night');await ready(()=>d.querySelectorAll('.pulse-row').length===3);$('accuracy-detail').open=true;await a.renderAccuracy();assert.ok($('hour-errors'));
$('evidence-mode').click();
for(const tab of ['normal','lastweek','factors','holidays','odd','models','failures','limits']){lab.state.tab=tab;await lab.render();assert.ok(d.querySelector('#lab-content .source'),tab+' '+$('lab-content').textContent);assert.ok(d.querySelector('#lab-content h2'))}
lab.state.tab='failures';for(const f of ['coverage','saturation','precision','adaptive']){lab.state.failure=f;await lab.render();assert.ok(d.querySelector('#lab-content .source'),f)}
lab.state.tab='models';for(const h of [1,24])for(const m of ['mae_pp','zone_mae_pp','capacity_weighted_mae_pp']){lab.state.h=h;lab.state.metric=m;await lab.render();const e=w.EV_EVIDENCE;let actual=Array.from(d.querySelectorAll('.bar-row')).map(x=>Number(x.dataset.value));let exp=['last_available','last_week','daytype_median','similar_scaled','ML','adaptive'].map(model=>e.metrics.find(r=>r.horizon===h&&r.model===model&&r.sample==='clean'&&r.segment==='overall'&&(r.train_mode==='clean'||r.train_mode==='baseline'))[m]);assert.deepEqual(actual,exp)}
assert.deepEqual(errors,[]);const result={engine:'Happy DOM simulated document; script injection intercepted and loaded from local disk (not a real browser or file:// validation)',initial_script_dom_ms:initial,first_day_dom_ms:day,random_zone_hours:10,exact_fields_per_row:4,saturated_warning:true,evidence_tabs:8,model_metric_combinations:6,map_zones:a.mapRenderer.zoneCount,default_palettes:true,world_navigation:true,worldStats,cityStats,projection_alignment_5_zones_3_zoom_levels:true,maxProjectionError,maxRoundtripError,console_errors:errors.length};fs.writeFileSync(path.join(root,'tools/build/world_dom_test_results.json'),JSON.stringify(result,null,2));console.log(result);await w.happyDOM.close();

