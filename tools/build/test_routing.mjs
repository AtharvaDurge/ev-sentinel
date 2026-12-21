import fs from 'node:fs';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..','..');
globalThis.window=globalThis;
vm.runInThisContext(fs.readFileSync(path.join(root,'app/js/routing.js'),'utf8'));
const enc=a=>Buffer.from(a.buffer).toString('base64');
const meta={projection:'EPSG:3857',extent_m:[0,0,1000,1000],width:100,height:100};
const fixture={...meta,q:1,nodes:enc(new Uint16Array([0,0,10,0,10,10,20,10,90,90,95,90])),edges:enc(new Uint32Array([0,1,1,2,2,3,4,5])),directions:enc(new Uint8Array([1,3,3,3]))};
const synthetic=EV_ROUTING.create(fixture,meta);
let r=synthetic.route([2,0],[18,10],{strictNearest:true});assert.ok(r.ok);assert.deepEqual(r.points,[[2,0],[10,0],[10,10],[18,10]]);
assert.equal(synthetic.route([8,0],[2,0],{strictNearest:true}).ok,false,'reverse one-way must not be invented');
assert.equal(synthetic.route([2,0],[92,90]).ok,false,'disconnected roads must not be invented');
const alt=synthetic.route([8,0],[2,0]);if(alt.ok){assert.ok(alt.accessAlternative);assert.ok(alt.endGap>0);assert.ok(alt.points.every(p=>p[0]>=8))}
// Divided road: the clicked lane heads north, a parallel same-grade lane heads south.
const divided={...meta,q:1,nodes:enc(new Uint16Array([0,0,0,30,2,30,2,0,12,0])),
 edges:enc(new Uint32Array([0,1,1,2,2,3,3,4])),directions:enc(new Uint8Array([1,1,1,3])),road_groups:enc(new Uint32Array([1,2,1,3]))};
const d=EV_ROUTING.create(divided,meta),fixed=d.route([0,5],[12,0],{departureMode:'clicked'}),either=d.route([0,5],[12,0]);
assert.ok(fixed.ok&&either.ok&&either.departureAlternative);
assert.deepEqual(fixed.points[0],[0,5]);assert.deepEqual(either.points[0],[2,5]);assert.ok(either.roadLength<fixed.roadLength);
const differentGrade={...divided,road_groups:enc(new Uint32Array([1,2,9,3]))};
assert.ok(!EV_ROUTING.create(differentGrade,meta).route([0,5],[12,0]).departureAlternative,'separate grade must not be treated as same road');
vm.runInThisContext(fs.readFileSync(path.join(root,'app/js/routing-graph.js'),'utf8'));
const realMeta=JSON.parse(fs.readFileSync(path.join(root,'app/basemap/basemap.json'),'utf8'));
const real=EV_ROUTING.create(EV_ROUTING_DATA,realMeta);
const zones=JSON.parse(fs.readFileSync(path.join(root,'app/data/zones.json'),'utf8'));
const R=6378137,[l,b,right,t]=realMeta.extent_m;
function project(z){const x=R*z.longitude*Math.PI/180,y=R*Math.log(Math.tan(Math.PI/4+z.latitude*Math.PI/360));return [(x-l)*realMeta.width/(right-l),(t-y)*realMeta.height/(t-b)]}
let routes=0,unavailable=0,alternative=0,detours=0,checkedEdges=0,improved=0,strictUnavailable=0,oppositeStarts=0,reviewRequired=0,junctionStarts=0;
const pathLen=r=>r.points.slice(1).reduce((a,p,i)=>a+Math.hypot(p[0]-r.points[i][0],p[1]-r.points[i][1]),0);
for(let j=0;j<zones.length;j++){
 const origin=real.nearest(project(zones[(j+13)%zones.length])).p;const dest=project(zones[j]);
 const strict=real.route(origin,dest,{strictNearest:true});r=real.route(origin,dest);
 if(!strict.ok)strictUnavailable++;
 if(r.ok){routes++;if(r.routeUncertain)reviewRequired++;if(r.departureJunction)junctionStarts++;assert.ok(r.points.length>=2);assert.ok(r.points.every(p=>p.every(Number.isFinite)));assert.ok(r.startGap<=(r.departureAlternative?45:35)&&r.endGap<=900);checkedEdges+=r.validatedEdges;if(r.accessAlternative)alternative++;if(r.departureAlternative){oppositeStarts++;assert.ok(r.departureOffset<=45);const clicked=real.route(origin,dest,{departureMode:"clicked"});assert.ok(!clicked.ok||r.totalLength<clicked.totalLength+1e-8)}if(r.largeDetour)detours++;if(strict.ok&&pathLen(r)+1e-5<pathLen(strict))improved++}else unavailable++;
}
assert.ok(routes>=200);
const result={graphNodes:real.nodeCount,graphSegments:real.segmentCount,syntheticRoadTurns:true,oneWayRejection:true,disconnectedRejection:true,realPairs:zones.length,mappedRoutes:routes,unavailable,directedEdgesValidated:checkedEdges,alternativeAccessRoutes:alternative,shorterThanNearestOnly:improved,strictNearestUnavailable:strictUnavailable,largeDetoursFlagged:detours,oppositeCarriagewayAlternatives:oppositeStarts,syntheticCarriagewaySelection:true,differentGradeRejection:true,reviewRequired,junctionStarts};
fs.writeFileSync(path.join(root,'tools/build/routing_test_results.json'),JSON.stringify(result,null,2));console.log(result);
