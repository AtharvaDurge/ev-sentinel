/* Native WebGL terrain renderer. All coordinates use the existing map projection. */
(function(){
'use strict';
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)), add=(a,b)=>a.map((v,i)=>v+b[i]), sub=(a,b)=>a.map((v,i)=>v-b[i]), mul=(a,s)=>a.map(v=>v*s), dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0), cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]], norm=a=>mul(a,1/(Math.hypot(...a)||1));
function multiply(a,b){let c=new Float32Array(16);for(let j=0;j<4;j++)for(let i=0;i<4;i++)for(let k=0;k<4;k++)c[j*4+i]+=a[k*4+i]*b[j*4+k];return c}
function camera(target,d,yaw,pitch,aspect){const eye=add(target,[d*Math.sin(yaw)*Math.cos(pitch),d*Math.sin(pitch),d*Math.cos(yaw)*Math.cos(pitch)]),f=norm(sub(target,eye)),r=norm(cross(f,[0,1,0])),u=cross(r,f),t=Math.tan(Math.PI/8),n=.1,far=18000;
const view=[r[0],u[0],-f[0],0,r[1],u[1],-f[1],0,r[2],u[2],-f[2],0,-dot(r,eye),-dot(u,eye),dot(f,eye),1], proj=[1/(aspect*t),0,0,0,0,1/t,0,0,0,0,(far+n)/(n-far),-1,0,0,2*far*n/(n-far),0];return {eye,f,r,u,t,aspect,mvp:multiply(proj,view)}}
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
const gradeEdges=new Map(),gradeCells=new Map(),gradeCell=24,gradeRoadKeys=new Set();
const roadKey=(a,b,c,d)=>{const p=[Math.round(a*8),Math.round(b*8)],q=[Math.round(c*8),Math.round(d*8)];return (p[0]<q[0]||p[0]===q[0]&&p[1]<=q[1]?[...p,...q]:[...q,...p]).join(',')};
if(gradeValid)for(const raw of gd.records){const e=raw.slice();for(let i=1;i<=4;i++)e[i]/=gd.q;
 gradeEdges.set(e[0],e);gradeRoadKeys.add(roadKey(...e.slice(1,5)));
 for(let i=Math.floor(Math.min(e[1],e[3])/gradeCell);i<=Math.floor(Math.max(e[1],e[3])/gradeCell);i++)for(let j=Math.floor(Math.min(e[2],e[4])/gradeCell);j<=Math.floor(Math.max(e[2],e[4])/gradeCell);j++){const k=i+','+j;if(!gradeCells.has(k))gradeCells.set(k,[]);gradeCells.get(k).push(e)}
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
const frag='precision mediump float;uniform sampler2D tex;uniform float textured;varying vec2 v;varying vec3 c;void main(){gl_FragColor=vec4(mix(c,c*texture2D(tex,v).rgb,textured),1.0);}';
function shader(type,s){let sh=gl.createShader(type);gl.shaderSource(sh,s);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));return sh}
let program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vert));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,frag));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));gl.useProgram(program);
const attrs=[['p',3,0],['uv',2,12],['col',3,20]].map(([n,s,o])=>[gl.getAttribLocation(program,n),s,o]),mat=gl.getUniformLocation(program,'m'),textured=gl.getUniformLocation(program,'textured');
const tb=gl.createBuffer(),ib=gl.createBuffer(),db=gl.createBuffer(),bb=gl.createBuffer(),rb=gl.createBuffer(),sb=gl.createBuffer(),routeBuffer=gl.createBuffer(),localBuffer=gl.createBuffer(),localSurfaceBuffer=gl.createBuffer(),gradeBuffer=gl.createBuffer();let localCount=null,localSurfaceCount=0,gradeCount=0,gradeKey='',visibleGrade=[];let vertices=[],indices=[];
for(let j=0;j<grid.rows;j++)for(let i=0;i<grid.cols;i++){let x=i/(grid.cols-1)*W,z=j/(grid.rows-1)*H;vertices.push(...world(x,z),x/W,z/H,1,1,1);if(i<grid.cols-1&&j<grid.rows-1){let a=j*grid.cols+i,b=a+grid.cols;indices.push(a,b,a+1,a+1,b,b+1)}}
gl.bindBuffer(gl.ARRAY_BUFFER,tb);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(vertices),gl.STATIC_DRAW);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(indices),gl.STATIC_DRAW);
const textures={};for(let name of ['day','night']){let t=gl.createTexture();textures[name]=t;gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(name==='day'?[147,172,157,255]:[44,75,74,255]));gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);let im=new Image();im.onload=()=>{gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);schedule()};im.onerror=()=>cb.failure('3D texture unavailable; returning to 2D.');im.src=assets.textures[name]}
// Regional context uses bundled Natural Earth/OSM geometry, not an invented coastline.
const contextTextures={},contextGeo=window.EV_GEOGRAPHY,regional=window.EV_REGION_DETAIL;
const bounds=[-W,-H,2*W,2*H];if(contextGeo&&typeof Path2D!=='undefined'){
 let verts=[];for(const [x,z,u,v] of [[bounds[0],bounds[1],0,0],[bounds[0],bounds[3],0,1],[bounds[2],bounds[1],1,0],[bounds[2],bounds[1],1,0],[bounds[0],bounds[3],0,1],[bounds[2],bounds[3],1,1]])verts.push(x-W/2,-.8,z-H/2,u,v,1,1,1);
 gl.bindBuffer(gl.ARRAY_BUFFER,rb);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(verts),gl.STATIC_DRAW);
 for(const name of ['day','night']){const day=name==='day',c=document.createElement('canvas');c.width=3072;c.height=1600;const ctx=c.getContext('2d');if(!ctx)continue;
  ctx.fillStyle=day?'#5394a4':'#122c3e';ctx.fillRect(0,0,c.width,c.height);ctx.setTransform(c.width/(3*W),0,0,c.height/(3*H),c.width/3,c.height/3);
  const paint=(values,fill,stroke,width=1)=>{if(!values?.length)return;for(const v of values){const path=new Path2D(v);if(fill){ctx.fillStyle=fill;ctx.fill(path,'evenodd')}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke(path)}}};
  paint(contextGeo.region,day?'#9eb8a5':'#304b45');paint(regional?.urban,day?'#a4b7b6':'#3a4a52');paint(regional?.lakes,day?'#5394a4':'#122c3e');paint(regional?.rivers,null,day?'#73a6ae':'#34586a',.9);paint(regional?.roads,null,day?'#d9dfd2':'#536d68',1.0);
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
const labelLayer=document.createElement('div');labelLayer.className='map3d-labels';labelLayer.hidden=true;stage.append(labelLayer);
const geo=window.EV_GEOGRAPHY||{},labels=(geo.districts||[]).map(([name,lon,lat])=>({name,p:EV_MAP.project(meta,lon,lat)}));
for(const l of labels){l.el=document.createElement('span');l.el.textContent=l.name;labelLayer.append(l.el)}
function placeLabels(){let used=[];for(const l of labels){let p=screen(C,world(...l.p,1),sw,sh);let visible=p&&p[2]<1&&p[0]>40&&p[0]<sw-40&&p[1]>25&&p[1]<sh-25&&!used.some(q=>Math.abs(q[0]-p[0])<90&&Math.abs(q[1]-p[1])<23);l.el.hidden=!visible;if(visible){l.el.style.transform='translate('+p[0]+'px,'+p[1]+'px) translate(-50%,-50%)';used.push(p)}}}
function schedule(){dirty=true;if(active&&!frame)frame=requestAnimationFrame(draw)}
function bind(buffer){gl.bindBuffer(gl.ARRAY_BUFFER,buffer);for(let [a,s,v] of attrs){gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,s,gl.FLOAT,false,32,v)}}
// At street zoom draw the SAME vector road network used by road hit testing,
 // rather than relying on pixelated overview roads. Rebuild only for changed camera
 // cells, palette, or zoom tier; pan and animate using the cached GPU buffer.
 let streetCells=null,streetKey='';
 function drawLocalRoads(){
  const d=window.EV_ROADS;
  if(dist>310||!d?.segments?.length)return;
  if(!streetCells){
   streetCells=new Map();const cell=24;
   d.segments.forEach((s,kind)=>{const a=new Uint16Array(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer);
    for(let i=0;i<a.length;i+=4){const seg=[a[i]/d.quantization,a[i+1]/d.quantization,a[i+2]/d.quantization,a[i+3]/d.quantization,kind];const [x,z,X,Z]=seg;
     for(let ix=Math.floor(Math.min(x,X)/cell);ix<=Math.floor(Math.max(x,X)/cell);ix++)for(let iz=Math.floor(Math.min(z,Z)/cell);iz<=Math.floor(Math.max(z,Z)/cell);iz++){const key=ix+','+iz;if(!streetCells.has(key))streetCells.set(key,[]);streetCells.get(key).push(seg)}
    }
   });
  }
  const cell=24,range=Math.ceil(dist*(Math.max(1,sw/sh)+.7)/cell)+1,ix=Math.floor(cx/cell),iz=Math.floor(cz/cell),tier=Math.round(Math.log(Math.max(12,dist))/Math.log(1.25)),key=[ix,iz,range,palette,tier].join('/');
  if(streetKey!==key){
   streetKey=key;const found=new Set(),v=[];mesh=[];
   for(let i=ix-range;i<=ix+range;i++)for(let j=iz-range;j<=iz+range;j++)for(const seg of streetCells.get(i+','+j)||[])found.add(seg);
   const colors=palette==='day'?[[.91,.93,.90],[.83,.87,.85],[.73,.81,.79]]:[[.60,.70,.68],[.49,.61,.59],[.39,.51,.51]];
   // Road surface follows the terrain instead of cutting through a hillside.
   for(const [x,z,X,Z,kind] of found){if(gradeRoadKeys.has(roadKey(x,z,X,Z)))continue;const n=Math.max(1,Math.ceil(Math.hypot(X-x,Z-z)/2.5)),col=colors[kind]||colors[2];
    if(Math.pow(1.25,tier)<=115&&kind<2){const width=Math.max((kind===0?6.4:4.2)*scale/3,Math.min(.27,Math.pow(1.25,tier)*.0018)),surface=palette==='day'?(kind===0?[.74,.78,.77]:[.79,.83,.81]):(kind===0?[.32,.42,.43]:[.36,.46,.45]);ribbon([[x,z],[X,Z]],width,surface,.035);continue}
    for(let j=0;j<n;j++)for(const f of [j/n,(j+1)/n])v.push(...world(x+(X-x)*f,z+(Z-z)*f,.16),0,0,...col);
   }
   localCount=v.length/8;gl.bindBuffer(gl.ARRAY_BUFFER,localBuffer);if(v.length)gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(v),gl.STATIC_DRAW);localSurfaceCount=mesh.length/8;gl.bindBuffer(gl.ARRAY_BUFFER,localSurfaceBuffer);if(mesh.length)gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh),gl.STATIC_DRAW);
  }
  if(localCount){bind(localBuffer);gl.drawArrays(gl.LINES,0,localCount)}if(localSurfaceCount){bind(localSurfaceBuffer);gl.drawArrays(gl.TRIANGLES,0,localSurfaceCount)}
 }

