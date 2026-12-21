import fs from 'node:fs';import vm from 'node:vm';import path from 'node:path';import assert from 'node:assert/strict';
const root=path.resolve(import.meta.dirname,'..','..');globalThis.window=globalThis;
for(const f of ['routing.js','routing-graph.js'])vm.runInThisContext(fs.readFileSync(path.join(root,'app/js',f),'utf8'));
const meta=JSON.parse(fs.readFileSync(path.join(root,'app/basemap/basemap.json'),'utf8')),zones=JSON.parse(fs.readFileSync(path.join(root,'app/data/zones.json'),'utf8')),data=EV_ROUTING_DATA,graph=EV_ROUTING.create(data,meta);
const R=6378137,[l,b,r,t]=meta.extent_m,project=z=>[(R*z.longitude*Math.PI/180-l)*meta.width/(r-l),(t-R*Math.log(Math.tan(Math.PI/4+z.latitude*Math.PI/360)))*meta.height/(t-b)];
const coords=zones.map(project),distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);let result={zone_origins:zones.length,valid:0,unavailable:0,review:0,backtracking_flagged:0,max_geometry_error:0,partial_coverage:!data.coverage_complete};
for(let i=0;i<coords.length;i++){
 const a=graph.nearest(coords[i]);if(!a){result.unavailable++;continue}
 const target=coords.map((p,j)=>({p,j,d:distance(p,a.p)})).filter(x=>x.j!==i).sort((a,b)=>a.d-b.d)[0];
 const route=graph.route(a.p,target.p);
 if(!route.ok){result.unavailable++;continue}
 result.valid++;if(route.routeUncertain)result.review++;if(route.backtrackMetres>25){assert.ok(route.routeUncertain);result.backtracking_flagged++}
 assert.ok(route.points.length>=2);assert.ok(route.points.every(p=>p.every(Number.isFinite)));
 const actual=route.points.slice(1).reduce((v,p,j)=>v+distance(p,route.points[j]),0);
 const error=Math.abs(actual-route.roadLength);result.max_geometry_error=Math.max(result.max_geometry_error,error);assert.ok(error<1e-5);
 assert.ok(route.departureOffset<=45.00001);
 assert.ok(route.startGap<=45.00001);
}
assert.equal(result.valid+result.unavailable,zones.length);
result.note='Nearest other zone from each zone-derived mapped road origin; not live navigation or proof of complete roads.';
fs.writeFileSync(path.join(root,'tools/build/waypoint_regression_results.json'),JSON.stringify(result,null,2));console.log(result);
