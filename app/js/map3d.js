/* Native WebGL terrain renderer. All coordinates use the existing map projection. */
(function(){
'use strict';
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)), add=(a,b)=>a.map((v,i)=>v+b[i]), sub=(a,b)=>a.map((v,i)=>v-b[i]), mul=(a,s)=>a.map(v=>v*s), dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0), cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]], norm=a=>mul(a,1/(Math.hypot(...a)||1));
function multiply(a,b){let c=new Float32Array(16);for(let j=0;j<4;j++)for(let i=0;i<4;i++)for(let k=0;k<4;k++)c[j*4+i]+=a[k*4+i]*b[j*4+k];return c}
function camera(target,d,yaw,pitch,aspect){const eye=add(target,[d*Math.sin(yaw)*Math.cos(pitch),d*Math.sin(pitch),d*Math.cos(yaw)*Math.cos(pitch)]),f=norm(sub(target,eye)),r=norm(cross(f,[0,1,0])),u=cross(r,f),t=Math.tan(Math.PI/8),n=.1,far=18000;
const view=[r[0],u[0],-f[0],0,r[1],u[1],-f[1],0,r[2],u[2],-f[2],0,-dot(r,eye),-dot(u,eye),dot(f,eye),1], proj=[1/(aspect*t),0,0,0,0,1/t,0,0,0,0,(far+n)/(n-far),-1,0,0,2*far*n/(n-far),0];return {eye,f,r,u,t,aspect,mvp:multiply(proj,view)}}
function inFrustum(c,x,z,X,Z,lo,hi,pad=0){const m=c.mvp,flags=[true,true,true,true,true,true];for(const a of [x,X])for(const b of [lo,hi])for(const d of [z,Z]){const u=m[0]*a+m[4]*b+m[8]*d+m[12],v=m[1]*a+m[5]*b+m[9]*d+m[13],k=m[2]*a+m[6]*b+m[10]*d+m[14],w=m[3]*a+m[7]*b+m[11]*d+m[15],ww=w*(1+pad);flags[0]&&=u< -ww;flags[1]&&=u>ww;flags[2]&&=v< -ww;flags[3]&&=v>ww;flags[4]&&=k< -w;flags[5]&&=k>w}return !flags.some(Boolean)}
function screen(c,p,w,h){let a=c.mvp,v=[...p,1],q=[0,0,0,0];for(let i=0;i<4;i++)for(let j=0;j<4;j++)q[i]+=a[j*4+i]*v[j];return q[3]>0?[(q[0]/q[3]+1)*w/2,(1-q[1]/q[3])*h/2,q[2]/q[3]]:null}
function decode(g){let b=atob(g.heights),v=new Int16Array(g.cols*g.rows);if(b.length!==v.length*2)throw Error('Invalid terrain grid');for(let i=0;i<v.length;i++)v[i]=(b.charCodeAt(i*2)|b.charCodeAt(i*2+1)<<8);return v}
// Each bridge edge carries two node levels plus its tagged deck level. Heights
// are schematic; transition endpoints meet the connected roads.
function levelAt(rec,t){const v=rec[5],a=rec[6],b=rec[7];t=clamp(t,0,1);
 if(a===v&&b===v)return v;
 if(a!==v&&b!==v)return t<=.5?a+(v-a)*t*2:v+(b-v)*(t-.5)*2;
 return a+(b-a)*t;
}
function create({canvas,stage,zones,meta,assets,callbacks:cb}){
if(JSON.stringify(meta.extent_m)!==JSON.stringify(assets.meta.extent_m))throw Error('3D map bounds differ from basemap');
const gl=canvas.getContext('webgl',{antialias:true,alpha:false})||canvas.getContext('experimental-webgl');if(!gl)throw Error('WebGL unavailable');
const W=meta.width,H=meta.height,grid=assets.grid,g=decode(grid),scale=3*W/(meta.extent_m[2]-meta.extent_m[0]),points=zones.map(z=>EV_MAP.project(meta,z.longitude,z.latitude)),maxPorts=Math.max(...zones.map(z=>z.ports));
function elev(x,z){let i=clamp(x/W*(grid.cols-1),0,grid.cols-1),j=clamp(z/H*(grid.rows-1),0,grid.rows-1),a=Math.floor(i),b=Math.floor(j),c=Math.min(a+1,grid.cols-1),d=Math.min(b+1,grid.rows-1);let u=i-a,v=j-b,A=g[b*grid.cols+a],B=g[d*grid.cols+a],C=g[b*grid.cols+c],D=g[d*grid.cols+c];return scale*(u+v<=1?A+(C-A)*u+(B-A)*v:D+(B-D)*(1-u)+(C-D)*(1-v))}
const world=(x,z,y=0)=>[x-W/2,elev(x,z)+y,z-H/2];
const gd=window.EV_ROAD_LEVELS,gradeValid=gd?.version===1&&gd.width===W&&gd.height===H&&JSON.stringify(gd.extent_m)===JSON.stringify(meta.extent_m);
const gradeEdges=new Map(),gradeCells=new Map(),gradeCell=16,gradeRoadKeys=new Set();
const roadKey=(a,b,c,d)=>{const p=[Math.round(a*8),Math.round(b*8)],q=[Math.round(c*8),Math.round(d*8)];return (p[0]<q[0]||p[0]===q[0]&&p[1]<=q[1]?[...p,...q]:[...q,...p]).join(',')};
if(gradeValid)for(const raw of gd.records){const e=raw.slice();for(let i=1;i<=4;i++)e[i]/=gd.q;
 gradeEdges.set(e[0],e);gradeRoadKeys.add(roadKey(...e.slice(1,5)));
 const k=Math.floor((e[1]+e[3])/2/gradeCell)+','+Math.floor((e[2]+e[4])/2/gradeCell);if(!gradeCells.has(k))gradeCells.set(k,[]);gradeCells.get(k).push(e);
}
function fraction(rec,x,z){const dx=rec[3]-rec[1],dz=rec[4]-rec[2];return clamp(((x-rec[1])*dx+(z-rec[2])*dz)/(dx*dx+dz*dz||1),0,1)}
function gradeOffset(rec,x,z){return rec?.[5]>0?Math.max(0,levelAt(rec,fraction(rec,x,z)))*scale*7:0}
function onRoad(rec,x,z,y=0){return world(x,z,y+gradeOffset(rec,x,z))}
function routeEdge(i){const id=o.route?.segmentEdges?.[i],rec=gradeEdges.get(id);if(!rec)return null;
 // A stale metadata file must not raise an unrelated edge after graph rebuild.
 const graph=window.EV_ROUTING_DATA;if(graph&&(graph.edge_count!==gd.edge_count||graph.node_count!==gd.node_count))return null;
 const pts=o.route.points;for(const p of [pts[i],pts[i+1]]){const t=fraction(rec,...p);if(Math.hypot(p[0]-rec[1]-(rec[3]-rec[1])*t,p[1]-rec[2]-(rec[4]-rec[2])*t)>.0001)return null}
 return rec}

const vert='attribute vec3 p;attribute vec2 uv;attribute vec3 col;uniform mat4 m;varying vec2 v;varying vec3 c;void main(){v=uv;c=col;gl_Position=m*vec4(p,1.0);}';
const frag='precision mediump float;uniform sampler2D tex;uniform float textured;uniform float terrainPass;uniform float terrainOpacity;varying vec2 v;varying vec3 c;void main(){vec3 colour=mix(c,c*texture2D(tex,v).rgb,textured);float edge=smoothstep(0.0,0.13,min(v.x,1.0-v.x))*smoothstep(0.0,0.17,min(v.y,1.0-v.y));float a=mix(1.0,terrainOpacity*edge,terrainPass);if(a<0.004)discard;gl_FragColor=vec4(colour,a);}';
function shader(type,s){let sh=gl.createShader(type);gl.shaderSource(sh,s);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));return sh}
let program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vert));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,frag));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));gl.useProgram(program);
const attrs=[['p',3,0],['uv',2,12],['col',3,20]].map(([n,s,o])=>[gl.getAttribLocation(program,n),s,o]),mat=gl.getUniformLocation(program,'m'),textured=gl.getUniformLocation(program,'textured'),terrainPass=gl.getUniformLocation(program,'terrainPass'),terrainOpacity=gl.getUniformLocation(program,'terrainOpacity');
const tb=gl.createBuffer(),ib=gl.createBuffer(),db=gl.createBuffer(),bb=gl.createBuffer(),rb=gl.createBuffer(),sb=gl.createBuffer(),routeBuffer=gl.createBuffer(),unusedBuffer=gl.createBuffer();let gradeCount=0,visibleGrade=[];let vertices=[],indices=[];
for(let j=0;j<grid.rows;j++)for(let i=0;i<grid.cols;i++){let x=i/(grid.cols-1)*W,z=j/(grid.rows-1)*H;vertices.push(...world(x,z),x/W,z/H,1,1,1)}
const terrainChunks=[],SIZE=16;for(let j=0;j<grid.rows-1;j+=SIZE)for(let i=0;i<grid.cols-1;i+=SIZE){const I=Math.min(i+SIZE,grid.cols-1),J=Math.min(j+SIZE,grid.rows-1),offset=indices.length;let lo=Infinity,hi=-Infinity;for(let y=j;y<=J;y++)for(let x=i;x<=I;x++){const h=vertices[(y*grid.cols+x)*8+1];lo=Math.min(lo,h);hi=Math.max(hi,h);if(x<I&&y<J){let a=y*grid.cols+x,b=a+grid.cols;indices.push(a,b,a+1,a+1,b,b+1)}}terrainChunks.push({x:i/(grid.cols-1)*W-W/2,z:j/(grid.rows-1)*H-H/2,X:I/(grid.cols-1)*W-W/2,Z:J/(grid.rows-1)*H-H/2,lo,hi,offset,count:indices.length-offset})}
let terrainDrawTriangles=0;
function drawTerrain(){terrainDrawTriangles=0;if(dist>=180){gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0);terrainDrawTriangles=indices.length/3;return}for(const b of terrainChunks)if(inFrustum(C,b.x,b.z,b.X,b.Z,b.lo,b.hi,.02)){gl.drawElements(gl.TRIANGLES,b.count,gl.UNSIGNED_SHORT,b.offset*2);terrainDrawTriangles+=b.count/3}}

