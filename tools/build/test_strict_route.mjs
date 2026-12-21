import fs from 'node:fs';import path from 'node:path';import vm from 'node:vm';import assert from 'node:assert/strict';
const root=path.resolve(import.meta.dirname,'..','..');globalThis.window=globalThis;vm.runInThisContext(fs.readFileSync(path.join(root,'app/js/routing.js'),'utf8'));
const enc=a=>Buffer.from(a.buffer).toString('base64'),meta={projection:'EPSG:3857',extent_m:[0,0,1000,1000],width:100,height:100};
const fixture=(nodes,edges,dirs,extra={})=>({...meta,q:1,nodes:enc(new Uint16Array(nodes)),edges:enc(new Uint32Array(edges)),directions:enc(new Uint8Array(dirs)),...extra});
// Junction with a real short turn and a long alternative. When the turn is forbidden,
// the graph must use the available detour, never draw a shortcut across the intersection.
const nodes=[10,10,20,10,30,10,20,40,30,40],edges=[0,1,1,2,1,3,3,4,4,2],dirs=[1,1,1,1,1];
const unrestricted=EV_ROUTING.create(fixture(nodes,edges,dirs),meta);
let r=unrestricted.route([11,10],[29,10],{strictNearest:true});assert.ok(r.ok);assert.equal(r.roadLength,18);
const restricted=EV_ROUTING.create(fixture(nodes,edges,dirs,{forbidden_turns:enc(new Uint32Array([0,2]))}),meta);
r=restricted.route([11,10],[29,10],{strictNearest:true});assert.equal(r.ok,false,'Cannot reach the end of forbidden one-way segment from wrong direction');
const r2=restricted.route([11,10],[30,10],{strictNearest:true});assert.ok(r2.ok);assert.equal(r2.roadLength,79);
// The same visual crossing at a different grade has no identical OSM node.
const cross=EV_ROUTING.create(fixture([10,20,30,20,20,10,20,30],[0,1,2,3],[3,3]),meta);
assert.equal(cross.route([12,20],[20,28],{strictNearest:true}).ok,false);
// Long route should be held for review, not promoted as verified navigation.
const detour=EV_ROUTING.create(fixture([10,10,10,80,80,80,80,10],[0,1,1,2,2,3],[3,3,3]),meta);
r=detour.route([10,11],[80,11],{departureMode:'clicked'});assert.ok(r.ok);assert.ok(r.routeUncertain);assert.ok(r.detourRatio>1.65);
const result={shortestUnrestricted:true,forbiddenTurnRejection:true,legalDetourToReachableEndpoint:true,differentGradeCrossingRejected:true,detourReview:true};
fs.writeFileSync(path.join(root,'tools/build/strict_route_checks.json'),JSON.stringify(result,null,2));console.log(result);
