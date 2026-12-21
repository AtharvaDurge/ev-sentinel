'use strict';
/* Both the generated images and every data mark use this one EPSG:3857 affine. */
(() => {
const R=6378137,merc=(lon,lat)=>[R*lon*Math.PI/180,R*Math.log(Math.tan(Math.PI/4+Math.max(-85.05112878,Math.min(85.05112878,lat))*Math.PI/360))];
function fallbackMeta(zones){const lo=d3.extent(zones,z=>z.longitude),la=d3.extent(zones,z=>z.latitude),w=lo[0]-(lo[1]-lo[0])*.05,e=lo[1]+(lo[1]-lo[0])*.05,s=la[0]-(la[1]-la[0])*.05,n=la[1]+(la[1]-la[0])*.05,a=merc(w,s),b=merc(e,n);return {available:false,projection:'EPSG:3857',extent_m:[...a,...b],width:1600,height:1600*(b[1]-a[1])/(b[0]-a[0]),detail_threshold:2.2}}
function project(meta,lon,lat){const [x,y]=merc(lon,lat),[l,b,r,t]=meta.extent_m;return [(x-l)*meta.width/(r-l),(t-y)*meta.height/(t-b)]}
function unproject(meta,x,y){const [l,b,r,t]=meta.extent_m,X=l+x*(r-l)/meta.width,Y=t-y*(t-b)/meta.height;return [X/R*180/Math.PI,(2*Math.atan(Math.exp(Y/R))-Math.PI/2)*180/Math.PI]}
const BUSY_COLOURS=['#26e0b4','#36a9ff','#ff983d','#ff507c'];
function legendBands(metric,domain){
 const max=domain[1],q=metric==='free'?[Math.ceil(max*.25),Math.ceil(max*.50),Math.ceil(max*.75)]:metric==='error'?[500,1000,2000]:[2000,5000,8000];
 const labels=metric==='busy'?['Quiet','Moderate','Busy','Near full']:metric==='error'?['Low','Moderate','High','Very high']:['Few','Some','Many','Most'];
 const ranges=metric==='busy'?['<20%','20-<50%','50-<80%','80-100%']:metric==='error'?['<5 pp','5-<10 pp','10-<20 pp','20+ pp']:[`<${q[0]}`,`${q[0]}-<${q[1]}`,`${q[1]}-<${q[2]}`,`${q[2]}+`];
 return labels.map((label,i)=>({label,range:ranges[i],colour:BUSY_COLOURS[metric==='free'?3-i:i],min:i?q[i-1]:0}));
}
function markerColour(value,metric,domain){const bands=legendBands(metric,domain);return bands[(value>=bands[3].min?3:value>=bands[2].min?2:value>=bands[1].min?1:0)].colour}
function detailOpacity(k){let t=Math.max(0,Math.min(1,(k-.78)/.22));return t*t*(3-2*t)}
// Road coordinates share the exact basemap affine; never infer roads from pixel colour.
function roadIndex(meta){
 const data=window.EV_ROADS;
 if(!meta.available||!data||data.projection!==meta.projection||data.width!==meta.width||data.height!==meta.height||data.extent_m.some((v,i)=>Math.abs(v-meta.extent_m[i])>.001))return null;
 const cell=24,grid=new Map(),q=data.quantization,arrays=data.segments.map(s=>{const raw=atob(s),bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));return new Uint16Array(bytes.buffer)});
 arrays.forEach((arr,kind)=>{for(let i=0;i<arr.length;i+=4){let x=arr[i]/q,y=arr[i+1]/q,a=arr[i+2]/q,b=arr[i+3]/q;
  for(let col=Math.floor(Math.min(x,a)/cell);col<=Math.floor(Math.max(x,a)/cell);col++)for(let row=Math.floor(Math.min(y,b)/cell);row<=Math.floor(Math.max(y,b)/cell);row++){let key=col+','+row;if(!grid.has(key))grid.set(key,[]);grid.get(key).push([kind,i])}
 }});
 return {drawLocal(ctx,x0,y0,x1,y1,project,layer=2){if(!arrays[layer])return;const seen=new Set();ctx.beginPath();for(let col=Math.floor(x0/cell);col<=Math.floor(x1/cell);col++)for(let row=Math.floor(y0/cell);row<=Math.floor(y1/cell);row++)for(const [kind,i] of grid.get(col+','+row)||[]){if(kind!==layer||seen.has(i))continue;seen.add(i);const a=arrays[layer],p=project(a[i]/q,a[i+1]/q),b=project(a[i+2]/q,a[i+3]/q);ctx.moveTo(...p);ctx.lineTo(...b)}ctx.stroke()},nearest(x,y,tol,minor){let best=null,d2=tol*tol;for(let col=Math.floor((x-tol)/cell);col<=Math.floor((x+tol)/cell);col++)for(let row=Math.floor((y-tol)/cell);row<=Math.floor((y+tol)/cell);row++)for(const [kind,i] of grid.get(col+','+row)||[]){if(kind>(minor===true?2:Number(minor)))continue;let arr=arrays[kind],ax=arr[i]/q,ay=arr[i+1]/q,dx=arr[i+2]/q-ax,dy=arr[i+3]/q-ay,t=Math.max(0,Math.min(1,((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy))),px=ax+t*dx,py=ay+t*dy,dist=(px-x)**2+(py-y)**2;if(dist<=d2){best=[px,py];best.kind=kind;d2=dist}}return best}};
}
function create({zones,stage,canvas,background,callbacks}){
const meta=window.EV_BASEMAP?.available&&window.EV_BASEMAP.projection==='EPSG:3857'?window.EV_BASEMAP:fallbackMeta(zones);
const points=zones.map(z=>project(meta,z.longitude,z.latitude)),rad=d3.scaleSqrt().domain([0,d3.max(zones,z=>z.ports)]).range([3.2,12.0]);
const ctx=canvas.getContext?.('2d'),bg=background.getContext?.('2d'),cache=new Map(),pending=new Map(),order=['water','land','parks','roads_major','roads_minor'];
const geo=window.EV_GEOGRAPHY,worldBounds=[project(meta,-180,85.05112878),project(meta,180,-85.05112878)],regionBounds=[project(meta,100,35),project(meta,130,10)];
const shapes=geo&&typeof Path2D!=='undefined'?{world:geo.world.map(x=>new Path2D(x)),region:geo.region.map(x=>new Path2D(x))}:null;
const regionDetails=shapes&&window.EV_REGION_DETAIL?Object.fromEntries(Object.entries(window.EV_REGION_DETAIL).map(([k,v])=>[k,v.length?[new Path2D(v.join(''))]:[]])):null;
const labelData=geo?Object.fromEntries(['countries','cities','districts','roads'].map(k=>[k,geo[k].map(([name,lon,lat,rank=0,pop=0])=>({name,p:project(meta,lon,lat),rank,pop}))])):null;
let minZoom=1,visibleLabels=0,contextLayer='local',route=null,roads=null,roadChecked=false,nearHover=null,carRoadKind=0,carPick=null;
let values=zones.map(()=>0),selected=null,compared=null,nearby=[],nearPoint=null,palette='day',transform=d3.zoomIdentity,fit=1,left=0,top=0,W=960,H=540,dpr=1,groups=[],frame=null,baseDirty=true,visible=false,hovered=null,failed=false,readyKey='',measure=null,compareStart=null,dragPoint=null,lastGroups=0,individualCount=0;
const note=document.getElementById('basemap-note'),attribution=document.getElementById('osm-attribution'),zoomValue=document.getElementById('zoom-level');
let domain=[0,10000],metric='busy',activeBands=legendBands(metric,domain);const col=value=>activeBands[value>=activeBands[3].min?3:value>=activeBands[2].min?2:value>=activeBands[1].min?1:0].colour;
function worldToScreen(x,y){return [transform.x+(left+x*fit)*transform.k,transform.y+(top+y*fit)*transform.k]}
function screenToWorld(x,y){return [((x-transform.x)/transform.k-left)/fit,((y-transform.y)/transform.k-top)/fit]}
function snapWorld(wx,wy,tolerance,local=false){
 if(!roadChecked){roads=roadIndex(meta);roadChecked=true}
 if(!roads||failed||wx<0||wx>meta.width||wy<0||wy>meta.height)return null;
 const tol=Math.min(Math.max(tolerance,30*meta.width/(meta.extent_m[2]-meta.extent_m[0])),150*meta.width/(meta.extent_m[2]-meta.extent_m[0]));
 const p=roads.nearest(wx,wy,tol,local?2:1);if(!p)return null;
 const geo=unproject(meta,...p);carPick={geo,kind:p.kind||0};return geo;
}
function snapRoad(x,y){
 if(!roadChecked){roads=roadIndex(meta);roadChecked=true}
 if(!roads||failed||transform.k<1)return null;
 const [wx,wy]=screenToWorld(x,y);
 if(wx<0||wx>meta.width||wy<0||wy>meta.height)return null;
 // Allow a small pointer hit tolerance, capped at about 150 projected metres.
 const tol=Math.min(Math.max(7/(fit*transform.k),30*meta.width/(meta.extent_m[2]-meta.extent_m[0])),150*meta.width/(meta.extent_m[2]-meta.extent_m[0]));
 const p=roads.nearest(wx,wy,tol,transform.k>=3?2:transform.k>=meta.detail_threshold?1:0);
 if(!p)return null;const geo=unproject(meta,...p);carPick={geo,kind:p.kind||0};return geo;
}
// Original isometric icons. Screen-space sizes stay stable as the map is panned.
function poly(c,pts,fill,stroke=null,width=1){c.beginPath();c.moveTo(...pts[0]);for(const p of pts.slice(1))c.lineTo(...p);c.closePath();c.fillStyle=fill;c.fill();if(stroke){c.strokeStyle=stroke;c.lineWidth=width;c.stroke()}}
function ellipse(c,x,y,rx,ry,fill,stroke=null,width=1){c.beginPath();c.ellipse(x,y,rx,ry,0,0,Math.PI*2);c.fillStyle=fill;c.fill();if(stroke){c.strokeStyle=stroke;c.lineWidth=width;c.stroke()}}
function strokeCurve(c,colour,width,draw){c.beginPath();draw(c);c.strokeStyle=colour;c.lineWidth=width;c.lineCap='round';c.lineJoin='round';c.stroke()}
function bolt(c,x,y,scale,colour){c.save();c.translate(x,y);c.scale(scale,scale);poly(c,[[2,-9],[-5,1],[0,1],[-2,9],[6,-2],[1,-2]],colour);c.restore()}
function tint(hex,amount){const n=parseInt(hex.slice(1),16);return '#'+[n>>16,(n>>8)&255,n&255].map(v=>Math.round(amount>=0?v+(255-v)*amount:v*(1+amount)).toString(16).padStart(2,'0')).join('')}
// The location remains exact. The illustrated vehicle length follows rendered road scale,
 // instead of using an oversized fixed-pixel icon. At city/world scale use a readable dot.
function carMetrics(k,f,kind=0){
 const roadWidth=(kind===1?.46:1.6)*Math.max(0,k*f);
 const length=k<2.2?roadWidth*2.35:Math.min(44,20+(k-2.2)*2.2+roadWidth*.45),scale=length/58;
 return {roadWidth,length,scale,vehicle:k>=2.2,dotRadius:Math.max(2.5,Math.min(5.5,roadWidth*.7+1.8))};
}
function drawCar(){
 if(!nearPoint)return;
 const [x,y]=worldToScreen(...(route?.ok?route.points[0]:project(meta,...nearPoint)));
 if(x<-48||y<-58||x>W+48||y>H+48)return;
 const m=carMetrics(transform.k,fit,carRoadKind);
 ctx.save();ctx.translate(x,y);
 if(!m.vehicle){
  ellipse(ctx,0,0,m.dotRadius+2,m.dotRadius+2,'rgba(98,202,75,.22)','#e5ffdc',.8);
  ellipse(ctx,0,0,m.dotRadius,m.dotRadius,'#61c749','#ffffff',1.2);
  if(transform.k>=.65){ctx.font='700 10px Segoe UI';ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineWidth=3;ctx.strokeStyle='#10232c';ctx.strokeText('YOU',0,-m.dotRadius-10);ctx.fillStyle='#fff';ctx.fillText('YOU',0,-m.dotRadius-10)}
  ctx.restore();return;
 }
 ctx.save();ctx.scale(m.scale,m.scale);
 // Location ring is centred on the selected road, vehicle artwork is original.
 ellipse(ctx,0,0,27,16,'rgba(98,202,75,.20)','#d4ffbc',1.4);
 ellipse(ctx,2,1,24,8,'rgba(5,17,26,.32)');
 // Four wheels with bright rims. Near wheels are drawn last, in front of body.
 ellipse(ctx,-19,-3,6.5,8,'#10212f');ellipse(ctx,16,-9,6.5,8,'#101f2b');
 // Sculpted lower body, upper hood, side panel and roof.
 poly(ctx,[[-28,-9],[-14,-20],[13,-18],[30,-5],[27,5],[12,11],[-18,7],[-28,0]],'#388d38','#214c29',1.2);
 poly(ctx,[[-28,-9],[-14,-20],[-2,-17],[-18,-5]],'#b4ef85');
 poly(ctx,[[-18,-5],[-2,-17],[18,-15],[30,-5],[13,1]],'#78d64f','#3c983e',.7);
 poly(ctx,[[-18,-5],[13,1],[13,11],[-18,7],[-28,0],[-28,-9]],'#58bd42');
 poly(ctx,[[13,1],[30,-5],[27,5],[13,11]],'#318039');
 // Raised cabin in isometric perspective, bright trim and contrasting glazing.
 poly(ctx,[[-16,-11],[-7,-25],[7,-29],[19,-20],[23,-12],[10,-6]],'#efffe7','#367e37',1);
 poly(ctx,[[-7,-25],[7,-29],[19,-20],[5,-16]],'#e0f9d5');
 poly(ctx,[[-16,-11],[-7,-25],[5,-16],[10,-6]],'#24443d','#b6eaa5',.8);
 poly(ctx,[[5,-16],[19,-20],[23,-12],[10,-6]],'#355e54','#a8e293',.8);
 strokeCurve(ctx,'#d4f8d8',1,c=>{c.moveTo(13,-18);c.lineTo(16,-8)});
 // Electric emblem on the hood, lights and bottom sill.
 bolt(ctx,-22,-10,.52,'#fff');
 poly(ctx,[[-28,-7],[-23,-5],[-23,-2],[-28,-4]],'#f6fcff');
 poly(ctx,[[26,-4],[30,-5],[29,-1],[25,0]],'#ff8092');
 strokeCurve(ctx,'#baf191',1,c=>{c.moveTo(-18,5);c.lineTo(13,9)});
 for(const [tx,ty] of [[-16,4],[12,8]]){
  ellipse(ctx,tx,ty,6.5,7.7,'#192b39','#0f1822',.8);
  ellipse(ctx,tx,ty,3.7,4.5,'#bad1de','#567f9e',.8);
  ellipse(ctx,tx,ty,1.4,1.8,'#496378');
 }
 // Label remains independent of the road direction (no GPS heading is available).
 ctx.restore(); // Return to screen-space for a readable, compact location label.
 ctx.font='700 10px Segoe UI';ctx.textAlign='center';ctx.textBaseline='middle';
 ctx.lineWidth=3;ctx.strokeStyle='#10232c';ctx.strokeText('YOUR EV',0,-29*m.scale-10);
 ctx.fillStyle='#fff';ctx.fillText('YOUR EV',0,-29*m.scale-10);ctx.restore();
}
const stationSprites=new Map(),stationZoom=3;
function stationSprite(color){
 if(stationSprites.has(color))return stationSprites.get(color);
 // A cached 3x canvas sprite: three-dimensional charger, cable, port and status colour.
 const c=document.createElement('canvas');c.width=132;c.height=162;
 const g=c.getContext('2d');g.scale(3,3);g.translate(22,43);
 const pale=tint(color,.5),dark=tint(color,-.35),mid=tint(color,-.14);
 ellipse(g,0,3,17,5,'rgba(8,20,28,.30)');
 poly(g,[[-16,-2],[-3,-8],[16,-3],[16,2],[3,7],[-16,2]],dark,'#13262d',.7);
 poly(g,[[-16,-2],[-3,-8],[16,-3],[3,3]],pale);
 // Main enclosure front, depth face and top cap.
 poly(g,[[-12,-37],[3,-33],[3,0],[-12,-4]],color,'#203039',.8);
 poly(g,[[3,-33],[13,-38],[13,-5],[3,0]],dark,'#203039',.7);
 poly(g,[[-12,-37],[-2,-42],[13,-38],[3,-33]],pale,'#203039',.7);
 poly(g,[[-10,-33],[1,-30],[1,-13],[-10,-16]],'#e9f6f7','#507278',.6);
 poly(g,[[-8.5,-30],[0,-28],[0,-17],[-8.5,-19]],'#142f38');
 bolt(g,-4.2,-23.5,.52,color);
 strokeCurve(g,'#e0f1f2',.7,c=>{c.moveTo(-9,-12);c.lineTo(0,-9);c.moveTo(-9,-10);c.lineTo(0,-7)});
 ellipse(g,9,-22,2.2,2.7,'#183039');
 // Hanging charging cable with highlight and a plug handle.
 strokeCurve(g,'#15272d',2.7,c=>{c.moveTo(9,-22);c.bezierCurveTo(21,-25,19,-1,10,1);c.bezierCurveTo(3,4,-1,-1,2,-8)});
 strokeCurve(g,'#93a7a9',.75,c=>{c.moveTo(10,-22);c.bezierCurveTo(19,-24,18,-2,10,0)});
 poly(g,[[0,-10],[3,-11],[5,-6],[2,-5]],mid,'#183039',.6);
 stationSprites.set(color,c);return c;
}
// Operator mode gets the same chargers earlier: compact single-zone icons at
 // city overview and full chargers once clustering splits at 2.2x.
function operatorMode(){return callbacks.isDriver?.()===false}
function isStation(g){return g.i!=null&&transform.k>=(operatorMode()?1:stationZoom)}
function stationSize(g){if(operatorMode()&&transform.k<2.2)return Math.min(26,17+g.r*.8);return Math.max(24,Math.min(44,24+g.r*1.6))}
function markerStyle(){return operatorMode()?(transform.k>=2.2?'charger':transform.k>=1?'mixed':'circle'):transform.k>=stationZoom?'charger':'circle'}
function markerBounds(g){if(!isStation(g))return [g.x-g.r-3,g.y-g.r-3,g.x+g.r+3,g.y+g.r+3];const w=stationSize(g),h=w*54/44;return [g.x-w/2-3,g.y-h*43/54-3,g.x+w/2+3,g.y+h*11/54+3]}
function drawStation(g,highlight=null){
 const w=stationSize(g),h=w*54/44;
 if(highlight){ellipse(ctx,g.x,g.y,Math.max(10,w*.45),Math.max(5,w*.22),'rgba(20,35,42,.45)',highlight,2.3)}
 ctx.drawImage(stationSprite(col(g.v)),g.x-w/2,g.y-h*43/54,w,h);
}
function pointScreen(e){const r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]}
function schedule(){if(frame===null)frame=requestAnimationFrame(t=>{frame=null;draw(t);if(visible&&(selected!==null||measure))schedule()})}
function resize(){let r=stage.getBoundingClientRect();if(r.width<1||r.height<1)return;W=r.width;H=r.height;dpr=Math.min(2,window.devicePixelRatio||1);for(const c of [canvas,background]){c.width=Math.round(W*dpr);c.height=Math.round(H*dpr)}fit=Math.min((W-45)/meta.width,(H-32)/meta.height);fit=Math.max(fit,.01);left=(W-meta.width*fit)/2;top=(H-meta.height*fit)/2;const a=worldBounds[0],b=worldBounds[1];minZoom=shapes?Math.min((W-24)/((b[0]-a[0])*fit),(H-24)/((b[1]-a[1])*fit)):1;
behavior.extent([[0,0],[W,H]]).scaleExtent([minZoom,12]);if(shapes)behavior.translateExtent([[left+a[0]*fit,top+a[1]*fit],[left+b[0]*fit,top+b[1]*fit]]);if(transform.k<minZoom)worldView();baseDirty=true;schedule()}
function image(src){return new Promise((resolve,reject)=>{const i=new Image();i.onload=()=>resolve(i);i.onerror=()=>reject(Error('OSM layer unavailable'));i.src=src})}
function requestLayer(p,l){const k=p+'_'+l;if(!meta.available||failed||cache.has(k)||pending.has(k))return;
 const relief=meta.terrain?.available?image('basemap/'+k+'_terrain.png').catch(()=>null):Promise.resolve(null);
 let promise=Promise.all([Promise.all(order.map(o=>image('basemap/'+k+'_'+o+'.'+(o==='labels'?'svg':(meta.vector_extension||'svg'))))),relief]).then(([images,terrain])=>{
 const c=document.createElement('canvas');c.width=Math.ceil(meta.width);c.height=Math.ceil(meta.height);const cx=c.getContext('2d');if(!cx)throw Error('Canvas unavailable');
 for(let i=0;i<images.length;i++){cx.drawImage(images[i],0,0,c.width,c.height);if(i===2&&terrain)cx.drawImage(terrain,0,0,c.width,c.height)}
 // Apply a feather mask once, rather than exposing a rectangular image tile.
 const edgeX=c.width*.075,edgeY=c.height*.095;
 if(cx.createLinearGradient){cx.globalCompositeOperation='destination-in';const gx=cx.createLinearGradient(0,0,c.width,0);gx.addColorStop(0,'transparent');gx.addColorStop(edgeX/c.width,'#fff');gx.addColorStop(1-edgeX/c.width,'#fff');gx.addColorStop(1,'transparent');cx.fillStyle=gx;cx.fillRect(0,0,c.width,c.height);const gy=cx.createLinearGradient(0,0,0,c.height);gy.addColorStop(0,'transparent');gy.addColorStop(edgeY/c.height,'#fff');gy.addColorStop(1-edgeY/c.height,'#fff');gy.addColorStop(1,'transparent');cx.fillStyle=gy;cx.fillRect(0,0,c.width,c.height);cx.globalCompositeOperation='source-over'}
 cache.set(k,{base:c,hasTerrain:!!terrain});baseDirty=true;note.hidden=true;attribution.hidden=false;schedule()
 }).catch(()=>{failed=true;note.hidden=false;attribution.hidden=true;baseDirty=true;schedule()}).finally(()=>pending.delete(k));pending.set(k,promise)}
let creditState=null;
function showCredits(img){
 const useTerrain=!!img.hasTerrain;
 const title=useTerrain?meta.terrain.attribution+' '+meta.terrain.disclaimer:'© OpenStreetMap contributors';
 if(creditState!==useTerrain){creditState=useTerrain;attribution.replaceChildren(document.createTextNode('© OpenStreetMap contributors'+(useTerrain?' · Relief: Copernicus DEM':'')+' · '));
 const a=document.createElement('a');a.href='basemap/CREDITS.txt';a.target='_blank';a.rel='noopener';a.textContent='Credits';a.title=title;attribution.appendChild(a);if(geo)attribution.appendChild(document.createTextNode(' / Natural Earth'));attribution.title=title;}
 if(!useTerrain&&meta.terrain){note.textContent='Relief unavailable or disabled · OSM map only';note.hidden=false}
}
function fallback(){if(!bg)return;bg.fillStyle=palette==='day'?'#aacbd1':'#152737';bg.fillRect(0,0,W,H);let hull=d3.polygonHull(points);if(hull){const centroid=d3.polygonCentroid(hull);bg.beginPath();hull.forEach((p,i)=>{const q=worldToScreen(centroid[0]+(p[0]-centroid[0])*1.07,centroid[1]+(p[1]-centroid[1])*1.10);i?bg.lineTo(...q):bg.moveTo(...q)});bg.closePath();bg.fillStyle=palette==='day'?'#d6e2e1':'#283b44';bg.fill();bg.strokeStyle=palette==='day'?'#869fa6':'#526b75';bg.setLineDash([5,5]);bg.stroke();bg.setLineDash([])}bg.fillStyle=palette==='day'?'#79939b':'#627f8a';bg.font='12px Segoe UI';bg.fillText('SCHEMATIC ZONE EXTENT — NOT A GEOGRAPHIC BOUNDARY',18,H-20)}
function contextDraw(){
 if(!shapes)return false;const day=palette==='day',water=day?'#5394a6':'#122b40',land=day?'#a7bca8':'#2e4745',border=day?'#849c93':'#536e67';
 const [ox,oy]=worldToScreen(0,0),scale=fit*transform.k;const [ra,rb]=regionBounds.map(p=>worldToScreen(...p));
 const inside=ra[0]<=0&&ra[1]<=0&&rb[0]>=W&&rb[1]>=H;const regional=transform.k>=.047&&inside;
 bg.setTransform(dpr*scale,0,0,dpr*scale,dpr*ox,dpr*oy);
 function paint(paths,fill,stroke,width){if(!paths)return;bg.fillStyle=fill||'transparent';bg.strokeStyle=stroke||'transparent';bg.lineWidth=width/scale;for(const p of paths){if(fill)bg.fill(p,'evenodd');if(stroke)bg.stroke(p)}}
 paint(regional?shapes.region:shapes.world,land,border,.7);
 if(regional&&regionDetails){
  // The contextual geography is coarse real Natural Earth data, rather than a stretched local tile.
  paint(regionDetails.urban,day?'#b7c3c2':'#394b54',null,0);
  paint(regionDetails.lakes,water,day?'#87b4bf':'#34596a',.6);
  paint(regionDetails.rivers,null,day?'#77b1bf':'#355e71',Math.min(1.6,Math.max(.6,transform.k*1.6)));
  if(transform.k>.15){paint(regionDetails.roads,null,day?'#c7d3c8':'#4c635f',1.9);paint(regionDetails.roads,null,day?'#eff1e6':'#839b94',.85)}
 }
 bg.setTransform(dpr,0,0,dpr,0,0);contextLayer=regional?'regional':'world';return true
}
function backgroundDraw(){if(!bg)return;bg.setTransform(dpr,0,0,dpr,0,0);bg.clearRect(0,0,W,H);bg.fillStyle=palette==='day'?'#5394a6':'#122b40';bg.fillRect(0,0,W,H);
 const level=transform.k>=meta.detail_threshold?'detail':'overview',key=palette+'_'+level,other=palette+'_'+(level==='detail'?'overview':'detail');const a=worldToScreen(meta.width*.075,meta.height*.095),b=worldToScreen(meta.width*.925,meta.height*.905),insideOpaque=transform.k>=1&&a[0]<=0&&a[1]<=0&&b[0]>=W&&b[1]>=H&&(cache.has(key)||cache.has(other))&&!failed;const geoReady=insideOpaque&&shapes?true:contextDraw(),alpha=geoReady?detailOpacity(transform.k):1;
 if(alpha===0&&geoReady){note.textContent='Forecasts cover Shenzhen only.';note.hidden=false;attribution.hidden=false;attribution.textContent='Made with Natural Earth';creditState=null;readyKey=contextLayer;return}
 requestLayer(palette,level);const img=!failed&&(cache.get(key)||cache.get(other));if(!img){if(!geoReady)fallback();note.textContent='Loading detailed Shenzhen map...';note.hidden=false;attribution.hidden=!geoReady;return}
 note.hidden=true;attribution.hidden=false;if(meta.style)showCredits(img);const [x,y]=worldToScreen(0,0),w=meta.width*fit*transform.k,h=meta.height*fit*transform.k;bg.globalAlpha=alpha;bg.drawImage(img.base,x,y,w,h);bg.globalAlpha=1;readyKey=cache.has(key)?key:other;contextLayer='local';
 if(geoReady){note.textContent='Shenzhen forecasts only.';note.hidden=false}
}
function renderLabels(){
 if(!labelData||!ctx||!ctx.measureText||!ctx.strokeText)return;const k=transform.k,day=palette==='day';visibleLabels=0;const used=[],panels=[];
 for(const id of ['controls-inner','side-inner']){const e=document.getElementById(id),r=e?.parentElement?.getBoundingClientRect(),a=canvas.getBoundingClientRect();if(r&&r.width>0&&r.height>0)panels.push([r.left-a.left,r.top-a.top,r.right-a.left,r.bottom-a.top])}
 const markers=groups.filter(g=>g.x>=-45&&g.y>=-45&&g.x<W+45&&g.y<H+55).map(markerBounds);
 const intersects=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
 function put(q,size,weight,type){const [x,y]=worldToScreen(...q.p);if(x<-10||y<-10||x>W+10||y>H+10)return;ctx.font=`${weight} ${size}px "Segoe UI", Arial, sans-serif`;ctx.textAlign='center';ctx.textBaseline='middle';const width=ctx.measureText(q.name).width+9,hh=size*.6+4;let offsets=type==='district'?[[0,0],[0,-23],[0,23],[25,-18],[-25,-18],[0,-43],[0,43],[42,0],[-42,0],[0,-60],[0,60],[60,-24],[-60,-24]]:type==='shenzhen'?[[0,-48],[0,48],[68,-28],[-68,-28]]:type==='country'?[[0,0],[0,-16],[0,16],[0,-31],[0,31]]:[[0,0],[0,-15],[0,15]];
  if(type==='district')offsets=[...offsets,...[26,40,55,70,85].flatMap(r=>Array.from({length:8},(_,i)=>[Math.cos(i*Math.PI/4)*r,Math.sin(i*Math.PI/4)*r]))];
  for(const [dx,dy] of offsets){const xx=x+dx,yy=y+dy,bb=[xx-width/2,yy-hh,xx+width/2,yy+hh];if(bb[0]<5||bb[2]>W-5||bb[1]<5||bb[3]>H-5||used.some(a=>intersects(a,bb))||panels.some(a=>intersects(a,bb))||markers.some(a=>intersects(a,bb)))continue;
   if(type==='district'&&Math.hypot(dx,dy)>28){ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(xx,yy);ctx.strokeStyle=day?'rgba(28,57,65,.55)':'rgba(220,242,231,.6)';ctx.lineWidth=.8;ctx.stroke()}
   ctx.lineJoin='round';ctx.miterLimit=2;ctx.lineWidth=type==='district'||type==='shenzhen'?4:3;ctx.strokeStyle=day?'#eef3e6':'#102329';ctx.fillStyle=day?(type==='road'?'#263f47':'#17343c'):(type==='road'?'#d9e5df':'#f5fbf5');ctx.strokeText(q.name,xx,yy);ctx.fillText(q.name,xx,yy);used.push(bb);visibleLabels++;return;
  }
 }
 if(k<.65){const sz=labelData.cities.find(q=>q.name==='Shenzhen')||{name:'Shenzhen',p:project(meta,114.0579,22.5431)};put(sz,16,750,'shenzhen');
  const rank=k<.012?3:k<.04?4:6;for(const q of labelData.countries.filter(q=>q.rank<=rank).sort((a,b)=>a.rank-b.rank||b.pop-a.pop))put(q,k<.012?12:14,700,'country');
  if(k>.018)for(const q of labelData.cities.filter(q=>q.name!=='Shenzhen'&&q.rank<=(k>.10?7:3)).sort((a,b)=>a.rank-b.rank||b.pop-a.pop))put(q,12,600,'city');
 }else{for(const q of labelData.districts)put(q,k<2.2?16:18,750,'district');}
 if(k>=2.2){for(const q of labelData.roads){if(q.rank>(k>=6?4:k>=3.5?3:2))continue;put(q,k>=6?13:12,600,'road')}}
}
function makeGroups(){if(transform.k>=2.2){individualCount=zones.length;lastGroups=0;return points.map((p,i)=>{const [x,y]=worldToScreen(...p);return {i,x,y,r:rad(zones[i].ports),ids:[i],v:values[i]}})}
const cells=new Map(),bin=47;points.forEach((p,i)=>{const px=p[0]*fit*transform.k,py=p[1]*fit*transform.k,q=Math.round(px/bin),r=Math.round((py-(q%2)*bin/2)/bin),key=q+','+r;let a=cells.get(key);if(!a)cells.set(key,a={x:0,y:0,ids:[],v:0,ports:0});a.x+=p[0];a.y+=p[1];a.ids.push(i);a.v+=values[i];a.ports+=zones[i].ports});individualCount=0;lastGroups=cells.size;return Array.from(cells.values(),a=>{const n=a.ids.length,[x,y]=worldToScreen(a.x/n,a.y/n);return {i:n===1?a.ids[0]:null,x,y,r:n===1?rad(zones[a.ids[0]].ports):Math.min(23,10+Math.sqrt(n)*3),ids:a.ids,v:a.v/n}})}
function selectedRouteVisible(){return nearPoint&&selected!==null&&route?.ok&&route.zone===selected}
function drawRoute(){
 if(nearPoint&&route&&!route.ok&&!route.loading&&route.zone===selected&&route.origin&&route.destination){
 ctx.save();ctx.setLineDash([6,7]);ctx.lineWidth=2;ctx.strokeStyle=palette==='day'?'#596b76':'#b6c9d2';ctx.beginPath();ctx.moveTo(...worldToScreen(...route.origin));ctx.lineTo(...worldToScreen(...route.destination));ctx.stroke();ctx.restore();return;
 }
 if(!selectedRouteVisible())return;
 const pp=route.points.map(p=>worldToScreen(...p));if(pp.length<2)return;
 ctx.save();ctx.lineJoin='round';ctx.lineCap='round';
 function trace(){ctx.beginPath();ctx.moveTo(...pp[0]);for(const p of pp.slice(1))ctx.lineTo(...p)}
 // White casing with blue core reads clearly over both day and night roads.
 trace();ctx.strokeStyle='#f1fbff';ctx.lineWidth=8;ctx.stroke();
 trace();ctx.strokeStyle=route.routeUncertain?'#e99a2c':'#208bff';ctx.lineWidth=4.5;ctx.stroke();
 // Direction arrows follow the actual polyline, including one-way interchange ramps.
 const total=pp.slice(1).reduce((s,p,i)=>s+Math.hypot(p[0]-pp[i][0],p[1]-pp[i][1]),0),spacing=Math.max(68,total/150);
 ctx.strokeStyle='#fff';ctx.lineWidth=1.5;ctx.beginPath();let next=spacing/2,travel=0;
 for(let i=1;i<pp.length;i++){const a=pp[i-1],b=pp[i],dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy);if(!len)continue;const ux=dx/len,uy=dy/len;
  while(next<=travel+len&&next<total-24){const x=a[0]+ux*(next-travel),y=a[1]+uy*(next-travel);if(x>=-12&&x<=W+12&&y>=-12&&y<=H+12){ctx.moveTo(x-ux*4-uy*2.2,y-uy*4+ux*2.2);ctx.lineTo(x,y);ctx.lineTo(x-ux*4+uy*2.2,y-uy*4-ux*2.2)}next+=spacing}travel+=len}
 ctx.stroke();
 const car=pp[0],dest=worldToScreen(...route.destination);
 ctx.setLineDash([6,4]);ctx.lineWidth=2.3;ctx.strokeStyle=palette==='day'?'#125c89':'#b9edff';
 for(const [a,b] of [[car,pp[0]],[pp.at(-1),dest]]){if(Math.hypot(a[0]-b[0],a[1]-b[1])>2){ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke()}}
 ctx.setLineDash([]);
 if(Math.hypot(pp.at(-1)[0]-dest[0],pp.at(-1)[1]-dest[1])>8){
  ellipse(ctx,pp.at(-1)[0],pp.at(-1)[1],4.5,4.5,route.routeUncertain?'#e99a2c':'#208bff','#fff',1.7);
 }
 ctx.restore();
}
function focusRoute(r){
 if(!r?.ok||!r.points.length)return;
 const pts=[r.origin,...r.points,r.destination],xs=pts.map(p=>left+p[0]*fit),ys=pts.map(p=>top+p[1]*fit),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
 const a=canvas.getBoundingClientRect(),controls=document.querySelector('.workspace-head'),drawer=document.getElementById('drawer');
 const l=Math.max(40,(controls?.getBoundingClientRect().right||a.left)-a.left+35),rr=drawer&&!drawer.hidden?drawer.getBoundingClientRect().left-a.left-35:W-40;
 const lo=rr-l>120?l:40,hi=rr-l>120?rr:W-40,cy=H*.5,cx=(lo+hi)/2,k=Math.max(minZoom,Math.min(12,(hi-lo)/Math.max(1,x1-x0),(H-144)/Math.max(1,y1-y0)));
 sel.interrupt();sel.transition().duration(500).call(behavior.transform,d3.zoomIdentity.translate(cx-(x0+x1)/2*k,cy-(y0+y1)/2*k).scale(k));
}
function draw(t){if(!visible)return;if(baseDirty){backgroundDraw();baseDirty=false}groups=makeGroups();if(zoomValue)zoomValue.textContent=transform.k<.018?'World':transform.k<.14?'Region':transform.k<.65?'City area':transform.k.toFixed(1)+'x';if(measure){if(measure.prev!==null)measure.intervals.push(t-measure.prev);measure.prev=t}if(!ctx)return;ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,W,H);
if(transform.k>=3&&window.EV_ROADS?.segments?.[2]){if(!roadChecked){roads=roadIndex(meta);roadChecked=true}let a=screenToWorld(0,0),b=screenToWorld(W,H);ctx.save();ctx.lineCap='round';const daylight=palette==='day',colors=daylight?['#f4f8f2','#e8f0ea','#e0e9e4']:['#91a9a5','#789391','#607d7b'];for(const layer of [2,1,0]){ctx.strokeStyle=colors[layer];ctx.lineWidth=[1.8,1.35,.85][layer];roads?.drawLocal(ctx,...a,...b,worldToScreen,layer)}ctx.restore()}
if(nearPoint&&nearby.length&&selected===null){
 const a=worldToScreen(...project(meta,...nearPoint)),day=palette==='day';
 ctx.save();ctx.lineCap='round';
 // At street zoom omit offscreen destinations to avoid a starburst of edge-crossing
 // links. The full nearby list and its road routes remain available unchanged.
 const links=nearby.map(i=>({i,p:worldToScreen(...points[i])})).filter(({i,p})=>transform.k<2.2||i===nearHover||(p[0]>=0&&p[0]<=W&&p[1]>=0&&p[1]<=H));
 links.sort((a,b)=>Number(a.i===nearHover)-Number(b.i===nearHover));
 for(const {i,p:b} of links){
  const active=i===nearHover;ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);
  ctx.setLineDash([4,5]);
  if(active){ctx.strokeStyle=day?'#f2ffff':'#102c37';ctx.lineWidth=3.2;ctx.globalAlpha=.75;ctx.stroke()}
  ctx.strokeStyle=active?(day?'#0065bb':'#70e8ff'):(day?'#275e6b':'#a8e7ed');
  ctx.lineWidth=active?2.1:1.2;ctx.globalAlpha=active?.96:(links.length>20?.32:day?.48:.52);ctx.stroke();
 }
 ctx.restore();
}
drawRoute();groups.slice().sort((a,b)=>a.y-b.y).forEach(g=>{if(g.x<-45||g.y<-45||g.x>W+45||g.y>H+60)return;if(isStation(g)){drawStation(g);return}ctx.beginPath();ctx.arc(g.x,g.y,g.r+2.3,0,Math.PI*2);ctx.fillStyle='#f2f8f6';ctx.globalAlpha=.85;ctx.fill();ctx.globalAlpha=1;ctx.beginPath();ctx.arc(g.x,g.y,g.r+1.1,0,Math.PI*2);ctx.fillStyle='#10232c';ctx.fill();ctx.beginPath();ctx.arc(g.x,g.y,g.r-.2,0,Math.PI*2);ctx.fillStyle=col(g.v);ctx.fill();if(g.ids.length>1){ctx.fillStyle='#10232c';ctx.font='bold 11px Segoe UI';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(g.ids.length,g.x,g.y+.3)}});
for(const [id,color] of [[selected,'#42e8d0'],[compared,'#f6f3de'],[hovered,'#ffffff']]){if(id===null||id===undefined)continue;const [x,y]=worldToScreen(...points[id]);const g={i:id,x,y,r:rad(zones[id].ports),v:values[id]};if(isStation(g)){drawStation(g,color);continue}ctx.beginPath();ctx.arc(x,y,rad(zones[id].ports),0,Math.PI*2);ctx.fillStyle=col(values[id]);ctx.fill();ctx.strokeStyle='#14292f';ctx.lineWidth=1.2;ctx.stroke();ctx.beginPath();ctx.arc(x,y,rad(zones[id].ports)+5+(id===selected&&!matchMedia('(prefers-reduced-motion: reduce)').matches?2*Math.sin(t/240):0),0,Math.PI*2);ctx.strokeStyle=color;ctx.lineWidth=2.2;ctx.stroke()}
if(compareStart!==null&&dragPoint){let a=worldToScreen(...points[compareStart]);ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...dragPoint);ctx.setLineDash([5,3]);ctx.strokeStyle='#5de2d0';ctx.stroke();ctx.setLineDash([])}
renderLabels();drawCar();
}
function hit(p){let best=null,d=Infinity;for(const g of groups){const box=markerBounds(g),v=Math.hypot(g.x-p[0],g.y-(isStation(g)?stationSize(g)*.30:0)-p[1]);const inside=isStation(g)?p[0]>=box[0]&&p[0]<=box[2]&&p[1]>=box[1]&&p[1]<=box[3]:v<=g.r+6;if(inside&&v<d){best=g;d=v}}return best}
const sel=d3.select(canvas),behavior=d3.zoom().scaleExtent([1,12]).extent([[0,0],[W,H]]).filter(e=>!(e.shiftKey&&e.type==='mousedown')&&(!e.button||e.type==='wheel')).on('zoom',e=>{transform=e.transform;baseDirty=true;schedule()});
sel.call(behavior).on('dblclick.zoom',null).on('dblclick',e=>{e.preventDefault();const [x,y]=pointScreen(e);sel.transition().duration(250).call(behavior.scaleBy,1.8,[x,y])});
canvas.addEventListener('click',e=>{if(e.defaultPrevented||e.shiftKey)return;const p=pointScreen(e),g=hit(p);if(g?.ids.length>1){if(transform.k<.65){reset();return}if(callbacks.compareMode?.()){callbacks.notice('Zoom into a cluster to compare individual zones.');return}sel.transition().duration(240).call(behavior.scaleBy,2.25,[p[0],p[1]]);return}if(g?.i!=null)callbacks.zone(g.i);else {const [x,y]=screenToWorld(...p);if(x<0||x>meta.width||y<0||y>meta.height){callbacks.notice?.('Forecasts are only available for Shenzhen.');return}if(callbacks.isDriver?.()){if(transform.k<1){callbacks.notice?.("Zoom into Shenzhen to select a mapped road.");return}const road=snapRoad(...p);if(road)callbacks.point(road);else callbacks.notice?.("Choose a visible mapped road. Parks, water and unmapped streets cannot be selected.");}}});
canvas.addEventListener('pointermove',e=>{const p=pointScreen(e);if(compareStart!==null){dragPoint=p;schedule();return}if(e.buttons)return;const g=hit(p);if(g)callbacks.hover(e,g);else callbacks.leave()});
canvas.addEventListener('pointerleave',()=>{callbacks.leave();if(compareStart!==null){compareStart=null;dragPoint=null;schedule()}});
canvas.addEventListener('pointerdown',e=>{if(e.shiftKey){const g=hit(pointScreen(e));if(g?.i!=null){compareStart=g.i;dragPoint=pointScreen(e);e.preventDefault()}}});
canvas.addEventListener('pointerup',e=>{if(compareStart!==null){const g=hit(pointScreen(e)),first=compareStart;compareStart=null;dragPoint=null;if(g?.i!=null&&g.i!==first)callbacks.compare(first,g.i);schedule()}});
canvas.addEventListener('keydown',e=>{if(e.key==='+'||e.key==='='){e.preventDefault();sel.call(behavior.scaleBy,1.5)}if(e.key==='-'){e.preventDefault();sel.call(behavior.scaleBy,1/1.5)}});
function setPalette(p){palette=p;stage.dataset.palette=p;document.querySelectorAll('[data-palette]').forEach(b=>b.classList.toggle('active',b.dataset.palette===p));baseDirty=true;requestLayer(p,'overview');schedule()}
function update(o){values=o.values;domain=o.domain;metric=o.metric;activeBands=legendBands(metric,domain);selected=o.selected;compared=o.compared;nearby=o.nearby||[];if(o.point!==nearPoint&&o.point){if(carPick&&Math.hypot(o.point[0]-carPick.geo[0],o.point[1]-carPick.geo[1])<1e-8)carRoadKind=carPick.kind;else if(roads){const p=roads.nearest(...project(meta,...o.point),1,true);carRoadKind=p?.kind||0}}
 nearPoint=o.point;route=o.route||null;groups=makeGroups();schedule()}
