'use strict';
// Offline shortest-path routing on OSM node IDs, including one-way ways.
// Projected lengths drive A*; the UI reports great-circle length along the reconstructed path.
(() => {
function unpack(s,Type){return new Type(Uint8Array.from(atob(s),v=>v.charCodeAt(0)).buffer)}
function create(data,meta){
 if(!data||data.projection!==meta.projection||data.width!==meta.width||data.height!==meta.height||data.extent_m.some((v,i)=>Math.abs(v-meta.extent_m[i])>.001))throw Error('Road routing map does not match the displayed map.');
 const xy=unpack(data.nodes,Uint16Array),edges=unpack(data.edges,Uint32Array),dirs=unpack(data.directions,Uint8Array),q=data.q,n=xy.length/2;
 const access=data.access?unpack(data.access,Uint8Array):new Uint8Array(dirs.length).fill(1);
 const groups=data.road_groups?unpack(data.road_groups,Uint32Array):new Uint32Array(dirs.length);
 const dx=(a,b)=>Math.hypot(xy[2*a]-xy[2*b],xy[2*a+1]-xy[2*b+1])/q;
 const point=i=>[xy[2*i]/q,xy[2*i+1]/q],offset=new Uint32Array(n+1);
 for(let e=0;e<dirs.length;e++){const a=edges[2*e],b=edges[2*e+1];if(dirs[e]&1)offset[a+1]++;if(dirs[e]&2)offset[b+1]++}
 for(let i=1;i<=n;i++)offset[i]+=offset[i-1];
 const to=new Uint32Array(offset[n]),len=new Float64Array(offset[n]),arcIds=new Uint32Array(offset[n]),cursor=offset.slice();
 function arc(a,b,id){let i=cursor[a]++;to[i]=b;len[i]=dx(a,b);arcIds[i]=id}
 for(let e=0;e<dirs.length;e++){let a=edges[e*2],b=edges[e*2+1];if(dirs[e]&1)arc(a,b,e*2);if(dirs[e]&2)arc(b,a,e*2+1)}
 const scale=(meta.extent_m[2]-meta.extent_m[0])/meta.width;
 const restrictions=new Map(),pairs=data.forbidden_turns?unpack(data.forbidden_turns,Uint32Array):[];
 for(let i=0;i<pairs.length;i+=2){if(!restrictions.has(pairs[i]))restrictions.set(pairs[i],new Set());restrictions.get(pairs[i]).add(pairs[i+1])}
 const permitted=(incoming,outgoing)=>incoming<0||!restrictions.get(incoming)?.has(outgoing);
 // Forbidden multi-edge turns (via-way) are matched by a prefix automaton.
 // A search state carries the incoming arc AND the matched prefix, not just a node.
 const trie=[{next:new Map(),fail:0,blocked:false}];
 for(const seq of data.forbidden_sequences||[]){
  let j=0;for(const a of seq){if(!trie[j].next.has(a)){trie[j].next.set(a,trie.length);trie.push({next:new Map(),fail:0,blocked:false})}j=trie[j].next.get(a)}trie[j].blocked=true
 }
 const queue=[...trie[0].next.values()];
 for(let i=0;i<queue.length;i++){const u=queue[i];for(const [a,v] of trie[u].next){let f=trie[u].fail;while(f&&!trie[f].next.has(a))f=trie[f].fail;trie[v].fail=trie[f].next.get(a)||0;trie[v].blocked||=trie[trie[v].fail].blocked;queue.push(v)}}
 function advance(state,arc){while(state&&!trie[state].next.has(arc))state=trie[state].fail;state=trie[state].next.get(arc)||0;return trie[state].blocked?-1:state}


 // Exact spatial index: edges are inserted in every cell touched by their bounding box.
 // Distance queries no longer scan the entire graph for each click.
 const cell=12,cols=Math.ceil(meta.width/cell)+1,rows=Math.ceil(meta.height/cell)+1,bins=new Map();
 for(let e=0;e<dirs.length;e++){const a=edges[2*e],b=edges[2*e+1],ax=xy[2*a]/q,ay=xy[2*a+1]/q,bx=xy[2*b]/q,by=xy[2*b+1]/q;
  for(let iy=Math.floor(Math.min(ay,by)/cell);iy<=Math.floor(Math.max(ay,by)/cell);iy++)for(let ix=Math.floor(Math.min(ax,bx)/cell);ix<=Math.floor(Math.max(ax,bx)/cell);ix++){const k=iy*cols+ix;if(!bins.has(k))bins.set(k,[]);bins.get(k).push(e)}
 }
 function candidates(p,radius,limit=Infinity,eligible=null){
  const x=p[0]*q,y=p[1]*q,best=radius*radius*q*q,hits=[],seen=new Set();
  for(let iy=Math.max(0,Math.floor((p[1]-radius)/cell));iy<=Math.min(rows-1,Math.floor((p[1]+radius)/cell));iy++)for(let ix=Math.max(0,Math.floor((p[0]-radius)/cell));ix<=Math.min(cols-1,Math.floor((p[0]+radius)/cell));ix++)for(const e of bins.get(iy*cols+ix)||[]){
   if(seen.has(e))continue;seen.add(e);const a=edges[e*2],b=edges[e*2+1],ax=xy[a*2],ay=xy[a*2+1],vx=xy[b*2]-ax,vy=xy[b*2+1]-ay,den=vx*vx+vy*vy;if(!den)continue;
   const t=Math.max(0,Math.min(1,((x-ax)*vx+(y-ay)*vy)/den)),px=ax+t*vx,py=ay+t*vy,d=(x-px)**2+(y-py)**2;if(d>best)continue;
   const hit={e,a,b,t,p:[px/q,py/q],span:Math.sqrt(den)/q,dir:dirs[e],gap:Math.sqrt(d)/q,access:access[e]};
   if(!eligible||eligible(hit))hits.push(hit)
  }
  hits.sort((a,b)=>a.gap-b.gap||a.e-b.e);return hits.slice(0,limit)
 }
 function nearest(p,maxDistance=Infinity){for(let r=Math.min(2,maxDistance);r>0;r=Math.min(r*2,maxDistance)){const h=candidates(p,r,1);if(h.length)return h[0];if(r>=maxDistance||r>=Math.max(meta.width,meta.height)*4)break}return null}
 function direction(e){const a=edges[2*e],b=edges[2*e+1],sign=dirs[e]===2?-1:1,dx=(xy[2*b]-xy[2*a])*sign,dy=(xy[2*b+1]-xy[2*a+1])*sign,len=Math.hypot(dx,dy);return [dx/len,dy/len]}
 function opposite(origin,a){
  if(!a||!groups[a.e]||a.dir===3)return [];
  const u=direction(a.e);
  // Filter by matching opposite road before ranking proximity. A dense series of
  // short segments on the clicked carriageway must not hide the other side.
  return candidates(origin,45/scale,Infinity,b=>{
   if(b.e===a.e||b.dir===3||groups[b.e]!==groups[a.e])return false;
   const v=direction(b.e),along=Math.abs((b.p[0]-a.p[0])*u[0]+(b.p[1]-a.p[1])*u[1])*scale;
   return u[0]*v[0]+u[1]*v[1]<-.85&&along<=15&&Math.hypot(b.p[0]-a.p[0],b.p[1]-a.p[1])*scale<=45;
  });
 }
 function backtrackMetres(points){
  // Include partial first/last edges, so an out-and-back through the start position
  // is detected even when the car is between two OSM nodes.
  let total=0;const prev=[];
  for(let i=1;i<points.length;i++){
   const a=points[i-1],b=points[i],dx=b[0]-a[0],dy=b[1]-a[1],length=Math.hypot(dx,dy);
   if(length<1e-9)continue;
   const ux=dx/length,uy=dy/length;
   for(const q of prev){
    if(ux*q.ux+uy*q.uy>-.98)continue;
    const p=q.a,r=q.b,perp=v=>Math.abs((v[0]-a[0])*uy-(v[1]-a[1])*ux);
    if(Math.max(perp(p),perp(r))*scale>18)continue;
    const along=v=>(v[0]-a[0])*ux+(v[1]-a[1])*uy;
    const u=along(p),v=along(r);
    total+=Math.max(0,Math.min(length,Math.max(u,v))-Math.max(0,Math.min(u,v)))*scale;
   }
   prev.push({a,b,ux,uy});
  }
  return total;
 }
 function route(origin,destination,{strictNearest=false,departureMode='either',startEdge=null}={}){
  const picked=Number.isInteger(startEdge)?candidates(origin,3/scale,1,b=>b.e===startEdge)[0]:null;
  const a=picked||nearest(origin,150/scale);
  if(!a)return {ok:false,reason:'No mapped departure road.'};
  // All plausible starts, not just the closest parallel segment. A junction candidate must
  // share the identical OSM node, never merely cross at the same coordinates.
  let starts=[{hit:a,type:'clicked'}];
  if(!strictNearest&&departureMode!=='clicked'){
   for(const b of opposite(origin,a))starts.push({hit:b,type:'opposite'});
   for(const b of candidates(origin,35/scale,Infinity,b=>b.e!==a.e&&b.gap*scale<=35)){
    const junction=[a.a,a.b].find(n=>[b.a,b.b].includes(n)&&Math.hypot(...point(n).map((v,i)=>v-origin[i]))*scale<=35);
    if(junction!==undefined&&!starts.some(x=>x.hit.e===b.e))starts.push({hit:b,type:'junction'});
   }
  }
  // Same road, same direction and an overlap at a common OSM node can produce duplicate
  // projections. Deduplicate identical starts without dropping viable distinct directions.
  let seen=new Set();starts=starts.filter(s=>{const k=s.hit.e;if(seen.has(k))return false;seen.add(k);return true});
  const env=strictNearest?null:destinationCandidates(destination);
  let winner=null,fixed=null;
  function tryStarts(targets){
   for(const st of starts){const r=findRoute(origin,destination,st.hit,strictNearest,st.type==='opposite'?45:35,targets);if(st.type==='clicked'&&!fixed?.ok)fixed=r;
    if(r.ok){const score=r.selectionCost;if(!winner||score<winner.score-1e-9)winner={r,st,score}}
   }
  }
  tryStarts(env);
  // A close road can be disconnected. Try other real nearby approaches only when
  // the initial candidate set fails, never inventing an inter-road connection.
  if(!winner&&!strictNearest&&env?.all.length>env.ends.length)tryStarts({...env,ends:env.all});
  if(!winner)return {...(fixed||{ok:false,reason:'No connected mapped route.'}),departureMode,departureCandidates:starts.length};
  let {r,st}=winner;
  // If the mapped path makes an unusually long detour, preserve the computed path for
  // inspection but do not present it as verified navigation. Never invent a missing turn.
  const straight=Math.hypot(origin[0]-destination[0],origin[1]-destination[1])*scale;
  const total=r.totalLength*scale,excess=total-straight,ratio=straight>1?total/straight:Infinity;
  const overlap=backtrackMetres(r.points);
  const uncertain=(!strictNearest&&((ratio>1.45&&excess>120)||(r.endGap>120)||r.controlledRoadAccess||overlap>25));
  return {...r,departureMode:strictNearest?'clicked':departureMode,departureAlternative:st.type==='opposite',departureJunction:st.type==='junction',
   departureOffset:Math.hypot(st.hit.p[0]-a.p[0],st.hit.p[1]-a.p[1])*scale,eitherSideAvailable:starts.some(x=>x.type==='opposite'),departureCandidates:starts.length,
   clickedSideRoadLength:fixed?.ok?fixed.roadLength*scale:null,straightDistance:straight,detourRatio:ratio,detourExcess:excess,routeUncertain:uncertain,coverageComplete:data.coverage_complete===true,
   backtrackMetres:overlap,uncertaintyReason:uncertain?(r.endGap>120?'No mapped charging entrance within 120 m.':r.controlledRoadAccess?'The approach ends on a controlled-access road.':overlap>25?'The mapped route doubles back; a missing connection or legal direction may explain it.':'The shortest mapped path is an unusual detour; missing local streets or turn restrictions may explain it.'):'',turnRestrictions:restrictions.size};
 }
 function destinationCandidates(destination){
  const closest=nearest(destination);if(!closest)return null;
  const radius=Math.min(900/scale,Math.max(150/scale,closest.gap+100/scale));
  const all=candidates(destination,radius),local=all.filter(b=>b.access);
  // A charging zone centroid is not a confirmed driveway. Prefer ordinary-road access
  // within the bounded radius over an expressway snap, and disclose the dashed gap.
  const nearestLocal=local[0];
  // Do not force a remote local approach when a much closer road is present.
  // A controlled-access approach is retained but never reported as verified charger access.
  const acceptable=nearestLocal&&nearestLocal.gap<=closest.gap+100/scale?local:all;
  return {closest,ends:acceptable,local,all};
 }
 function findRoute(origin,destination,a,strictNearest,maxStartGap=35,env=null){
  const closest=env?.closest||nearest(destination);
  if(!a||!closest||a.gap*scale>maxStartGap||closest.gap*scale>900)return {ok:false,reason:'No sufficiently close mapped road at the car or charging zone.'};
  let ends=strictNearest?[closest]:(env||destinationCandidates(destination)).ends;
  if(!ends.length)ends=[closest];
  const extra=b=>b.gap*3;
  if(restrictions.size||trie.length>1)return turnAware(origin,destination,a,ends,closest);
  const distance=new Float64Array(n);distance.fill(Infinity);const prev=new Int32Array(n);prev.fill(-1);const prevArc=new Int32Array(n);prevArc.fill(-1);const heap=[];
  // Distance to the zone centre is a lower bound because the access-gap distance
  // is at least the straight distance from every candidate endpoint to the centre.
  const heuristic=i=>Math.hypot(xy[2*i]/q-destination[0],xy[2*i+1]/q-destination[1]);
  function push(i,d){let x={i,d,f:d+heuristic(i)},j=heap.length;heap.push(x);while(j){let k=(j-1)>>1;if(heap[k].f<=x.f)break;heap[j]=heap[k];j=k}heap[j]=x}
  function pop(){const x=heap[0],tail=heap.pop();if(heap.length){let j=0;while(true){let k=j*2+1;if(k>=heap.length)break;if(k+1<heap.length&&heap[k+1].f<heap[k].f)k++;if(heap[k].f>=tail.f)break;heap[j]=heap[k];j=k}heap[j]=tail}return x}
  function seed(i,d){if(d<distance[i]){distance[i]=d;push(i,d)}}
  if(a.dir&1)seed(a.b,(1-a.t)*a.span);if(a.dir&2)seed(a.a,a.t*a.span);
  if(a.t<1e-7)seed(a.a,0);if(a.t>1-1e-7)seed(a.b,0);
  const goals=new Map();
  function goal(i,tail,b){const cost=tail+extra(b);if(!goals.has(i)||cost<goals.get(i).cost)goals.set(i,{cost,tail,b})}
  let best=Infinity,last=-1,direct=false,chosen=null,roadLength=Infinity;
  for(const b of ends){
   if(b.dir&1)goal(b.a,b.t*b.span,b);if(b.dir&2)goal(b.b,(1-b.t)*b.span,b);
   if(b.t<1e-7)goal(b.a,0,b);if(b.t>1-1e-7)goal(b.b,0,b);
   if(a.e===b.e&&((b.t>=a.t&&(a.dir&1))||(b.t<=a.t&&(a.dir&2)))){const length=Math.abs(a.t-b.t)*a.span,score=length+extra(b);if(score<best){best=score;roadLength=length;direct=true;chosen=b}}
  }
  while(heap.length){const x=pop();if(x.d!==distance[x.i])continue;if(x.f>best+1e-5)break;
   const target=goals.get(x.i);if(target&&x.d+target.cost<best){best=x.d+target.cost;roadLength=x.d+target.tail;last=x.i;direct=false;chosen=target.b}
   for(let j=offset[x.i];j<offset[x.i+1];j++){const k=to[j],d=x.d+len[j];if(d<distance[k]){distance[k]=d;prev[k]=x.i;prevArc[k]=arcIds[j];push(k,d)}}
  }
  if(!chosen||!Number.isFinite(best))return {ok:false,reason:'No connected route in the available directed road network.'};
  const chain=[];if(!direct)for(let i=last;i>=0;i=prev[i])chain.push(i);chain.reverse();
  // Verify each reconstructed edge against the directed adjacency before publishing.
  for(let j=1;j<chain.length;j++){let valid=false;for(let k=offset[chain[j-1]];k<offset[chain[j-1]+1];k++)if(to[k]===chain[j]){valid=true;break}if(!valid)return {ok:false,reason:'Road path failed topology validation.'}}
  const points=[a.p],segmentEdges=[];function append(p,e){if(Math.hypot(p[0]-points.at(-1)[0],p[1]-points.at(-1)[1])>1e-10){points.push(p);segmentEdges.push(e)}}for(let i=0;i<chain.length;i++)append(point(chain[i]),i?prevArc[chain[i]]>>1:a.e);append(chosen.p,chosen.e);if(points.length===1){points.push(points[0]);segmentEdges.push(a.e)}const measured=points.slice(1).reduce((v,p,i)=>v+Math.hypot(p[0]-points[i][0],p[1]-points[i][1]),0);if(Math.abs(measured-roadLength)>1e-5)return {ok:false,reason:'Route geometry failed distance validation.'};
  const directDistance=Math.hypot(origin[0]-destination[0],origin[1]-destination[1]);
  return {ok:true,points,segmentEdges,origin,destination,startGap:a.gap*scale,endGap:chosen.gap*scale,accessAlternative:chosen.e!==closest.e,controlledRoadAccess:!chosen.access,largeDetour:roadLength>2.5*directDistance&&roadLength-directDistance>1000/scale,validatedEdges:Math.max(0,chain.length-1),startEdge:a.e,endEdge:chosen.e,roadLength,totalLength:roadLength+a.gap+chosen.gap,selectionCost:roadLength+3*(a.gap+chosen.gap),accessCandidates:ends.length,roadCoverage:data.coverage||'major and tertiary roads only'};
 }
 // A* on incoming directed-edge state when OSM node-via turn restrictions exist.
 function turnAware(origin,destination,a,ends,closest){
  const m=dirs.length*2,width=m+2,distances=new Map(),heap=[];
  const nodeOf=id=>id===m?a.a:id===m+1?a.b:edges[id^1];
  const heuristic=i=>Math.hypot(xy[2*i]/q-destination[0],xy[2*i+1]/q-destination[1]);
  function push(id,automaton,d,prev=null){if(automaton<0)return;const key=id+automaton*width,old=distances.get(key);if(old&&d>=old.d)return;
   const x={id,automaton,d,prev,key,f:d+heuristic(nodeOf(id))};distances.set(key,x);let j=heap.length;heap.push(x);while(j){let k=(j-1)>>1;if(heap[k].f<=x.f)break;heap[j]=heap[k];j=k}heap[j]=x}
  function pop(){const x=heap[0],tail=heap.pop();if(heap.length){let j=0;while(j*2+1<heap.length){let k=j*2+1;if(k+1<heap.length&&heap[k+1].f<heap[k].f)k++;if(heap[k].f>=tail.f)break;heap[j]=heap[k];j=k}heap[j]=tail}return x}
  if(a.dir&1)push(a.e*2,advance(0,a.e*2),(1-a.t)*a.span);
  if(a.dir&2)push(a.e*2+1,advance(0,a.e*2+1),a.t*a.span);
  if(a.t<1e-7)push(m,0,0);if(a.t>1-1e-7)push(m+1,0,0);
  const goals=new Map();let best=Infinity,chosen=null,last=null,roadLength=Infinity;
  function goal(i,tail,b,out){if(!goals.has(i))goals.set(i,[]);goals.get(i).push({tail,b,out,cost:tail+b.gap*3})}
  for(const b of ends){
   if(b.dir&1)goal(b.a,b.t*b.span,b,b.e*2);if(b.dir&2)goal(b.b,(1-b.t)*b.span,b,b.e*2+1);
   if(b.t<1e-7)goal(b.a,0,b,-1);if(b.t>1-1e-7)goal(b.b,0,b,-1);
   if(a.e===b.e&&((b.t>=a.t&&(a.dir&1))||(b.t<=a.t&&(a.dir&2)))){let d=Math.abs(b.t-a.t)*a.span;if(d+b.gap*3<best){best=d+b.gap*3;roadLength=d;chosen=b;last=null}}
  }
  while(heap.length){const x=pop();if(distances.get(x.key)!==x)continue;if(x.f>best+1e-8)break;const node=nodeOf(x.id),incoming=x.id<m?x.id:-1;
   for(const g of goals.get(node)||[])if((g.out<0||g.tail<1e-8||(permitted(incoming,g.out)&&advance(x.automaton,g.out)>=0))&&x.d+g.cost<best){best=x.d+g.cost;roadLength=x.d+g.tail;last=x;chosen=g.b}
   for(let j=offset[node];j<offset[node+1];j++){const arc=arcIds[j];if(permitted(incoming,arc))push(arc,advance(x.automaton,arc),x.d+len[j],x)}
  }
  if(!chosen)return {ok:false,reason:'No connected route obeying the mapped turn restrictions.'};
  const chain=[],states=[];for(let x=last;x;x=x.prev){chain.push(nodeOf(x.id));states.push(x.id)}chain.reverse();states.reverse();
  const points=[a.p],segmentEdges=[];function append(p,e){if(Math.hypot(p[0]-points.at(-1)[0],p[1]-points.at(-1)[1])>1e-10){points.push(p);segmentEdges.push(e)}}for(let i=0;i<chain.length;i++)append(point(chain[i]),states[i]<m?states[i]>>1:a.e);append(chosen.p,chosen.e);if(points.length===1){points.push(points[0]);segmentEdges.push(a.e)}
  const measured=points.slice(1).reduce((v,p,i)=>v+Math.hypot(p[0]-points[i][0],p[1]-points[i][1]),0);
  if(Math.abs(measured-roadLength)>1e-5)return {ok:false,reason:'Route geometry failed distance validation.'};
  return {ok:true,points,segmentEdges,origin,destination,startGap:a.gap*scale,endGap:chosen.gap*scale,accessAlternative:chosen.e!==closest.e,controlledRoadAccess:!chosen.access,largeDetour:false,validatedEdges:Math.max(0,chain.length-1),startEdge:a.e,endEdge:chosen.e,roadLength,totalLength:roadLength+a.gap+chosen.gap,selectionCost:roadLength+3*(a.gap+chosen.gap),accessCandidates:ends.length,roadCoverage:data.coverage||'mapped roads'};
 }
 return {route,nearest,nodeCount:n,segmentCount:dirs.length};
}
// Keep graph construction and A* off the UI thread. A Blob worker supports the
// project's offline file:// launcher; browsers that block workers keep a fallback.
async function createAsync(data,meta){
 if(typeof Worker!=='function'||typeof Blob!=='function'||!URL.createObjectURL)return create(data,meta);
 let worker,url;
 try{
  const program=unpack.toString()+'\n'+create.toString()+'\n'+
  'let graph;self.onmessage=e=>{const m=e.data;try{if(m.type==="init"){graph=create(m.data,m.meta);self.postMessage({type:"ready"})}else if(m.type==="route"){self.postMessage({id:m.id,result:graph.route(...m.args)})}}catch(error){self.postMessage({id:m.id,error:String(error.message||error)})}}';
  url=URL.createObjectURL(new Blob([program],{type:'application/javascript'}));worker=new Worker(url);
  await new Promise((resolve,reject)=>{worker.onmessage=e=>e.data.type==='ready'?resolve():reject(Error(e.data.error||'Road worker failed'));worker.onerror=e=>{e.preventDefault?.();reject(Error(e.message||'Road worker blocked'))};worker.postMessage({type:'init',data,meta})});
 }catch(e){worker?.terminate();if(url)URL.revokeObjectURL(url);await new Promise(r=>setTimeout(r,0));return create(data,meta)}
 URL.revokeObjectURL(url);let id=0,running=null,queued=null,failed=false;
 const send=job=>{running=job;worker.postMessage({type:'route',id:job.id,args:job.args})};
 worker.onmessage=e=>{const m=e.data;if(!running||m.id!==running.id)return;const job=running;running=null;if(m.error)job.reject(Error(m.error));else job.resolve(m.result);if(queued){const next=queued;queued=null;send(next)}};
 worker.onerror=e=>{e.preventDefault?.();failed=true;const err=Error(e.message||'Road worker stopped');running?.reject(err);queued?.reject(err);running=queued=null;worker.terminate()};
 return {background:true,route(...args){return new Promise((resolve,reject)=>{if(failed){reject(Error('Road worker unavailable'));return}const job={id:++id,args,resolve,reject};if(running){queued?.reject(Error('Route replaced by a newer selection'));queued=job}else send(job)})}};
}
window.EV_ROUTING={create,createAsync};
})();
