import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const D=window.APIARY_DATA, $=id=>document.getElementById(id);
// Schematic presentation coordinates only; D.sites remains the model's authoritative data.
const layout={NAIMA:[155,86],RAJIB:[-78,76],KARIMA:[-173,110],ABIN:[38,-126],KAFR:[154,-126],WADI:[-170,-65],SHOP:[-42,-42],WAREHOUSE:[28,4],SHOP2:[104,-19]};
const S=Object.fromEntries(Object.entries(D.sites).map(([id,v])=>[id,{...v,x:layout[id][0],z:layout[id][1]}])), E=D.events, C=D.config;
const labels={NAIMA:'النعيمة',RAJIB:'راجب',KARIMA:'كريمة',ABIN:'عبين',KAFR:'كفر ايا',WADI:'وادي النوم',SHOP:'متجر عجلون',SHOP2:'المتجر المقترح',WAREHOUSE:'المستودع'};
const station={calendar:'التقويم',transport:'النقل',prepare:'التهيئة',harvest:'القطف',receiving:'الاستلام',opening:'فتح البراويز',extractor:'الفرز',packing:'التعبئة',tank:'المنضجات',stock:'المخزون',wrapping:'التغليف',weather:'الطقس',shop:'المتجر'};
if(D.expansion)document.querySelector('.brand small').textContent='تجربة V10 · '+C.trucks+' شاحنات · '+D.expansion.shops+' متجر · '+C.workers+' عمال';
if(D.run_id){const brand=document.querySelector('.brand small');brand.title='Run ID: '+D.run_id;brand.textContent+=' · ID '+D.run_id;}
const root=$('viewport');let cameraMode='site',roomView='plan',showLabels=true,cameraTween=null,mode='outside',selected={type:'site',id:'NAIMA'},follow=null,t=0,playing=false,last=0,previousOutdoor=null,journey=null,followPos=null,followYaw=null;
let sceneOut=new T.Scene(),sceneIn=new T.Scene();sceneOut.background=new T.Color('#a8c6db');sceneOut.fog=new T.Fog(0xb7cbd2,240,820);sceneIn.background=new T.Color('#9da9ab');
const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.setSize(root.clientWidth,root.clientHeight);renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.02;root.appendChild(renderer.domElement);
const gl=renderer.getContext(),debugGL=gl.getExtension('WEBGL_debug_renderer_info'),gpuName=debugGL?gl.getParameter(debugGL.UNMASKED_RENDERER_WEBGL):'',software=/swiftshader|llvmpipe|software|basic render/i.test(gpuName);
let quality=software?'fast':'balanced',envTexture=null;const cheapMats=new Map(),detailedTrees=[],liteTrees=[];
function getCheapMaterial(m){if(!cheapMats.has(m)){let v=new T.MeshLambertMaterial({color:m.color||0xffffff,map:m.map||null,vertexColors:m.vertexColors===true,transparent:m.transparent,opacity:m.opacity,alphaTest:m.alphaTest||0,side:m.side,emissive:m.emissive||0x000000,emissiveIntensity:m.emissiveIntensity??1});cheapMats.set(m,v);}return cheapMats.get(m);}
function applyQuality(k){quality=k;renderer.setPixelRatio(Math.min(devicePixelRatio,k==='high'?1.5:k==='balanced'?1.15:.72));renderer.setSize(root.clientWidth,root.clientHeight);renderer.shadowMap.enabled=k!=='fast';renderer.shadowMap.needsUpdate=true;renderer.shadowMap.autoUpdate=false;for(const {sun} of Object.values(lights)){const size=k==='high'?2048:1024;if(sun.shadow.mapSize.x!==size){sun.shadow.mapSize.set(size,size);if(sun.shadow.map){sun.shadow.map.dispose();sun.shadow.map=null;}}}for(let ob of detailedTrees)ob.visible=k!=='fast';for(let ob of liteTrees)ob.visible=k==='fast';sky.visible=k!=='fast';
 for(const sc of [sceneOut,sceneIn]){sc.environment=k==='fast'?null:envTexture;sc.traverse(o=>{if(!o.isMesh||Array.isArray(o.material))return;let m=o.userData.originalMaterial||o.material;if(m.isMeshStandardMaterial){o.userData.originalMaterial=m;o.material=k==='fast'?getCheapMaterial(m):m;}});}
 dirty=true;}
const cam=new T.PerspectiveCamera(49,root.clientWidth/root.clientHeight,.13,1900);cam.position.set(110,390,350);
const controls=new OrbitControls(cam,renderer.domElement);controls.target.set(-8,0,2);controls.enableDamping=true;controls.maxPolarAngle=Math.PI/2-.03;controls.minDistance=7;controls.maxDistance=650;controls.update();
const lights={};for (const sc of [sceneOut,sceneIn]) {const hemi=new T.HemisphereLight(0xe7f3ff,0x888d70,sc===sceneIn?1.5:1.08);sc.add(hemi);const sun=new T.DirectionalLight(0xffe2b6,sc===sceneIn?2.1:2.55);sun.position.set(-125,150,76);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);const span=sc===sceneIn?42:290;Object.assign(sun.shadow.camera,{left:-span,right:span,top:span,bottom:-span,near:1,far:540});sun.shadow.normalBias=.028;sun.shadow.bias=-.00012;sun.shadow.radius=3;sc.add(sun);sc.add(sun.target);lights[sc===sceneIn?'inside':'outside']={sun,hemi};}
// Reflections on stainless steel and glass are generated locally, without external HDR assets.
if(!software){const pmrem=new T.PMREMGenerator(renderer),envRoom=new RoomEnvironment();envTexture=pmrem.fromScene(envRoom,.05).texture;sceneOut.environment=envTexture;sceneIn.environment=envTexture;envRoom.dispose();pmrem.dispose();}sceneOut.environmentIntensity=.32;sceneIn.environmentIntensity=.72;