gl.bindBuffer(gl.ARRAY_BUFFER,tb);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STATIC_DRAW);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(indices),gl.STATIC_DRAW);
const textures={};for(let name of ['day','night']){let t=gl.createTexture();textures[name]=t;gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(name==='day'?[147,172,157,255]:[44,75,74,255]));gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);let im=new Image();im.onload=()=>{gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);schedule()};im.onerror=()=>cb.failure('3D texture unavailable; returning to 2D.');im.src=assets.textures[name]}
// Regional context uses bundled Natural Earth/OSM geometry, not an invented coastline.
const contextTextures={},contextGeo=window.EV_GEOGRAPHY,regional=window.EV_REGION_DETAIL;
const bounds=[-2*W,-3*H,3*W,4*H],regionWidth=bounds[2]-bounds[0],regionHeight=bounds[3]-bounds[1];
const regionalPalette={day:{water:'#5394a8',land:'#b7c9b3',urban:'#acbdbd',coast:'#96afa8',river:'#76aabd',road:'#e3e7dc',roadCase:'#a4b6ae'},night:{water:'#132c40',land:'#344d44',urban:'#35454d',coast:'#44665f',river:'#30566a',road:'#586e69',roadCase:'#2b403f'}};
function overviewDetail(d){const t=clamp((d-860)/390,0,1);return 1-t*t*(3-2*t)}
let regionalBlend=1,previousAttribution=null;const attributionEl=document.getElementById('osm-attribution');
if(contextGeo&&typeof Path2D!=='undefined'){
 let verts=[];for(const [x,z,u,v] of [[bounds[0],bounds[1],0,0],[bounds[0],bounds[3],0,1],[bounds[2],bounds[1],1,0],[bounds[2],bounds[1],1,0],[bounds[0],bounds[3],0,1],[bounds[2],bounds[3],1,1]])verts.push(x-W/2,-.8,z-H/2,u,v,1,1,1);
 gl.bindBuffer(gl.ARRAY_BUFFER,rb);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(verts),gl.STATIC_DRAW);
 // The same cartographic palette covers the whole region, not a rectangular city tile.
 // Only process shapes whose projected bounds touch the context surface.
 const relevant=values=>{const out=[];for(const v of values||[]){let lo=Infinity,hi=-Infinity,top=Infinity,bottom=-Infinity;for(const m of v.matchAll(/(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)/g)){const x=Number(m[1]),z=Number(m[2]);lo=Math.min(lo,x);hi=Math.max(hi,x);top=Math.min(top,z);bottom=Math.max(bottom,z)}if(hi>=bounds[0]&&lo<=bounds[2]&&bottom>=bounds[1]&&top<=bounds[3])out.push(new Path2D(v))}return out};
 const paths={land:relevant(contextGeo.region),urban:relevant(regional?.urban),lakes:relevant(regional?.lakes),rivers:relevant(regional?.rivers),roads:relevant(regional?.roads)};
 for(const name of ['day','night']){const theme=regionalPalette[name],c=document.createElement('canvas');c.width=2560;c.height=1792;const ctx=c.getContext('2d');if(!ctx)continue;
  ctx.fillStyle=theme.water;ctx.fillRect(0,0,c.width,c.height);ctx.setTransform(c.width/regionWidth,0,0,c.height/regionHeight,-bounds[0]*c.width/regionWidth,-bounds[1]*c.height/regionHeight);
  ctx.lineJoin='round';ctx.lineCap='round';
  const paint=(values,fill,stroke,width=1)=>{for(const path of values){if(fill){ctx.fillStyle=fill;ctx.fill(path,'evenodd')}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke(path)}}};
  paint(paths.land,theme.land,theme.coast,1.25);paint(paths.urban,theme.urban);paint(paths.lakes,theme.water,theme.coast,.75);paint(paths.rivers,null,theme.river,1.5);paint(paths.roads,null,theme.roadCase,5.1);paint(paths.roads,null,theme.road,3.0);
  const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);contextTextures[name]=t;
 }
}
const rgb=h=>[parseInt(h.slice(1,3),16)/255,parseInt(h.slice(3,5),16)/255,parseInt(h.slice(5,7),16)/255],shade=(c,s)=>c.map(v=>clamp(v*s,0,1));
let mesh=[];function tri(a,b,c,k){for(let p of [a,b,c])mesh.push(...p,0,0,...k)}function quad(a,b,c,d,k){tri(a,b,c,k);tri(a,c,d,k)}
function box(p,s,c,yaw=0){const [x,y,z]=p,[a,b,d]=s.map(v=>v/2),v=[];for(let q of [[-a,-b,-d],[a,-b,-d],[a,-b,d],[-a,-b,d],[-a,b,-d],[a,b,-d],[a,b,d],[-a,b,d]])v.push([x+q[0]*Math.cos(yaw)-q[2]*Math.sin(yaw),y+q[1],z+q[0]*Math.sin(yaw)+q[2]*Math.cos(yaw)]);for(let [i,j,k,l,f] of [[0,1,5,4,.82],[1,2,6,5,.64],[2,3,7,6,.92],[3,0,4,7,.74],[4,5,6,7,1.14],[0,3,2,1,.6]])quad(v[i],v[j],v[k],v[l],shade(c,f))}
function ring(x,z,r,width,y,c){for(let i=0;i<32;i++){let a=i*Math.PI/16,b=(i+1)*Math.PI/16;let p=(t,s)=>world(x+Math.cos(t)*s,z+Math.sin(t)*s,y);quad(p(a,r),p(b,r),p(b,r-width),p(a,r-width),c)}}
function roofTriangles(pts){let ids=pts.map((_,i)=>i),out=[],area=pts.reduce((s,p,i)=>{let q=pts[(i+1)%pts.length];return s+p[0]*q[1]-q[0]*p[1]},0),sg=Math.sign(area),turn=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);for(let attempts=0;ids.length>2&&attempts<pts.length**2;attempts++){let found=false;for(let i=0;i<ids.length;i++){let a=ids[(i+ids.length-1)%ids.length],b=ids[i],c=ids[(i+1)%ids.length];if(turn(pts[a],pts[b],pts[c])*sg<=1e-9)continue;if(ids.some(k=>k!==a&&k!==b&&k!==c&&[turn(pts[a],pts[b],pts[k]),turn(pts[b],pts[c],pts[k]),turn(pts[c],pts[a],pts[k])].every(v=>v*sg>=-1e-9)))continue;out.push([a,b,c]);ids.splice(i,1);found=true;break}if(!found)break}return out}
for(let [height,measured,pts] of assets.buildings){const base=Math.min(...pts.map(p=>elev(...p))),top=base+height*scale/3,low=pts.map(([x,z])=>[x-W/2,base,z-H/2]),high=low.map(p=>[p[0],top,p[2]]);for(let i=0;i<pts.length;i++){let j=(i+1)%pts.length;quad(low[i],low[j],high[j],high[i],[.43,.49,.50])}for(let [a,b,c] of roofTriangles(pts))tri(high[a],high[b],high[c],[.64,.69,.70])}
const buildingCount=mesh.length/8;gl.bindBuffer(gl.ARRAY_BUFFER,bb);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh),gl.STATIC_DRAW);
let active=false,palette='day',frame=0,dist=1200,goalDist=1200,yaw=0,pitch=1.13,cx=W/2,cz=H/2,goalX=W/2,goalZ=H/2,lastFrame=0,C,sw=1,sh=1,pan=true,bars=false,o={values:[],nearby:[]},hits=[],hovered=null,nearHover=null,anim=null,routeRef=null,arrived=false,drag=null,dirty=true,markerKey='',markerCount=0,markerSizes=[],routeKey='',routeCount=0,drawCount=0,layoutDirty=true;
const overviewCanvas=document.createElement('canvas');overviewCanvas.className='map3d-overview';Object.assign(overviewCanvas.style,{position:'absolute',inset:'0',width:'100%',height:'100%',pointerEvents:'none',zIndex:'1'});overviewCanvas.hidden=true;stage.append(overviewCanvas);const overviewCtx=overviewCanvas.getContext('2d');
let overviewMode=true,overviewGroups=0,clusteredZones=0,visibleModels=0,markerRevision=0,tileBuilds=0,visibleTiles=0,tileQueue=0,frameMS=[],lastPaint=0,cpuMS=[],quality=1,resolution=1,overviewCount=0;
const labelLayer=document.createElement('div');labelLayer.className='map3d-labels';labelLayer.hidden=true;stage.append(labelLayer);
const geo=window.EV_GEOGRAPHY||{},labels=(geo.districts||[]).map(([name,lon,lat])=>({name,p:EV_MAP.project(meta,lon,lat),regional:false}));
const regionalLabels=(geo.cities||[]).filter(([name,lon,lat])=>lon>111&&lon<117&&lat>20&&lat<26).map(([name,lon,lat,rank])=>({name,p:EV_MAP.project(meta,lon,lat),regional:true,rank:name==='Shenzhen'?-1:rank})).sort((a,b)=>a.rank-b.rank);labels.push(...regionalLabels);
for(const l of labels){l.el=document.createElement('span');l.el.textContent=l.name;labelLayer.append(l.el)}
let labelPanels=[],labelPanelTime=-Infinity;
function placeLabels(){const used=[],broad=dist>=1120,now=performance.now();if(now-labelPanelTime>250){labelPanelTime=now;labelPanels=[];const stageBox=canvas.getBoundingClientRect();
 for(const el of stage.querySelectorAll('.workspace-head,.side-panel,.map-legend,.map-toolbar,.map3d-controls')){if(el.hidden||!el.getClientRects().length)continue;const r=el.getBoundingClientRect();labelPanels.push([r.left-stageBox.left,r.top-stageBox.top,r.right-stageBox.left,r.bottom-stageBox.top])}}
 for(const l of labels){const inside=l.p[0]>=0&&l.p[0]<=W&&l.p[1]>=0&&l.p[1]<=H,p=screen(C,l.regional&&!inside?[l.p[0]-W/2,.2,l.p[1]-H/2]:world(...l.p,1),sw,sh),eligible=l.regional?(broad||!inside&&dist>650):!broad;
  let pos=null;if(eligible&&p&&p[2]<1){const half=Math.max(26,l.name.length*3.8),offsets=l.regional?[[0,0],[0,-24],[0,-38],[0,26],[30,-14],[-30,-14],[0,-52],[0,48],[55,-22],[-55,-22],[65,18],[-65,18]]:[[0,0],[0,-17],[0,18],[24,-15],[-24,-15]];let best=null;
   for(const [dx,dy] of offsets){const x=p[0]+dx,y=p[1]+dy,box=[x-half,y-9,x+half,y+9];if(box[0]<8||box[2]>sw-8||box[1]<10||box[3]>sh-10)continue;
    const overlaps=b=>box[0]<b[2]+4&&box[2]>b[0]-4&&box[1]<b[3]+4&&box[3]>b[1]-4;
    if(used.some(overlaps)||labelPanels.some(overlaps))continue;
    const collisions=hits.reduce((n,h)=>n+Number(overlaps([h.x-h.radius*.6,h.y-h.radius*.6,h.x+h.radius*.6,h.y+h.radius*.6])),0),score=collisions*30+Math.hypot(dx,dy)*.24;if(!best||score<best.score)best={pos:[x,y],box,score};if(!collisions)break
   }if(best){pos=best.pos;used.push(best.box)}}
  l.el.hidden=!pos;if(pos){if(l.regional&&overviewMode&&overviewCtx&&Math.hypot(pos[0]-p[0],pos[1]-p[1])>20){const g=overviewCtx,dx=pos[0]-p[0],dy=pos[1]-p[1],len=Math.hypot(dx,dy);g.save();g.strokeStyle=palette==='day'?'rgba(36,67,74,.66)':'rgba(224,241,239,.55)';g.lineWidth=1;g.beginPath();g.moveTo(p[0],p[1]);g.lineTo(pos[0]-dx/len*12,pos[1]-dy/len*12);g.stroke();g.restore()}l.el.style.transform='translate('+pos[0]+'px,'+pos[1]+'px) translate(-50%,-50%)';l.el.style.fontSize=l.regional?'13px':'14px';l.el.style.letterSpacing=l.regional?'.025em':'';l.el.style.color=l.regional&&palette==='day'?'#24434a':'#f2f8f6';l.el.style.textShadow=l.regional&&palette==='day'?'0 1px 2px #eaf3ea, 0 0 4px #f1f6ef, 0 0 4px #f1f6ef':'0 1px 3px #14262b, 0 0 4px #14262b'}
 }
}
function schedule(){dirty=true;if(active&&!frame)frame=requestAnimationFrame(draw)}
function bind(buffer){gl.bindBuffer(gl.ARRAY_BUFFER,buffer);for(let [a,s,v] of attrs){gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,s,gl.FLOAT,false,32,v)}}
// At street zoom draw the SAME vector road network used by road hit testing,
 // rather than relying on pixelated overview roads. Rebuild only for changed camera
 // cells, palette, or zoom tier; pan and animate using the cached GPU buffer.
 const tileData=window.EV_ROAD_TILES,tilesValid=tileData?.version===1&&tileData.width===W&&tileData.height===H&&JSON.stringify(tileData.extent_m)===JSON.stringify(meta.extent_m)&&JSON.stringify(tileData.counts)===JSON.stringify(window.EV_ROADS?.counts);
 const tileCache=new Map(),rawCache=new Map(),TILE=16,MAX_CACHE_BYTES=40*1024*1024;let tileBytes=0;const tileKeys=new Set([...Object.keys(tilesValid?tileData.tiles:{}),...gradeCells.keys()]);
 function rawTile(key){if(rawCache.has(key)){const v=rawCache.get(key);rawCache.delete(key);rawCache.set(key,v);return v}const v=(tilesValid?tileData.tiles[key]:null)?.map(s=>new Uint16Array(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer))||[];rawCache.set(key,v);while(rawCache.size>180)rawCache.delete(rawCache.keys().next().value);return v}
 function upload(data){if(!data.length)return null;const buffer=gl.createBuffer(),v=new Float32Array(data);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,v,gl.STATIC_DRAW);return {buffer,count:v.length/8,bytes:v.byteLength}}
 function buildTile(key,style){
  const day=style==='day',lines=[],local=rawTile(key),q=tileData?.q||8;mesh=[];
  for(let kind=0;kind<local.length;kind++){const a=local[kind];for(let i=0;i<a.length;i+=4){const x=a[i]/q,z=a[i+1]/q,X=a[i+2]/q,Z=a[i+3]/q;if(gradeRoadKeys.has(roadKey(x,z,X,Z)))continue;
   if(kind<2){const width=(kind===0?6.4:4.2)*scale/3,colour=day?(kind===0?[.74,.78,.77]:[.79,.83,.81]):(kind===0?[.32,.42,.43]:[.36,.46,.45]);ribbon([[x,z],[X,Z]],width,colour,.035)}
   else{const col=day?[.83,.87,.85]:[.39,.49,.49];ribbon([[x,z],[X,Z]],2.4*scale/3,col,.035)}
  }}
  const groundVertices=mesh.length/8,grades=gradeCells.get(key)||[];for(const rec of grades){const [id,x,z,X,Z,level,a,b,kind]=rec,dx=X-x,dz=Z-z,len=Math.hypot(dx,dz);if(!len)continue;const width=(kind===2?6.4:kind===1?4.2:2.6)*scale/3,nx=-dz/len*width,nz=dx/len*width,n=Math.max(2,Math.ceil(len/.7)),top=day?[.65,.70,.70]:[.25,.34,.38],side=day?[.36,.44,.45]:[.12,.20,.24];
   for(let j=0;j<n;j++){const f=j/n,g=(j+1)/n,ax=x+dx*f,az=z+dz*f,bx=x+dx*g,bz=z+dz*g;
    if(level<0){if(Math.floor(f*len*4)%2===0)ribbon([[ax,az],[bx,bz]],width*.25,day?[.45,.48,.53]:[.52,.61,.68],.055);continue}
    const A=onRoad(rec,ax+nx,az+nz,.035),B=onRoad(rec,bx+nx,bz+nz,.035),C=onRoad(rec,bx-nx,bz-nz,.035),D=onRoad(rec,ax-nx,az-nz,.035);quad(A,B,C,D,top);const low=p=>[p[0],p[1]-.065,p[2]];quad(low(A),low(B),B,A,side);quad(low(D),D,C,low(C),side);
   }}
  const line=upload(lines),surface=upload(mesh),bytes=(line?.bytes||0)+(surface?.bytes||0);tileBuilds++;tileBytes+=bytes;return {line,surface,bytes,grades,gradeVertices:mesh.length/8-groundVertices}
 }
 function tileInView(i,j){const key=i+','+j,b=tileData?.bounds?.[key],q=tileData?.q||8;let x=i*TILE,z=j*TILE,X=x+TILE,Z=z+TILE;if(b){x=Math.min(x,b[0]/q);z=Math.min(z,b[1]/q);X=Math.max(X,b[2]/q);Z=Math.max(Z,b[3]/q)}
 for(const e of gradeCells.get(key)||[]){x=Math.min(x,e[1],e[3]);z=Math.min(z,e[2],e[4]);X=Math.max(X,e[1],e[3]);Z=Math.max(Z,e[2],e[4])}
 let ymin=Infinity,ymax=-Infinity;for(const a of [x,(x+X)/2,X])for(const b of [z,(z+Z)/2,Z]){const h=elev(a,b);ymin=Math.min(ymin,h);ymax=Math.max(ymax,h)}
 return inFrustum(C,x-W/2,z-H/2,X-W/2,Z-H/2,ymin-1,ymax+3,.18)
}
 function drawRoadTiles(interacting){
  visibleGrade=[];gradeCount=0;visibleTiles=0;tileQueue=0;if(dist>105)return false;
  const range=Math.ceil((dist*Math.max(1.2,sw/sh)+Math.max(4,tileData?.max_half_span||0))/TILE)+1,ix=Math.floor(cx/TILE),iz=Math.floor(cz/TILE),wanted=[];
  for(let i=ix-range;i<=ix+range;i++)for(let j=iz-range;j<=iz+range;j++){const k=i+','+j;if(tileKeys.has(k)&&tileInView(i,j))wanted.push([k,(i+.5-cx/TILE)**2+(j+.5-cz/TILE)**2])}
  wanted.sort((a,b)=>a[1]-b[1]);const keys=wanted.slice(0,96).map(v=>v[0]),used=new Set(keys.map(k=>palette+'/'+k));let built=0;const start=performance.now();
  for(const k of keys){const cacheKey=palette+'/'+k;let item=tileCache.get(cacheKey);if(!item){
   if(built>=(interacting?1:3)||built&&performance.now()-start>4){tileQueue++;continue}
   item=buildTile(k,palette);tileCache.set(cacheKey,item);built++;
  }else{tileCache.delete(cacheKey);tileCache.set(cacheKey,item)}
   if(item.line){bind(item.line.buffer);gl.drawArrays(gl.LINES,0,item.line.count)}
   if(item.surface){bind(item.surface.buffer);gl.drawArrays(gl.TRIANGLES,0,item.surface.count);gradeCount+=item.gradeVertices}
   visibleGrade.push(...item.grades.filter(e=>e[5]>0));visibleTiles++;
  }
  for(const [k,v] of tileCache){if(tileBytes<=MAX_CACHE_BYTES&&tileCache.size<=140)break;if(used.has(k))continue;for(const b of [v.line,v.surface])if(b)gl.deleteBuffer(b.buffer);tileBytes-=v.bytes;tileCache.delete(k)}
  return tileQueue>0;
 }
 function snapTiled(x,z,tolerance,all=false){if(!tilesValid)return null;const tol=Math.min(Math.max(tolerance,30*W/(meta.extent_m[2]-meta.extent_m[0])),150*W/(meta.extent_m[2]-meta.extent_m[0])),r=tol+(tileData.max_half_span||0),q=tileData.q;let best=null,d2=tol*tol;
  for(let i=Math.floor((x-r)/TILE);i<=Math.floor((x+r)/TILE);i++)for(let j=Math.floor((z-r)/TILE);j<=Math.floor((z+r)/TILE);j++){const arrays=rawTile(i+','+j);for(let k=0;k<arrays.length;k++){if(!all&&dist>105&&k===2)continue;const a=arrays[k];for(let t=0;t<a.length;t+=4){const A=a[t]/q,B=a[t+1]/q,dx=a[t+2]/q-A,dz=a[t+3]/q-B,f=clamp(((x-A)*dx+(z-B)*dz)/(dx*dx+dz*dz||1),0,1),X=A+dx*f,Z=B+dz*f,d=(X-x)**2+(Z-z)**2;if(d<=d2){d2=d;best={point:[X,Z],angle:Math.atan2(dz,dx),kind:k}}}}}return best
 }