// Draw raised deck strips with side faces; tunnels remain schematic dashed surface guides.
function drawGradeRoads(){
 if(!gradeValid||dist>310){visibleGrade=[];gradeKey='';return}
 const cell=gradeCell,range=Math.ceil(dist*(Math.max(1,sw/sh)+.7)/cell)+1,ix=Math.floor(cx/cell),iz=Math.floor(cz/cell),bucket=Math.round(Math.log(Math.max(12,dist))/Math.log(1.25)),key=[ix,iz,range,palette,bucket].join('/');
 if(gradeKey!==key){gradeKey=key;const found=new Set();for(let i=ix-range;i<=ix+range;i++)for(let j=iz-range;j<=iz+range;j++)for(const e of gradeCells.get(i+','+j)||[])found.add(e);visibleGrade=[...found].filter(e=>e[5]>0);mesh=[];
  for(const rec of found){const [id,x,z,X,Z,level,a,b,kind]=rec,dx=X-x,dz=Z-z,len=Math.hypot(dx,dz);if(!len)continue;
   const width=Math.max((kind===2?6.4:kind===1?4.2:2.6)*scale/3,Math.min(.27,Math.pow(1.25,bucket)*.0018)),nx=-dz/len*width,nz=dx/len*width,n=Math.max(2,Math.ceil(len/.7));
   const day=palette==='day',top=day?[.65,.70,.70]:[.25,.34,.38],side=day?[.36,.44,.45]:[.12,.20,.24];
   for(let j=0;j<n;j++){const f=j/n,g=(j+1)/n,ax=x+dx*f,az=z+dz*f,bx=x+dx*g,bz=z+dz*g;
    if(level<0){if(Math.floor((f*len)*4)%2===0)ribbon([[ax,az],[bx,bz]],width*.25,day?[.45,.48,.53]:[.52,.61,.68],.055);continue}
    const A=onRoad(rec,ax+nx,az+nz,.035),B=onRoad(rec,bx+nx,bz+nz,.035),C=onRoad(rec,bx-nx,bz-nz,.035),D=onRoad(rec,ax-nx,az-nz,.035);
    quad(A,B,C,D,top);const low=p=>[p[0],p[1]-.065,p[2]];quad(low(A),low(B),B,A,side);quad(low(D),D,C,low(C),side);
   }
  }gradeCount=mesh.length/8;gl.bindBuffer(gl.ARRAY_BUFFER,gradeBuffer);if(mesh.length)gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh),gl.STATIC_DRAW)
 }
 if(gradeCount){bind(gradeBuffer);gl.drawArrays(gl.TRIANGLES,0,gradeCount)}
}
function ribbon(pts,width,colour,lift,rec=null){for(let i=1;i<pts.length;i++){let a=pts[i-1],b=pts[i],dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz);if(!len)continue;let nx=-dz/len*width,nz=dx/len*width,steps=Math.max(rec?4:1,Math.ceil(len/(rec?.[5]>0?.35:2)));for(let j=0;j<steps;j++){let f=j/steps,g=(j+1)/steps,x=a[0]+dx*f,z=a[1]+dz*f,X=a[0]+dx*g,Z=a[1]+dz*g;quad(onRoad(rec,x+nx,z+nz,lift),onRoad(rec,X+nx,Z+nz,lift),onRoad(rec,X-nx,Z-nz,lift),onRoad(rec,x-nx,z-nz,lift),colour)}}}
function routeArrows(pts,width,lift){
 const total=pts.slice(1).reduce((s,p,i)=>s+Math.hypot(p[0]-pts[i][0],p[1]-pts[i][1]),0),spacing=Math.max(width*17,total/150);let next=spacing/2,travel=0;
 for(let i=1;i<pts.length;i++){const a=pts[i-1],b=pts[i],dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz);if(!len)continue;const ux=dx/len,uz=dz/len;
 while(next<=travel+len&&next<total-width*5){const x=a[0]+ux*(next-travel),z=a[1]+uz*(next-travel),p=[x,z],q=[x-ux*width*1.8-uz*width*.48,z-uz*width*1.8+ux*width*.48],r=[x-ux*width*1.8+uz*width*.48,z-uz*width*1.8-ux*width*.48];const rec=routeEdge(i-1);if(!(rec?.[5]<0))ribbon([q,p,r],width*.16,[1,1,1],lift,rec);next+=spacing}travel+=len}
}
function dashed(a,b,unit,colour=[.73,.88,.95]){if(!a||!b)return;let dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz),step=Math.max(.3,unit*.8);for(let i=0;i<len;i+=step*2){let j=Math.min(len,i+step);ribbon([[a[0]+dx*i/len,a[1]+dz*i/len],[a[0]+dx*j/len,a[1]+dz*j/len]],unit*.10,colour,Math.max(.35,unit*.36))}}
function car(x,z,size,angle,rec=null){let p=onRoad(rec,x,z,size*.47+.035),c=[.36,.82,.18],dark=[.08,.13,.17];box(p,[size*1.7,size*.54,size*.94],c,angle);box(add(p,[0,size*.43,0]),[size*.88,size*.4,size*.83],[.15,.34,.37],angle);box(add(p,[0,size*.66,0]),[size*.69,size*.12,size*.76],c,angle);for(let a of [-.53,.53])for(let b of [-.5,.5])box(add(p,[size*(a*Math.cos(angle)-b*Math.sin(angle)),-size*.27,size*(a*Math.sin(angle)+b*Math.cos(angle))]),[size*.34,size*.35,size*.18],dark,angle)}
function animatedPoint(now){let pts=o.route?.points;if(!pts?.length)return null;if(!anim){let i=arrived?pts.length-2:0,j=i+1,a=pts[i],b=pts[j]||a;return [arrived?pts.at(-1):pts[0],Math.atan2(b[1]-a[1],b[0]-a[0]),routeEdge(i)]};let d=clamp((now-anim.start)/anim.duration,0,1)*anim.total,i=1;while(i<anim.lengths.length-1&&anim.lengths[i]<d)i++;let a=pts[i-1],b=pts[i],t=clamp((d-anim.lengths[i-1])/(anim.lengths[i]-anim.lengths[i-1]||1),0,1);if(d>=anim.total){arrived=true;anim=null;cb.animation?.(false)}return [[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t],Math.atan2(b[1]-a[1],b[0]-a[0]),routeEdge(i-1)]}
function draw(now){frame=0;if(!active)return;dirty=false;drawCount++;let step=lastFrame?clamp(now-lastFrame,8,45):16;lastFrame=now;let ease=1-Math.exp(-step/45);dist+=(goalDist-dist)*ease;cx+=(goalX-cx)*ease;cz+=(goalZ-cz)*ease;let moving=Math.abs(goalDist-dist)>.08||Math.hypot(goalX-cx,goalZ-cz)>.08;if(!moving){dist=goalDist;cx=goalX;cz=goalZ}if(layoutDirty){let rect=canvas.getBoundingClientRect();sw=Math.max(1,rect.width);sh=Math.max(1,rect.height);layoutDirty=false}let dpr=Math.min(1.5,devicePixelRatio||1),w=Math.round(sw*dpr),h=Math.round(sh*dpr);if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}C=camera(world(cx,cz),dist,yaw,pitch,sw/sh);gl.viewport(0,0,w,h);gl.enable(gl.DEPTH_TEST);gl.clearColor(...(palette==='day'?[.325,.58,.643,1]:[.071,.173,.243,1]));gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.uniformMatrix4fv(mat,false,C.mvp);gl.activeTexture(gl.TEXTURE0);gl.uniform1f(textured,1);if(contextTextures[palette]){gl.bindTexture(gl.TEXTURE_2D,contextTextures[palette]);bind(rb);gl.drawArrays(gl.TRIANGLES,0,6)}gl.bindTexture(gl.TEXTURE_2D,textures[palette]);bind(tb);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0);gl.uniform1f(textured,0);drawLocalRoads();drawGradeRoads();bind(bb);gl.drawArrays(gl.TRIANGLES,0,buildingCount);
// Rebuild static scene geometry only when the metric, selection, route, or zoom bucket changes.
const bucket=Math.pow(1.12,Math.round(Math.log(Math.max(20,dist))/Math.log(1.12))),unit=clamp(bucket*.014,.28,33),near=new Set(o.nearby||[]);
const mk=[bucket,o.metric,o.selected,o.compared,hovered,nearHover,bars,cb.mode(),o.values.join(',')].join('|');
if(markerKey!==mk){markerKey=mk;mesh=[];markerSizes=[];
 for(let i=0;i<points.length;i++){let [x,z]=points[i],val=o.values[i];if(!Number.isFinite(val)){markerSizes.push(null);continue}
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
const rk=[bucket,o.route?.ok,o.route?.routeUncertain,o.route?.loading,cb.mode()].join('|');
if(routeKey!==rk||routeRef!==o.route){routeKey=rk;mesh=[];if(cb.mode()==='driver'&&o.route?.ok&&o.route.points.length>1){const width=clamp(bucket*.0035,.12,5);
 const pts=o.route.points,core=o.route.routeUncertain?[.95,.55,.10]:[.03,.52,.98];
 for(let i=0;i<pts.length-1;i++){const rec=routeEdge(i),a=pts[i],b=pts[i+1];
  if(rec?.[5]<0){const len=Math.hypot(b[0]-a[0],b[1]-a[1]),n=Math.max(1,Math.ceil(len/Math.max(.25,width*4)));for(let k=0;k<n;k++){const f=k/n,t=Math.min(1,(k+.62)/n),p=[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f],q=[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];ribbon([p,q],width,[.95,.99,1],.075);ribbon([p,q],width*.66,core,.095)}}
  else{ribbon([a,b],width,[.95,.99,1],Math.max(.065,width*.15),rec);ribbon([a,b],width*.66,core,Math.max(.085,width*.18),rec)}
 }routeArrows(pts,width,Math.max(.105,width*.22));dashed(o.route.points.at(-1),o.route.destination,width*2);}else if(cb.mode()==='driver'&&o.route&&!o.route.loading&&o.route.origin&&o.route.destination){dashed(o.route.origin,o.route.destination,clamp(bucket*.008,.25,8),[.58,.67,.72])}
 routeCount=mesh.length/8;gl.bindBuffer(gl.ARRAY_BUFFER,routeBuffer);if(mesh.length)gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh),gl.DYNAMIC_DRAW);
}
if(routeCount){bind(routeBuffer);gl.drawArrays(gl.TRIANGLES,0,routeCount)}if(markerCount){bind(sb);gl.drawArrays(gl.TRIANGLES,0,markerCount)}
mesh=[];if(o.point&&cb.mode()==='driver'){let p=EV_MAP.project(meta,...o.point),heading=0,rec=gradeEdges.get(o.pointEdge);if(o.route?.ok){let t=animatedPoint(now);if(t){p=t[0];heading=t[1];rec=t[2]}}car(...p,clamp(bucket*.017,.48,30),heading,rec)}
if(mesh.length){gl.bindBuffer(gl.ARRAY_BUFFER,db);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh),gl.DYNAMIC_DRAW);bind(db);gl.drawArrays(gl.TRIANGLES,0,mesh.length/8)}
hits=[];for(let i=0;i<points.length;i++){let m=markerSizes[i];if(!m)continue;let q=screen(C,world(...points[i],m[1]*.65),sw,sh),top=screen(C,world(...points[i],m[1]+m[0]*.2),sw,sh),bottom=screen(C,world(...points[i],0),sw,sh);if(q&&q[2]<1&&q[0]>-40&&q[0]<sw+40&&q[1]>-40&&q[1]<sh+40)hits.push({i,x:q[0],y:q[1],depth:q[2],top,bottom,radius:top&&bottom?clamp(Math.hypot(top[0]-bottom[0],top[1]-bottom[1])*.30,10,24):14})}
placeLabels();if(anim||moving)schedule()}