function activate(v){visible=v;if(v){resize();schedule()}}
function worldView(){if(!shapes)return;const [a,b]=worldBounds;const x=left+(a[0]+b[0])*fit/2,y=top+(a[1]+b[1])*fit/2;sel.interrupt();sel.call(behavior.transform,d3.zoomIdentity.translate(W/2-x*minZoom,H/2-y*minZoom).scale(minZoom));baseDirty=true;schedule()}
function reset(){sel.interrupt();sel.call(behavior.transform,d3.zoomIdentity);baseDirty=true;schedule()}
function zoomBy(f){sel.transition().duration(180).call(behavior.scaleBy,f)}
function focusZone(i){if(!points[i])return;const p=points[i],k=Math.min(12,Math.max(3,transform.k));const a=canvas.getBoundingClientRect(),drawer=document.getElementById('drawer'),controls=document.querySelector('.workspace-head');const l=controls?.getBoundingClientRect().right-a.left||0,r=drawer&&!drawer.hidden?drawer.getBoundingClientRect().left-a.left:W;
 const targetX=r-l>100?(l+r)/2:W*.5,targetY=H*.49;sel.interrupt();sel.transition().duration(420).call(behavior.transform,d3.zoomIdentity.translate(targetX-(left+p[0]*fit)*k,targetY-(top+p[1]*fit)*k).scale(k));}