function ribbon(pts,width,colour,lift,rec=null){for(let i=1;i<pts.length;i++){let a=pts[i-1],b=pts[i],dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz);if(!len)continue;let nx=-dz/len*width,nz=dx/len*width,steps=Math.max(rec?4:1,Math.ceil(len/(rec?.[5]>0?.35:2)));for(let j=0;j<steps;j++){let f=j/steps,g=(j+1)/steps,x=a[0]+dx*f,z=a[1]+dz*f,X=a[0]+dx*g,Z=a[1]+dz*g;quad(onRoad(rec,x+nx,z+nz,lift),onRoad(rec,X+nx,Z+nz,lift),onRoad(rec,X-nx,Z-nz,lift),onRoad(rec,x-nx,z-nz,lift),colour)}}}
function routeArrows(pts,width,lift){
 const total=pts.slice(1).reduce((s,p,i)=>s+Math.hypot(p[0]-pts[i][0],p[1]-pts[i][1]),0),spacing=Math.max(width*17,total/150);let next=spacing/2,travel=0;
 for(let i=1;i<pts.length;i++){const a=pts[i-1],b=pts[i],dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz);if(!len)continue;const ux=dx/len,uz=dz/len;
 while(next<=travel+len&&next<total-width*5){const x=a[0]+ux*(next-travel),z=a[1]+uz*(next-travel),p=[x,z],q=[x-ux*width*1.8-uz*width*.48,z-uz*width*1.8+ux*width*.48],r=[x-ux*width*1.8+uz*width*.48,z-uz*width*1.8-ux*width*.48];const rec=routeEdge(i-1);if(!(rec?.[5]<0))ribbon([q,p,r],width*.16,[1,1,1],lift,rec);next+=spacing}travel+=len}
}
function dashed(a,b,unit,colour=[.73,.88,.95]){if(!a||!b)return;let dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz),step=Math.max(.3,unit*.8);for(let i=0;i<len;i+=step*2){let j=Math.min(len,i+step);ribbon([[a[0]+dx*i/len,a[1]+dz*i/len],[a[0]+dx*j/len,a[1]+dz*j/len]],unit*.10,colour,Math.max(.35,unit*.36))}}
// Original closed-door sports EV: raised fenders, tapered bodywork, glass cabin,
// low-profile tyres and alloy wheels. The icon is projected in 3D, then composited
// above the map so the route ribbon, terrain and zone clusters never hide the car.
const CAR_LENGTH=4.5,CAR_WIDTH=1.94,ROAD_WIDTH=[12.8,8.4,4.8],metre=scale/3;
let carPose=null,carMode='none',carDetails=null,roadCacheKey='',roadCache=null;
const sportsFaces=[];
function sportsFace(v,c,inside,edge=false){
 const mid=mul(v.reduce((a,b)=>add(a,b),[0,0,0]),1/v.length);
 let n=norm(cross(sub(v[1],v[0]),sub(v[2],v[0])));
 if(dot(n,sub(mid,inside))<0)n=mul(n,-1);
 const light=clamp(.78+.34*dot(n,norm([.45,1,-.6])),.48,1.14);
 sportsFaces.push({v,n,mid,c:shade(c,light),edge});
}
const paint=[.36,.78,.15],bright=[.57,.92,.22],lower=[.16,.42,.12],glass=[.12,.24,.29],glassTop=[.19,.34,.38],rubber=[.055,.075,.085],alloy=[.61,.71,.74];
function shell(rings,cols,inside){
 for(let i=0;i<rings.length-1;i++)for(let k=0;k<rings[i].length;k++){
  const j=(k+1)%rings[i].length;
  sportsFace([rings[i][k],rings[i+1][k],rings[i+1][j],rings[i][j]],cols[k%cols.length],inside,true);
 }
 sportsFace(rings[0],cols[0],inside,true);sportsFace(rings.at(-1),cols[0],inside,true);
}
const bodyRing=(x,w,bot,top)=>[[x,bot,-w*.78],[x,bot,w*.78],[x,bot+.14,w],[x,top-.10,w],[x,top,w*.72],[x,top,-w*.72],[x,top-.10,-w],[x,bot+.14,-w]];
shell([bodyRing(-2.26,.75,.20,.69),bodyRing(-1.64,.96,.20,.83),bodyRing(-.72,.89,.19,.73),bodyRing(.72,.90,.17,.64),bodyRing(1.63,.95,.18,.63),bodyRing(2.24,.75,.18,.42)],[lower,lower,paint,bright,paint,bright,paint,lower],[0,.43,0]);
const cabinRing=(x,w0,w1,lo,hi)=>[[x,lo,-w0],[x,lo,w0],[x,hi,w1],[x,hi,-w1]];
shell([cabinRing(-1.52,.64,.48,.72,.75),cabinRing(-.75,.72,.53,.72,1.23),cabinRing(.35,.65,.48,.67,1.24),cabinRing(1.06,.59,.43,.63,.68)],[lower,glass,paint,glass],[0,.83,0]);
// Windshield and rear glass use the real sloped cabin roof; a narrow roof is green.
sportsFace([[-.75,1.235,-.53],[.35,1.245,-.48],[.35,1.245,.48],[-.75,1.235,.53]],paint,[0,.9,0],true);
sportsFace([[.35,1.25,-.48],[1.065,.685,-.43],[1.065,.685,.43],[.35,1.25,.48]],glassTop,[0,.8,0],true);
sportsFace([[-1.525,.755,-.48],[-.75,1.24,-.53],[-.75,1.24,.53],[-1.525,.755,.48]],glass,[0,.8,0],true);
// Separate black lower splitter, grille, front/rear light strips and side sill.
for(const side of [-1,1]){
 sportsFace([[1.71,.61,side*.69],[2.23,.44,side*.54],[2.23,.40,side*.71],[1.79,.55,side*.84]],[.91,1,1],[0,.35,0]);
 sportsFace([[-2.27,.62,side*.31],[-2.27,.62,side*.70],[-2.27,.54,side*.73],[-2.27,.54,side*.31]],[1,.20,.17],[0,.45,0]);
 sportsFace([[-1.03,.25,side*.87],[1.02,.25,side*.89],[1.02,.34,side*.90],[-1.03,.34,side*.88]],rubber,[0,.35,0]);
}
sportsFace([[2.245,.23,-.49],[2.245,.23,.49],[2.245,.36,.47],[2.245,.36,-.47]],rubber,[0,.3,0]);
sportsFace([[2.27,.18,-.74],[2.27,.18,.74],[2.27,.24,.74],[2.27,.24,-.74]],lower,[0,.28,0]);
for(const x of [-1.42,1.42])for(const side of [-1,1]){
 const N=16,cy=.32,inner=side*.72,outer=side*.98;
 const circ=(z,r,k)=>[x+r*Math.cos(k*2*Math.PI/N),cy+r*Math.sin(k*2*Math.PI/N),z];
 const I=[x,cy,side*.84];
 for(let k=0;k<N;k++){
  const j=(k+1)%N;
  sportsFace([circ(inner,.34,k),circ(inner,.34,j),circ(outer,.34,j),circ(outer,.34,k)],rubber,I);
  sportsFace([circ(outer,.34,k),circ(outer,.34,j),circ(outer+.004*side,.245,j),circ(outer+.004*side,.245,k)],rubber,I);
  sportsFace([circ(outer+.006*side,.245,k),circ(outer+.006*side,.245,j),circ(outer+.006*side,.195,j),circ(outer+.006*side,.195,k)],alloy,I);
  sportsFace([circ(outer+.008*side,.195,k),circ(outer+.008*side,.195,j),[x,cy,outer+.008*side]],k%3===0?alloy:rubber,I);
 }
}
function selectedRoad(p){
 const key=p.join(',')+'|'+o.pointEdge;if(key!==roadCacheKey){roadCacheKey=key;roadCache=o.pointRoad||null;const rec=gradeEdges.get(o.pointEdge);if(rec)roadCache={angle:Math.atan2(rec[4]-rec[2],rec[3]-rec[1]),kind:2-rec[8]};else if(!roadCache){const hit=snapTiled(...p,metre*4,true);if(hit)roadCache=hit}}
 return roadCache
}
function drawVehicle(now){
 carPose=null;carDetails=null;if(!o.point||cb.mode()!=='driver'){carMode='none';return}
 let p=EV_MAP.project(meta,...o.point),road=selectedRoad(p),heading=road?.angle??null,kind=road?.kind??2,rec=gradeEdges.get(o.pointEdge);
 if(o.route?.ok){const t=animatedPoint(now);if(t){p=t[0];heading=t[1];rec=t[2];if(rec)kind=2-rec[8]}}
 const [x,z]=p,angle=heading??0,dx=Math.cos(angle),dz=Math.sin(angle),sample=CAR_LENGTH*metre*.45,base=onRoad(rec,x,z,.037),
 front=onRoad(rec,x+dx*sample,z+dz*sample,.037),back=onRoad(rec,x-dx*sample,z-dz*sample,.037),
 forward=norm(sub(front,back)),right=norm(cross(forward,[0,1,0])),up=norm(cross(right,forward)),centre=screen(C,base,sw,sh);
 if(!centre||centre[2]>=1||centre[0]<-56||centre[0]>sw+56||centre[1]<-56||centre[1]>sh+56){carMode='none';return}
 // Bounded visual size, not literal metres: always recognizable at a city view,
 // gently grows when zooming in, never becomes a giant map object.
 const iconSize=clamp(46-5.6*Math.log2(Math.max(3.2,dist)/3.2),30,46);
 const toWorld=v=>add(mul(forward,v[0]),add(mul(up,v[1]),mul(right,v[2])));
 const project=v=>{const d=toWorld(v);return [dot(C.r,d),-dot(C.u,d),dot(C.f,d)]};
 const ext=sportsFaces.flatMap(f=>f.v).map(project),xs=ext.map(p=>p[0]),ys=ext.map(p=>p[1]);
 const size=iconSize/Math.max(Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys),.1);
 carMode='model';carPose={centre,project,toWorld,size,iconSize};
 carDetails={mode:'model',style:'sports-ev',heading,roadKind:kind,roadWidthMetres:ROAD_WIDTH[kind]||ROAD_WIDTH[2],modelLengthMetres:CAR_LENGTH,modelWidthMetres:CAR_WIDTH,screenLength:iconSize,position:p,grade:rec?.[5]||0,forward,roadHeight:base[1]};
}
function drawCarIcon(){
 if(!carPose||!overviewCtx)return;
 const g=overviewCtx,{centre:[x,y],project,toWorld,size}=carPose;
 const pp=v=>{const a=project(v);return [x+a[0]*size,y+a[1]*size]};
 const poly=(v)=>{g.beginPath();for(let i=0;i<v.length;i++){const p=pp(v[i]);if(i)g.lineTo(...p);else g.moveTo(...p)}g.closePath()};
 g.save();g.lineJoin='round';g.lineCap='round';
 const shadow=Array.from({length:24},(_,i)=>{const a=i*Math.PI/12;return [Math.cos(a)*2.35,0,Math.sin(a)*1.16]});
 poly(shadow);g.fillStyle='rgba(11,28,23,.46)';g.shadowColor='rgba(10,27,20,.36)';g.shadowBlur=3;g.fill();g.shadowBlur=0;
 const visible=sportsFaces.filter(f=>dot(C.f,toWorld(f.n))<-.001).sort((a,b)=>project(b.mid)[2]-project(a.mid)[2]);
 for(const f of visible){poly(f.v);const color=f.c.map(v=>Math.round(v*255)).join(',');g.fillStyle='rgb('+color+')';g.fill();g.strokeStyle=g.fillStyle;g.lineWidth=.45;g.stroke();if(f.edge){g.strokeStyle='rgba(17,47,26,.23)';g.lineWidth=.43;g.stroke()}}
 g.restore();
}
function clearOverlay(){const ctx=overviewCtx;if(!ctx)return;const pixel=Math.min(1.5,devicePixelRatio||1),w=Math.round(sw*pixel),h=Math.round(sh*pixel);if(overviewCanvas.width!==w||overviewCanvas.height!==h){overviewCanvas.width=w;overviewCanvas.height=h}ctx.setTransform(pixel,0,0,pixel,0,0);ctx.clearRect(0,0,sw,sh)}
function animatedPoint(now){let pts=o.route?.points;if(!pts?.length)return null;if(!anim){let i=arrived?pts.length-2:0,j=i+1,a=pts[i],b=pts[j]||a;return [arrived?pts.at(-1):pts[0],Math.atan2(b[1]-a[1],b[0]-a[0]),routeEdge(i)]};let d=clamp((now-anim.start)/anim.duration,0,1)*anim.total,i=1;while(i<anim.lengths.length-1&&anim.lengths[i]<d)i++;let a=pts[i-1],b=pts[i],t=clamp((d-anim.lengths[i-1])/(anim.lengths[i]-anim.lengths[i-1]||1),0,1);if(d>=anim.total){arrived=true;anim=null;cb.animation?.(false)}return [[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t],Math.atan2(b[1]-a[1],b[0]-a[0]),routeEdge(i-1)]}
function draw(now){frame=0;if(!active)return;dirty=false;drawCount++;const drawStart=performance.now();if(lastPaint&&now-lastPaint<250){frameMS.push(now-lastPaint);if(frameMS.length>120)frameMS.shift()}lastPaint=now;let step=lastFrame?clamp(now-lastFrame,8,45):16;lastFrame=now;let ease=1-Math.exp(-step/45);dist+=(goalDist-dist)*ease;cx+=(goalX-cx)*ease;cz+=(goalZ-cz)*ease;let moving=Math.abs(goalDist-dist)>.08||Math.hypot(goalX-cx,goalZ-cz)>.08;if(!moving){dist=goalDist;cx=goalX;cz=goalZ}if(layoutDirty){let rect=canvas.getBoundingClientRect();sw=Math.max(1,rect.width);sh=Math.max(1,rect.height);layoutDirty=false}const interacting=moving||!!drag||!!anim;const recent=frameMS.slice(-10);if(interacting&&recent.length>=6&&drawCount%12===0){const avg=recent.reduce((a,b)=>a+b,0)/recent.length;if(avg>36)quality=Math.max(.65,quality-.035);else if(avg<19)quality=Math.min(1,quality+.015)}const wanted=interacting?Math.min(1,devicePixelRatio||1)*quality:Math.min(1.35,devicePixelRatio||1);let dpr=Math.max(.65,Math.round(wanted*10)/10),w=Math.round(sw*dpr),h=Math.round(sh*dpr);resolution=dpr;if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}C=camera(world(cx,cz),dist,yaw,pitch,sw/sh);regionalBlend=contextTextures[palette]?overviewDetail(dist):1;if(attributionEl){const credit='© OpenStreetMap contributors · Natural Earth · Shenzhen historical replay';if(attributionEl.textContent!==credit)attributionEl.textContent=credit}gl.viewport(0,0,w,h);gl.enable(gl.DEPTH_TEST);gl.clearColor(...(palette==='day'?[.3255,.5804,.6588,1]:[.0745,.1725,.251,1]));gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.uniformMatrix4fv(mat,false,C.mvp);gl.activeTexture(gl.TEXTURE0);gl.uniform1f(textured,1);gl.uniform1f(terrainPass,0);if(contextTextures[palette]){gl.bindTexture(gl.TEXTURE_2D,contextTextures[palette]);bind(rb);gl.drawArrays(gl.TRIANGLES,0,6)}
 if(regionalBlend>.004){gl.bindTexture(gl.TEXTURE_2D,textures[palette]);bind(tb);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);if(contextTextures[palette]){gl.uniform1f(terrainPass,1);gl.uniform1f(terrainOpacity,regionalBlend);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)}drawTerrain();gl.disable(gl.BLEND);gl.uniform1f(terrainPass,0)}else terrainDrawTriangles=0;
 gl.uniform1f(textured,0);const pendingTiles=drawRoadTiles(moving||!!drag);bind(bb);gl.drawArrays(gl.TRIANGLES,0,buildingCount);