function pick(x,y){const distance=p=>{if(!p.top||!p.bottom)return Math.hypot(p.x-x,p.y-y);let a=p.top,b=p.bottom,dx=b[0]-a[0],dy=b[1]-a[1],t=clamp(((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy||1),0,1);return Math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)};let h=hits.filter(p=>distance(p)<p.radius).sort((a,b)=>distance(a)-distance(b)||a.depth-b.depth);return h[0]?.i??null}
function hitGround(x,y){if(!C)return null;let v=norm(add(add(C.f,mul(C.r,(x/sw*2-1)*C.t*C.aspect)),mul(C.u,(1-y/sh*2)*C.t)));if(v[1]>=-.001)return null;let f=t=>{let p=add(C.eye,mul(v,t));return p[1]-elev(p[0]+W/2,p[2]+H/2)},a=0,b=(C.eye[1]+10)/(-v[1]);if(f(b)>0)return null;for(let i=0;i<30;i++){let m=(a+b)/2;if(f(m)>0)a=m;else b=m}let p=add(C.eye,mul(v,b)),X=p[0]+W/2,Z=p[2]+H/2;return X>=0&&X<=W&&Z>=0&&Z<=H?[X,Z]:null}
function pickDeck(x,y){if(!C||!visibleGrade.length)return null;let best=null;
 for(const e of visibleGrade){const len=Math.hypot(e[3]-e[1],e[4]-e[2]),n=Math.max(2,Math.ceil(len/1.2));for(let i=0;i<n;i++){const f=i/n,g=(i+1)/n,a=[e[1]+(e[3]-e[1])*f,e[2]+(e[4]-e[2])*f],b=[e[1]+(e[3]-e[1])*g,e[2]+(e[4]-e[2])*g],A=screen(C,onRoad(e,...a,.035),sw,sh),B=screen(C,onRoad(e,...b,.035),sw,sh);if(!A||!B)continue;const dx=B[0]-A[0],dy=B[1]-A[1],t=clamp(((x-A[0])*dx+(y-A[1])*dy)/(dx*dx+dy*dy||1),0,1),d=Math.hypot(x-A[0]-t*dx,y-A[1]-t*dy),depth=A[2]+(B[2]-A[2])*t;if(d<5&&(!best||d<best.d-.75||Math.abs(d-best.d)<.75&&depth<best.depth))best={d,depth,edge:e[0],point:[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]}}}
 return best}
