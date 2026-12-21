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
Object.defineProperty(w.HTMLCanvasElement.prototype,'getContext',{value:function(){return new Proxy({measureText:t=>({width:String(t).length*7}),fillText:t=>drawn.push(String(t)),strokeText:()=>{},createLinearGradient:()=>({addColorStop(){}})},{get:(o,k)=>o[k]??(()=>{}),set:(o,k,v)=>(o[k]=v,true)})}});
const errors=[];w.console.error=(...args)=>errors.push(args.join(' '));
const start=performance.now();
w.document.write(fs.readFileSync(path.join(app,'index.html'),'utf8').replace(/<script[\s\S]*?<\/script>/g,'').replace(/<link[^>]*rel="stylesheet"[^>]*>/g,'<style>'+fs.readFileSync(path.join(app,'css/app.css'),'utf8')+'</style>'));
const append=w.document.head.append.bind(w.document.head);
w.document.head.append=function(el){if(el.tagName==='SCRIPT'&&el.src){const p=new URL(el.src).pathname.slice(1);try{w.eval(fs.readFileSync(path.join(app,p),'utf8'));queueMicrotask(()=>el.onload?.())}catch(e){errors.push(e.message);queueMicrotask(()=>el.onerror?.())}return}return append(el)};
w.eval('window.EV_DAY=Object.create(null);window.EV_PROFILE=Object.create(null);');for(const f of ['js/vendor/d3.min.js','data/generated/meta.js','js/basemap-manifest.js','js/world-geography.js','js/region-detail.js','js/road-geometry.js','js/routing.js','js/map.js','js/app.js','js/evidence.js'])w.eval(fs.readFileSync(path.join(app,f),'utf8'));
const {EV_APP:a,EV_LAB:lab,document:d}=w,initial=Math.round(performance.now()-start);const $=id=>d.getElementById(id);const fixtures=JSON.parse(fs.readFileSync(path.join(root,'tools/build/ui_samples.json'),'utf8'));$('map-stage').getBoundingClientRect=()=>({width:1150,height:650,left:0,top:0,right:1150,bottom:650});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));const ready=async fn=>{for(let i=0;i<100;i++){if(fn())return;await sleep(10)}throw Error('timeout')};
let t=performance.now();d.querySelector('[data-mode=driver]').click();await ready(()=>a.state.data);let day=Math.round(performance.now()-t);assert.equal(a.mapRenderer.zoneCount,275); assert.equal(a.mapRenderer.stats().palette,'day'); await ready(()=>a.mapRenderer.stats().layer==='day_overview');const cityStats=a.mapRenderer.stats();assert.equal(d.querySelectorAll('.legend-band').length,4);assert.equal(new Set(w.EV_MAP.legendBands('busy',[0,10000]).map(b=>b.colour)).size,4);for(const v of [0,1999,2000,4999,5000,7999,8000,10000]){const bands=w.EV_MAP.legendBands('busy',[0,10000]);assert.equal(w.EV_MAP.markerColour(v,'busy',[0,10000]),bands.filter(b=>v>=b.min).at(-1).colour)}assert.equal(w.EV_MAP.detailOpacity(.45),0);assert.equal(w.EV_MAP.detailOpacity(.78),0);assert.equal(w.EV_MAP.detailOpacity(1),1);assert.ok(w.EV_MAP.detailOpacity(.9)>0&&w.EV_MAP.detailOpacity(.9)<1);a.mapRenderer.debugZoom(.45,310,180);await ready(()=>a.mapRenderer.stats().layer==='regional');const regionStats=a.mapRenderer.stats();assert.equal(regionStats.contextLayer,'regional');a.mapRenderer.reset();await ready(()=>a.mapRenderer.stats().layer==='day_overview');assert.ok(cityStats.visibleLabels>0);$('zoom-world').click();await ready(()=>a.mapRenderer.stats().layer==='world');const worldStats=a.mapRenderer.stats();assert.ok(worldStats.zoom<.01);assert.ok(worldStats.visibleLabels>0);assert.ok(drawn.includes('China')||drawn.includes('India'));$('zoom-reset').click();await ready(()=>a.mapRenderer.stats().layer==='day_overview');assert.equal(a.mapRenderer.stats().zoom,1);console.log('World and city checks passed',worldStats,cityStats);
const alignment=JSON.parse(fs.readFileSync(path.join(root,'tools/build/basemap_test_results.json'),'utf8')).zone_alignment_checks;
let maxProjectionError=0,maxRoundtripError=0;
for(const k of [1,3,8]){a.mapRenderer.debugZoom(k,41,-35);for(const z of alignment){const p=a.mapRenderer.project(z.lon,z.lat),t=a.mapRenderer.worldToScreen(...p),q=a.mapRenderer.screenToWorld(...t);maxProjectionError=Math.max(maxProjectionError,Math.hypot(p[0]-z.pixel[0],p[1]-z.pixel[1]));maxRoundtripError=Math.max(maxRoundtripError,Math.hypot(p[0]-q[0],p[1]-q[1]));}if(k>2.2)assert.equal(a.mapRenderer.stats().individualCount,275)}
assert.ok(maxProjectionError<1e-7);assert.ok(maxRoundtripError<1e-7);
a.mapRenderer.debugZoom(1);assert.ok(a.mapRenderer.stats().clusters<275);