// Rebuild static scene geometry only when the metric, selection, route, or zoom bucket changes.
const bucket=Math.pow(1.18,Math.round(Math.log(Math.max(12,dist))/Math.log(1.18))),unit=clamp(bucket*.014,.27,3.2);
 const previousOverview=overviewMode;overviewMode=overviewMode?dist>138:dist>162;if(previousOverview!==overviewMode)markerKey='';
 overviewCanvas.hidden=!overviewMode;overviewGroups=0;clusteredZones=0;visibleModels=0;

const mk=[bucket,Math.floor(cx/24),Math.floor(cz/24),o.metric,o.selected,o.compared,hovered,nearHover,bars,cb.mode(),markerRevision].join('|');
if(!overviewMode&&markerKey!==mk){markerKey=mk;mesh=[];markerSizes=[];
 for(let i=0;i<points.length;i++){let [x,z]=points[i],val=o.values[i];if(!Number.isFinite(val)||Math.abs(x-cx)>dist*2+48||Math.abs(z-cz)>dist*2+48){markerSizes.push(null);continue}
  let size=unit*(.72+.68*Math.sqrt(zones[i].ports/maxPorts)),chosen=i===o.selected||i===o.compared||i===hovered||i===nearHover;if(chosen)size*=1.28;
  let c=rgb(EV_MAP.markerColour(val,o.metric,o.domain)),base=world(x,z),height=size*2.05;if(bars&&cb.mode()==='operator')height=unit*(.4+6*clamp((val-o.domain[0])/(o.domain[1]-o.domain[0]||1),0,1));
  // Sculpted charger: dark plinth, coloured shell, contrasting inset face, screen and top cap.
  box(add(base,[0,size*.10,0]),[size*1.5,size*.20,size*1.15],[.075,.11,.13]);
  box(add(base,[0,size*.20+height/2,0]),[size*.82,height,size*.67],c);
  box(add(base,[0,size*.20+height+size*.06,0]),[size*.91,size*.12,size*.75],shade(c,1.22));
  box(add(base,[0,size*.20+height*.68,size*.35]),[size*.58,size*.58,size*.10],[.05,.12,.15]);
  box(add(base,[0,size*.20+height*.72,size*.41]),[size*.37,size*.27,size*.03],[.87,.98,.95]);
  box(add(base,[size*.53,size*.2+height*.43,0]),[size*.11,height*.60,size*.12],[.1,.14,.16]);
  if(chosen)ring(x,z,size*1.15,size*.22,size*.18,[.12,1,.82]);
  markerSizes.push([size,height]);
 }
 markerCount=mesh.length/8;gl.bindBuffer(gl.ARRAY_BUFFER,sb);if(mesh.length)gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh),gl.DYNAMIC_DRAW);
}
const routeBucket=Math.pow(1.18,Math.round(Math.log(Math.max(3.2,dist))/Math.log(1.18))),rk=[routeBucket,o.route?.ok,o.route?.routeUncertain,o.route?.loading,cb.mode()].join('|');
if(routeKey!==rk||routeRef!==o.route){routeKey=rk;mesh=[];if(cb.mode()==='driver'&&o.route?.ok&&o.route.points.length>1){const width=clamp(routeBucket*.0035,.018,5);
 const pts=o.route.points,core=o.route.routeUncertain?[.95,.55,.10]:[.03,.52,.98];
 for(let i=0;i<pts.length-1;i++){const rec=routeEdge(i),a=pts[i],b=pts[i+1];
  if(rec?.[5]<0){const len=Math.hypot(b[0]-a[0],b[1]-a[1]),n=Math.max(1,Math.ceil(len/Math.max(.25,width*4)));for(let k=0;k<n;k++){const f=k/n,t=Math.min(1,(k+.62)/n),p=[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f],q=[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];ribbon([p,q],width,[.95,.99,1],.075);ribbon([p,q],width*.66,core,.095)}}
  else{ribbon([a,b],width,[.95,.99,1],Math.max(.038,width*.15),rec);ribbon([a,b],width*.66,core,Math.max(.042,width*.18),rec)}
 }routeArrows(pts,width,Math.max(.047,width*.22));dashed(o.route.points.at(-1),o.route.destination,width*2);}else if(cb.mode()==='driver'&&o.route&&!o.route.loading&&o.route.origin&&o.route.destination){dashed(o.route.origin,o.route.destination,clamp(bucket*.008,.25,8),[.58,.67,.72])}
 routeCount=mesh.length/8;gl.bindBuffer(gl.ARRAY_BUFFER,routeBuffer);if(mesh.length)gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh),gl.DYNAMIC_DRAW);
}
if(routeCount){bind(routeBuffer);gl.drawArrays(gl.TRIANGLES,0,routeCount)}if(!overviewMode&&markerCount){bind(sb);gl.drawArrays(gl.TRIANGLES,0,markerCount);visibleModels=markerSizes.filter(Boolean).length}
drawVehicle(now)
hits=[];if(overviewMode)drawOverview();else for(let i=0;i<points.length;i++){let m=markerSizes[i];if(!m)continue;let q=screen(C,world(...points[i],m[1]*.65),sw,sh),top=screen(C,world(...points[i],m[1]+m[0]*.2),sw,sh),bottom=screen(C,world(...points[i],0),sw,sh);if(q&&q[2]<1&&q[0]>-40&&q[0]<sw+40&&q[1]>-40&&q[1]<sh+40)hits.push({i,x:q[0],y:q[1],depth:q[2],top,bottom,radius:top&&bottom?clamp(Math.hypot(top[0]-bottom[0],top[1]-bottom[1])*.30,10,24):14})}
if(carPose){overviewCanvas.hidden=false;if(!overviewMode)clearOverlay();drawCarIcon()}else if(!overviewMode)overviewCanvas.hidden=true;placeLabels();cpuMS.push(performance.now()-drawStart);if(cpuMS.length>120)cpuMS.shift();if(anim||moving||pendingTiles)schedule();}