function xy(e){let r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]}
canvas.addEventListener('pointerdown',e=>{canvas.setPointerCapture(e.pointerId);drag={p:xy(e),last:xy(e),moved:false,pan:e.shiftKey?!pan:pan};cb.leave()});
canvas.addEventListener('pointermove',e=>{let p=xy(e);if(drag){let dx=p[0]-drag.last[0],dy=p[1]-drag.last[1];if(Math.hypot(p[0]-drag.p[0],p[1]-drag.p[1])>4)drag.moved=true;if(drag.moved){if(drag.pan){let k=dist/sh*.85;goalX=cx=clamp(cx-k*(dx*Math.cos(yaw)+dy*Math.sin(yaw)),-W*.25,W*1.25);goalZ=cz=clamp(cz-k*(-dx*Math.sin(yaw)+dy*Math.cos(yaw)),-H*.25,H*1.25)}else{yaw-=dx*.006;pitch=clamp(pitch+dy*.005,.30,1.49)}schedule()}drag.last=p}else{let i=pick(...p);if(i!=null)cb.hover(e,i);else cb.leave()}});
canvas.addEventListener('pointerup',e=>{if(!drag)return;let moved=drag.moved;drag=null;if(moved)return;let p=xy(e),i=pick(...p);if(i!=null){cb.zone(i);return}if(cb.mode()!=='driver')return;const deck=pickDeck(...p);if(deck){cb.point(EV_MAP.unproject(meta,...deck.point),deck.edge);return}let g=hitGround(...p),snap=g&&cb.snap(...g,dist/sh*7,dist<=310);if(snap)cb.point(snap);else cb.notice('Choose a mapped road or zoom in to place your EV.')});
canvas.addEventListener('pointercancel',()=>{drag=null});canvas.addEventListener('pointerleave',cb.leave);
canvas.addEventListener('keydown',e=>{if(e.key==='+'||e.key==='='){e.preventDefault();zoomBy(1.25)}else if(e.key==='-'){e.preventDefault();zoomBy(.8)}else if(e.key.startsWith('Arrow')&&e.shiftKey){e.preventDefault();yaw+=(e.key==='ArrowLeft'?.12:e.key==='ArrowRight'?-.12:0);pitch=clamp(pitch+(e.key==='ArrowUp'?.08:e.key==='ArrowDown'?-.08:0),.30,1.49);schedule()}});canvas.addEventListener('wheel',e=>{e.preventDefault();const delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?sh:1);zoomBy(Math.exp(-clamp(delta,-240,240)*.0028),xy(e))},{passive:false});canvas.addEventListener('dblclick',e=>{e.preventDefault();zoomBy(1.4)});canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();cb.failure('Graphics context lost; returning to 2D.')});
function zoomBy(k,anchor){const before=goalDist,next=clamp(before/k,12,2600);if(anchor&&C){const a=hitGround(...anchor);if(a){const r=next/before;goalX=clamp(a[0]+(goalX-a[0])*r,-W*.25,W*1.25);goalZ=clamp(a[1]+(goalZ-a[1])*r,-H*.25,H*1.25)}}goalDist=next;schedule()}
function reset(){goalX=W/2;goalZ=H/2;yaw=0;pitch=1.13;let r=stage.getBoundingClientRect();goalDist=Math.max(H,W/Math.max(1,r.width/r.height))*1.03;if(!active){cx=goalX;cz=goalZ;dist=goalDist}schedule()}
function focusZone(i){if(!points[i])return;[goalX,goalZ]=points[i];goalDist=Math.min(goalDist,260);schedule()}
function focusRoute(r){if(!r?.points?.length)return;let pts=[r.origin,...r.points,r.destination].filter(Boolean),xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]),a=Math.min(...xs),b=Math.max(...xs),c=Math.min(...ys),d=Math.max(...ys);goalX=(a+b)/2;goalZ=(c+d)/2;goalDist=clamp(Math.max(b-a,d-c)*2.25,40,2200);schedule()}
function drive(){if(anim){anim=null;cb.animation?.(false);schedule();return}let p=o.route?.points;if(!o.route?.ok||p.length<2){cb.notice('Select a charging zone with a road route first.');return}let lengths=[0];for(let i=1;i<p.length;i++)lengths.push(lengths[i-1]+Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]));arrived=false;anim={start:performance.now(),duration:14000,total:lengths.at(-1),lengths};cb.animation?.(true);schedule()}
const ro=new ResizeObserver(()=>{layoutDirty=true;schedule()});ro.observe(stage);reset();
return {activate(v){active=v;labelLayer.hidden=!v;if(v){layoutDirty=true;lastFrame=0;schedule()}else{if(frame)cancelAnimationFrame(frame);frame=0;anim=null;cb.animation?.(false)}},update(v){o=v;if(routeRef!==v.route){routeKey='';arrived=false;anim=null;routeRef=v.route;cb.animation?.(false)}schedule()},setPalette(v){palette=v;schedule()},reset,zoomBy,focusZone,focusRoute,hoverZone(i){hovered=i;schedule()},hoverNearby(i){nearHover=i;schedule()},setPan(v){pan=v},setBars(v){bars=v;schedule()},drive,stats:()=>({vertices:vertices.length/8,triangles:indices.length/3,buildings:assets.buildings.length,markers:markerSizes.filter(Boolean).length,distance:goalDist,renderedDistance:dist,routeVertices:routeCount,gradeSegments:gradeEdges.size,gradeVertices:gradeCount,drawCount})};
}
window.EV_3D={create,math:{camera,screen,decode,multiply,levelAt}};
})();
