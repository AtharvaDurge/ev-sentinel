import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const root=path.resolve(import.meta.dirname,'..','..'),app=path.join(root,'app'),mod=process.env.EV_DOM_MODULE||'C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js';
const {Window}=await import(pathToFileURL(mod).href);
const w=new Window({url:'https://offline.test/index.html',settings:{enableJavaScriptEvaluation:true,disableJavaScriptFileLoading:true,disableCSSFileLoading:true}});
let draws=0,vertices=0,texUploads=0;const errors=[];
const gl=new Proxy({getShaderParameter:()=>true,getProgramParameter:()=>true,getAttribLocation:()=>0,createBuffer:()=>({}),createTexture:()=>({}),createProgram:()=>({}),createShader:()=>({}),getUniformLocation:()=>({}),bufferData:(t,a)=>{assert.ok(a.length>0);if(a instanceof Float32Array)assert.ok(a.every(Number.isFinite));vertices+=a.length},drawArrays:()=>draws++,drawElements:()=>draws++,texImage2D:()=>texUploads++},{get:(o,k)=>o[k]??(k===k.toUpperCase()?1:(()=>{}))});
w.Image=class{set src(v){assert.ok(v.startsWith('data:image/jpeg;base64,')||fs.existsSync(path.join(app,v)),v.slice(0,60));queueMicrotask(()=>this.onload?.())}};
w.Path2D=class{};
let noGL=true;
Object.defineProperty(w.HTMLCanvasElement.prototype,'getContext',{value:function(k){if(k==='webgl'||k==='experimental-webgl')return noGL?null:gl;return new Proxy({measureText:t=>({width:String(t).length*7}),createLinearGradient:()=>({addColorStop(){}})},{get:(o,k)=>o[k]??(()=>{}),set:(o,k,v)=>(o[k]=v,true)})}});
w.document.write(fs.readFileSync(path.join(app,'index.html'),'utf8').replace(/<script[\s\S]*?<\/script>/g,''));
const d=w.document,$=id=>d.getElementById(id);
for(const id of ['map-stage','city-map','city-3d'])$(id).getBoundingClientRect=()=>({width:1150,height:650,left:0,top:0,right:1150,bottom:650});
const append=d.head.append.bind(d.head);d.head.append=function(el){if(el.tagName==='SCRIPT'&&el.src){const p=new URL(el.src).pathname.slice(1);try{w.eval(fs.readFileSync(path.join(app,p),'utf8'));queueMicrotask(()=>el.onload?.())}catch(e){errors.push(e.message);queueMicrotask(()=>el.onerror?.())}return}return append(el)};
w.eval('window.EV_DAY=Object.create(null);window.EV_PROFILE=Object.create(null);');
for(const f of ['js/vendor/d3.min.js','data/generated/meta.js','js/basemap-manifest.js','js/world-geography.js','js/region-detail.js','js/road-geometry.js','js/routing.js','js/map.js','js/map3d.js','js/app.js','js/evidence.js'])w.eval(fs.readFileSync(path.join(app,f),'utf8'));
const wait=async fn=>{for(let i=0;i<200;i++){if(fn())return;await new Promise(r=>setTimeout(r,10))}throw Error('timeout')};
d.querySelector('[data-mode=driver]').click();await wait(()=>w.EV_APP.state.data);
$('view-3d').click();await wait(()=>$('toast').textContent.includes('3D unavailable'));assert.equal(w.EV_3D_STATUS().active,false);assert.equal($('city-3d').hidden,true);
noGL=false;$('view-3d').click();await wait(()=>w.EV_3D_STATUS().active&&w.EV_3D_STATUS().scene.markers===275);
let scene=w.EV_3D_STATUS().scene;assert.equal(scene.vertices,256*133);assert.equal(scene.triangles,255*132*2);assert.equal(scene.buildings,28);
assert.equal($('city-3d').hidden,false);assert.equal($('map3d-controls').hidden,false);
let before=scene.distance;$('zoom-in').click();assert.ok(w.EV_3D_STATUS().scene.distance<before);
$('operator-mode').click();await wait(()=>!$('bars-3d').hidden);$('bars-3d').click();assert.ok($('bars-3d').classList.contains('active'));await wait(()=>w.EV_3D_STATUS().scene.markers===275);
$('view-2d').click();assert.ok($('city-3d').hidden);assert.equal(w.EV_3D_STATUS().active,false);
$('view-3d').click();await wait(()=>w.EV_3D_STATUS().active);$('zoom-world').click();assert.equal(w.EV_3D_STATUS().active,false);
const math=w.EV_3D.math;let c=math.camera([0,0,0],100,0,.9,1.5),p=math.screen(c,[0,0,0],900,600);assert.ok(Math.abs(p[0]-450)<1e-4&&Math.abs(p[1]-300)<1e-4);assert.equal(math.decode(w.EV_3D_ASSETS.grid).length,256*133);assert.ok(draws>=3);assert.equal(texUploads,6);
// Integration: an unusual real mapped detour is visibly distinguished without hiding the route.
$('driver-mode').click();await wait(()=>w.EV_APP.state.data);
w.eval(fs.readFileSync(path.join(app,'js/routing-graph.js'),'utf8'));
const A=w.EV_APP,graph=w.EV_ROUTING.create(w.EV_ROUTING_DATA,A.mapRenderer.meta);let flagged=null;
for(let i=0;i<A.Z.length&&!flagged;i++){let z=A.Z[(i+13)%A.Z.length],dest=A.Z[i],p=graph.nearest(A.mapRenderer.project(z.longitude,z.latitude)).p,r=graph.route(p,A.mapRenderer.project(dest.longitude,dest.latitude));if(r.ok&&r.routeUncertain)flagged={i,p}}
assert.ok(flagged);A.state.point=w.EV_MAP.unproject(A.mapRenderer.meta,...flagged.p);A.selectZone(flagged.i);
await wait(()=>A.state.route?.ok&&!!$('fit-route'));assert.ok(A.state.route.routeUncertain);assert.ok(! $('show-detour'));assert.ok(d.querySelector('.route-caution'));$('view-3d').click();await wait(()=>w.EV_3D_STATUS().active&&w.EV_3D_STATUS().scene.routeVertices>0);assert.equal($('drive-3d').hidden,false);$('view-2d').click();
// Disconnected route is a direction-only indication, never enabled for drive replay.
const zoneXY=A.Z.map(z=>A.mapRenderer.project(z.longitude,z.latitude));let disconnected=null;
for(let i=0;i<zoneXY.length&&!disconnected;i++){
 const a=graph.nearest(zoneXY[i]);if(!a)continue;
 const j=zoneXY.map((p,j)=>({j,d:Math.hypot(p[0]-a.p[0],p[1]-a.p[1])})).filter(x=>x.j!==i).sort((a,b)=>a.d-b.d)[0].j;
 const r=graph.route(a.p,zoneXY[j]);if(!r.ok)disconnected={i:j,p:a.p}
}
assert.ok(disconnected);A.state.point=w.EV_MAP.unproject(A.mapRenderer.meta,...disconnected.p);A.selectZone(disconnected.i);
await wait(()=>A.state.route&&!A.state.route.loading&&!A.state.route.ok);assert.ok(d.querySelector('.route-caution').textContent.includes('direction only'));
$('view-3d').click();await wait(()=>w.EV_3D_STATUS().active&&w.EV_3D_STATUS().scene.routeVertices>0);
assert.ok($('drive-3d').hidden);$('view-2d').click();
assert.deepEqual(errors,[]);
const result={test:'Happy DOM + WebGL API mock; not GPU/browser rendering',webgl_unavailable_fallback:true,scene,driver_operator_switch:true,metric_columns_toggle:true,zoom_and_world_switch:true,detour_visible_with_warning:true,unavailable_direction_only:true,projection_center:true,texture_upload_calls:texUploads,draw_calls:draws,console_errors:errors};
fs.writeFileSync(path.join(root,'tools/build/terrain3d_test_results.json'),JSON.stringify(result,null,2));console.log(result);await w.happyDOM.close();