function drawOverview(){
 const ctx=overviewCtx;if(!ctx)return;const pixel=Math.min(1.5,devicePixelRatio||1),w=Math.round(sw*pixel),h=Math.round(sh*pixel);if(overviewCanvas.width!==w||overviewCanvas.height!==h){overviewCanvas.width=w;overviewCanvas.height=h}ctx.setTransform(pixel,0,0,pixel,0,0);ctx.clearRect(0,0,sw,sh);
 const cells=new Map(),bin=dist>650?42:32;for(let i=0;i<points.length;i++){const val=o.values[i];if(!Number.isFinite(val))continue;const p=screen(C,world(...points[i],.1),sw,sh);if(!p||p[2]>=1||p[0]<-25||p[0]>sw+25||p[1]<-25||p[1]>sh+25)continue;const selected=i===o.selected||i===o.compared||i===nearHover;let col=Math.round(p[0]/bin),row=Math.round((p[1]-(col%2)*bin/2)/bin),key=selected?'selected:'+i:col+','+row,g=cells.get(key);if(!g){g={ids:[],x:0,y:0,z:0,wx:0,wz:0,ports:0,value:0,selected};cells.set(key,g)}const weight=Math.max(1,zones[i].ports);g.ids.push(i);g.x+=p[0];g.y+=p[1];g.z+=p[2];g.wx+=points[i][0];g.wz+=points[i][1];g.value+=val*weight;g.ports+=weight}
 const groups=[...cells.values()].sort((a,b)=>Number(a.selected)-Number(b.selected));overviewGroups=groups.length;clusteredZones=groups.reduce((n,g)=>n+g.ids.length,0);
 for(const g of groups){const n=g.ids.length,x=g.x/n,y=g.y/n,r=n>1?Math.min(15,8+Math.sqrt(n)*1.05):clamp(3.9+Math.sqrt(g.ports/maxPorts)*3.0,4,7),colour=EV_MAP.markerColour(g.value/g.ports,o.metric,o.domain);
  ctx.beginPath();ctx.arc(x,y,r+2,0,Math.PI*2);ctx.fillStyle=palette==='day'?'rgba(245,250,248,.85)':'rgba(11,27,34,.8)';ctx.fill();
  ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=colour;ctx.fill();ctx.strokeStyle=palette==='day'?'rgba(19,45,55,.65)':'rgba(224,249,250,.8)';ctx.lineWidth=1;ctx.stroke();
  if(g.selected){ctx.beginPath();ctx.arc(x,y,r+4,0,Math.PI*2);ctx.strokeStyle='#18e8c4';ctx.lineWidth=2;ctx.stroke()}
  if(n>1){ctx.font='600 10px Segoe UI,Arial,sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';const c=rgb(colour);ctx.fillStyle=c[0]*.299+c[1]*.587+c[2]*.114>.53?'#10222d':'#fff';ctx.fillText(String(n),x,y+.2)}
  hits.push({i:n===1?g.ids[0]:null,ids:g.ids,world:[g.wx/n,g.wz/n],x,y,depth:g.z/n,radius:r+5})
 }
}
function pick(x,y){const distance=p=>{if(!p.top||!p.bottom)return Math.hypot(p.x-x,p.y-y);let a=p.top,b=p.bottom,dx=b[0]-a[0],dy=b[1]-a[1],t=clamp(((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy||1),0,1);return Math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)};let h=hits.filter(p=>distance(p)<p.radius).sort((a,b)=>distance(a)-distance(b)||a.depth-b.depth);return h[0]??null}
function hitGround(x,y){if(!C)return null;let v=norm(add(add(C.f,mul(C.r,(x/sw*2-1)*C.t*C.aspect)),mul(C.u,(1-y/sh*2)*C.t)));if(v[1]>=-.001)return null;let f=t=>{let p=add(C.eye,mul(v,t));return p[1]-elev(p[0]+W/2,p[2]+H/2)},a=0,b=(C.eye[1]+10)/(-v[1]);if(f(b)>0)return null;for(let i=0;i<30;i++){let m=(a+b)/2;if(f(m)>0)a=m;else b=m}let p=add(C.eye,mul(v,b)),X=p[0]+W/2,Z=p[2]+H/2;return X>=0&&X<=W&&Z>=0&&Z<=H?[X,Z]:null}
function pickDeck(x,y){if(!C||!visibleGrade.length)return null;let best=null;
 for(const e of visibleGrade){const len=Math.hypot(e[3]-e[1],e[4]-e[2]),n=Math.max(2,Math.ceil(len/1.2));for(let i=0;i<n;i++){const f=i/n,g=(i+1)/n,a=[e[1]+(e[3]-e[1])*f,e[2]+(e[4]-e[2])*f],b=[e[1]+(e[3]-e[1])*g,e[2]+(e[4]-e[2])*g],A=screen(C,onRoad(e,...a,.035),sw,sh),B=screen(C,onRoad(e,...b,.035),sw,sh);if(!A||!B)continue;const dx=B[0]-A[0],dy=B[1]-A[1],t=clamp(((x-A[0])*dx+(y-A[1])*dy)/(dx*dx+dy*dy||1),0,1),d=Math.hypot(x-A[0]-t*dx,y-A[1]-t*dy),depth=A[2]+(B[2]-A[2])*t;if(d<5&&(!best||d<best.d-.75||Math.abs(d-best.d)<.75&&depth<best.depth))best={d,depth,edge:e[0],point:[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]}}}
 return best}