const mat=(c,metal=0,rough=.8)=>new T.MeshStandardMaterial({color:c,roughness:rough,metalness:metal});
const mats={soil:mat('#a39671'),dark:mat('#263b39'),road:mat('#484e50'),line:mat('#e4e1cd'),wood:mat('#a88050'),hive:mat('#dbb574'),lid:mat('#d5d8d3',.32),truck:mat('#d99b35',.25,.4),tyre:mat('#222628'),glass:mat('#315971',.37,.2),floor:mat('#b9b5a8'),wall:mat('#e8e0cd'),steel:mat('#bec8c8',.65,.28),honey:mat('#d78f24',.08,.35),crate:mat('#aa7748'),shelf:mat('#536665',.32),worker:mat('#367066'),hat:mat('#dbb955'),blue:mat('#437f93'),white:mat('#f5f3df'),black:mat('#161c20'),concrete:mat('#adb2aa'),roof:mat('#567274',.28,.58),stone:mat('#c8b89b'),orange:mat('#e9a833'),red:mat('#ad4c3c'),rubber:mat('#353b3b'),silver:mat('#bfcacc',.7,.3),trim:mat('#3b5657')};
const grassMat=new T.MeshStandardMaterial({vertexColors:true,roughness:1});
function noiseTexture(base,variance=24,scale=32,lines=false){const cv=document.createElement('canvas');cv.width=cv.height=128;const ctx=cv.getContext('2d');let c=new T.Color(base);ctx.fillStyle=base;ctx.fillRect(0,0,128,128);let im=ctx.getImageData(0,0,128,128),seed=711;for(let i=0;i<im.data.length;i+=4){seed=(seed*48271)%2147483647;let v=(seed/2147483647-.5)*variance;for(let k=0;k<3;k++)im.data[i+k]=Math.min(255,Math.max(0,im.data[i+k]+v));}ctx.putImageData(im,0,0);if(lines){ctx.strokeStyle='#ffffff22';for(let i=0;i<128;i+=16){ctx.beginPath();ctx.moveTo(i,0);ctx.lineTo(i,128);ctx.stroke();}}const tex=new T.CanvasTexture(cv);tex.colorSpace=T.SRGBColorSpace;tex.wrapS=tex.wrapT=T.RepeatWrapping;tex.repeat.set(scale,scale);tex.anisotropy=4;return tex;}
grassMat.map=noiseTexture('#c6c7a9',38,36);
mats.road.map=noiseTexture('#c3c3c3',13,8);
mats.floor.map=noiseTexture('#d6d3c9',22,9);
mats.concrete.map=noiseTexture('#d5d6ce',18,8);
function textureCanvas(size,draw,repeat=1){const cv=document.createElement('canvas');cv.width=cv.height=size;const c=cv.getContext('2d');draw(c,size);const tex=new T.CanvasTexture(cv);tex.colorSpace=T.SRGBColorSpace;tex.wrapS=tex.wrapT=T.RepeatWrapping;tex.repeat.set(repeat,repeat);tex.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());return tex;}
function paintStone(c,n){c.fillStyle='#aaa59a';c.fillRect(0,0,n,n);for(let row=0;row<8;row++){const h=n/8;for(let j=-1;j<=7;j++){const w=n/6,xx=j*w+(row%2)*w*.5,yy=row*h;const v=190+Math.floor(30*Math.sin(row*19+j*9));c.fillStyle='rgb('+v+','+(v-9)+','+(v-22)+')';c.fillRect(xx+2,yy+2,w-4,h-4);c.strokeStyle='#fff9eb55';c.strokeRect(xx+3,yy+3,w-6,h-6);}}}
mats.stone.map=textureCanvas(256,paintStone,2);mats.stone.color.set('#e3d6bd');
mats.wood.map=textureCanvas(256,(c,n)=>{c.fillStyle='#b8a288';c.fillRect(0,0,n,n);for(let i=0;i<110;i++){let x=(i*17.7)%n;c.strokeStyle=i%3?'#674b3634':'#f7e6c75c';c.lineWidth=i%5===0?2:.7;c.beginPath();c.moveTo(x,0);c.bezierCurveTo(x+3*Math.sin(i),70,x-5*Math.cos(i),180,x+1,n);c.stroke();}},2);
mats.roof.map=textureCanvas(256,(c,n)=>{c.fillStyle='#aeb7b3';c.fillRect(0,0,n,n);for(let x=0;x<n;x+=32){let g=c.createLinearGradient(x,0,x+32,0);g.addColorStop(0,'#737e82');g.addColorStop(.28,'#dce1e0');g.addColorStop(.5,'#939c9a');g.addColorStop(1,'#a2aca9');c.fillStyle=g;c.fillRect(x,0,32,n);}},1);
mats.glass.roughness=.13;mats.glass.metalness=.36;mats.steel.roughness=.23;mats.silver.roughness=.27;
const warmColors=[mat('#dcbe82'),mat('#d7c08a'),mat('#bfc9b4'),mat('#d8c4ae'),mat('#e4d5aa')];
const pickOut=[],pickIn=[],sitePads={},hives=[],trucks=[],peopleOut=[],peopleIn=[],tankFill=[],packObjects=[],siteLabels={};
function box(parent,w,h,d,x,y,z,m,cast=true){let o=new T.Mesh(new T.BoxGeometry(w,h,d),m);o.position.set(x,y,z);o.castShadow=cast;o.receiveShadow=true;parent.add(o);return o;}
function rounded(parent,w,h,d,x,y,z,m,r=.09){let o=new T.Mesh(new RoundedBoxGeometry(w,h,d,2,Math.min(r,w/3,h/3,d/3)),m);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;parent.add(o);return o;}
function cyl(parent,r,h,x,y,z,m,rt=r){let o=new T.Mesh(new T.CylinderGeometry(rt,r,h,20),m);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;parent.add(o);return o;}
function group(parent,x=0,y=0,z=0){const g=new T.Group();g.position.set(x,y,z);parent.add(g);return g;}
function clickable(obj,data,list){obj.userData.pick=data;list.push(obj);return obj;}
// Mesh labels are billboards, set at a readable height and sized for the scale of the world.
function label(text,sub='',scale=1,color='#183b38'){
 const cv=document.createElement('canvas');cv.width=640;cv.height=sub?176:96;const ctx=cv.getContext('2d');ctx.fillStyle=color;ctx.beginPath();ctx.roundRect(3,3,634,cv.height-6,18);ctx.fill();ctx.fillStyle='#d2a44b';ctx.fillRect(610,8,19,cv.height-16);ctx.strokeStyle='#d8e2d65c';ctx.lineWidth=2;ctx.strokeRect(4,4,632,cv.height-8);ctx.fillStyle='#fff9e9';ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 55px Arial';ctx.fillText(text,307,sub?52:48,570);if(sub){ctx.font='40px Arial';ctx.fillStyle='#d6e5d6';ctx.fillText(sub,307,123,570);}
 const tex=new T.CanvasTexture(cv);tex.colorSpace=T.SRGBColorSpace;const sp=new T.Sprite(new T.SpriteMaterial({map:tex,transparent:true,depthTest:false}));sp.scale.set(25*scale,(sub?6.9:3.75)*scale,1);sp.renderOrder=8;return sp;
}
function mergeModel(src){src.updateWorldMatrix(true,true);const inverse=src.parent?src.parent.matrixWorld.clone().invert():new T.Matrix4();let parts=[];src.traverse(o=>{if(!o.isMesh)return;const g=o.geometry.index?o.geometry.toNonIndexed():o.geometry.clone();g.applyMatrix4(new T.Matrix4().multiplyMatrices(inverse,o.matrixWorld));let c=o.material.color||new T.Color('white');const colors=[];for(let k=0;k<g.attributes.position.count;k++)colors.push(c.r,c.g,c.b);g.setAttribute('color',new T.Float32BufferAttribute(colors,3));parts.push(g);});let geo=mergeGeometries(parts,false);parts.forEach(x=>x.dispose());return geo;}
const vertexMat=new T.MeshStandardMaterial({vertexColors:true,roughness:.79});
function mergedMesh(geo,parent,x=0,y=0,z=0){let m=new T.Mesh(geo,vertexMat);m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;}
const unitSphere=new T.SphereGeometry(1,10,7);
function ball(parent,x,y,z,sx,sy,sz,m){const a=new T.Mesh(unitSphere,m);a.position.set(x,y,z);a.scale.set(sx,sy,sz);a.castShadow=true;a.receiveShadow=true;parent.add(a);return a;}
const LAND_W=510,LAND_H=430,GRID_X=180,GRID_Z=152;
const skyUniforms={horizon:{value:new T.Color('#c6d4d6')},zenith:{value:new T.Color('#5c95c3')},cloud:{value:new T.Color('#f5f1df')},cloudiness:{value:.16}};
const sky=new T.Mesh(new T.SphereGeometry(1350,40,22),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,uniforms:skyUniforms,vertexShader:'varying vec3 v; void main(){v=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:`varying vec3 v;uniform vec3 horizon;uniform vec3 zenith;uniform vec3 cloud;uniform float cloudiness;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n(vec2 p){vec2 f=fract(p);vec2 i=floor(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);}
void main(){vec3 d=normalize(v);float h=max(d.y,0.);vec3 rgb=mix(horizon,zenith,smoothstep(0.,.78,h));vec2 p=d.xz/(h+.18)*2.8;float v=n(p)*.57+n(p*2.1)*.28+n(p*5.3)*.15;float cl=smoothstep(.57-cloudiness*.22,.78-cloudiness*.28,v)*smoothstep(.025,.19,h);rgb=mix(rgb,cloud,cl*.78);gl_FragColor=vec4(rgb,1.);}`}));
sky.frustumCulled=false;sceneOut.add(sky);
function rawHeight(x,z){const edge=Math.max(Math.abs(x)-LAND_W/2,Math.abs(z)-LAND_H/2,0);let h=8*Math.sin((x+24)*.015)*Math.cos((z-18)*.019)+13*Math.exp(-((x-115)**2+(z+89)**2)/6100)+10*Math.exp(-((x+120)**2+(z-40)**2)/7500)+2*Math.sin(x*.051+z*.041);if(edge>0){let a=T.MathUtils.smoothstep(edge,0,155);
 const ridge=1-Math.abs(Math.sin(x*.014+z*.009+Math.sin(z*.03)*.65)*Math.cos(z*.017-x*.005));
 h+=a*(24+ridge*78+19*Math.sin(x*.025-z*.011)+10*Math.cos(z*.054+x*.026)+6*Math.sin(x*.09+z*.04));}return h;}
function height(x,z){let h=rawHeight(x,z);for(const s of Object.values(S)){let d=Math.hypot(Math.max(0,Math.abs(x-s.x)-24),Math.max(0,s.z-19-z,z-(s.z+35)));if(d<11){let a=T.MathUtils.smoothstep(d,0,11);h=h*a+rawHeight(s.x,s.z)*(1-a);}}return h;}
// Interpolate the actual surface triangles to keep moving wheels exactly on the rendered terrain.
function surfaceY(x,z){if(Math.abs(x)>=LAND_W/2||Math.abs(z)>=LAND_H/2)return height(x,z);let dx=LAND_W/GRID_X,dz=LAND_H/GRID_Z,u=(x+LAND_W/2)/dx,v=(z+LAND_H/2)/dz,i=Math.floor(u),j=Math.floor(v),fx=u-i,fz=v-j,x0=i*dx-LAND_W/2,z0=j*dz-LAND_H/2;let a=height(x0,z0),b=height(x0+dx,z0),c=height(x0,z0+dz),d=height(x0+dx,z0+dz);return fx+fz<=1?a+(b-a)*fx+(c-a)*fz:d+(c-d)*(1-fx)+(b-d)*(1-fz);}
const atSite=(id)=>new T.Vector3(S[id].x,height(S[id].x,S[id].z),S[id].z);
const anchors=Object.fromEntries(Object.entries(S).map(([id,s])=>[id,{x:s.x,z:s.z+38}]));
function atRoad(id){let s=anchors[id];return new T.Vector3(s.x,surfaceY(s.x,s.z)+.05,s.z);}
let mapCanvas,mapCtx,mapTexture,ground;
const wpx=(x)=> (x+LAND_W/2)/LAND_W*mapCanvas.width;
const zpx=(z)=> (z+LAND_H/2)/LAND_H*mapCanvas.height;
function buildTerrain(){
 mapCanvas=document.createElement('canvas');mapCanvas.width=3060;mapCanvas.height=2580;mapCtx=mapCanvas.getContext('2d');
 const low=document.createElement('canvas');low.width=512;low.height=456;const c=low.getContext('2d'),im=c.createImageData(low.width,low.height);let seed=992;
 for(let y=0;y<low.height;y++)for(let x=0;x<low.width;x++){let xx=x/low.width*LAND_W-LAND_W/2,zz=y/low.height*LAND_H-LAND_H/2;seed=seed*48271%2147483647;let m=Math.sin(xx*.05+zz*.02)*Math.cos(zz*.06)+.38*Math.sin(xx*.24+zz*.14)+.25*Math.sin(xx*.81+zz*.33),dry=.5+.22*Math.sin(xx*.024-zz*.035)+.13*Math.cos(zz*.017+xx*.026),noise=(seed/2147483647-.5)*17;let i=(y*low.width+x)*4;im.data[i]=108+dry*30+m*13+noise;im.data[i+1]=129+dry*13+m*14+noise;im.data[i+2]=68+dry*26+m*7+noise;im.data[i+3]=255;}
 c.putImageData(im,0,0);mapCtx.drawImage(low,0,0,mapCanvas.width,mapCanvas.height);
 // Agricultural parcels: muted dry fields, ploughed soil, orchard beds. Rough irregular borders remain visible.
 const parcels=[[-152,-103,54,42,-.26,'#96945c'],[-36,-126,58,43,.22,'#ad9769'],[150,17,40,64,-.19,'#839154'],[146,120,57,45,.17,'#a69c64'],[4,132,60,32,-.08,'#918f57'],[-156,11,35,48,.25,'#a19062'],[24,-43,31,28,.15,'#9e9e66'],[-67,-67,49,31,-.31,'#798952'],[130,-133,42,24,.29,'#b3a173']];
 for(const [x,z,w,d,ang,col] of parcels){let ctx=mapCtx;ctx.save();ctx.translate(wpx(x),zpx(z));ctx.rotate(ang);const sx=w*mapCanvas.width/LAND_W,sz=d*mapCanvas.height/LAND_H;ctx.beginPath();ctx.moveTo(-sx*.49,-sz*.45);ctx.lineTo(sx*.47,-sz*.5);ctx.lineTo(sx*.49,sz*.38);ctx.lineTo(sx*.25,sz*.49);ctx.lineTo(-sx*.5,sz*.44);ctx.closePath();ctx.fillStyle=col;ctx.globalAlpha=.74;ctx.fill();ctx.clip();ctx.lineWidth=1.6;for(let i=-sx/2;i<sx/2;i+=12){ctx.beginPath();ctx.moveTo(i,-sz/2);ctx.lineTo(i+4,sz/2);ctx.strokeStyle='#4c59332f';ctx.stroke();ctx.beginPath();ctx.moveTo(i+3,-sz/2);ctx.lineTo(i+7,sz/2);ctx.strokeStyle='#ecd8aa38';ctx.stroke();}ctx.restore();}
 const g=new T.PlaneGeometry(LAND_W,LAND_H,GRID_X,GRID_Z);g.rotateX(-Math.PI/2);const a=g.attributes.position;for(let i=0;i<a.count;i++)a.setY(i,height(a.getX(i),a.getZ(i)));g.computeVertexNormals();mapTexture=new T.CanvasTexture(mapCanvas);mapTexture.colorSpace=T.SRGBColorSpace;mapTexture.anisotropy=Math.min(12,renderer.capabilities.getMaxAnisotropy());ground=new T.Mesh(g,new T.MeshStandardMaterial({map:mapTexture,roughness:.96}));ground.receiveShadow=true;sceneOut.add(ground);
 // Continuous hills surrounding the observation region, no floating rectangular slab.
 const farMat=new T.MeshStandardMaterial({vertexColors:true,roughness:1});farMat.map=noiseTexture('#d6d5ba',34,44);
 const limits=[[-680,-LAND_W/2,-680,680],[LAND_W/2,680,-680,680],[-LAND_W/2,LAND_W/2,-680,-LAND_H/2],[-LAND_W/2,LAND_W/2,LAND_H/2,680]];
 for(const [x1,x2,z1,z2] of limits){let meshGeo=new T.PlaneGeometry(x2-x1,z2-z1,Math.ceil((x2-x1)/7),Math.ceil((z2-z1)/7));meshGeo.rotateX(-Math.PI/2);let a=meshGeo.attributes.position,cols=[],c=new T.Color();for(let i=0;i<a.count;i++){let x=a.getX(i)+(x1+x2)/2,z=a.getZ(i)+(z1+z2)/2,h=height(x,z);a.setXYZ(i,x,h-.035,z);let v=Math.sin(x*.031+z*.014)*Math.cos(z*.041);c.setHSL(.25+v*.022,.28+v*.045,.25+h*.0013+v*.023);
 c.lerp(new T.Color('#999889'),T.MathUtils.smoothstep(h+v*18,46,110)*.83);cols.push(c.r,c.g,c.b);}meshGeo.setAttribute('color',new T.Float32BufferAttribute(cols,3));meshGeo.computeVertexNormals();let m=new T.Mesh(meshGeo,farMat);m.receiveShadow=true;sceneOut.add(m);}
}
function pathCanvas(ctx,pts){ctx.beginPath();for(const [i,p] of pts.entries()){const x=wpx(p.x),z=zpx(p.z);if(i)ctx.lineTo(x,z);else ctx.moveTo(x,z);}}
// Physically shared, paved road network. Each edge is painted once.
// All site access roads terminate at the front loading compound, never at the buildings.
const nodes={},edges=[],roadSamples=[],routeCache=new Map();
function node(id,x,z){nodes[id]={x,z};return id;}
function connect(a,b){if(a===b)return;edges.push({a,b,pts:[nodes[a],nodes[b]]});}
function corridor(prefix,z,xs){let prev=null;for(const x of xs){const id=node(prefix+x,x,z);if(prev)connect(prev,id);prev=id;}}
corridor('M',49,[-225,-170,-125,-96,-42,28,...(S.SHOP2?[104]:[]),213]);
corridor('N',-73,[-96,38,154,213]);
corridor('S',181,[-225,-173,-125,-78,155,213]);
for(const [a,b] of [['M-225','S-225'],['M-125','S-125'],['M213','S213'],['M-96','N-96'],['M213','N213']])connect(a,b);
const approach={NAIMA:'S155',RAJIB:'S-78',KARIMA:'S-173',ABIN:'N38',KAFR:'N154',WADI:'M-170',SHOP:'M-42',WAREHOUSE:'M28',SHOP2:'M104'};
for(const [id,a] of Object.entries(anchors)){node(id,a.x,a.z);connect(id,approach[id]);}
const adjacency=Object.fromEntries(Object.keys(nodes).map(id=>[id,[]]));
for(const e of edges){const a=nodes[e.a],b=nodes[e.b],len=Math.hypot(b.x-a.x,b.z-a.z);e.len=len;adjacency[e.a].push([e.b,len]);adjacency[e.b].push([e.a,len]);for(let i=0;i<=Math.ceil(len);i++){let f=i/Math.ceil(len);roadSamples.push({x:T.MathUtils.lerp(a.x,b.x,f),z:T.MathUtils.lerp(a.z,b.z,f)});}}
function shortest(a,b){const dist={[a]:0},prev={},todo=new Set(Object.keys(nodes));while(todo.size){let u=[...todo].sort((x,y)=>(dist[x]??Infinity)-(dist[y]??Infinity))[0];todo.delete(u);if(u===b)break;if(dist[u]===undefined)break;for(const [v,w] of adjacency[u])if(todo.has(v)&&dist[u]+w<(dist[v]??Infinity)){dist[v]=dist[u]+w;prev[v]=u;}}if(a===b)return[a];if(!prev[b])throw Error('Disconnected road '+a+' '+b);let path=[b];while(path[0]!==a)path.unshift(prev[path[0]]);return path;}
function roundedRoute(ids){const p=ids.map(id=>new T.Vector3(nodes[id].x,0,nodes[id].z));const pts=[p[0]];
 for(let i=1;i<p.length-1;i++){const a=p[i-1],b=p[i],c=p[i+1],r=Math.min(6,a.distanceTo(b)*.38,b.distanceTo(c)*.38),u=b.clone().lerp(a,r/(a.distanceTo(b)||1)),v=b.clone().lerp(c,r/(c.distanceTo(b)||1));pts.push(u);for(let j=1;j<=12;j++){const f=j/12;pts.push(u.clone().multiplyScalar((1-f)**2).addScaledVector(b,2*f*(1-f)).addScaledVector(v,f*f));}}
 pts.push(p.at(-1));return polyRoute(pts);}
function polyRoute(pts){const len=[0];for(let i=1;i<pts.length;i++)len.push(len.at(-1)+pts[i-1].distanceTo(pts[i]));return{pts,len,total:len.at(-1)};}
function routeFor(path){let key=path.join('|');if(routeCache.has(key))return routeCache.get(key);let ids=[];for(let i=0;i<path.length-1;i++){const a=i===0?path[i]:approach[path[i]],b=i===path.length-2?path[i+1]:approach[path[i+1]],leg=shortest(a,b);ids.push(...(i?leg.slice(1):leg));}if(ids.length<2)ids=[path[0],approach[path[0]]];let r=roundedRoute(ids);routeCache.set(key,r);return r;}
function sampleRoute(r,f,lane=0){let d=T.MathUtils.clamp(f,0,1)*r.total,i=1;while(i<r.len.length-1&&r.len[i]<d)i++;let a=r.pts[i-1],b=r.pts[i],p=a.clone().lerp(b,(d-r.len[i-1])/(r.len[i]-r.len[i-1]||1)),v=b.clone().sub(a).normalize();p.x+=v.z*lane;p.z-=v.x*lane;p.y=surfaceY(p.x,p.z)+.09;return p;}
function routePos(path,f,lane=0){return path.length<2?atRoad(path[0]):sampleRoute(routeFor(path),f,lane);}
function finishRoads(){
 const c=mapCtx,k=mapCanvas.width/LAND_W;c.lineJoin='round';c.lineCap='round';
 function stroke(pts,width,color){pathCanvas(c,pts);c.lineWidth=width*k;c.strokeStyle=color;c.stroke();}
 // Gravel shoulder, asphalt curb and dark asphalt; wider junctions accommodate rounded turns.
 for(const [w,col] of [[10.6,'#a5a18a'],[8.8,'#24292d'],[8.15,'#343a3d']])for(const e of edges)stroke(e.pts,w,col);
 for(const [id,p] of Object.entries(nodes)){if(adjacency[id].length<2)continue;c.beginPath();c.arc(wpx(p.x),zpx(p.z),4.65*k,0,2*Math.PI);c.fillStyle='#343a3d';c.fill();}
 for(const e of edges){let [a,b]=e.pts;let v={x:(b.x-a.x)/e.len,z:(b.z-a.z)/e.len};const point=(d,o=0)=>({x:a.x+v.x*d+v.z*o,z:a.z+v.z*d-v.x*o});if(e.len<18)continue;for(const side of [-1,1])stroke([point(7,side*3.65),point(e.len-7,side*3.65)],.13,'#dbdfd8');for(let d=8;d+3<e.len-7;d+=7)stroke([point(d),point(d+3)],.16,'#e8d6a0');}
 // Site apron and marked bays on the terrain, not floating meshes.
 for(const [id,p] of Object.entries(S)){const x=p.x,z=p.z,width=Math.max(23,C.trucks*6.1+5);
 const rect=(xx,zz,w,h,col)=>{c.fillStyle=col;c.fillRect(wpx(xx),zpx(zz),w*k,h*k);};
 rect(x-width/2,z+17,width,19,'#a49e90');rect(x-width/2+.65,z+17.65,width-1.3,17.7,'#4b5050');
 rect(x-4.35,z+33,8.7,6,'#343a3d');
 rect(x-width/2,z+16.1,width,1.1,'#c6c2b0');
 rect(x-1.15,z+14,2.3,4,'#c6c2b0');
 const bay=C.trucks*6.1;
 for(let i=0;i<=C.trucks;i++){let bx=x-bay/2+i*6.1;stroke([{x:bx,z:z+18.5},{x:bx,z:z+29.5}],.13,'#e0ded3');}
 for(let i=1;i<=C.trucks;i++){let bx=x+(i-(C.trucks+1)/2)*6.1;stroke([{x:bx-1.95,z:z+18.7},{x:bx+1.95,z:z+18.7}],.25,'#d9ab54');c.font='bold '+Math.round(1.1*k)+'px Arial';c.textAlign='center';c.fillStyle='#e9eeea';c.fillText('T'+i,wpx(bx),zpx(z+21));}
 for(let i=0;i<5;i++)rect(x-1.9+i*.8,z+31.6,.4,2.1,'#b5baae');
 }
 mapTexture.needsUpdate=true;
}
// Clustered juniper boughs and tiered pine whorls. Geometry is reused by instancing.
function makeTreeGeo(seed,lite=false){
 const g=new T.Group(),pine=seed%2===0,wood=mat('#513e32');
 const colors=(pine?['#122f27','#163b2f','#214936','#30563e']:['#11332e','#1b4036','#234b42','#365a49']).map(c=>mat(c));
 const h=(pine?7.8:5.65)+seed*.31;
 const trunk=new T.Mesh(new T.CylinderGeometry(.055,.22,h*.87,7),wood);trunk.position.y=h*.435;g.add(trunk);
 function foliage(x,y,z,w,d,high,k,a){
  let geo=new T.CylinderGeometry(.025,1,1,lite?6:9,1,false),v=geo.attributes.position;
  for(let j=0;j<v.count;j++){let u=v.getX(j),q=v.getZ(j),jitter=Math.sin(u*23+q*35+seed*13+k*7);
    v.setXYZ(j,u*(1+.15*jitter),v.getY(j)+.09*jitter,q*(1+.13*jitter));}
  geo.computeVertexNormals();let o=new T.Mesh(geo,colors[k%4]);o.position.set(x,y,z);o.scale.set(w,high,d);o.rotation.y=a;g.add(o);return o;
 }
 if(pine){
  const count=lite?3:7;
  for(let k=0;k<count;k++){let f=k/(count-1),w=1.93-1.27*f,y=h*(.27+.61*f);
   foliage(0,y,0,w,w*.95,h*(lite?.38:.295),k%3+1,k*2.4);
   if(!lite&&k<5)for(let j=0;j<4;j++){let a=j*Math.PI/2+k*1.4;
    let b=foliage(Math.cos(a)*w*.59,y-.22,Math.sin(a)*w*.59,w*.64,w*.43,1.14,k%3,-a);b.rotation.z=.22;}
  }
 }else{
  const count=lite?3:10;
  for(let k=0;k<count;k++){let a=k*2.4+seed,r=k===0?0:.79+.35*Math.sin(k*5);
    let b=foliage(Math.cos(a)*r,k===0?h*.60:h*(.38+.14*Math.sin(k*1.4)),Math.sin(a)*r,1.15,1.07,k===0?h*.88:h*.65,(k+1)%4,-a);b.rotation.z=k===0?0:.15;}
 }
 return mergeModel(g);
}
const treeGeos=Array.from({length:4},(_,i)=>makeTreeGeo(i));const treeInstances=[[],[],[],[]],farTreeInstances=[[],[],[],[]];
function tree(x,z,seed,scale=1){let a=new T.Object3D();a.position.set(x,height(x,z),z);a.rotation.y=seed*2.4;a.scale.setScalar(scale);a.updateMatrix();(Math.abs(x)>LAND_W/2+5||Math.abs(z)>LAND_H/2+5?farTreeInstances:treeInstances)[seed%4].push(a.matrix.clone());}
buildTerrain();finishRoads();
const winterEvent=E.find(e=>e.kind==="WEATHER_NORMAL"||e.kind==="WEATHER_SEVERE");
const severeEvent=E.find(e=>e.kind==='WEATHER_SEVERE');
const rainGeo=new T.BufferGeometry(),snowGeo=new T.BufferGeometry(),N=950;
const lines=new Float32Array(N*6),flakes=new Float32Array(N*3);
rainGeo.setAttribute('position',new T.BufferAttribute(lines,3));snowGeo.setAttribute('position',new T.BufferAttribute(flakes,3));
const rain=new T.LineSegments(rainGeo,new T.LineBasicMaterial({color:0xbddcf6,transparent:true,opacity:.54,depthWrite:false}));
const snow=new T.Points(snowGeo,new T.PointsMaterial({color:0xf7fbff,transparent:true,opacity:.92,size:.19,depthWrite:false}));
for(const ob of [rain,snow]){ob.visible=false;ob.frustumCulled=false;sceneOut.add(ob);}
function weatherParticles(now){
 if(!rain.visible||mode==='inside'||(!playing && !dirty))return;
 const sec=playing?now*.001:0,span=cam.position.y>65?190:62;
 for(let j=0;j<N;j++){
  const x=cam.position.x+((j*.61803399)%1-.5)*span,z=cam.position.z+((j*.3471263)%1-.5)*span;
  const y=cam.position.y+(((j*3.917-sec*19)%span+span)%span)-span*.6;
  lines.set([x,y,z,x+.21,y+1.6,z+.06],j*6);
  flakes.set([x+Math.sin(sec+j)*.68,cam.position.y+(((j*5.92-sec*2.1)%span+span)%span)-span*.6,z+.4],j*3);
 }
 rainGeo.attributes.position.needsUpdate=snowGeo.attributes.position.needsUpdate=true;dirty=true;
}
function updateWeather(){
 const wet=!!severeEvent&&t>=severeEvent.time&&t<severeEvent.time+14*1440;
 const dt=new Date(Date.UTC(2026,8,20)+t*60000),m=dt.getUTCMonth()+1;
 const mud=D.trucks.some(v=>v.destination==='KARIMA'&&v.entity.startsWith('JAN')&&t>=v.depart&&t<v.arrive);
 rain.visible=snow.visible=wet;
 sceneOut.fog.color.set(wet?'#8b9aa4':'#b7cbd2');sceneOut.fog.near=wet?34:430;sceneOut.fog.far=wet?205:1100;
 sceneOut.background.set(wet?'#8294a4':'#a8c6db');lights.outside.sun.intensity=wet?.53:2.55;
 skyUniforms.horizon.value.set(wet?'#96a7b3':'#c6d4d6');skyUniforms.zenith.value.set(wet?'#536575':'#5c95c3');skyUniforms.cloudiness.value=wet?.93:.16;
 const season=(m===9&&dt.getUTCDate()>=20)||(m===10&&dt.getUTCDate()<=15);
 const msg=wet?'أمطار وثلوج · تأجيل 14 يومًا · نقص أول إنتاج 50%':mud?'طين كريمة · 30 دقيقة إضافية':m===1?'يناير · '+(severeEvent?'انتهى تأجيل الطقس':'طقس عادي'):season?'الطيون · '+C.warm_days+' أيام دافئة · '+(C.warm_days<4?'تخطّي القطف':'القطف متاح'):m===3?'آذار · طقس جيد':'';
 $('weatherStatus').textContent=msg;$('weatherStatus').hidden=!msg||mode==='inside';$('weatherStatus').classList.toggle('storm',wet);
}
function staffNow(){
 if(D.scenario?.decision!=='S5')return C.workers;
 const when=new Date(Date.UTC(2026,8,20)+t*60000),m=when.getUTCMonth()+1,day=when.getUTCDate();
 return (m===6||m===9&&day>=20||m===10&&day<=15)?8:6;
}
let randomSeed=781;function rnd(){randomSeed=(randomSeed*48271)%2147483647;return randomSeed/2147483647}
function openGround(x,z,spacing=7){return !Object.values(S).some(v=>Math.abs(x-v.x)<26&&z>v.z-21&&z<v.z+41)&&!roadSamples.some(p=>Math.hypot(x-p.x,z-p.z)<spacing);}
for(let n=0;n<340;n++){let x=(rnd()-.5)*368,z=(rnd()-.5)*323;if(openGround(x,z,8))tree(x,z,n,.75+rnd()*.52);}
// Rows of olive trees, orchards and field parcels give the regions a distinctive agricultural character.
for(const [cx,cz,angle] of [[-157,-109,.15],[145,10,-.28],[-35,-130,-.1],[157,109,.15],[2,122,.2],[-71,-65,.25],[-159,25,.2],[130,-130,.28]]){
 for(let a=-3;a<=3;a++)for(let b=-2;b<=2;b++){let x=cx+a*6.3*Math.cos(angle)-b*7*Math.sin(angle),z=cz+a*6.3*Math.sin(angle)+b*7*Math.cos(angle);if(openGround(x,z,9))tree(x,z,a*a+b*b,0.65);}
}
for(const [id,v] of Object.entries(S)){if(id==='SHOP'||id==='SHOP2'||id==='WAREHOUSE')continue;for(let i=0;i<7;i++){let sign=(i%2?1:-1),x=v.x+sign*(19.5+(i%3)*2),z=v.z-12+Math.floor(i/2)*7;if(!roadSamples.some(p=>Math.hypot(x-p.x,z-p.z)<7.8))tree(x,z,i+id.length,.77+(i%3)*.14);}}
for(let n=0;n<850;n++){let x=(rnd()-.5)*920,z=(rnd()-.5)*875;if(Math.abs(x)<LAND_W/2+8&&Math.abs(z)<LAND_H/2+8)continue;if(Math.sin(x*.029+z*.02)*Math.cos(z*.034)>.1)tree(x,z,n,.74+rnd()*1.15);}
function liteTreeGeo(i){return makeTreeGeo(i,true);}
for(let i=0;i<4;i++){let instance=new T.InstancedMesh(treeGeos[i],vertexMat,treeInstances[i].length);treeInstances[i].forEach((m,j)=>instance.setMatrixAt(j,m));instance.castShadow=true;instance.receiveShadow=true;sceneOut.add(instance);detailedTrees.push(instance);let low=new T.InstancedMesh(treeGeos[i],vertexMat,farTreeInstances[i].length);farTreeInstances[i].forEach((m,j)=>low.setMatrixAt(j,m));low.castShadow=false;low.receiveShadow=false;sceneOut.add(low);detailedTrees.push(low);
 let all=[...treeInstances[i],...farTreeInstances[i].filter((_,j)=>j%2===0)],lite=new T.InstancedMesh(liteTreeGeo(i),vertexMat,all.length);all.forEach((m,j)=>lite.setMatrixAt(j,m));lite.castShadow=false;lite.receiveShadow=false;sceneOut.add(lite);liteTrees.push(lite);}
const grassClumps=new T.Group();for(let n=0;n<420;n++){let x=(rnd()-.5)*371,z=(rnd()-.5)*329;if(!openGround(x,z,5))continue;let m=mat(n%4===0?'#bea95b':'#667d45');let y=height(x,z);for(let j=0;j<3;j++){let a=box(grassClumps,.13,.42+rnd()*.42,.12,x+rnd()*.7,y+.2,z+rnd()*.7,m,false);a.rotation.z=(rnd()-.5)*.7;}}
if(grassClumps.children.length)mergedMesh(mergeModel(grassClumps),sceneOut).castShadow=false;
const stoneGeo=new T.IcosahedronGeometry(1,1),stoneMat=mat('#a69d85'),rockPositions=[];
for(let n=0;n<310;n++){let x=(rnd()-.5)*375,z=(rnd()-.5)*332;if(openGround(x,z,6))rockPositions.push([x,z,.18+rnd()*.5,rnd()*3.14]);}
let rocks=new T.InstancedMesh(stoneGeo,stoneMat,rockPositions.length);for(const [i,[x,z,r,ang]] of rockPositions.entries()){let o=new T.Object3D();o.position.set(x,surfaceY(x,z)+r*.25,z);o.scale.set(r,r*.55,r*.8);o.rotation.y=ang;o.updateMatrix();rocks.setMatrixAt(i,o.matrix);}rocks.castShadow=true;rocks.receiveShadow=true;sceneOut.add(rocks);
const roadFurniture=new T.Group();for(const e of edges){let [a,b]=e.pts,v=new T.Vector3(b.x-a.x,0,b.z-a.z).normalize();for(let d=13;d<e.len-10;d+=18){for(const side of [-1,1]){let x=a.x+v.x*d+v.z*5.3*side,z=a.z+v.z*d-v.x*5.3*side;if(Object.values(S).some(s=>Math.abs(x-s.x)<26&&z>s.z-22&&z<s.z+41))continue;let y=surfaceY(x,z);box(roadFurniture,.14,.72,.14,x,y+.36,z,mats.white);box(roadFurniture,.15,.16,.15,x,y+.54,z,mats.dark);}}}
for(const [id,v] of Object.entries(S)){
 let a=anchors[id],g=group(roadFurniture,a.x+7,surfaceY(a.x+7,a.z),a.z-2);for(let x of [-1.25,1.25])box(g,.13,2.3,.13,x,1.15,0,mats.trim);
 box(g,3.45,.9,.15,0,2.02,0,mats.roof);let board=label(labels[id],id==='WAREHOUSE'?'مدخل التحميل':'مدخل الموقع',.38);board.position.set(a.x+7,surfaceY(a.x+7,a.z)+3.1,a.z-2);sceneOut.add(board);
}
if(roadFurniture.children.length)mergedMesh(mergeModel(roadFurniture),sceneOut);
function roofGable(g,w,d,y,h,material){let geom=new T.BufferGeometry();let positions=[-w/2,y,-d/2,w/2,y,-d/2,0,y+h,-d/2,-w/2,y,d/2,w/2,y,d/2,0,y+h,d/2];geom.setAttribute('position',new T.Float32BufferAttribute(positions,3));geom.setIndex([0,2,5,0,5,3,1,4,5,1,5,2,0,1,2,3,5,4]);geom.computeVertexNormals();let m=new T.Mesh(geom,material);m.material.side=T.DoubleSide;m.castShadow=true;m.receiveShadow=true;g.add(m);for(let z=-d/2;z<=d/2;z+=.72){for(let side of [-1,1]){const slope=Math.hypot(w/2,h);let rib=box(g,slope,.10,.09,side*w/4,y+h/2+.03,z,mats.trim);rib.rotation.z=-side*Math.atan2(h,w/2);}}}
function windowPanel(g,x,y,z,w,h){box(g,w+.23,h+.23,.19,x,y,z,mats.trim);box(g,w,h,.20,x,y,z+.035,mats.glass);box(g,.09,h+.02,.24,x,y,z+.10,mats.white);box(g,w,.08,.24,x,y,z+.10,mats.white);}
function roller(g,x,z,w,h){box(g,w+.35,h+.35,.31,x,h/2+.18,z,mats.trim);box(g,w,h,.34,x,h/2+.15,z+.18,mats.silver);for(let y=.42;y<h;y+=.26)box(g,w,.04,.38,x,y,z+.19,mats.shelf);}
function signPlane(g,title,sub,x,y,z,scale=.65){let l=label(title,sub,scale);l.position.set(x,y,z);g.add(l);return l;}
function building(parent,id){const p=atSite(id),g=group(parent,p.x,p.y,p.z),wh=id==='WAREHOUSE',w=wh?29:18,d=wh?18:12;
 box(g,w+2,.24,d+2,0,.12,0,mats.concrete,false);
 box(g,w,wh?6.1:4.9,d,0,(wh?6.1:4.9)/2+.2,0,wh?mats.wall:mats.stone);
 box(g,w+.04,.8,d+.04,0,.52,0,mats.trim);
 if(wh){
  roofGable(g,w+1.4,d+1.3,6.3,3,mats.roof);box(g,w+.3,.37,.35,0,6.18,d/2+.2,mats.trim);
  for(let j of [-1,0,1]){let x=j*6.1;roller(g,x,d/2+.14,5.7,4.25);box(g,.58,.16,.32,x,4.68,d/2+.22,mats.white);box(g,5.95,.2,3.5,x,4.85,d/2+1.5,mats.roof);for(let k of [-1,1])box(g,.18,4.45,.18,x+k*2.95,2.2,d/2+3,mats.trim);}
  for(let j of [-1,1])windowPanel(g,j*10.1,5.42,d/2+.12,3.1,1.10);
  for(let i=0;i<3;i++){let x=(i-1)*7;cyl(g,.65,.9,x,7.4,-2.6,mats.silver);cyl(g,.84,.18,x,7.95,-2.6,mats.trim);}
  for(let i=0;i<7;i++){let z=-d/2+1.8+i*2.45;for(let k of [-1,1]){let panel=group(g,k*(w/2+.10),3.8,z);panel.rotation.y=k*Math.PI/2;windowPanel(panel,0,0,0,1.6,1.5);box(g,.17,5.1,.22,k*(w/2+.11),2.7,z+1.21,mats.trim);}}for(let x of [-w/2+.2,w/2-.2])box(g,.28,6.1,.28,x,3.16,-d/2-.11,mats.trim);
  box(g,w+3,.14,7.1,0,.09,d/2+3.55,mats.concrete,false);for(let x of [-10,-3,4,11])box(g,.14,.027,8,x,.19,d/2+5,mats.orange,false);
  for(let i=0;i<3;i++){let x=-11+i*2;box(g,1.5,.2,1.5,x,.26,d/2+3,mats.wood);for(let j=0;j<3;j++)box(g,1.36,.55,1.36,x,.68+j*.55,d/2+3,mats.crate);}
  let fascia=textureCanvas(256,(c,n)=>{c.fillStyle='#203c37';c.fillRect(0,0,n,n);c.fillStyle='#e8d1a0';c.textAlign='center';c.textBaseline='middle';c.font='bold 40px Arial';c.fillText('مستودع المنحل',128,128,238);},1);let sm=new T.MeshStandardMaterial({map:fascia,roughness:.8});box(g,10.0,.97,.25,0,5.65,d/2+.22,sm);signPlane(g,'المستودع','فرز · تعبئة · تخزين',0,10.65,0,.85);
 } else {
  roofGable(g,w+1.2,d+1.2,5.12,1.65,mat('#8d6c50',.12));let aw=box(g,w-.4,.25,3.4,0,3.75,d/2+1.2,mats.roof);aw.rotation.x=.13;
  for(let j of [-1,1]){windowPanel(g,j*4.9,2.65,d/2+.12,6.1,2.25);box(g,.21,3.3,.21,j*8.4,1.75,d/2+2.8,mats.trim);}box(g,2.45,3,.19,0,1.7,d/2+.21,mats.glass);box(g,.10,3,.22,0,1.7,d/2+.34,mats.white);
  box(g,19,.15,8,0,.075,12,mats.concrete,false);
  for(let i=0;i<5;i++)box(g,.10,.035,7,-8+i*4,.16,12,mats.white,false);
  signPlane(g,labels[id],id==='SHOP2'?'فرع تجريبي · تسليم العسل':'نقطة تسليم العسل',0,8.15,0,.9);
 }
 // Lit facade, curbs and the entrance bay remain distinct from the traffic lane.
 clickable(g,{type:'site',id},pickOut);return g;
}
for(const [id,s] of Object.entries(S)){const p=atSite(id);if(id==='SHOP'||id==='SHOP2'||id==='WAREHOUSE'){building(sceneOut,id);continue;}
 const g=group(sceneOut,p.x,p.y+.055,p.z);sitePads[id]=g;
 for(let j=0;j<10;j++){let x=-14.5+j*3.22;box(g,2.9,.28,.68,x,.23,-15.65,mats.stone);for(let k=0;k<3;k++)box(g,.93,.21,.67,x+(k-1)*.92,.47,-15.62,mats.stone);}
 box(g,31,.20,30,0,.04,0,mats.soil,false);const gravel=mat('#a9a589');gravel.map=noiseTexture('#cbc4aa',50,13);box(g,29.5,.05,28.5,0,.17,-.4,gravel,false);for(let x of [-1.14,1.14])box(g,.20,.017,23,x,.207,1.0,mats.concrete,false);
 // Walkways, fence rails and perimeter entrance. Two repeated blocks of hives create proper aisles.
 for(let x of [-15.5,15.5]){for(let k=-3;k<=3;k++)box(g,.23,1.6,.23,x,.86,k*4.6,mats.wood);for(let y of [.45,1.03])box(g,.15,.12,30,x,y,0,mats.wood);}
 for(let k=-3;k<=3;k++)box(g,.23,1.6,.23,k*4.6,.86,-15,mats.wood);for(let y of [.45,1.03])box(g,31,.12,.15,0,y,-15,mats.wood);
 for(let x of [-11,11]){box(g,8,.16,3.4,x,.18,16.3,mats.concrete,false);for(let j=0;j<3;j++)box(g,.1,.035,3,x+(j-1)*2.2,.29,16.3,mats.white,false);}
 box(g,2.3,.075,4,0,.2,16.5,mats.concrete,false);
 for(let x of [-4.9,4.9]){box(g,.28,2.1,.3,x,1.1,15,mats.trim);box(g,5.7,.12,.16,x+(x<0?-3:3),1.02,15,mats.wood);}
 let shed=group(g,-12.4,0,-11.8);box(shed,3.8,2.9,4,0,1.55,0,mats.stone);roofGable(shed,4.3,4.5,3.05,1.05,mats.roof);box(shed,1.18,2,.17,0,1.12,2.03,mats.dark);windowPanel(shed,-1.25,1.86,2.1,.58,.72);box(shed,2.75,.15,1.48,0,2.75,2.5,mats.roof);
 // Small bench, water station and loading equipment.
 box(g,2.5,.16,1.1,12.6,1.12,-11.3,mats.wood);for(let x of [-.85,.85])box(g,.15,1,.65,12.6+x,.53,-11.3,mats.trim);
 cyl(g,.7,1.3,13.2,.76,-7.5,mats.blue);cyl(g,.76,.11,13.2,1.45,-7.5,mats.silver);let aw=group(g,10.8,0,-11.3);for(let x of [-1.9,1.9])for(let z of [-1.2,1.2])box(aw,.13,2.5,.13,x,1.25,z,mats.trim);let cover=box(aw,4.3,.13,2.9,0,2.54,0,mats.roof);cover.rotation.x=-.07;for(let k=0;k<3;k++){box(g,1.0,.2,.85,-12+k*.95,.38,12,mats.wood);box(g,.96,.63,.81,-12+k*.95,.82,12,mats.crate);}
 const l=label(labels[id],'0 خلية',.86);l.position.set(0,6.2,-13);g.add(l);siteLabels[id]=l;l.userData.count=0;
 clickable(g,{type:'site',id},pickOut);
}
const hiveGeos=warmColors.map((paint,i)=>{let g=new T.Group();for(let x of [-.47,.47])box(g,.12,.24,1.20,x,.13,0,mats.dark);box(g,1.20,.18,1.24,0,.32,0,mats.wood);box(g,1.20,.48,1.13,0,.62,0,paint);box(g,1.23,.06,1.15,0,.88,0,mats.wood);box(g,1.20,.47,1.13,0,1.14,0,paint);box(g,1.30,.12,1.21,0,1.43,0,mats.wood);box(g,1.38,.15,1.29,0,1.56,0,mats.lid);box(g,1.1,.07,.23,0,.43,.66,mats.wood);box(g,.54,.06,.05,0,.49,.61,mats.dark);for(let z of [-.58,.58]){for(let y of [.65,1.16])box(g,.42,.075,.04,0,y,z,mats.wood);}for(let x of [-.62,.62])box(g,.042,.10,.36,x,.64,0,mats.wood);return mergeModel(g);});
function makeHive(i){let g=group(sceneOut);mergedMesh(hiveGeos[Math.floor((i-1)/30)%5],g);clickable(g,{type:'hive',id:i},pickOut);return g;}
for(let i=1;i<=150;i++)hives.push(makeHive(i));
// Each destination has painted loading bays with enough space for the assigned fleet.
// Paved yards are rendered in the terrain texture. Add raised wheel stops and short bollards.
for(const [id,p] of Object.entries(S)){
 const g=group(sceneOut);for(let i=1;i<=C.trucks;i++){const x=p.x+(i-(C.trucks+1)/2)*6.1,z=p.z+19.4;
 for(const side of [-1,1])box(g,.55,.18,.32,x+side*1.05,surfaceY(x+side*1.05,z)+.09,z,mats.dark,false);}
 for(let side of [-1,1]){const x=p.x+side*12.4,z=p.z+17.8;box(g,.2,.8,.2,x,surfaceY(x,z)+.4,z,mats.orange);}
 batchStatic(g);
}
const truckPaints=[mat('#d8a13e',.22,.42),mat('#43808a',.23,.42),mat('#b75d43',.23,.42),mat('#c8c9b6',.28,.42),mat('#607f4a',.22,.42)];
function truckModel(i){let g=group(sceneOut),body=group(g),paint=truckPaints[(i-1)%truckPaints.length];box(body,2.75,.48,6.4,0,.91,.07,mats.black);box(body,3.06,.32,6.5,0,1.27,.06,mats.trim);
 // Cab, proper front grille, angled windshield, side mirrors, bumper and lights.
 rounded(body,2.91,2.03,2.1,0,2.24,-1.87,paint,.17);rounded(body,2.83,.28,2.15,0,3.31,-1.87,paint,.12);
 box(body,2.62,.92,.12,0,2.79,-2.965,mats.glass);box(body,.10,.95,.15,0,2.78,-3.032,mats.trim);box(body,2.60,.12,.16,0,2.27,-3.035,mats.trim);
 box(body,2.10,.58,.19,0,1.66,-3.03,mats.black);for(let k=0;k<6;k++)box(body,1.94,.036,.04,0,1.46+k*.08,-3.15,mats.silver);
 box(body,3.08,.24,.3,0,1.13,-3.13,mats.silver);
 for(let x of [-1,1]){box(body,.20,.39,.13,x*1.26,1.67,-3.07,mats.white);box(body,.15,.15,.14,x*1.31,1.94,-3.07,mats.orange);box(body,.08,.78,1.07,x*1.485,2.78,-1.78,mats.glass);box(body,.095,.08,.23,x*1.49,2.14,-1.25,mats.black);box(body,.42,.08,.08,x*1.69,2.67,-2.78,mats.black);box(body,.18,.44,.12,x*1.92,2.65,-2.79,mats.black);box(body,.09,.45,.145,x*1.9,2.65,-2.72,mats.silver);box(body,.24,.29,.11,x*1.29,1.36,3.40,mats.red);}
 // Flatbed engineered with working side rails, tie-downs and three axles.
 box(body,3.12,.28,4.02,0,1.55,1.42,mats.wood);for(let j=0;j<9;j++)box(body,3.04,.055,.045,0,1.72,-.44+j*.47,mats.dark);
 for(let x of [-1.52,1.52]){for(let z of [-.48,.65,1.85,3.31])box(body,.13,.73,.14,x,2.02,z,paint);for(let y of [1.84,2.36])box(body,.11,.12,3.95,x,y,1.42,paint);}
 box(body,3.04,.16,.13,0,1.91,3.34,paint);box(body,2.94,.2,.17,0,2.35,3.34,paint);
 box(body,2.94,.65,.15,0,2.0,-.57,mats.trim);box(body,.65,.16,.28,0,1.15,3.37,mats.white);
 box(body,.7,.34,1.28,-1.28,1.0,.13,mats.silver);box(body,.7,.34,1.28,1.28,1.0,.13,mats.silver);for(let side of [-1,1]){box(body,.24,.20,1.15,side*1.52,1.26,-1.85,mats.trim);box(body,.24,.12,.93,side*1.52,1.07,-1.83,mats.black);box(body,.08,.19,.25,side*1.51,2.15,-1.24,mats.silver);box(body,.10,.10,3.65,side*1.47,1.75,1.41,mats.orange);}box(body,1.0,.15,.12,0,1.16,-3.23,mats.white);
 // Merge the chassis and metallic details into one draw call; keep wheel objects independently animated.
 batchStatic(body);
 const wheels=[];for(let x of [-1.49,1.49])for(let z of [-2.02,1.55,2.67]){let ax=group(g,x,.72,z);let spin=group(ax);let tyre=cyl(spin,.66,.51,0,0,0,mats.tyre);tyre.rotation.z=Math.PI/2;for(let edge of [-1,1]){let side=cyl(spin,.385,.09,edge*.28,0,0,mats.silver);side.rotation.z=Math.PI/2;let hub=cyl(spin,.18,.11,edge*.34,0,0,mats.trim);hub.rotation.z=Math.PI/2;for(let j=0;j<6;j++){let th=j*Math.PI/3;let lug=cyl(spin,.042,.1,edge*.335,Math.sin(th)*.25,Math.cos(th)*.25,mats.black);lug.rotation.z=Math.PI/2;}}for(let j=0;j<12;j++){let th=j*Math.PI/6,te=box(spin,.49,.055,.11,0,Math.cos(th)*.645,Math.sin(th)*.645,mats.rubber);te.rotation.x=th;}let mg=mergedMesh(mergeModel(spin),ax);ax.remove(spin);wheels.push(mg);}
 const load=group(g,0,1.72,0),cargoGroups={};
 for(let kind of ['hives','frames','honey']){
  cargoGroups[kind]=[];
  for(let k=0;k<8;k++){
   let a=group(load,(k%2-.5)*1.34,0,Math.floor(k/2)*.91-.02);
   if(kind==='hives'){box(a,1.18,.89,.81,0,.45,0,mats.hive);box(a,1.24,.105,.85,0,.95,0,mats.lid);box(a,1.18,.055,.82,0,.42,0,mats.wood);}
   else if(kind==='frames'){box(a,1.15,.67,.81,0,.36,0,mats.crate);for(let j=0;j<5;j++)box(a,.04,.54,.79,-.46+j*.225,.47,0,mats.wood);}
   else{box(a,1.16,.65,.81,0,.34,0,mats.crate);for(let j=0;j<3;j++)cyl(a,.14,.25,-.29+j*.29,.78,0,mats.honey);}
   batchStatic(a);a.visible=false;cargoGroups[kind].push(a);
  }
 }
 const transfer=group(g);rounded(transfer,.96,.70,.75,0,.35,0,mats.hive,.035);box(transfer,1.03,.09,.8,0,.76,0,mats.lid);transfer.visible=false;
 g.userData.transfer=transfer;g.userData.load=load;g.userData.cargoGroups=cargoGroups;g.userData.wheels=wheels;g.userData.lastPos=null;g.userData.roll=0;let l=label('T'+i,'',.23,'#173c43');l.position.y=4.5;g.add(l);g.userData.tag=l;clickable(g,{type:'truck',id:i},pickOut);return g;}
for(let i=1;i<=C.trucks;i++)trucks.push(truckModel(i));
function person(parent,i,list){const g=group(parent),body=group(g),skin=mat('#b88c69'),out=parent===sceneOut,suit=out?mat('#e4ddc4'):i%2?mat('#557d79'):mat('#7e9b92');rounded(body,.48,.63,.32,0,1.18,0,suit,.12);rounded(body,.44,.32,.31,0,.79,0,suit,.09);ball(body,0,1.72,0,.18,.225,.18,skin);box(body,.36,.07,.34,0,.83,0,mats.dark);if(out){cyl(body,.28,.16,0,1.95,0,mats.wall);cyl(body,.36,.06,0,1.86,0,mats.wall);let hood=cyl(body,.245,.29,0,1.74,0,mat('#b6c2ad'));hood.material.transparent=true;hood.material.opacity=.70;}else{cyl(body,.26,.13,0,1.95,0,mats.hat);cyl(body,.31,.06,0,1.87,0,mats.hat);}
 batchStatic(body);
 const arms=[],legs=[];for(let side of [-1,1]){let arm=group(g,side*.285,1.43,0);rounded(arm,.17,.36,.17,0,-.20,0,suit,.075);let fore=group(arm,0,-.37,0);rounded(fore,.145,.29,.145,0,-.15,0,suit,.062);ball(fore,0,-.31,0,.075,.085,.075,out?mats.wall:skin);arm.rotation.z=-side*.12;arms.push({arm,fore});
 let leg=group(g,side*.134,.77,0);rounded(leg,.19,.61,.21,0,-.30,0,out?suit:mats.dark,.07);rounded(leg,.22,.15,.35,0,-.68,-.075,mats.black,.05);legs.push(leg);}
 const payload=group(g,0,1.02,-.52);box(payload,.68,.48,.52,0,0,0,mats.hive);box(payload,.73,.07,.55,0,.27,0,mats.lid);payload.visible=false;let l=label('W'+i,'',.12);l.position.y=2.5;g.add(l);g.userData={...g.userData,arms,legs,tag:l,payload};clickable(g,{type:'worker',id:i},list);return g;}
function animatePerson(g,active,phase,offset,cycle=0,carry=false){
 const v=cycle*2*Math.PI*5,arms=g.userData.arms,legs=g.userData.legs;
 for(let j=0;j<2;j++){let side=j?1:-1;
  arms[j].arm.rotation.x=carry?1.04:active&&phase==='walk'?.50*Math.sin(v+side*Math.PI/2):active?-0.54-.29*Math.sin(v+side*.7):0;
  arms[j].fore.rotation.x=carry?.62:active&&phase==='walk'?-.24:active?-.70-.20*Math.cos(v+side*.4):-.1;
  legs[j].rotation.x=active&&phase==='walk'?.48*Math.sin(v+side*Math.PI/2):0;
 }
 g.userData.payload.visible=carry;g.userData.tag.visible=showLabels&&cameraMode!=='ground'&&roomView!=='walk';
}
for(let i=1;i<=C.workers;i++){peopleOut.push(person(sceneOut,i,pickOut));peopleIn.push(person(sceneIn,i,pickIn));}
// Warehouse cutaway: the working floor is intentionally separated into an incoming side,
// processing side and dry storage side, with a continuous forklift and pedestrian aisle.
const W=61,H=39;
box(sceneIn,W+.9,.55,H+.9,0,-.32,0,mats.trim,false);box(sceneIn,W,.35,H,0,-.115,0,mats.floor,false);
const wallMat=mat('#e5e3d8');const plinth=mat('#567776');
box(sceneIn,W,5.45,.38,0,2.75,-H/2,wallMat);box(sceneIn,W,.75,.46,0,.43,-H/2,plinth);
box(sceneIn,.42,4.2,H,-W/2,2.08,0,wallMat);box(sceneIn,.46,.75,H,-W/2,.42,0,plinth);
box(sceneIn,.42,.75,H,W/2,.4,0,wallMat);
for(let x=-27;x<=27;x+=9){box(sceneIn,.5,5.6,.55,x,2.77,-H/2+.35,mats.trim);windowPanel(sceneIn,x+3.8,3.75,-H/2+.25,4.4,1.45);}
for(let z=-15;z<18;z+=8){let g=group(sceneIn,-W/2+.24,2.68,z);g.rotation.y=Math.PI/2;windowPanel(g,0,0,0,4.3,1.4);}
for(let x=-28;x<=28;x+=4)box(sceneIn,.045,.013,H,x,.076,0,mat('#949a91'),false);for(let z=-18;z<=18;z+=4)box(sceneIn,W,.013,.045,0,.076,z,mat('#949a91'),false);
const trafficMat=mat('#7c8c86');box(sceneIn,W-1,.018,5.6,0,.086,0,trafficMat,false);
for(let z of [-2.73,2.73])box(sceneIn,W-1,.028,.13,0,.11,z,mats.orange,false);
for(let x=-27;x<=26;x+=8){box(sceneIn,2.2,.025,.13,x,.12,0,mats.white,false);for(let z of [-.33,.33]){let l=box(sceneIn,.88,.027,.13,x+.82,.12,z,mats.white,false);l.rotation.y=z>0?-.7:.7;}}
for(let x of [-27,27])for(let z of [-16,15]){cyl(sceneIn,.12,1.2,x,.6,z,mats.orange);for(let y of [.3,.85])cyl(sceneIn,.125,.17,x,y,z,mats.black);}
// Functional, non-resource fixtures: structural columns, ceiling beams and overhead lighting.
const roofGroup=group(sceneIn);const walkWalls=group(sceneIn);roofGroup.visible=false;walkWalls.visible=false;
const ceilingMat=mat('#c9d0cf',.2,.7);box(roofGroup,W,.32,H,0,6.37,0,ceilingMat,false);
for(let x=-27;x<=27;x+=9){box(roofGroup,.24,.26,H,x,6.10,0,mats.trim,false);for(let z of [-10,0,10]){box(roofGroup,3.8,.11,.48,x,5.97,z,mats.shelf,false);const glow=new T.Mesh(new T.BoxGeometry(3.35,.075,.32),new T.MeshStandardMaterial({color:'#ffffff',emissive:'#fff8e6',emissiveIntensity:.7,roughness:.4}));glow.position.set(x,5.88,z);roofGroup.add(glow);}}
box(walkWalls,W,4.45,.4,0,2.24,H/2-.1,mats.wall);box(walkWalls,.4,4.6,H,W/2-.1,2.3,0,mats.wall);box(walkWalls,W,.76,.43,0,.39,H/2-.1,mats.trim);
for(let j=-23;j<=24;j+=9){let g=group(walkWalls,j,2.9,H/2-.34);g.rotation.y=Math.PI;windowPanel(g,0,0,0,3.2,1.4);}
for(let z=-14;z<16;z+=8){let g=group(walkWalls,W/2-.35,2.8,z);g.rotation.y=-Math.PI/2;windowPanel(g,0,0,0,3.1,1.35);}
for(let x=-27;x<=27;x+=9){for(let z of [-17.8,17.9])box(sceneIn,.33,5.75,.33,x,2.86,z,mats.trim);}
for(let x of [-14,0,14]){const glow=new T.PointLight(0xfff7e8,24,36,1.6);glow.position.set(x,5.6,0);sceneIn.add(glow);}
const workPos={receiving:[-24,-10],opening:[-12,-10],extractor:[0,-10],tank:[17,-10],packing:[16,11],stock:[-22,11],wrapping:[-6,11],shop:[28,11],transport:[-27,-12]};
const stationZones={};function indoorZone(st,x,z,w,d,title,sub){let g=group(sceneIn,x,0,z);box(g,w,.025,d,0,.1,0,mat('#c2cbbf'),false);for(let a of [-1,1]){box(g,w,.023,.085,0,.123,a*d/2,mats.white,false);box(g,.085,.023,d,a*w/2,.123,0,mats.white,false);}const l=label(title,sub,.39);l.position.set(0,4.8,-d/2+.6);g.add(l);g.userData.stationTag=l;stationZones[st]=g;clickable(g,{type:'station',id:st},pickIn);return g;}
function tableFrame(g,w,d,x=0,z=0,h=1.46){box(g,w,.16,d,x,h,z,mats.steel);for(let xx of [-1,1])for(let zz of [-1,1]){box(g,.13,h-.1,.13,x+xx*(w/2-.22),(h-.1)/2,z+zz*(d/2-.22),mats.shelf);}box(g,w-.4,.13,d-.4,x,.37,z,mats.silver);return h;}
function woodenBox(g,x,y,z,w=1.4,d=1.19,h=.64){box(g,w,h,d,x,y+h/2,z,mats.crate);for(let zz of [-1,1])for(let k=0;k<3;k++)box(g,w+.02,.045,.03,x,y+.16+k*(h-.17)/3,z+zz*d/2,mats.wood);for(let xx of [-1,1])box(g,.11,h+.03,d+.04,x+xx*w*.43,y+h/2,z,mats.wood);}
function pallet(g,x,z,w=2.3,d=2){for(let n=0;n<5;n++)box(g,w,.13,.19,x,.15,z+(n-2)*d/5,mats.wood);for(let n=-1;n<=1;n++)box(g,.18,.14,d,x+n*w*.4,.07,z,mats.wood);}
const receiving=indoorZone('receiving',-24,-10,11,12,'الاستلام','تسجيل وتحضير الدفعات');
roller(sceneIn,-25,-H/2+.29,6.5,4.6);
for(let j=0;j<3;j++){let x=(j-1)*3.1;pallet(receiving,x,-1.8,2.5,2.4);for(let k=0;k<4;k++)woodenBox(receiving,x+(k%2-.5)*1.15,.27+Math.floor(k/2)*.62,-1.8,1.05,1.12,.60);}
tableFrame(receiving,3.6,2.2,0,3.6,1.35);box(receiving,1.28,.13,.85,0,1.5,3.6,mats.trim);box(receiving,.7,.62,.13,0,1.86,3.1,mats.dark);box(receiving,.58,.47,.15,0,1.87,3.19,mats.glass);
const opening=indoorZone('opening',-12,-10,11,12,'فتح البراويز','طاولة التهيئة');
for(let z of [-1.9,2.15]){tableFrame(opening,7.8,2.7,0,z);box(opening,6.7,.12,2.2,0,1.64,z,mats.trim);for(let j=0;j<6;j++){let x=(j-2.5)*1.02;box(opening,.81,.10,1.78,x,1.76,z,mats.wood);box(opening,.62,.11,1.57,x,1.80,z,mats.honey);}}
for(let i=0;i<2;i++){let d=cyl(opening,.62,.83,4.25,.42,i*2.0-1,mats.steel);cyl(opening,.65,.14,4.25,.88,i*2-1,mats.trim);}
const extract=indoorZone('extractor',0,-10,11,12,'ماكينة الفرز','8 براويز · 13 دقيقة');
for(let th=0;th<6;th++){let r=th*Math.PI/3;box(extract,.22,1.15,.24,Math.cos(r)*2.05,.58,Math.sin(r)*2.05,mats.shelf);}
cyl(extract,2.30,2.75,0,2.13,0,mats.steel);cyl(extract,2.36,.17,0,3.57,0,mats.shelf);cyl(extract,2.28,.09,0,3.71,0,mats.silver);const rotor=group(extract,0,3.77,0);cyl(rotor,1.97,.10,0,0,0,mats.dark);
for(let k=0;k<8;k++){const th=k*Math.PI/4;let f=group(rotor,Math.cos(th)*1.07,.08,Math.sin(th)*1.07);f.rotation.y=-th+Math.PI/2;box(f,.38,.23,1.34,0,0,0,mats.wood);box(f,.27,.25,1.15,0,.04,0,mats.honey);}cyl(rotor,.25,.25,0,.19,0,mats.silver);
let motor=group(extract,-2.75,0,0);box(motor,.72,1.35,.82,0,.73,0,mats.trim);box(motor,.75,.62,.40,0,1.63,0,mats.glass);box(motor,.16,.14,.04,-.18,1.64,.23,mats.red);box(motor,.16,.14,.04,.12,1.64,.23,mats.worker);
let tap=cyl(extract,.14,1.05,0,1.22,2.53,mats.silver);tap.rotation.x=Math.PI/2;box(extract,.40,.11,.16,0,1.40,2.76,mats.orange);
const tanksZone=indoorZone('tank',17,-10,22,12,'المنضجات','100 كغ لكل منضج');
for(let i=0;i<C.tanks;i++){const x=(i-(C.tanks-1)/2)*5.0;let g=group(tanksZone,x,0,-.9);for(let k=0;k<3;k++){let a=k*Math.PI*2/3;box(g,.18,.67,.18,Math.cos(a)*1.58,.38,Math.sin(a)*1.58,mats.shelf);}cyl(g,1.98,3.48,0,2.35,0,mats.steel);cyl(g,2.05,.22,0,4.15,0,mats.silver);cyl(g,1.98,.12,0,.63,0,mats.shelf);box(g,.86,2.5,.15,0,2.13,1.99,mats.dark);let fill=box(g,.60,1,.12,0,1.0,2.10,mats.honey);tankFill.push(fill);for(let y=1.0;y<=3.5;y+=.5)box(g,.12,.045,.10,.47,y,2.04,mats.white);let pipe=cyl(g,.12,.85,0,.85,2.28,mats.silver);pipe.rotation.x=Math.PI/2;box(g,.31,.1,.11,0,1.02,2.50,mats.orange);let l=label('M'+(i+1),'',.18);l.position.set(0,4.7,0);g.add(l);clickable(g,{type:'tank',id:i},pickIn);}
const pipeRun=cyl(tanksZone,.10,18,0,.64,2.76,mats.silver);pipeRun.rotation.z=Math.PI/2;
const packing=indoorZone('packing',16,11,23,12,'التعبئة','نقاط التعبئة');
for(let i=0;i<C.packing_points;i++){const x=(i-(C.packing_points-1)/2)*5.4;let g=group(packing,x,0,-.4);tableFrame(g,4.8,3.0,0,0);box(g,1.04,1.19,.85,-1.55,2.12,-.7,mats.steel);cyl(g,.38,.80,-1.55,3.11,-.7,mats.steel);cyl(g,.16,.55,-.78,2.2,-.16,mats.silver);for(let j=0;j<8;j++){let x=(j%4-1.5)*.64+.4,z=Math.floor(j/4)*.69-.13;let a=cyl(g,.24,.55,x,1.82,z,mats.honey);cyl(g,.255,.085,x,2.14,z,mats.lid);cyl(g,.245,.17,x,1.78,z,mats.white);}let l=label('P'+(i+1),'',.17);l.position.set(0,3.9,0);g.add(l);packObjects.push(g);clickable(g,{type:'pack',id:i+1},pickIn);}
const shelves=indoorZone('stock',-22,11,15,12,'الخزانات','براويز محمية');
const stockBars=[];let nCab=Math.max(1,Math.ceil(C.storage_capacity/200));for(let i=0;i<nCab;i++){let x=(i%3-1)*4.4,z=nCab>6?Math.floor(i/3)*3.55-3.55:Math.floor(i/3)*4.3-2.25,g=group(shelves,x,0,z);for(let xx of [-1.8,1.8])for(let zz of [-1.18,1.18])box(g,.16,3.8,.16,xx,1.94,zz,mats.shelf);box(g,3.7,.16,2.45,0,3.95,0,mats.silver);box(g,3.55,3.68,.10,0,1.96,-1.15,mats.trim);for(let h=0;h<4;h++){box(g,3.55,.10,2.23,0,.43+h*.87,.0,mats.silver);let row=group(g,0,.56+h*.87,.16);for(let j=0;j<9;j++){box(row,.27,.67,1.75,(j-4)*.34,.31,0,mats.wood);box(row,.22,.57,1.57,(j-4)*.34,.33,0,mats.hive);}stockBars.push(row);}clickable(g,{type:'station',id:'stock'},pickIn);}
const wrap=indoorZone('wrapping',-6,11,14,12,'التغليف','حماية البراويز');
tableFrame(wrap,10.1,3.3,0,-.6);for(let i=0;i<5;i++){let x=(i-2)*1.62;box(wrap,1.35,.22,2.1,x,1.67,-.6,mats.lid);box(wrap,1.25,.10,2.0,x,1.82,-.6,mats.white);}for(let i=0;i<2;i++){let o=cyl(wrap,.33,1.38,-4+i*.9,2.1,-1.75,mats.wall);o.rotation.z=Math.PI/2;}pallet(wrap,4.4,3.2,2.2,2.1);for(let i=0;i<2;i++)woodenBox(wrap,4.4,.28+i*.7,3.2,1.8,1.75,.67);
const exit=indoorZone('shop',28,11,5.4,12,'الشحن','إلى متجر عجلون');pallet(exit,0,0,3.5,3.4);for(let i=0;i<6;i++){let x=(i%2-.5)*1.42,z=(Math.floor(i/2)-1)*.98;woodenBox(exit,x,.26,z,1.31,.90,.69);box(exit,1.18,.05,.83,x,.98,z,mats.honey);}
const jack=group(sceneIn,-25,.08,-3.7);
for(let x of [-.54,.54]){rounded(jack,.26,.12,1.8,x,.18,0,mats.orange,.045);let w=cyl(jack,.13,.15,x,.12,-.64,mats.black);w.rotation.z=Math.PI/2;}
rounded(jack,1.28,.33,.4,0,.31,.95,mats.orange,.08);let handle=box(jack,.1,1.2,.13,0,.96,1.4,mats.trim);handle.rotation.x=.32;rounded(jack,.63,.12,.18,0,1.53,1.6,mats.dark,.04);
const sink=group(sceneIn,10,.05,-17.5);tableFrame(sink,3.8,1.7,0,0,1.35);box(sink,3.2,.11,1.5,0,1.51,0,mats.silver);box(sink,1.3,.05,.95,0,1.57,0,mats.dark);cyl(sink,.08,.55,0,1.76,-.55,mats.silver);let spout=cyl(sink,.07,.55,0,2.01,-.28,mats.silver);spout.rotation.x=Math.PI/2;
const conduit=group(sceneIn);for(let x=-27;x<=27;x+=9){box(conduit,.16,.16,29,x,5.3,0,mats.shelf,false);for(let z of [-9,9])box(conduit,3.3,.12,.12,x,5.3,z,mats.shelf,false);}const safetySign=label('ممر التشغيل','منطقة حركة المعدات',.39,'#344844');safetySign.position.set(0,3.85,1.6);sceneIn.add(safetySign);
function batchStatic(root,protectedSet=new Set()){root.updateWorldMatrix(true,true);const inv=root.matrixWorld.clone().invert(),sets=new Map();
 function visit(node){for(let o of [...node.children]){if(protectedSet.has(o)||o.userData.pick)continue;if(o.isMesh){let m=o.material;if(Array.isArray(m))continue;let geo=o.geometry.index?o.geometry.toNonIndexed():o.geometry.clone();geo.applyMatrix4(new T.Matrix4().multiplyMatrices(inv,o.matrixWorld));let ar=sets.get(m)||[];ar.push({o,geo});sets.set(m,ar);}else if(o.isGroup)visit(o);}}
 visit(root);for(const [material,arr] of sets){if(arr.length<2){arr[0].geo.dispose();continue;}const geo=mergeGeometries(arr.map(x=>x.geo),false);if(!geo){for(let x of arr)x.geo.dispose();continue;}const mesh=new T.Mesh(geo,material);mesh.castShadow=arr.some(x=>x.o.castShadow);mesh.receiveShadow=true;for(let x of arr){x.o.removeFromParent();x.geo.dispose();}root.add(mesh);}
}
for(const g of Object.values(sitePads))batchStatic(g);
for(const o of pickOut){if(o.userData.pick?.type==='site'&&!Object.values(sitePads).includes(o))batchStatic(o);}
const protectedSet=new Set([rotor,...tankFill,...stockBars]);
for(const o of pickIn)if(o.userData.pick?.type==='pack'||o.userData.pick?.type==='tank')batchStatic(o,protectedSet);
for(const o of Object.values(stationZones))batchStatic(o,protectedSet);
function lastLe(arr,tt,key=x=>x.time){let l=0,r=arr.length-1,b=-1;while(l<=r){let m=(l+r)>>1;if(key(arr[m])<=tt+1e-8){b=m;l=m+1}else r=m-1;}return b;}
const hiveHist=Array.from({length:151},()=>[]);for(const m of D.hive_moves)for(const i of m.hives)hiveHist[i].push(m);
const truckHist=Array.from({length:C.trucks+1},()=>[]),workerHist=Array.from({length:C.workers+1},()=>[]),stationHist={},stationTasks={};
for(const tr of D.trucks){truckHist[tr.truck].push(tr);}
for(const r of D.resource_intervals){for(const w of r.workers)workerHist[w].push({...r,isAbsent:false});if(r.absent)workerHist[r.absent].push({...r,isAbsent:true});(stationHist[r.station]??=[]).push(r);}
for(const r of D.tasks)(stationTasks[r.station]??=[]).push(r);
for (const arr of [...truckHist,...workerHist,...Object.values(stationHist)])arr.sort((a,b)=>a.start-b.start);
function current(arr,tt){let i=lastLe(arr,tt,x=>x.start);return i>=0&&arr[i].end>tt?arr[i]:null;}
function snap(){const i=lastLe(D.snapshots,t,x=>x[0]);return D.snapshots[Math.max(i,0)]||[0,0,0,0,0,0,0,Array(C.tanks).fill(0),0,0,0,C.workers,C.trucks,'بداية الدورة'];}
function currentSite(i){let a=hiveHist[i],j=lastLe(a,t);return j<0?'NAIMA':a[j].destination;}
function currentTrip(i){return current(truckHist[i],t);}
const ledgerMap=new Map(D.transport_ledger.map(x=>[x.entity,x]));
const clamp=x=>T.MathUtils.clamp(x,0,1),smooth=x=>{x=clamp(x);return x*x*(3-2*x);};
const fraction=(v,a,b)=>clamp((v-a)/Math.max(.000001,b-a));
function dockPoint(id,i){const p=atRoad(id);p.x+=(i-(C.trucks+1)/2)*6.1;p.z-=13;p.y=surfaceY(p.x,p.z)+.15;return p;}
const dockAngle=Math.PI;
function phaseOf(tr,tt=t){
 const l=ledgerMap.get(tr.entity);
 if(tt<l.service_start)return 'queue';
 if(tt<l.load_start)return 'repair';
 if(tt<l.depart)return 'loading';
 if(tt<l.arrive)return 'outbound';
 if(tt<l.deliver)return 'unloading';
 if(tt<l.end)return 'return';
 return 'done';
}
function phaseProgress(l,phase,tt=t){const b={queue:[l.queue_enter,l.service_start],repair:[l.service_start,l.load_start],loading:[l.load_start,l.depart],outbound:[l.depart,l.arrive],unloading:[l.arrive,l.deliver],return:[l.deliver,l.end]}[phase];return b?fraction(tt,...b):1;}
// Presentation trajectory: exact model timestamps; gradual acceleration and braking.
const driveCache=new Map();
function flat(p){return new T.Vector3(p.x,0,p.z);}
function cubic(a,b,c,d,f){const g=1-f;return a.clone().multiplyScalar(g*g*g).addScaledVector(b,3*g*g*f).addScaledVector(c,3*g*f*f).addScaledVector(d,f*f*f);}
function driveRoute(path,i){const key=path.join('|')+'#'+i;if(driveCache.has(key))return driveCache.get(key);
 const r=routeFor(path),a=flat(dockPoint(path[0],i)),b=flat(dockPoint(path.at(-1),i)),lane=1.55;
 const roadStart=flat(sampleRoute(r,0,lane)),roadEnd=flat(sampleRoute(r,1,lane));
 const n=Math.max(60,Math.ceil(r.total/1.25)),points=[a];
 // Leave each parking bay moving forward, then merge into the correct lane.
 for(let k=1;k<=20;k++)points.push(cubic(a,a.clone().add(new T.Vector3(0,0,7)),roadStart.clone().add(new T.Vector3(0,0,-5)),roadStart,k/20));
 for(let k=1;k<=n;k++)points.push(flat(sampleRoute(r,k/n,lane)));
 // Enter the apron, swing toward the designated bay, then back into it.
 const end=b.clone().add(new T.Vector3(0,0,6.4)),side=i>(C.trucks+1)/2?-1:1;
 const turn=new T.Vector3(b.x+side*4.3,0,b.z+5.2);
 for(let k=1;k<=16;k++)points.push(cubic(roadEnd,roadEnd.clone().add(new T.Vector3(0,0,-4.1)),turn.clone().add(new T.Vector3(side*2,0,1)),turn,k/16));
 for(let k=1;k<=16;k++)points.push(cubic(turn,turn.clone().add(new T.Vector3(-side*3.0,0,-1.7)),end.clone().add(new T.Vector3(0,0,-2.2)),end,k/16));
 const forward=polyRoute(points);const back=polyRoute([end,b]);const data={forward,back,total:forward.total+back.total};driveCache.set(key,data);return data;
}
function easeTravel(f){const edge=.075;f=clamp(f);if(f<edge)return f*f/(2*edge*(1-edge));if(f>1-edge)return 1-(1-f)**2/(2*edge*(1-edge));return (f-edge/2)/(1-edge);}
function drivePose(path,f,i){const r=driveRoute(path,i),d=easeTravel(f)*r.total,reverse=d>=r.forward.total;const seg=reverse?r.back:r.forward,u=reverse?(d-r.forward.total)/r.back.total:d/r.forward.total;
 const p=sampleRoute(seg,u),before=sampleRoute(seg,Math.max(0,u-.003)),after=sampleRoute(seg,Math.min(1,u+.003)),dir=after.sub(before);
 let angle=Math.atan2(-dir.x,-dir.z)+(reverse?Math.PI:0);if(f<=0||f>=1)angle=dockAngle;
 p.y=surfaceY(p.x,p.z)+.15;return {p,angle,reverse};}
const gapPlan=new Map(),resetTrips=new Set();
for(let i=1;i<=C.trucks;i++){let prev=null;for(const tr of truckHist[i]){const from=prev?.origin||'NAIMA',gapStart=prev?.end||0,gap=tr.start-gapStart;if(from!==tr.origin){
 if(gap>0.001){const duration=Math.min(gap,Math.max(8,(S[from].from_shop+S[tr.origin].from_shop)));gapPlan.set(tr.entity,{start:tr.start-duration,end:tr.start,from,to:tr.origin,path:[from,tr.origin],next:tr});}
 else resetTrips.add(tr.entity);
 }prev=tr;}}
function truckPose(i){
 const tr=currentTrip(i);
 if(!tr){const hist=truckHist[i],j=lastLe(hist,t,x=>x.end),next=hist[j+1],o=j<0?'NAIMA':hist[j].origin,gap=next&&gapPlan.get(next.entity);
  if(gap&&t>=gap.start&&t<gap.end){const f=fraction(t,gap.start,gap.end);return {...drivePose(gap.path,f,i),tr:null,load:false,fill:0,phase:'reposition',progress:f,move:gap,site:null};}
  return {p:dockPoint(o,i),angle:dockAngle,tr:null,load:false,fill:0,phase:'parked',progress:0,site:o};}
 const l=ledgerMap.get(tr.entity),phase=phaseOf(tr),f=phaseProgress(l,phase),a=dockPoint(tr.origin,i),b=dockPoint(tr.destination,i);
 if(phase==='repair'||phase==='loading')return {p:a,angle:dockAngle,tr,load:phase==='loading',fill:phase==='loading'?f:0,phase,progress:f,site:tr.origin};
 if(phase==='unloading')return {p:b,angle:dockAngle,tr,load:true,fill:1-f,phase,progress:f,site:tr.destination};
 const returning=phase==='return',path=returning?[...tr.path].reverse():tr.path;
 return {...drivePose(path,f,i),tr,load:!returning,fill:returning?0:1,phase,progress:f,site:null};
}
function groundPosition(g,x,z){g.position.set(x,surfaceY(x,z)+.2,z);}
function workerHandling(g,pose,r,i){
 const index=Math.max(0,r.workers.indexOf(i)),side=index%2?1:-1,loading=pose.phase==='loading';
 const cycles=pose.tr?.cargo==='hives'?Math.max(2,Math.ceil(pose.tr.hives.length/Math.max(1,r.workers.length))):5;
 const cycle=(pose.progress*cycles+index*.31)%1,out=cycle<.5,local=out?cycle*2:2-2*cycle;
 const site=S[pose.site],bay=pose.p;
 // Walk behind the vehicle up to the site staging strip, stay out of the truck chassis.
 const handoff=new T.Vector3(bay.x+side*1.7,0,site.z+16.7),truckRear=new T.Vector3(bay.x+side*1.95,0,bay.z-3.45),a=loading?handoff:truckRear,b=loading?truckRear:handoff;
 const q=smooth(clamp((local-.10)/.80)),loc=a.clone().lerp(b,q);groundPosition(g,loc.x,loc.z);
 const dir=b.clone().sub(a).multiplyScalar(out?1:-1);g.rotation.y=Math.atan2(-dir.x,-dir.z);
 animatePerson(g,true,local>.10&&local<.90?'walk':'work',i,cycle,out);
}
let viewDt=1/60;let oldT=-1,counts={};let lastUI=0,dirty=true,lastShadow=0,renderedMode='',lastRender=0;
function updateWorld(){dirty=true;updateWeather();const ss=snap();counts={};const carried=new Set(),visualCargo=new Set(),visualDelivered=new Map(),sceneCounts={};
 for(let i=1;i<=C.trucks;i++){let a=truckPose(i),tr=trucks[i-1],u=tr.userData,dist=u.lastPos?u.lastPos.distanceTo(a.p):0;tr.position.copy(a.p);tr.position.y+=.015;tr.rotation.y=a.angle;u.tag.visible=showLabels&&(follow===null||follow===i);if(dist<24&&['outbound','return','reposition'].includes(a.phase))u.roll+=(a.reverse?1:-1)*dist/.66;u.lastPos=a.p.clone();for(const wheel of u.wheels)wheel.rotation.x=u.roll;
 for(const [kind,items] of Object.entries(u.cargoGroups))for(const [j,mesh] of items.entries())mesh.visible=!!a.tr&&a.tr.cargo===kind&&j<Math.round(a.fill*items.length);
 u.load.visible=!!a.tr&&a.fill>0;u.transfer.visible=false;
 if(a.tr&&a.tr.cargo==='hives'){
 const ids=a.tr.hives;if(t>=a.tr.depart&&t<a.tr.deliver)for(const h of ids)carried.add(h);
 if(['loading','outbound','unloading'].includes(a.phase)){
  const n=Math.min(ids.length,Math.max(0,Math.floor(a.fill*ids.length+1e-7)));
  for(let j=0;j<n;j++)visualCargo.add(ids[j]);
  if(a.phase==='unloading')for(let j=n;j<ids.length;j++)visualDelivered.set(ids[j],a.tr.destination);
 }
 }}
 for(let i=1;i<=150;i++){const actual=currentSite(i),h=hives[i-1];if(!carried.has(i))counts[actual]=(counts[actual]||0)+1;
 if(visualCargo.has(i)){h.visible=false;continue;}
 const s=visualDelivered.get(i)||actual,n=i-1;let p=atSite(s);let col=n%12,row=Math.floor(n/12),offset=col<6?-1.22:1.22;h.visible=true;h.position.set(p.x+(col-5.5)*1.73+offset,p.y+.25,p.z-8.4+row*1.52);}

 for(const [id,l] of Object.entries(siteLabels)){const count=counts[id]||0;if(count!==l.userData.count){const next=label(labels[id],count+' خلية',.86);next.position.copy(l.position);sitePads[id].add(next);sitePads[id].remove(l);l.material.map.dispose();l.material.dispose();next.userData.count=count;siteLabels[id]=next;}siteLabels[id].visible=showLabels&&(['overview','free'].includes(cameraMode)||(['site','ground'].includes(cameraMode)&&selected.id===id));let ss=cameraMode==='overview'?1:.61;siteLabels[id].scale.set(25*.86*ss,6.9*.86*ss,1);}
 for(let i=1;i<=C.workers;i++){
  const r=current(workerHist[i],t),po=peopleOut[i-1],pi=peopleIn[i-1],hist=workerHist[i],j=lastLe(hist,t,x=>x.end),idleSite=j>=0?hist[j].site:'NAIMA';
  if(i>staffNow()){pi.visible=po.visible=false;continue;}
  const a=r?.truck?truckPose(r.truck):null;
  po.visible=r?!r.isAbsent&&(!!a||r.site!=='WAREHOUSE'):idleSite!=='WAREHOUSE';
  pi.visible=r?!r.isAbsent&&!a&&r.site==='WAREHOUSE':idleSite==='WAREHOUSE';
  po.userData.payload.visible=false;pi.userData.payload.visible=false;
  if(po.visible){
   if(a&&['outbound','return'].includes(a.phase))po.visible=false;
   else if(a&&['loading','unloading'].includes(a.phase))workerHandling(po,a,r,i);
   else {
    const p=a?a.p:atSite(r?.site||idleSite),cy=r?fraction(t,r.start,r.end)*4:0;
    if(r&&!a&&['harvest','prepare'].includes(r.station)){
 const n=Math.max(1,r.workers.length),idx=r.workers.indexOf(i),f=fraction(t,r.start,r.end),row=Math.min(11,Math.floor(f*12)),col=idx%6;groundPosition(po,p.x+(col-2.5)*3.46,p.z-9+row*1.52);po.rotation.y=Math.PI;animatePerson(po,true,'work',i,cy,false);
 }else groundPosition(po,p.x+(i%3-1)*1.7+(r?Math.sin(cy*Math.PI*2)*.7:0),p.z+(a?5:13.7)+(i%2)*1.3);
    po.rotation.y=a?dockAngle:Math.PI;animatePerson(po,!!r,'work',i,cy,false);
   }
  }
  if(pi.visible){let [x,z]=workPos[r?.station]||workPos.receiving,cy=r?(fraction(t,r.start,r.end)*3+i*.13)%1:0,travel=r&&['receiving','stock','wrapping','shop'].includes(r.station);
   const dx=travel?Math.sin(cy*Math.PI*2)*1.3:Math.sin(cy*Math.PI*2)*.15;
   pi.position.set(x+(i%3-1)*1.3+dx,0,z+3+(i%2)*1.25);pi.rotation.y=travel?(Math.cos(cy*Math.PI*2)>0?-Math.PI/2:Math.PI/2):Math.PI;animatePerson(pi,!!r,travel?'walk':'work',i,cy,!!travel&&cy<.5);}
 }
 window.__apiaryInTransit=carried.size;
 // A pallet jack's short illustrative handling motion follows actual receiving jobs, not a new resource.
 const receivingJob=current(stationHist.receiving||[],t);jack.position.z=-3.7+(receivingJob?Math.sin(Math.PI*T.MathUtils.clamp((t-receivingJob.start)/(receivingJob.end-receivingJob.start||1),0,1))*1.8:0);

 for(let j=0;j<tankFill.length;j++){let frac=Math.min(1,Math.max(0,(ss[7][j]||0)/C.tank_capacity));let bar=tankFill[j];bar.scale.y=Math.max(.025,frac*2.5);bar.position.y=.91+bar.scale.y/2;}
 let frac=ss[2]/Math.max(1,C.storage_capacity);for(let j=0;j<stockBars.length;j++)stockBars[j].visible=j<Math.ceil(stockBars.length*frac);
 if(current(stationHist.extractor||[],t)&&playing)rotor.rotation.y=t*.19;
 if(follow&&mode==='outside'&&!cameraTween){const a=truckPose(follow),p=a.p,target=p.clone().add(new T.Vector3(0,1.55,0));if(cameraMode==='chase'||cameraMode==='front'){
  let dir=new T.Vector3(Math.sin(a.angle),0,Math.cos(a.angle)),side=new T.Vector3(dir.z,0,-dir.x),goal=p.clone().addScaledVector(dir,cameraMode==='front'?-10:13).addScaledVector(side,cameraMode==='front'?7:10).add(new T.Vector3(0,cameraMode==='front'?5.4:10.2,0));let factor=cam.position.distanceTo(goal)>45?1:1-Math.exp(-7*viewDt);cam.position.lerp(goal,factor);controls.target.lerp(target,1-Math.exp(-14*viewDt));
 }else {let delta=target.clone().sub(controls.target);if(delta.length()>60){cam.position.add(delta);controls.target.copy(target);}else{delta.multiplyScalar(.20);cam.position.add(delta);controls.target.add(delta);}}}
 // Visible evidence status is updated from the same timestamp.
 updateJourneyUI();updateMiniMap();refreshNav();const d=E[Math.max(0,lastLe(E,t))];$('time').textContent=fmtTime(t);$('stage').textContent=ss[13]||'بداية الدورة';$('hudHives').textContent=(150-carried.size)+' / 150';$('hudTransit').textContent=carried.size+' قيد النقل';$('hudQueue').textContent=ss[10];$('hudWorkers').textContent=Math.max(0,staffNow()-ss[11])+' / '+staffNow();$('hudStock').textContent=ss[2]+' / '+C.storage_capacity;$('hudPacked').textContent=Math.round(ss[8])+' kg';$('hudRisk').textContent=ss[3]+' | '+ss[5];
 $('seek').value=t;$('eventNow').textContent=d?(eventArabic[d.kind]||d.kind)+' • '+(labels[d.site]||station[d.station]||d.station)+' • '+d.entity:'—';
 if(!inspectorSignature||performance.now()-lastUI>180||t===0){lastUI=performance.now();updateInspector(ss);}
}
function fmtTime(v){const dt=new Date(Date.UTC(2026,8,20)+v*60000);return dt.toISOString().slice(0,16).replace('T',' ');}
let inspectorSignature='';
function prop(k,v){return '<div class="prop"><span>'+k+'</span><b>'+esc(v)+'</b></div>'}
function esc(s){return String(s??'—').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));}
function updateInspector(ss){let x=selected,html='',title='التفاصيل',tasks=[];
 if(x.type==='site'){title=labels[x.id]||x.id;html=prop('حالة الموقع',S[x.id].role);
 if(['SHOP','SHOP2'].includes(x.id)&&D.retail){
   const tt=Math.min(t,D.retail.horizon-1e-7),j=lastLe(D.retail.days,tt),sold=j<0?0:(D.retail.days[j].sold[x.id]||0),received=D.retail.deliveries.filter(v=>v.site===x.id&&v.time<=tt).reduce((sum,v)=>sum+v.kg,0);
   html+=prop('المستلم (كغ)',received.toFixed(1))+prop('المباع تجريبيًا (كغ)',sold.toFixed(1))+prop('رصيد العسل (كغ)',Math.max(0,received-sold).toFixed(1))+prop('قدرة البيع اليومية',D.retail.capacity_per_store_day+' كغ')+prop('طلب السوق المشترك',D.retail.demand_per_day+' كغ/يوم')+prop('وقت مبيعات اليوم','18:00 · افتراض تجريبي');if(x.id==='SHOP2')html+=prop(' من المستودع',D.expansion.second_travel+' دقيقة');
 }else html+=prop('خلايا في الموقع',counts[x.id]||0)+prop('من المتجر',S[x.id].from_shop+' دقيقة');if(x.id==='WAREHOUSE')html+='<button id="enterInside" class="accent full">دخول المستودع ↗</button>';}
 if(x.type==='hive'){title='خلية H'+x.id;html=prop('المجموعة',Math.ceil(x.id/30))+prop('آخر موقع',labels[currentSite(x.id)])+prop('حالة مرئية',hives[x.id-1].visible?'بالموقع':'على العربة');}
 if(x.type==='truck'){title='العربة T'+x.id;let a=truckPose(x.id),r=a.tr;html=prop('الحالة',phaseNames[a.phase]||'متاحة')+(a.move?prop('من',labels[a.move.from])+prop('إلى',labels[a.move.to])+prop('ملاحظة','انتقال مرئي غير محسوب'):a.site?prop('الموقع',labels[a.site]):'')+(r?prop('من',labels[r.origin])+prop('إلى',labels[r.destination])+prop('الوجهة الحالية',a.phase==='return'?labels[r.origin]:labels[r.destination])+prop('الحمولة',ledgerMap.get(r.entity).quantity.toFixed(r.cargo==='honey'?1:0)+' '+ledgerMap.get(r.entity).unit)+prop('معرف الرحلة',r.entity)+prop('العمال',r.workers.join(', '))+prop('التسليم',fmtTime(r.deliver))+prop('نسبة السير',Math.round(a.progress*100)+'%'):'');html+='<button id="followTruck" class="full">'+(follow===x.id?'إيقاف التتبع':'تتبع العربة')+'</button>';}
 if(x.type==='worker'){title='العامل W'+x.id;let r=current(workerHist[x.id],t);html=prop('الحالة',x.id>staffNow()?'خارج الفترة الموسمية':r?(r.isAbsent?'غائب':'مشغول'):'متاح / خارج الوردية')+(r?prop('المحطة',station[r.station])+prop('المهمة',r.entity)+(r.truck?prop('العربة','T'+r.truck)+prop('مرحلة النقل',phaseNames[truckPose(r.truck).phase]):'')+prop('الانتهاء',fmtTime(r.end)):'');}
 if(x.type==='station'||x.type==='tank'||x.type==='pack'){
  let st=x.type==='tank'?'tank':x.type==='pack'?'packing':x.id;title=x.type==='tank'?'منضج M'+(x.id+1):x.type==='pack'?'نقطة P'+x.id:(station[st]||st);
  if(st==='tank'){html=prop('السعة المتاحة',C.tank_capacity+' kg')+ss[7].map((q,i)=>prop('M'+(i+1),(q||0).toFixed(1)+' / '+C.tank_capacity+' kg')).join('');}
  else if(st==='stock'){html=prop('المخزّن',ss[2]+' / '+C.storage_capacity)+prop('غير محمي',ss[3])+prop('مغلّف',ss[4])+prop('مصاب',ss[5])+prop('إعادة استخدام',ss[6]);}
  else {let rs=(stationTasks[st]||[]).filter(r=>x.type!=='pack'||r.server===x.id),active=rs.filter(r=>r.start<=t&&t<r.end),queued=rs.filter(r=>r.arrival<=t&&t<r.start);html=prop('في الخدمة',active.length)+prop('في الانتظار',queued.length);if(active.length)html+=prop('الدفعة',active[0].entity)+prop('انتهاء الخدمة',fmtTime(active[0].end));tasks=active.concat(queued).slice(0,5);if(!tasks.length){let upcoming=rs.filter(r=>r.start>=t).slice(0,3);tasks=upcoming;} if(tasks.length){html+='<div class="hint">صفوف الشابتر 3 — انقر للانتقال</div><div class="jobs">'+tasks.map(r=>'<button data-job="'+r.start+'">'+esc(r.entity)+' <small>W '+Math.round(r.wait)+'m</small></button>').join('')+'</div>';}}
 }
 const sig=title+html;if(sig!==inspectorSignature){inspectorSignature=sig;$('inspectTitle').textContent=title;$('inspectBody').innerHTML=html;const ent=$('enterInside');if(ent)ent.onclick=enterWarehouse;const fol=$('followTruck');if(fol)fol.onclick=()=>{if(follow===x.id){follow=null;$('truckSelect').value='';inspectorSignature='';updateInspector(snap());}else followTruck(x.id);};for(const b of $('inspectBody').querySelectorAll('[data-job]'))b.onclick=()=>seek(Number(b.dataset.job));}
}
const phaseNames={reposition:'انتقال فارغ توضيحي',queue:'انتظار الموارد',repair:'إصلاح العربة',loading:'تحميل',outbound:'في الطريق',unloading:'وصلت • تفريغ',return:'تم التسليم • العودة',parked:'متوقفة',done:'اكتملت الرحلة'};
const tripList=[...D.trucks].sort((a,b)=>a.depart-b.depart),firstHive=tripList.find(x=>x.cargo==='hives')||tripList[0];
let routeHighlight=null;
function clearRoute(){if(routeHighlight){sceneOut.remove(routeHighlight);routeHighlight.geometry.dispose();routeHighlight.material.dispose();routeHighlight=null;}}
function paintRoute(tr){clearRoute();const points=[];for(let i=0;i<=150;i++){let p=routePos(tr.path,i/150,0);p.y+=.045;points.push(p);}const curve=new T.CatmullRomCurve3(points);routeHighlight=new T.Mesh(new T.TubeGeometry(curve,160,.075,5,false),new T.MeshBasicMaterial({color:'#e6ba50',transparent:true,opacity:.92}));sceneOut.add(routeHighlight);}
const phaseRows=[['queue_enter','طلب النقل A'],['service_start','حجز الموارد B'],['load_start','بدء التحميل'],['depart','المغادرة'],['arrive','الوصول'],['deliver','التسليم'],['end','نهاية الخدمة E']];
let journeySignature='';
const eventArabic={SIM_START:'بداية الدورة',STAGE:'مرحلة تشغيلية',QUEUE_ENTER:'طلب موارد / دخول الطابور',SERVICE_START:'بدء الخدمة',SERVICE_END:'انتهاء الخدمة',LOAD_START:'بدء التحميل',TRAVEL_START:'انطلاق الشاحنة',UNLOAD_START:'وصول الشاحنة · بدء التفريغ',DELIVER:'اكتمل التفريغ والتسليم',TRUCK_REPAIR:'عطل · إصلاح',HARVEST_DONE:'اكتمل القطف',HARVEST_SKIPPED:'تعذّر القطف',FRAMES_RECEIVED:'استلام البراويز',EXTRACT_DONE:'انتهاء الفرز',TANK_FILL:'انتقال العسل للمنضج',PACK_DONE:'تمت التعبئة',SHOP_RECEIVED:'استلام المتجر',FRAME_STORED:'تخزين برواز',FRAME_WRAPPED:'تغليف برواز',FRAME_DAMAGED:'إصابة برواز',FRAME_WAIT:'برواز ينتظر الحماية',FRAME_REUSE:'إعادة استخدام البرواز',QUEUE_CANCEL:'إلغاء الطلب',WEATHER_SEVERE:'مطر وثلوج · تأجيل'};
function fleetUI(){const card=$('fleetStatus');if(!card)return;const h=Array.from({length:C.trucks},(_,j)=>{const a=truckPose(j+1),r=a.tr,label=a.move?labels[a.move.from]+' → '+labels[a.move.to]:r?labels[a.phase==='return'?r.destination:r.origin]+' → '+labels[a.phase==='return'?r.origin:r.destination]:labels[a.site]||'—';return '<button class="fleetRow" data-truck="'+(j+1)+'"><strong>T'+(j+1)+'</strong><span>'+esc(phaseNames[a.phase])+'<small>'+esc(label)+'</small></span></button>';}).join('');if(card.innerHTML!==h){card.innerHTML=h;for(const b of card.querySelectorAll('button'))b.onclick=()=>{if(tour)stopTour();journey=null;clearRoute();$('journeySelect').value='';followTruck(Number(b.dataset.truck));};}}
let activeRouteSignature='';
function updateJourneyUI(){
 fleetUI();
 const tracked=follow?truckPose(follow):null,active=journey||tracked?.tr,routeSig=mode==='outside'?(active?.entity||tracked?.move?.next?.entity||''):'';
 if(routeSig!==activeRouteSignature){activeRouteSignature=routeSig;if(active)paintRoute(active);else if(tracked?.move)paintRoute({path:tracked.move.path});else clearRoute();}

 const tr=journey||(follow?currentTrip(follow):null);
 if(!tr){$('journeyCard').hidden=true;journeySignature='';return;}
 const l=ledgerMap.get(tr.entity),phase=phaseOf(tr),progress=phaseProgress(l,phase);
 $('journeyCard').hidden=false;
 $('journeyTitle').textContent=(phase==='return'?labels[tr.destination]+' ← '+labels[tr.origin]:labels[tr.origin]+' ← '+labels[tr.destination]);
 $('journeyInfo').textContent=(phase==='queue'?'العربة لاحقًا T':'T')+tr.truck+' · '+l.quantity.toFixed(l.cargo==='honey'?1:0)+' '+({hives:'خلية',frames:'برواز',honey:'كغ عسل'}[l.cargo])+' · '+phaseNames[phase];
 $('journeyProgress').style.width=100*progress+'%';
 const ends={queue:l.service_start,repair:l.load_start,loading:l.depart,outbound:l.arrive,unloading:l.deliver,return:l.end,done:l.end};$('journeyClock').textContent='متبقي '+Math.max(0,Math.ceil(ends[phase]-t))+' د. محاكاة';
 $('journeyAction').textContent=({queue:'انتظار توفر الطاقم والشاحنة',repair:'الشاحنة ثابتة حتى انتهاء الإصلاح',loading:'تحميل تدريجي في '+labels[tr.origin],outbound:'تتجه إلى '+labels[tr.destination],unloading:'وصلت إلى '+labels[tr.destination]+' · تتوقف حتى انتهاء التفريغ',return:'العودة فارغة إلى '+labels[tr.origin],done:'الرحلة اكتملت وأصبحت الموارد متاحة'})[phase]+(resetTrips.has(tr.entity)&&phase==='loading'?' · تخصيص مباشر من المحرك':'');
 $('journeyModel').textContent='W '+l.wait.toFixed(0)+' | S '+l.service.toFixed(0)+' | T '+l.system.toFixed(0)+' min';
 const sig=tr.entity+'|'+phase;
 if(sig!==journeySignature){journeySignature=sig;
  $('journeyPhases').innerHTML=['queue','repair','loading','outbound','unloading','return','done'].filter(k=>k!=='repair'||l.repair>0).map(k=>'<span class="phaseChip '+(k===phase?'active':'')+'">'+({queue:'انتظار',repair:'إصلاح',loading:'تحميل',outbound:'نقل',unloading:'وصول / تفريغ',return:'عودة',done:'انتهاء'}[k])+'</span>').join('');
  $('journeyEvents').innerHTML=phaseRows.map(([k,label])=>'<button data-event="'+k+'" class="'+(t>=l[k]?'passed':'')+'"><span>'+label+'</span><small>#'+l.event_ids[k]+' · '+fmtTime(l[k])+'</small></button>').join('');
  for(const b of $('journeyEvents').querySelectorAll('button'))b.onclick=()=>{$('tripDetails').open=false;journey=tr;seek(l[b.dataset.event],true);followTruck(tr.truck);paintRoute(tr);$('journeySelect').value=String(tripList.indexOf(tr));};
 }
}
function setPlaying(value){playing=value;$('play').textContent=playing?'Ⅱ إيقاف':'▶ تشغيل';}
function seek(v,keepJourney=false){if(!keepJourney){if(tour)stopTour();journey=null;clearRoute();$('journeySelect').value='';}t=Math.max(0,Math.min(D.end,Number(v)));setPlaying(false);updateWorld();}
function followTruck(id,close=true){if(mode==='inside')exitWarehouse();controls.minDistance=3;controls.maxDistance=650;follow=id;selected={type:'truck',id};let a=truckPose(id),p=a.p,dir=new T.Vector3(Math.sin(a.angle),0,Math.cos(a.angle)),side=new T.Vector3(dir.z,0,-dir.x);if(close)viewAt(p.clone().addScaledVector(dir,13).addScaledVector(side,10).add(new T.Vector3(0,10.2,0)),p.clone().add(new T.Vector3(0,1.55,0)),'chase',true);$('truckSelect').value=String(id);$('modeTitle').textContent='تتبع الشاحنة T'+id;inspectorSignature='';updateWorld();}
function startJourney(tr,fromLoading=true,inTour=false){if(!tr)return;if(!inTour&&tour)stopTour();if(mode==='inside')exitWarehouse();journey=tr;seek(fromLoading?ledgerMap.get(tr.entity).service_start:tr.depart,true);paintRoute(tr);$('journeySelect').value=String(tripList.indexOf(tr));followTruck(tr.truck,true);setPlaying(true);last=performance.now();}
function advanceJourney(dt){
 const l=ledgerMap.get(journey.entity),p=phaseOf(journey);
 if(p==='done'){setPlaying(false);return;}
 const ph={queue:[l.queue_enter,l.service_start,3],repair:[l.service_start,l.load_start,5],loading:[l.load_start,l.depart,9],outbound:[l.depart,l.arrive,15],unloading:[l.arrive,l.deliver,10],return:[l.deliver,l.end,12]}[p];
 const rate=Math.max(.00001,(ph[1]-ph[0])/ph[2]);t=Math.min(ph[1],t+rate*dt);
 if(t>=l.end-1e-6){t=l.end;setPlaying(false);}
}
// A guided annual tour uses representative REAL intervals, in chronological order.
// It never manufactures tasks, changes model durations or rewrites event history.
let tour=null,tourIndex=-1,tourSteps=[];
function createTour(){
 const list=[],used=new Set();
 function task(r,title){if(r&&!used.has(r.entity+'|'+r.station)){used.add(r.entity+'|'+r.station);list.push({start:r.start,end:r.end,site:r.site,station:r.station,title,entity:r.entity});}}
 function trip(r){if(r&&!used.has(r.entity)){used.add(r.entity);list.push({start:r.start,end:r.end,trip:r,site:r.origin,title:({hives:'نقل الخلايا',frames:'نقل البراويز',honey:'تسليم العسل'})[r.cargo]+' · '+labels[r.origin]+' ← '+labels[r.destination]});}}
 // First representative operation per station, then real transport for every annual stage/route.
 for(const st of ['harvest','prepare','wrapping'])task((stationHist[st]||[])[0],station[st]);
 const framesTrip=tripList.find(r=>r.cargo==='frames');trip(framesTrip);
 let cursor=framesTrip?.end||0;
 for(const st of ['opening','extractor','packing']){const r=(stationHist[st]||[]).find(x=>x.start>=cursor);if(r){task(r,station[st]);cursor=r.end;}else task((stationHist[st]||[])[0],station[st]);}
 trip(tripList.find(r=>r.cargo==='hives'));trip(tripList.find(r=>r.cargo==='honey'&&r.start>=cursor)||tripList.find(r=>r.cargo==='honey'));
 const unique=new Set();for(const tr of tripList){let k=tr.cargo+'|'+tr.origin+'|'+tr.destination;if(!unique.has(k)){unique.add(k);trip(tr);}}
 for(const stage of D.stages){let q=(stationHist.harvest||[]).find(r=>r.start>=stage.actual&&r.start<stage.actual+7*1440);if(q)task(q,stage.stage);}
 for(const kind of ['FRAME_STORED','FRAME_DAMAGED','HARVEST_SKIPPED','WEATHER_SEVERE']){const e=E.find(x=>x.kind===kind);if(e)list.push({start:e.time,end:e.time,site:e.site,station:e.station,event:e,title:eventArabic[kind]});}
 list.sort((a,b)=>a.start-b.start||Number(!!b.trip)-Number(!!a.trip));
 // Do not rewind time when intervals overlap; transport clips are always shown in full.
 const result=[];for(const q of list){let prev=result.at(-1);if(prev&&q.start<prev.end){if(q.trip&&!prev.trip){prev.end=q.start;if(prev.end<=prev.start)result.pop();}else if(q.trip&&prev.trip){continue;}else if(q.end>prev.end&&!q.event){q.start=prev.end;}else continue;}result.push(q);}
 return result;
}
function updateTourUI(){const el=$('tourStatus');el.hidden=!tour;if(!tour)return;const q=tourSteps[tourIndex];$('tourTitle').textContent=(tourIndex+1)+' / '+tourSteps.length+' · '+q.title;$('tourTimes').textContent=fmtTime(q.start)+' — '+fmtTime(q.end)+(q.trip?' · رحلة كاملة':' · '+(q.event?'حدث فعلي':'عملية فعلية'));$('tourSelect').value=String(tourIndex);}
function stopTour(){tour=null;tourIndex=-1;$('tourStatus').hidden=true;$('tourButton').textContent='▶ عرض العمليات';}
function tourGo(i){if(i<0||i>=tourSteps.length){stopTour();setPlaying(false);return;}tour={hold:0};tourIndex=i;const q=tourSteps[i];if(q.trip){startJourney(q.trip,true,true);}else{
 if(mode==='inside')exitWarehouse();journey=null;clearRoute();follow=null;seek(q.start,true);
 if(q.site==='WAREHOUSE'){enterWarehouse();if(stationZones[q.station])focusStation(q.station,false);}
 else {focusSite(S[q.site]?q.site:'NAIMA',true);}
 setPlaying(true);
 }
 $('tourButton').textContent='■ إيقاف العرض';updateTourUI();}
function advanceTour(dt){const q=tourSteps[tourIndex];if(!q)return;if(q.trip){advanceJourney(dt);if(t>=q.end-1e-6){setPlaying(true);tour.hold+=dt;}}
 else if(t<q.end){t=Math.min(q.end,t+Math.max(.001,(q.end-q.start)/12)*dt);}else tour.hold+=dt;
 if(tour.hold>=2){tourGo(tourIndex+1);}
}
function advanceCalendar(dt){
 let v=Number($('speed').value),smart=$('speed').value==='smart';if(smart)v=1440;
 if(smart){for(const r of tripList){if(t<r.start||t>=r.end)continue;const l=ledgerMap.get(r.entity),p=phaseOf(r);let duration={repair:l.repair,loading:l.load,outbound:l.outbound,unloading:l.unload,return:l.return_min}[p];if(duration>0)v=Math.min(v,duration/(p==='loading'||p==='unloading'?7:9));}}
 if(smart&&mode==='inside'){for(const st of ['opening','extractor','packing','wrapping']){const r=current(stationHist[st]||[],t);if(r)v=Math.min(v,Math.max(.05,(r.end-r.start)/6));}}
 let next=Math.min(D.end,t+v*dt);
 if(smart&&mode==='inside'){for(const st of ['opening','extractor','packing','wrapping']){const a=stationHist[st]||[],j=lastLe(a,t,x=>x.start);for(const q of [a[j]?.end,a[j+1]?.start])if(q>t+1e-7&&q<next)next=q;}}
 if(smart)for(const l of D.transport_ledger)for(const boundary of [l.service_start,l.load_start,l.depart,l.arrive,l.deliver,l.end])if(boundary>t+1e-7&&boundary<next)next=boundary;
 t=next;if(t>=D.end)setPlaying(false);
}
function viewAt(position,target,kind,instant=false){cameraMode=kind;controls.enabled=kind!=='free';cameraTween=null;$('cameraSelect').value=kind;$('cameraHint').textContent=kind==='free'?'يسار: نظر · يمين: حركة · عجلة: أمام/خلف · وسط: ارتفاع':['ground','walk'].includes(kind)?'WASD أو الأسهم للحركة · اسحب لتدوير الكاميرا':'اسحب للتدوير · عجلة للتقريب';$('freeCamera').setAttribute('aria-pressed',String(kind==='free'));refreshFreeHint();controls.enableDamping=true;if(instant||software){cam.position.copy(position);controls.target.copy(target);if(kind==='free')cam.lookAt(controls.target);else controls.update();dirty=true;}else{cameraTween={start:performance.now(),duration:700,from:cam.position.clone(),targetFrom:controls.target.clone(),to:position.clone(),targetTo:target.clone()};dirty=true;}}
function setRoomView(view,st='extractor',instant=false){roomView=view;roofGroup.visible=view==='walk';walkWalls.visible=view==='walk';safetySign.visible=view!=='walk'&&showLabels;for(const [key,g] of Object.entries(stationZones))g.userData.stationTag.visible=showLabels&&view!=='walk';if(view==='walk'){let [x,z]=workPos[st]||workPos.extractor;let side=z<0?1:-1;let pos=new T.Vector3(T.MathUtils.clamp(x+4,-27,27),3.1,z+side*5.3);viewAt(pos,new T.Vector3(x,1.7,z), 'walk',instant);controls.minDistance=1.0;controls.maxDistance=18;}else{controls.minDistance=4;controls.maxDistance=135;viewAt(new T.Vector3(31,40,45),new T.Vector3(0,0,1),'plan',instant);}renderer.shadowMap.needsUpdate=true;dirty=true;}
function focusStation(st,walk=roomView==='walk'){if(mode!=='inside')enterWarehouse();selected={type:'station',id:st};$('stationSelect').value=st;inspectorSignature='';if(walk)setRoomView('walk',st);else{let p=workPos[st]||workPos.extractor;roomView='plan';roofGroup.visible=false;walkWalls.visible=false;viewAt(new T.Vector3(p[0]+12,13,p[1]+14),new T.Vector3(p[0],1.3,p[1]),'plan');}updateWorld();}
function enterWarehouse(){if(mode==='inside')return;previousOutdoor={p:cam.position.clone(),target:controls.target.clone(),type:cameraMode};mode='inside';follow=null;$('truckSelect').value='';journey=null;clearRoute();$('journeySelect').value='';setPlaying(false);$('warehouseBtn').textContent='خروج من المستودع';$('siteSelect').value='WAREHOUSE';$('modeTitle').textContent='المستودع الداخلي';selected={type:'station',id:'extractor'};$('stationSelect').value='extractor';$('stationSelect').hidden=false;controls.maxDistance=135;setRoomView('plan','extractor',true);enterFreeCamera();inspectorSignature='';updateWorld();}
function exitWarehouse(){if(mode==='outside')return;mode='outside';roofGroup.visible=false;walkWalls.visible=false;roomView='plan';$('stationSelect').hidden=true;controls.maxDistance=650;controls.minDistance=4;controls.update();$('warehouseBtn').textContent='دخول المستودع';$('modeTitle').textContent='المنطقة التشغيلية';selected={type:'site',id:'WAREHOUSE'};if(previousOutdoor)viewAt(previousOutdoor.p,previousOutdoor.target,previousOutdoor.type,true);else focusSite('WAREHOUSE',true);inspectorSignature='';updateWorld();}
function overview(instant=false){if(mode==='inside')exitWarehouse();follow=null;$('truckSelect').value='';controls.maxDistance=650;viewAt(new T.Vector3(110,410,355),new T.Vector3(0,0,16),'overview',instant===true);$('modeTitle').textContent='الخريطة الإقليمية';updateWorld();}
function focusSite(id,instant=false,groundView=false){if(mode==='inside')exitWarehouse();follow=null;$('truckSelect').value='';let p=atSite(id),target=p.clone().add(new T.Vector3(0,1.4,groundView?-2:4.0));let pos=groundView?new T.Vector3(p.x+9,p.y+3.5,p.z+17):new T.Vector3(p.x+38,p.y+37,p.z+56);controls.maxDistance=650;controls.minDistance=2;viewAt(pos,target,groundView?'ground':'site',instant);selected={type:'site',id};$('siteSelect').value=id;$('modeTitle').textContent=labels[id];inspectorSignature='';updateWorld();}
const ray=new T.Raycaster(),mouse=new T.Vector2();let pressed;
renderer.domElement.addEventListener('pointerdown',ev=>{pressed=ev.button===0?[ev.clientX,ev.clientY]:null;});
renderer.domElement.addEventListener('pointerup',ev=>{if(ev.button!==0||!pressed||Math.hypot(ev.clientX-pressed[0],ev.clientY-pressed[1])>5)return;const b=renderer.domElement.getBoundingClientRect();mouse.set((ev.clientX-b.left)/b.width*2-1,-(ev.clientY-b.top)/b.height*2+1);ray.setFromCamera(mouse,cam);let hits=ray.intersectObjects(mode==='outside'?pickOut:pickIn,true).filter(h=>{let o=h.object;while(o){if(!o.visible)return false;o=o.parent;}return true;});
 if(hits.length){let o=hits[0].object;while(o&&!o.userData.pick)o=o.parent;if(o?.userData.pick){selected=o.userData.pick;inspectorSignature='';if(selected.type==='site'&&selected.id==='WAREHOUSE')enterWarehouse();else if(mode==='inside'&&selected.type==='station'&&roomView==='walk')focusStation(selected.id,true);else updateInspector(snap());}}});
$('seek').max=D.end;$('seek').oninput=()=>seek($('seek').value);$('play').onclick=()=>{if(!tour&&journey&&t>=journey.end){startJourney(journey);return;}setPlaying(!playing);};$('reset').onclick=()=>{follow=null;$('truckSelect').value='';seek(0);overview();};
$('prev').onclick=()=>{const i=lastLe(E,t-0.0001);if(i>=0)seek(E[i].time)};$('next').onclick=()=>{const i=lastLe(E,t);if(i+1<E.length)seek(E[i+1].time)};
$('overview').onclick=overview;$('warehouseBtn').onclick=()=>mode==='outside'?enterWarehouse():exitWarehouse();$('siteSelect').onchange=()=>{if($('siteSelect').value)focusSite($('siteSelect').value);else overview();};
for(const id of Object.keys(S)){let opt=document.createElement('option');opt.value=id;opt.textContent=labels[id];$('siteSelect').appendChild(opt);}
for(const st of D.stages){let opt=document.createElement('option');opt.value=st.actual;opt.textContent=fmtTime(st.actual).slice(0,10)+' • '+st.stage;$('stageSelect').appendChild(opt);}
$('stageSelect').onchange=()=>{if($('stageSelect').value!=='')seek(Number($('stageSelect').value));};
$('warehouseJump').onclick=()=>{const e=E.find(e=>e.kind==='SERVICE_START'&&e.station==='extractor');if(e)seek(e.time);enterWarehouse();};
$('fullscreen').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen?.();
$('truckSelect').onchange=()=>{let v=Number($('truckSelect').value);if(!v){follow=null;journey=null;clearRoute();updateWorld();return;}if(tour)stopTour();journey=null;clearRoute();$('journeySelect').value='';followTruck(v);};
for(let i=1;i<=C.trucks;i++){let o=document.createElement('option');o.value=i;o.textContent='T'+i;$('truckSelect').appendChild(o);}
for(const [i,r] of tripList.entries()){let o=document.createElement('option');o.value=String(i);o.textContent=fmtTime(r.depart).slice(5,16)+' · T'+r.truck+' · '+labels[r.origin]+' → '+labels[r.destination]+' · '+(r.cargo==='hives'?'خلايا':r.cargo==='frames'?'براويز':'عسل');$('journeySelect').appendChild(o);}
$('journeySelect').onchange=()=>{if($('journeySelect').value!=='')startJourney(tripList[Number($('journeySelect').value)],true);};
$('watchTransport').onclick=()=>startJourney(firstHive,true);
tourSteps=createTour();for(const [i,q] of tourSteps.entries()){let opt=document.createElement('option');opt.value=String(i);opt.textContent=fmtTime(q.start).slice(5,10)+' · '+q.title;$('tourSelect').appendChild(opt);}
$('tourButton').onclick=()=>{if(tour){stopTour();setPlaying(false);}else tourGo(0);};
$('tourSelect').onchange=()=>{if($('tourSelect').value!=='')tourGo(Number($('tourSelect').value));};
$('tourNext').onclick=()=>tourGo(tourIndex+1);
$('tourPrev').onclick=()=>tourGo(Math.max(0,tourIndex-1));
$('nextTrip').onclick=()=>{let idx=journey?tripList.indexOf(journey):-1;let next=idx>=0?tripList[idx+1]:tripList.find(r=>r.depart>t);startJourney(next||firstHive,true);};
const mini=$('miniMap'),mc=mini.getContext('2d');let miniHits=[],navSignature='';
const navIds=Object.keys(S); const stationIds=['receiving','opening','extractor','tank','packing','stock','wrapping','shop'];
function mapPoint(x,z,w,h){return [12+(x+LAND_W/2)/LAND_W*(w-24),12+(z+LAND_H/2)/LAND_H*(h-24)];}
let miniLast=-10000,miniMode='';function updateMiniMap(){const now=performance.now();if(playing&&miniMode===mode&&now-miniLast<120)return;miniLast=now;miniMode=mode;const w=mini.width,h=mini.height;mc.clearRect(0,0,w,h);mc.fillStyle='#152721';mc.fillRect(0,0,w,h);miniHits=[];
 if(mode==='outside'){mc.lineCap='round';for(const v of edges){mc.beginPath();for(const [i,p] of v.pts.entries()){let [x,y]=mapPoint(p.x,p.z,w,h);i?mc.lineTo(x,y):mc.moveTo(x,y);}mc.strokeStyle='#4c6559';mc.lineWidth=3;mc.stroke();}
 const shown=journey||(follow?currentTrip(follow):null);if(shown){mc.beginPath();for(let k=0;k<=70;k++){let v=routePos(shown.path,k/70);let [x,y]=mapPoint(v.x,v.z,w,h);k?mc.lineTo(x,y):mc.moveTo(x,y);}mc.strokeStyle='#d9b868';mc.lineWidth=3;mc.stroke();}
 for(const [id,s] of Object.entries(S)){const [x,y]=mapPoint(s.x,s.z,w,h);const active=selected.type==='site'&&selected.id===id;mc.beginPath();mc.arc(x,y,active?6:4.3,0,Math.PI*2);mc.fillStyle=active?'#f4c76c':id==='WAREHOUSE'?'#94c5c7':'#a1bf9e';mc.fill();mc.font='10px Arial';mc.fillStyle='#e6eada';mc.textAlign='center';mc.fillText(labels[id],x,y-9);miniHits.push({x,y,id});}
 for(let i=0;i<trucks.length;i++){const p=trucks[i].position;let [x,y]=mapPoint(p.x,p.z,w,h);mc.fillStyle=follow===i+1?'#f6bd57':'#e5a46d';mc.fillRect(x-2.5,y-2.5,5,5);}
 }else{mc.fillStyle='#5d7968';mc.fillRect(12,12,w-24,h-24);mc.fillStyle='#263d37';mc.fillRect(12,h/2-8,w-24,16);for(const id of stationIds){let [x,z]=workPos[id];let px=12+(x+31)/62*(w-24),py=12+(z+19.5)/39*(h-24);mc.beginPath();mc.arc(px,py,4.5,0,Math.PI*2);mc.fillStyle=selected.id===id?'#efc36b':'#bcd0be';mc.fill();mc.font='10px Arial';mc.fillStyle='#f3f0e7';mc.fillText(station[id],px,py-8);miniHits.push({x:px,y:py,id});}}
}
mini.addEventListener('click',e=>{const r=mini.getBoundingClientRect(),x=(e.clientX-r.left)*mini.width/r.width,y=(e.clientY-r.top)*mini.height/r.height;let target=miniHits.map(q=>({...q,d:Math.hypot(x-q.x,y-q.y)})).sort((a,b)=>a.d-b.d)[0];if(target&&target.d<23){if(mode==='inside')focusStation(target.id,true);else focusSite(target.id);}});
function refreshNav(){let rows=mode==='outside'?navIds:stationIds,sig=mode+selected.id+rows.map(id=>counts[id]||0).join(':');if(sig===navSignature)return;navSignature=sig;$('navTitle').textContent=mode==='outside'?'المواقع':'محطات المستودع';$('navList').innerHTML=rows.map(id=>'<button class="loc '+(selected.id===id?'sel':'')+'" data-nav="'+id+'"><span class="locDot"></span><span>'+esc(mode==='outside'?labels[id]:station[id])+'</span><b>'+(mode==='outside'&&!['SHOP','SHOP2','WAREHOUSE'].includes(id)?counts[id]||0:'›')+'</b></button>').join('');for(const b of $('navList').querySelectorAll('[data-nav]'))b.onclick=()=>{let id=b.dataset.nav;if(mode==='inside')focusStation(id,true);else focusSite(id);};}
for(const id of stationIds){let o=document.createElement('option');o.value=id;o.textContent=station[id];$('stationSelect').appendChild(o);}
$('stationSelect').onchange=()=>{if($('stationSelect').value)focusStation($('stationSelect').value,true);};
$('cameraSelect').onchange=()=>{let k=$('cameraSelect').value;if(k==='free'){enterFreeCamera();return;}if(k==='overview'){overview();return;}if(k==='plan'||k==='walk'){if(mode!=='inside')enterWarehouse();setRoomView(k,selected.type==='station'?selected.id:'extractor');updateWorld();return;}if(k==='truckOrbit'){if(follow){cameraMode='truckOrbit';dirty=true;updateWorld();}else startJourney(firstHive);return;}if(k==='front'||k==='chase'){if(!follow){if(journey)followTruck(journey.truck);else startJourney(firstHive);if(k==='front'){cameraMode='front';$('cameraSelect').value='front';}}else{cameraMode=k;dirty=true;updateWorld();}return;}let id=selected.type==='site'&&S[selected.id]?selected.id:'NAIMA';focusSite(id,false,k==='ground');};
$('toggleLabels').onclick=()=>{showLabels=!showLabels;$('toggleLabels').setAttribute('aria-pressed',String(showLabels));for(const l of sceneOut.children){if(l.isSprite)l.visible=showLabels;}for(const o of pickOut){if(o.userData.pick?.type==='site'){for(const ch of o.children)if(ch.isSprite)ch.visible=showLabels;}}for(const [key,g] of Object.entries(stationZones))g.userData.stationTag.visible=showLabels&&roomView!=='walk';updateWorld();};
$('togglePanels').onclick=()=>{document.body.classList.toggle('hide-panels');$('togglePanels').textContent=document.body.classList.contains('hide-panels')?'إظهار اللوحات':'إخفاء اللوحات';};
renderer.domElement.addEventListener('pointerdown',()=>{cameraTween=null;if(cameraMode==='chase'||cameraMode==='front'){cameraMode='truckOrbit';$('cameraSelect').value='truckOrbit';}});
// Free camera: independent of the simulation clock and of moving vehicles.
function refreshFreeHint(){const el=$('freeHint');if(el)el.hidden=cameraMode!=='free';}
function enterFreeCamera(){
 cameraTween=null;follow=null;$('truckSelect').value='';cameraMode='free';controls.enabled=false;
 if(mode==='inside'){
  roomView='plan';roofGroup.visible=false;walkWalls.visible=false;safetySign.visible=showLabels;
  for(const g of Object.values(stationZones))g.userData.stationTag.visible=showLabels;
 }
 $('cameraSelect').value='free';$('freeCamera').setAttribute('aria-pressed','true');
 $('modeTitle').textContent=mode==='inside'?'المستودع · كاميرا حرة':'تجول حر في المنطقة';
 $('cameraHint').textContent='يسار: نظر · يمين: حركة · عجلة: أمام/خلف · وسط: ارتفاع';refreshFreeHint();
 cam.lookAt(controls.target);inspectorSignature='';updateWorld();dirty=true;
}
const motion={yaw:0,pitch:0,move:new T.Vector3()};
function glide(dt){
 if(cameraMode!=='free'){motion.yaw=motion.pitch=0;motion.move.set(0,0,0);return;}
 const f=1-Math.exp(-19*Math.min(.15,dt));
 if(Math.abs(motion.yaw)+Math.abs(motion.pitch)>.015){
  freeLook(motion.yaw*f,motion.pitch*f);motion.yaw*=1-f;motion.pitch*=1-f;
 }
 if(motion.move.lengthSq()>.000001){freeMove(motion.move.clone().multiplyScalar(f));motion.move.multiplyScalar(1-f);}
}
function freeDirection(){return cam.getWorldDirection(new T.Vector3()).normalize();}
function freeClamp(p){
 if(mode==='inside'){p.x=T.MathUtils.clamp(p.x,-38,38);p.z=T.MathUtils.clamp(p.z,-29,29);p.y=T.MathUtils.clamp(p.y,1.45,58);}
 else{p.x=T.MathUtils.clamp(p.x,-355,355);p.z=T.MathUtils.clamp(p.z,-315,315);p.y=T.MathUtils.clamp(p.y,surfaceY(p.x,p.z)+1.6,310);}
 return p;
}
function freeMove(delta){
 const dir=freeDirection();cam.position.copy(freeClamp(cam.position.clone().add(delta)));
 controls.target.copy(cam.position).addScaledVector(dir,12);cam.lookAt(controls.target);dirty=true;
}
function freeLook(dx,dy){
 const d=freeDirection(),yaw=Math.atan2(d.x,d.z)-dx*.004,pitch=T.MathUtils.clamp(Math.asin(T.MathUtils.clamp(d.y,-1,1))-dy*.004,-1.47,1.47);
 const next=new T.Vector3(Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch));
 controls.target.copy(cam.position).addScaledVector(next,12);cam.lookAt(controls.target);dirty=true;
}
function freeScale(){return mode==='inside'?T.MathUtils.clamp(cam.position.y*.012,.035,.32):T.MathUtils.clamp((cam.position.y-surfaceY(cam.position.x,cam.position.z))*.012,.05,1.7);}
const freeCanvas=renderer.domElement;let freePointer=null;
freeCanvas.addEventListener('contextmenu',ev=>ev.preventDefault());
freeCanvas.addEventListener('pointerdown',ev=>{
 if(cameraMode!=='free'||![0,1,2].includes(ev.button))return;
 freePointer={id:ev.pointerId,b:ev.button,x:ev.clientX,y:ev.clientY};
 freeCanvas.setPointerCapture(ev.pointerId);if(ev.button!==0)ev.preventDefault();
});
freeCanvas.addEventListener('pointermove',ev=>{
 if(cameraMode!=='free'||!freePointer||ev.pointerId!==freePointer.id)return;
 const dx=ev.clientX-freePointer.x,dy=ev.clientY-freePointer.y,b=freePointer.b;freePointer.x=ev.clientX;freePointer.y=ev.clientY;
 if(b===0){motion.yaw+=dx;motion.pitch+=dy;return;}
 const k=freeScale(),dir=freeDirection();dir.y=0;dir.normalize();
 const right=new T.Vector3(-dir.z,0,dir.x);
 if(b===2)motion.move.add(right.multiplyScalar(dx*k*.64).addScaledVector(dir,-dy*k*.64));
 else motion.move.y-=dy*k*.68;
});
function finishFreePointer(ev){if(freePointer&&ev.pointerId===freePointer.id){freePointer=null;if(freeCanvas.hasPointerCapture(ev.pointerId))freeCanvas.releasePointerCapture(ev.pointerId);}}
freeCanvas.addEventListener('pointerup',finishFreePointer);freeCanvas.addEventListener('pointercancel',finishFreePointer);freeCanvas.addEventListener('lostpointercapture',()=>freePointer=null);
freeCanvas.addEventListener('wheel',ev=>{
 if(cameraMode!=='free')return;ev.preventDefault();const units=ev.deltaMode===1?16:ev.deltaMode===2?100:1,step=T.MathUtils.clamp(-ev.deltaY*units,-180,180)*freeScale()*.9;
 motion.move.addScaledVector(freeDirection(),step*.56);
},{passive:false});
$('freeCamera').onclick=enterFreeCamera;
$('winterJump').onclick=()=>{
 if(!winterEvent)return;motion.yaw=motion.pitch=0;motion.move.set(0,0,0);
 if(mode==='inside')exitWarehouse();
 seek(winterEvent.time);focusSite('RAJIB',true,true);enterFreeCamera();
};
$('helpView').onclick=()=>$('guide').showModal();
$('closeHelp').onclick=()=>$('guide').close();
const marks=$('timelineMarks');for(const stage of D.stages){let b=document.createElement('button');b.type='button';b.className='timelineMark';b.title=stage.stage+' · '+fmtTime(stage.actual);b.style.left=100*stage.actual/D.end+'%';b.onclick=()=>seek(stage.actual);marks.appendChild(b);}
$('qualitySelect').value=quality;$('qualitySelect').onchange=()=>applyQuality($('qualitySelect').value);applyQuality(quality);
const keys=new Set();renderer.domElement.tabIndex=0;renderer.domElement.addEventListener('pointerdown',()=>renderer.domElement.focus());window.addEventListener('keydown',ev=>{if(['walk','ground','free'].includes(cameraMode)&&['w','a','s','d','q','e','arrowup','arrowdown','arrowleft','arrowright'].includes(ev.key.toLowerCase())&&!['INPUT','SELECT','TEXTAREA'].includes(document.activeElement?.tagName)){keys.add(ev.key.toLowerCase());ev.preventDefault();cameraTween=null;}});window.addEventListener('keyup',ev=>keys.delete(ev.key.toLowerCase()));window.addEventListener('blur',()=>keys.clear());
function keyboardMove(dt){
 if(cameraMode==='free'&&keys.size){
  const f=freeDirection(),right=new T.Vector3(-f.z,0,f.x).normalize(),d=new T.Vector3();
  if(keys.has('w')||keys.has('arrowup'))d.add(f);if(keys.has('s')||keys.has('arrowdown'))d.sub(f);
  if(keys.has('d')||keys.has('arrowright'))d.add(right);if(keys.has('a')||keys.has('arrowleft'))d.sub(right);
  if(keys.has('e'))d.y+=1;if(keys.has('q'))d.y-=1;
  if(d.lengthSq()){freeMove(d.normalize().multiplyScalar(Math.min(dt,.2)*(mode==='inside'?9:25)));return true;}return false;
 }
 if(!keys.size||!['walk','ground'].includes(cameraMode))return false;let forward=controls.target.clone().sub(cam.position);forward.y=0;if(forward.lengthSq()<1e-6)return false;forward.normalize();const side=new T.Vector3(forward.z,0,-forward.x),move=new T.Vector3();if(keys.has('w')||keys.has('arrowup'))move.add(forward);if(keys.has('s')||keys.has('arrowdown'))move.sub(forward);if(keys.has('d')||keys.has('arrowright'))move.sub(side);if(keys.has('a')||keys.has('arrowleft'))move.add(side);if(move.lengthSq()===0)return false;move.normalize().multiplyScalar(Math.min(dt,.2)*3.2);let next=cam.position.clone().add(move);if(mode==='inside'){next.x=T.MathUtils.clamp(next.x,-28.8,28.8);next.z=T.MathUtils.clamp(next.z,-17.6,17.6);next.y=3.05;}else{next.x=T.MathUtils.clamp(next.x,-185,185);next.z=T.MathUtils.clamp(next.z,-163,163);next.y=surfaceY(next.x,next.z)+3.2;}let shift=next.clone().sub(cam.position);cam.position.copy(next);controls.target.add(shift);dirty=true;return true;}
controls.addEventListener('change',()=>dirty=true);
function resize(){dirty=true;renderer.setSize(root.clientWidth,root.clientHeight);cam.aspect=root.clientWidth/Math.max(1,root.clientHeight);cam.updateProjectionMatrix();}window.addEventListener('resize',resize);new ResizeObserver(resize).observe(root);
function animate(now){requestAnimationFrame(animate);let delta=last?Math.max(0,Math.min(.85,(now-last)/1000)):0;last=now;viewDt=Math.min(.13,Math.max(.001,delta));glide(viewDt);if(playing){if(tour)advanceTour(Math.min(.16,delta));else if(journey)advanceJourney(Math.min(.16,delta));else advanceCalendar(delta);}let changed=t!==oldT;if(changed||(follow&&playing)){updateWorld();oldT=t;}if(cameraTween){let q=T.MathUtils.clamp((now-cameraTween.start)/cameraTween.duration,0,1),ease=q*q*(3-2*q);cam.position.lerpVectors(cameraTween.from,cameraTween.to,ease);controls.target.lerpVectors(cameraTween.targetFrom,cameraTween.targetTo,ease);dirty=true;if(q>=1)cameraTween=null;}keyboardMove(delta);weatherParticles(now);let moved=cameraMode==='free'?false:controls.update();if(renderedMode!==mode||changed&&now-lastShadow>220){renderer.shadowMap.needsUpdate=true;lastShadow=now;}if((dirty||moved||changed||renderedMode!==mode)&&(now-lastRender>(quality==='fast'?28:quality==='balanced'?15:9)||renderedMode!==mode)){sky.position.copy(cam.position);renderer.render(mode==='outside'?sceneOut:sceneIn,cam);dirty=false;renderedMode=mode;lastRender=now;}}
window.apiaryReplay={getTour:()=>tourSteps.map(q=>({start:q.start,end:q.end,title:q.title,station:q.station,trip:q.trip?.entity})),getTripRecords:()=>tripList.map(r=>({entity:r.entity,truck:r.truck,start:r.start,depart:r.depart,arrive:r.arrive,deliver:r.deliver,end:r.end,origin:r.origin,destination:r.destination,cargo:r.cargo})),getLayout:()=>({sites:S,anchors,nodes,edges:edges.map(({a,b})=>[a,b])}),sampleRoad:(path,f)=>routePos(path,f).toArray(),seek,enterWarehouse,exitWarehouse,focusSite,playFirstTrip:()=>startJourney(firstHive),selectTrip:(entity,minute)=>{const tr=tripList.find(x=>x.entity===entity);if(tr){journey=tr;seek(minute,true);paintRoute(tr);followTruck(tr.truck);$('journeySelect').value=String(tripList.indexOf(tr));}},freeCamera:enterFreeCamera,getState:()=>({camera:{x:cam.position.x,y:cam.position.y,z:cam.position.z,quaternion:cam.quaternion.toArray()},time:t,mode,cameraMode,roomView,counts,config:C,playing,follow,journey:journey?.entity,truckPositions:trucks.map(x=>({x:x.position.x,y:x.position.y,z:x.position.z,roll:x.userData.roll})),truckPhases:trucks.map((x,i)=>truckPose(i+1).phase),visualHives:hives.filter(h=>h.visible).length,tourIndex,tourActive:!!tour,cargoFill:trucks.map((x,i)=>truckPose(i+1).fill),inTransit:window.__apiaryInTransit,workerPositions:peopleOut.map(x=>({x:x.position.x,z:x.position.z,visible:x.visible,carrying:x.userData.payload.visible})),activePhase:journey?phaseOf(journey):null})};
if(D.boot?.minute!=null){seek(D.boot.minute);if(D.boot.inside){enterWarehouse();focusStation(D.boot.station||'extractor',false);}else if(D.boot.trip)window.apiaryReplay.selectTrip(D.boot.trip,D.boot.minute);else focusSite('NAIMA',true);}
else if(D.boot?.scenarioStart){
 const june=D.stages.find(x=>x.stage.includes('يونيو'));
 if(D.scenario?.decision==='S1'&&june){seek(june.actual);focusSite('KARIMA',true);enterFreeCamera();$('speed').value='60';setPlaying(true);}
 else if(['S2','S3','S4','S5'].includes(D.scenario?.decision)){
  const job=E.find(e=>e.kind==='SERVICE_START'&&e.station==='extractor'&&(D.scenario.decision!=='S4'||e.entity.startsWith('TYOUN-27'))) || E.find(e=>e.kind==='SERVICE_START'&&e.station==='extractor');
  if(job){seek(job.time);enterWarehouse();$('speed').value='10';setPlaying(true);}else startJourney(firstHive);
 }else startJourney(firstHive);
}else {overview(true);enterFreeCamera();}$('loading').style.display='none';requestAnimationFrame(animate);
