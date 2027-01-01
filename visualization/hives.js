// Shared procedural materials and geometry: keep the 150 hives lightweight.
const geoCache = new Map();
const materialCache = new Map();
function boxGeo(w,h,d){
    const key=[w,h,d].join("/");
    if(!geoCache.has(key))geoCache.set(key,new THREE.BoxGeometry(w,h,d));
    return geoCache.get(key);
}
function material(name,color,roughness=.8,metalness=0){
    if(!materialCache.has(name))materialCache.set(name,new THREE.MeshStandardMaterial({color,roughness,metalness}));
    return materialCache.get(name);
}
function part(parent,w,h,d,mat,x,y,z,shadow=true){
    const o=new THREE.Mesh(boxGeo(w,h,d),mat);
    o.position.set(x,y,z);o.castShadow=shadow;o.receiveShadow=true;parent.add(o);return o;
}
function texCanvas(w,h,paint){
    const c=document.createElement("canvas");c.width=w;c.height=h;paint(c.getContext("2d"),w,h);
    const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;
    t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=4;return t;
}
function seededRandom(seed){
    return ()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
}
let woodMap;
function getWoodMap(){
    if(woodMap)return woodMap;
    woodMap=texCanvas(256,256,(ctx,w,h)=>{
        const rand=seededRandom(821);
        ctx.fillStyle="#c69a59";ctx.fillRect(0,0,w,h);
        for(let y=0;y<h;y+=2){
            ctx.strokeStyle=rand()>.5?"rgba(97,56,29,.16)":"rgba(250,224,165,.22)";
            ctx.beginPath();ctx.moveTo(0,y);ctx.bezierCurveTo(70,y+(rand()-.5)*9,180,y+(rand()-.5)*8,w,y);ctx.stroke();
        }
        for(let i=1;i<3;i++){ctx.fillStyle="#805a36";ctx.fillRect(0,i*h/3-1,w,3);ctx.fillStyle="#dbb377";ctx.fillRect(0,i*h/3+2,w,2);}
        for(let i=0;i<10;i++){ctx.fillStyle="rgba(75,45,24,.23)";ctx.fillRect(3,(i+.5)*h/10,3,3);ctx.fillRect(w-6,(i+.5)*h/10,3,3);}
    });
    return woodMap;
}
function createHive(x,z,id){
    const g=new THREE.Group();
    const woodColors=[0xffe5b8,0xf8d39f,0xdccba6,0xf4e1bc];
    const wood=material("wood-"+(id%4),woodColors[id%4],.87);
    wood.map=getWoodMap();
    const metal=material("hive-roof",0xadb5b7,.52,.55);
    const dark=material("dark-wood",0x725335);
    const paint=material("entrance",0x33352c);
    part(g,1.48,.17,1.35,dark,0,.12,0,false);
    part(g,1.39,1.66,1.28,wood,0,1.06,0);
    part(g,1.56,.14,1.44,metal,0,1.99,0);
    part(g,1.53,.06,1.41,metal,0,2.09,0,false);
    part(g,1.24,.09,.04,paint,0,.29,.653,false);
    part(g,1.30,.10,.33,dark,0,.19,.78,false);
    part(g,.38,.09,.055,dark,0,1.10,.665,false);
    g.position.set(x,0,z);g.userData={type:"hive",id,status:"Waiting"};
    return g;
}