function xy(e){let r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]}
canvas.addEventListener('pointerdown',e=>{canvas.setPointerCapture(e.pointerId);drag={p:xy(e),last:xy(e),moved:false,pan:e.shiftKey?!pan:pan};cb.leave()});
canvas.addEventListener('pointermove',e=>{let p=xy(e);if(drag){let dx=p[0]-drag.last[0],dy=p[1]-drag.last[1];if(Math.hypot(p[0]-drag.p[0],p[1]-drag.p[1])>4)drag.moved=true;if(drag.moved){if(drag.pan){let k=dist/sh*.85;goalX=cx=clamp(cx-k*(dx*Math.cos(yaw)+dy*Math.sin(yaw)),-W*.25,W*1.25);goalZ=cz=clamp(cz-k*(-dx*Math.sin(yaw)+dy*Math.cos(yaw)),-H*.25,H*1.25)}else{yaw-=dx*.006;pitch=clamp(pitch+dy*.005,.30,1.49)}schedule()}drag.last=p}else{let h=pick(...p);if(h?.i!=null)cb.hover(e,h.i);else cb.leave()}});
canvas.addEventListener('pointerup',e=>{if(!drag)return;let moved=drag.moved;drag=null;if(moved)return;let p=xy(e),h=pick(...p);if(h){if(h.ids?.length>1){[goalX,goalZ]=h.world;goalDist=Math.max(30,goalDist*.48);schedule();return}if(h.i!=null){cb.zone(h.i);return}}if(cb.mode()!=='driver')return;const deck=pickDeck(...p);if(deck){const r=gradeEdges.get(deck.edge);cb.point(EV_MAP.unproject(meta,...deck.point),deck.edge,{angle:Math.atan2(r[4]-r[2],r[3]-r[1]),kind:2-r[8]});return}let g=hitGround(...p),tiled=g&&snapTiled(...g,dist/sh*7),snap=tiled?EV_MAP.unproject(meta,...tiled.point):(!tilesValid&&g?cb.snap(...g,dist/sh*7,dist<=310):null);if(snap)cb.point(snap,null,tiled);else cb.notice('Choose a mapped road or zoom in to place your EV.')});
canvas.addEventListener('pointercancel',()=>{drag=null});canvas.addEventListener('pointerleave',cb.leave);
canvas.addEventListener('keydown',e=>{if(e.key==='+'||e.key==='='){e.preventDefault();zoomBy(1.25)}else if(e.key==='-'){e.preventDefault();zoomBy(.8)}else if(e.key.startsWith('Arrow')&&e.shiftKey){e.preventDefault();yaw+=(e.key==='ArrowLeft'?.12:e.key==='ArrowRight'?-.12:0);pitch=clamp(pitch+(e.key==='ArrowUp'?.08:e.key==='ArrowDown'?-.08:0),.30,1.49);schedule()}});canvas.addEventListener('wheel',e=>{e.preventDefault();const delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?sh:1);zoomBy(Math.exp(-clamp(delta,-240,240)*.0028),xy(e))},{passive:false});canvas.addEventListener('dblclick',e=>{e.preventDefault();zoomBy(1.4)});canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();cb.failure('Graphics context lost; returning to 2D.')});
function zoomBy(k,anchor){const before=goalDist,next=clamp(before/k,3.2,2600);if(anchor&&C){const a=hitGround(...anchor);if(a){const r=next/before;goalX=clamp(a[0]+(goalX-a[0])*r,-W*.25,W*1.25);goalZ=clamp(a[1]+(goalZ-a[1])*r,-H*.25,H*1.25)}}goalDist=next;schedule()}
function reset(){goalX=W/2;goalZ=H/2;yaw=0;pitch=1.13;let r=stage.getBoundingClientRect();goalDist=Math.max(H,W/Math.max(1,r.width/r.height))*1.03;if(!active){cx=goalX;cz=goalZ;dist=goalDist}schedule()}
function focusZone(i){if(!points[i])return;[goalX,goalZ]=points[i];goalDist=Math.min(goalDist,260);schedule()}
function focusRoute(r){if(!r?.points?.length)return;let pts=[r.origin,...r.points,r.destination].filter(Boolean),xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]),a=Math.min(...xs),b=Math.max(...xs),c=Math.min(...ys),d=Math.max(...ys);goalX=(a+b)/2;goalZ=(c+d)/2;goalDist=clamp(Math.max(b-a,d-c)*2.25,40,2200);schedule()}
function drive(){if(anim){anim=null;cb.animation?.(false);schedule();return}let p=o.route?.points;if(!o.route?.ok||p.length<2){cb.notice('Select a charging zone with a road route first.');return}let lengths=[0];for(let i=1;i<p.length;i++)lengths.push(lengths[i-1]+Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]));arrived=false;anim={start:performance.now(),duration:14000,total:lengths.at(-1),lengths};cb.animation?.(true);schedule()}
const ro=new ResizeObserver(()=>{layoutDirty=true;schedule()});ro.observe(stage);reset();
return {activate(v){if(v&&!active&&attributionEl)previousAttribution=attributionEl.textContent;if(!v&&active&&attributionEl&&previousAttribution!==null)attributionEl.textContent=previousAttribution;active=v;labelLayer.hidden=!v;overviewCanvas.hidden=!v||!overviewMode;if(v){layoutDirty=true;lastFrame=0;lastPaint=0;schedule()}else{if(frame)cancelAnimationFrame(frame);frame=0;anim=null;cb.animation?.(false)}},update(v){o=v;markerRevision++;if(routeRef!==v.route){routeKey='';arrived=false;anim=null;routeRef=v.route;cb.animation?.(false)}schedule()},setPalette(v){palette=v;schedule()},reset,zoomBy,focusZone,focusRoute,hoverZone(i){hovered=i;schedule()},hoverNearby(i){nearHover=i;schedule()},setPan(v){pan=v},setBars(v){bars=v;schedule()},drive,stats:()=>({vertices:vertices.length/8,triangles:indices.length/3,terrainDrawTriangles,regionalBlend,buildings:assets.buildings.length,markers:overviewMode?clusteredZones:visibleModels,overviewMode,overviewGroups,clusteredZones,modelVertices:overviewMode?0:markerCount,tileBuilds,visibleTiles,tileQueue,tileCacheBytes:tileBytes,renderScale:resolution,meanFrameMS:frameMS.length?frameMS.reduce((a,b)=>a+b,0)/frameMS.length:null,meanCpuMS:cpuMS.length?cpuMS.reduce((a,b)=>a+b,0)/cpuMS.length:null,distance:goalDist,renderedDistance:dist,routeVertices:routeCount,gradeSegments:gradeEdges.size,gradeVertices:gradeCount,car:carDetails,drawCount})};
}
window.EV_3D={create,math:{camera,screen,decode,multiply,levelAt}};
})();
