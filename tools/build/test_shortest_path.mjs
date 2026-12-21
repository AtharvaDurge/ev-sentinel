import fs from 'node:fs';import path from 'node:path';import vm from 'node:vm';import assert from 'node:assert/strict';
const root=path.resolve(import.meta.dirname,'..','..');globalThis.window=globalThis;
for(const f of ['routing.js','routing-graph.js'])vm.runInThisContext(fs.readFileSync(path.join(root,'app/js',f),'utf8'));
const meta=JSON.parse(fs.readFileSync(path.join(root,'app/basemap/basemap.json'),'utf8')),zones=JSON.parse(fs.readFileSync(path.join(root,'app/data/zones.json'),'utf8')),data=EV_ROUTING_DATA,graph=EV_ROUTING.create(data,meta);
const decode=(s,T)=>new T(Uint8Array.from(Buffer.from(s,'base64')).buffer),xy=decode(data.nodes,Uint16Array),edges=decode(data.edges,Uint32Array),dirs=decode(data.directions,Uint8Array),q=data.q,n=xy.length/2;
const point=i=>[xy[i*2]/q,xy[i*2+1]/q],dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]),adj=Array.from({length:n},()=>[]);
for(let e=0;e<dirs.length;e++){let a=edges[2*e],b=edges[2*e+1],d=dist(point(a),point(b));if(dirs[e]&1)adj[a].push([b,d,e*2]);if(dirs[e]&2)adj[b].push([a,d,e*2+1])}
const patterns=[...(data.forbidden_sequences||[])],pairs=data.forbidden_turns?decode(data.forbidden_turns,Uint32Array):[];
for(let i=0;i<pairs.length;i+=2)patterns.push([pairs[i],pairs[i+1]]);
const forbidden=new Set(patterns.map(p=>p.join(','))),prefixes=new Set(),maxLen=Math.max(1,...patterns.map(p=>p.length));
for(const p of patterns)for(let j=1;j<p.length;j++)prefixes.add(p.slice(0,j).join(','));
function step(history,arc){const seq=[...history,arc];for(let size=1;size<=Math.min(maxLen,seq.length);size++)if(forbidden.has(seq.slice(-size).join(',')))return null;
 for(let size=Math.min(maxLen-1,seq.length);size>0;size--){const suffix=seq.slice(-size);if(prefixes.has(suffix.join(',')))return suffix}return []}
function dijkstra(route){const ae=route.startEdge,be=route.endEdge,a=edges[ae*2],b=edges[ae*2+1],c=edges[be*2],d=edges[be*2+1],start=route.points[0],end=route.points.at(-1);
 let heap=[],D=new Map();const push=(i,v,h)=>{if(!h)return;const key=i+'|'+h.join(',');if(v>=(D.get(key)??Infinity))return;D.set(key,v);const item={i,v,h,key};let j=heap.length;heap.push(item);while(j>0){let p=(j-1)>>1;if(heap[p].v<=v)break;heap[j]=heap[p];j=p}heap[j]=item};
 const pop=()=>{const x=heap[0],last=heap.pop();if(heap.length){let j=0;while(j*2+1<heap.length){let k=j*2+1;if(k+1<heap.length&&heap[k+1].v<heap[k].v)k++;if(heap[k].v>=last.v)break;heap[j]=heap[k];j=k}heap[j]=last}return x};
 if(dirs[ae]&1)push(b,dist(start,point(b)),step([],ae*2));if(dirs[ae]&2)push(a,dist(start,point(a)),step([],ae*2+1));if(dist(start,point(a))<1e-7)push(a,0,[]);if(dist(start,point(b))<1e-7)push(b,0,[]);
 let best=Infinity;if(ae===be){let t=dist(point(a),start),u=dist(point(a),end);if((u>=t&&dirs[ae]&1)||(u<=t&&dirs[ae]&2))best=dist(start,end)}
 while(heap.length){let {i,v,h,key}=pop();if(v!==D.get(key))continue;if(v>best)break;
  if(i===c&&(dist(end,point(c))<1e-7||((dirs[be]&1)&&step(h,be*2))))best=Math.min(best,v+dist(end,point(c)));
  if(i===d&&(dist(end,point(d))<1e-7||((dirs[be]&2)&&step(h,be*2+1))))best=Math.min(best,v+dist(end,point(d)));
  for(const [j,len,arc] of adj[i])push(j,v+len,step(h,arc))}
 return best;
}
const R=6378137,[l,b,r,t]=meta.extent_m,project=z=>[(R*z.longitude*Math.PI/180-l)*meta.width/(r-l),(t-R*Math.log(Math.tan(Math.PI/4+z.latitude*Math.PI/360)))*meta.height/(t-b)];
let checked=0,maxError=0;for(let j=0;j<zones.length&&checked<12;j+=17){const origin=graph.nearest(project(zones[(j+13)%zones.length])).p,route=graph.route(origin,project(zones[j]));if(!route.ok)continue;let reference=dijkstra(route),error=Math.abs(reference-route.roadLength);assert.ok(error<1e-6,'A* mismatch: '+error);maxError=Math.max(maxError,error);checked++}assert.equal(checked,12);
const result={checked,independentDijkstra:'shortest directed path between selected access points with forbidden turn sequences',maximumErrorMapUnits:maxError,restriction_patterns:patterns.length,scope:'Mapped graph only; no guarantee for omitted roads or unsupported restrictions.'};console.log(result);fs.writeFileSync(path.join(root,'tools/build/shortest_path_check.json'),JSON.stringify(result,null,2));
const zone=zones.find(z=>String(z.id)==='343');assert.ok(zone);
const origin=graph.nearest(project({longitude:114.0081,latitude:22.616})).p;
const fixed=graph.route(origin,project(zone),{departureMode:'clicked'}),either=graph.route(origin,project(zone),{departureMode:'either'});
assert.ok(fixed.ok&&either.ok);assert.ok(Math.abs(dijkstra(fixed)-fixed.roadLength)<1e-6);assert.ok(Math.abs(dijkstra(either)-either.roadLength)<1e-6);
assert.ok(fixed.backtrackMetres<1);assert.ok(either.backtrackMetres<1);
const inverse=([x,y])=>[ (l+x*(r-l)/meta.width)/R*180/Math.PI,(2*Math.atan(Math.exp((t-y*(t-b)/meta.height)/R))-Math.PI/2)*180/Math.PI];
const radians=x=>x*Math.PI/180;
const km=(a,b)=>{let [x,y]=inverse(a).map(radians),[X,Y]=inverse(b).map(radians);return 12742*Math.asin(Math.min(1,Math.sqrt(Math.sin((Y-y)/2)**2+Math.cos(y)*Math.cos(Y)*Math.sin((X-x)/2)**2)))};
const summarize=route=>({road_km:route.points.slice(1).reduce((s,p,i)=>s+km(route.points[i],p),0),endpoint_gap_km:km(route.points.at(-1),route.destination),backtrack_projected_metres:route.backtrackMetres,detour_ratio:route.detourRatio,independent_shortest_path_error:Math.abs(dijkstra(route)-route.roadLength),start_edge:route.startEdge,end_edge:route.endEdge});
const audit={origin_assumed:[114.0081,22.616],origin_snapped:inverse(origin),destination:zone,clicked:summarize(fixed),either:summarize(either),scope:'Approximate screenshot reconstruction; shortest legal path between selected access points in imported graph, not verified real-world navigation.'};
console.log(audit);fs.writeFileSync(path.join(root,'tools/build/interchange_route_check.json'),JSON.stringify(audit,null,2));