function measureStart(){measure={prev:null,intervals:[]};schedule()}
function measureStop(){const a=measure?.intervals||[];measure=null;const elapsed=d3.sum(a);return {frames:a.length,elapsed_ms:elapsed,fps:elapsed?a.length*1000/elapsed:null,p95_frame_ms:a.length?d3.quantile(a.slice().sort(d3.ascending),.95):null}}
if(typeof ResizeObserver!=='undefined')new ResizeObserver(resize).observe(stage);else window.addEventListener('resize',resize);
note.hidden=!!meta.available;attribution.hidden=true;
return {meta,points,zoneCount:zones.length,setPalette,update,activate,reset,worldView,zoomBy,focusZone,focusRoute,snapRoad,snapWorld,hoverNearby:i=>{nearHover=i;schedule()},measureStart,measureStop,worldToScreen,screenToWorld,project:(lon,lat)=>project(meta,lon,lat),stats:()=>({zoom:transform.k,clusters:lastGroups,individualCount,markerStyle:markerStyle(),carMarker:nearPoint?carMetrics(transform.k,fit,carRoadKind):null,layer:readyKey,palette,failed,contextLayer,visibleLabels,minZoom}),hoverZone:i=>{hovered=i;schedule()},debugZoom:(k,x=0,y=0)=>{sel.call(behavior.transform,d3.zoomIdentity.translate(x,y).scale(k));groups=makeGroups();schedule()}};
}
window.EV_MAP={create,project,unproject,fallbackMeta,legendBands,markerColour,detailOpacity};
})();
