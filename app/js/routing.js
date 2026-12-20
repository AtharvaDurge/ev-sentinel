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
 const to=new Uint32Array(offset[n]),len=new Float64Array(offset[n]),cursor=offset.slice();
 function arc(a,b){let i=cursor[a]++;to[i]=b;len[i]=dx(a,b)}
 for(let e=0;e<dirs.length;e++){let a=edges[e*2],b=edges[e*2+1];if(dirs[e]&1)arc(a,b);if(dirs[e]&2)arc(b,a)}
 const scale=(meta.extent_m[2]-meta.extent_m[0])/meta.width;
 function candidates(p,radius=Infinity,limit=1,eligible=null){
  let hits=[],best=radius*radius*q*q;const x=p[0]*q,y=p[1]*q;
  for(let e=0;e<dirs.length;e++){const a=edges[2*e],b=edges[2*e+1],ax=xy[2*a],ay=xy[2*a+1],vx=xy[2*b]-ax,vy=xy[2*b+1]-ay,den=vx*vx+vy*vy;if(!den)continue;
   const t=Math.max(0,Math.min(1,((x-ax)*vx+(y-ay)*vy)/den)),px=ax+t*vx,py=ay+t*vy,d=(x-px)**2+(y-py)**2;if(d>best)continue;
   const hit={e,a,b,t,p:[px/q,py/q],span:Math.sqrt(den)/q,dir:dirs[e],gap:Math.sqrt(d)/q,access:access[e]};
   if(eligible&&!eligible(hit))continue;hits.push(hit);hits.sort((a,b)=>a.gap-b.gap||a.e-b.e);if(hits.length>limit)hits.pop();if(hits.length===limit)best=Math.min(best,(hits.at(-1).gap*q)**2);
  }return hits
 }
 function nearest(p){return candidates(p,Infinity,1)[0]||null}
 function direction(e){const a=edges[2*e],b=edges[2*e+1],sign=dirs[e]===2?-1:1,dx=(xy[2*b]-xy[2*a])*sign,dy=(xy[2*b+1]-xy[2*a+1])*sign,len=Math.hypot(dx,dy);return [dx/len,dy/len]}
 function opposite(origin,a){
  if(!a||!groups[a.e]||a.dir===3)return null;
  const u=direction(a.e);
  // Filter by matching opposite road before ranking proximity. A dense series of
  // short segments on the clicked carriageway must not hide the other side.
  return candidates(origin,45/scale,1,b=>{
   if(b.e===a.e||b.dir===3||groups[b.e]!==groups[a.e])return false;
   const v=direction(b.e),along=Math.abs((b.p[0]-a.p[0])*u[0]+(b.p[1]-a.p[1])*u[1])*scale;
   return u[0]*v[0]+u[1]*v[1]<-.85&&along<=15&&Math.hypot(b.p[0]-a.p[0],b.p[1]-a.p[1])*scale<=45;
  })[0]||null;
 }
 function route(origin,destination,{strictNearest=false,departureMode='either'}={}){
  const a=nearest(origin);
  const fixed=findRoute(origin,destination,a,strictNearest);
  if(departureMode==='clicked'||strictNearest||!a)return {...fixed,departureMode:'clicked'};
  const other=opposite(origin,a);if(!other)return {...fixed,departureMode:'either'};
  const alt=findRoute(origin,destination,other,strictNearest,45);
  // Don't switch for a trivial improvement. No connection across lanes is inserted:
  // the route starts from the hypothetical other carriageway.
  if(alt.ok&&(!fixed.ok||(fixed.roadLength-alt.roadLength)*scale>100&&alt.roadLength<fixed.roadLength*.85)){
   return {...alt,departureMode:'either',departureAlternative:true,departureOffset:Math.hypot(other.p[0]-a.p[0],other.p[1]-a.p[1])*scale,clickedSideRoadLength:fixed.ok?fixed.roadLength*scale:null,eitherSideAvailable:true}
  }
  return {...fixed,departureMode:'either',eitherSideAvailable:true};
 }
 function findRoute(origin,destination,a,strictNearest,maxStartGap=35){
  const closest=nearest(destination);
  if(!a||!closest||a.gap*scale>maxStartGap||closest.gap*scale>900)return {ok:false,reason:'No sufficiently close mapped road at the car or charging zone.'};
  // The car's lane is fixed. Only the unknown charging-zone access point may vary.
  // Nearby alternatives stay within 80 projected metres of the closest road.
  let ends=strictNearest?[closest]:candidates(destination,Math.min(900/scale,closest.gap+80/scale),32);
  if(!ends.length)ends=[closest];
  const local=ends.some(b=>b.access);
  const extra=b=>3*b.gap+(!b.access&&local?250/scale:0);
  const distance=new Float64Array(n);distance.fill(Infinity);const prev=new Int32Array(n);prev.fill(-1);const heap=[];
  // Distance to the zone centre is a lower bound because the access-gap penalty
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
   for(let j=offset[x.i];j<offset[x.i+1];j++){const k=to[j],d=x.d+len[j];if(d<distance[k]){distance[k]=d;prev[k]=x.i;push(k,d)}}
  }
  if(!chosen||!Number.isFinite(best))return {ok:false,reason:'No connected route in the available directed road network.'};
  const chain=[];if(!direct)for(let i=last;i>=0;i=prev[i])chain.push(i);chain.reverse();
  // Verify each reconstructed edge against the directed adjacency before publishing.
  for(let j=1;j<chain.length;j++){let valid=false;for(let k=offset[chain[j-1]];k<offset[chain[j-1]+1];k++)if(to[k]===chain[j]){valid=true;break}if(!valid)return {ok:false,reason:'Road path failed topology validation.'}}
  const points=[a.p,...chain.map(point),chosen.p];
  const directDistance=Math.hypot(origin[0]-destination[0],origin[1]-destination[1]);
  return {ok:true,points,origin,destination,startGap:a.gap*scale,endGap:chosen.gap*scale,accessAlternative:chosen.e!==closest.e,controlledRoadAccess:!chosen.access,largeDetour:roadLength>2.5*directDistance&&roadLength-directDistance>1000/scale,validatedEdges:Math.max(0,chain.length-1),startEdge:a.e,endEdge:chosen.e,roadLength};
 }
 return {route,nearest,nodeCount:n,segmentCount:dirs.length};
}
window.EV_ROUTING={create};
})();