// Actual bundled road geometry and every nearby zone, with a fixed car origin.
const cv=$('city-map');cv.getBoundingClientRect=()=>({width:1150,height:650,left:0,top:0,right:1150,bottom:650});
a.mapRenderer.reset();await sleep(50);
const click=(x,y)=>cv.dispatchEvent(new w.MouseEvent('click',{clientX:x,clientY:y,bubbles:true}));
const raw=Buffer.from(w.EV_ROADS.segments[0],'base64');let chosen=null;
for(let j=0;j<raw.length;j+=8*31){const x=(raw.readUInt16LE(j)+raw.readUInt16LE(j+4))/16,y=(raw.readUInt16LE(j+2)+raw.readUInt16LE(j+6))/16;const p=a.mapRenderer.worldToScreen(x,y);if(p[0]<300||p[0]>850||p[1]<80||p[1]>550)continue;if(!a.mapRenderer.snapRoad(...p))continue;click(...p);if(a.state.point){chosen=p;break}a.closeDrawer()}
assert.ok(chosen,'road click must place car');const origin=[...a.state.point];const carSizes=[];for(const zoom of [0.5,1,3,6,12]){a.mapRenderer.debugZoom(zoom);carSizes.push(a.mapRenderer.stats().carMarker.length)}assert.ok(carSizes.every((v,i)=>i===0||v>=carSizes[i-1]));assert.ok(carSizes.at(-1)>carSizes[0]);assert.ok(carSizes.at(-1)<=44);a.mapRenderer.reset();
const hav=(x,y)=>{let r=Math.PI/180,dy=(y[1]-x[1])*r,dx=(y[0]-x[0])*r;return 12742*Math.asin(Math.min(1,Math.sqrt(Math.sin(dy/2)**2+Math.cos(x[1]*r)*Math.cos(y[1]*r)*Math.sin(dx/2)**2)))};
for(const radius of [3,5,10,15,25]){a.state.radius=radius;await a.setMoment();const expected=Array.from(a.Z,(z,i)=>({i,d: hav(origin,[z.longitude,z.latitude])})).filter(z=>z.d<=radius).sort((x,y)=>x.d-y.d).map(z=>z.i);assert.deepEqual(Array.from(a.state.nearby,z=>z.i),expected);assert.equal(d.querySelectorAll('#nearby-list [data-zone]').length,expected.length)}
const resultIndex=a.state.nearby.find(z=>a.state.data.prediction[a.state.hour*a.Z.length+z.i]>=5000)?.i??a.state.nearby[0].i;
const button=d.querySelector('#nearby-list [data-zone="'+resultIndex+'"]');assert.ok(button);button.click();assert.equal(a.state.zone,resultIndex);assert.equal($('drawer-title').textContent,'Zone '+a.Z[resultIndex].id);assert.deepEqual(Array.from(a.state.point),origin);await ready(()=>a.state.route&&!a.state.route.loading);assert.ok(a.state.route.ok||a.state.route.reason);if(a.state.route.ok)assert.ok(a.state.route.km>=0);await sleep(600);assert.ok(a.mapRenderer.stats().zoom>0);a.closeDrawer();a.mapRenderer.reset();await sleep(40);assert.equal(a.mapRenderer.stats().markerStyle,'circle');
let rejected=false;for(let x=320;x<850&&!rejected;x+=30)for(let y=80;y<550&&!rejected;y+=30){if(a.mapRenderer.snapRoad(x,y))continue;click(x,y);if($('toast').textContent.includes('Choose a visible mapped road')){assert.deepEqual(Array.from(a.state.point),origin);rejected=true}}
assert.ok(rejected,'off-road click should reject');$('clear-location').click();assert.equal(a.state.point,null);assert.equal(a.state.nearby.length,0);
console.log('Driver road selection, all-zone radius, destination focus and fixed car origin checks passed');
for(const f of fixtures.samples){await a.setMoment(f.date,f.horizon,f.hour);a.selectZone(f.zone);$('reveal').click();for(const k of ['prediction','actual','lower','upper'])assert.equal(Number($('detail-'+k).dataset.bp),f[k],k+' '+f.date);assert.equal(!!$('confidence-warning'),!!f.low_confidence_asof)}
let f=fixtures.saturated;await a.setMoment(f.date,f.horizon,f.hour);a.selectZone(f.zone);$('reveal').click();assert.ok($('confidence-warning'));assert.equal(Number($('detail-actual').dataset.bp),10000);
$('operator-mode').click();assert.equal(a.mapRenderer.stats().palette,'night');await ready(()=>d.querySelectorAll('.pulse-row').length===3);$('accuracy-detail').open=true;await a.renderAccuracy();assert.ok($('hour-errors'));
$('evidence-mode').click();
for(const tab of ['normal','lastweek','factors','holidays','odd','models','failures','limits']){lab.state.tab=tab;await lab.render();assert.ok(d.querySelector('#lab-content .source'),tab+' '+$('lab-content').textContent);assert.ok(d.querySelector('#lab-content h2'))}
lab.state.tab='failures';for(const f of ['coverage','saturation','precision','adaptive']){lab.state.failure=f;await lab.render();assert.ok(d.querySelector('#lab-content .source'),f)}
lab.state.tab='models';for(const h of [1,24])for(const m of ['mae_pp','zone_mae_pp','capacity_weighted_mae_pp']){lab.state.h=h;lab.state.metric=m;await lab.render();const e=w.EV_EVIDENCE;let actual=Array.from(d.querySelectorAll('.bar-row')).map(x=>Number(x.dataset.value));let exp=['last_available','last_week','daytype_median','similar_scaled','ML','adaptive'].map(model=>e.metrics.find(r=>r.horizon===h&&r.model===model&&r.sample==='clean'&&r.segment==='overall'&&(r.train_mode==='clean'||r.train_mode==='baseline'))[m]);assert.deepEqual(actual,exp)}
assert.deepEqual(errors,[]);const result={engine:'Happy DOM simulated document; script injection intercepted and loaded from local disk (not a real browser or file:// validation)',initial_script_dom_ms:initial,first_day_dom_ms:day,random_zone_hours:10,exact_fields_per_row:4,saturated_warning:true,evidence_tabs:8,model_metric_combinations:6,map_zones:a.mapRenderer.zoneCount,default_palettes:true,world_navigation:true,worldStats,cityStats,regionStats,distinct_colour_bands:true,regional_tile_hidden:true,feathered_transition_math:true,projection_alignment_5_zones_3_zoom_levels:true,maxProjectionError,maxRoundtripError,driver_road_selection:true,driver_all_radius_matches:true,driver_destination_focus:true,driver_offroad_rejection:true,zoom_relative_car_sizes:carSizes,console_errors:errors.length};fs.writeFileSync(path.join(root,'tools/build/map_style_test_results.json'),JSON.stringify(result,null,2));console.log(result);await w.happyDOM.close();





