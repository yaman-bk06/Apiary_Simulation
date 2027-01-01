function createVehicle(x,z,id){
    const truck=new THREE.Group();
    const body=material("truckBody",0xe1a231,.38,.4);
    const trim=material("truckTrim",0x606663,.65,.1);
    const rubber=material("tyre",0x232628,.93);
    const silver=material("rim",0xa3adb0,.4,.65);
    const glass=material("truckGlass",0x355d72,.22,.45);
    const black=material("grille",0x292e2e,.7);
    const lamp=material("truckLamp",0xffedc9,.31);lamp.emissive=new THREE.Color(0xffe4aa);
    const red=material("tailLamp",0xb93023,.32);
    const bed=material("truckBed",0x817a6e,.83,.22);
    part(truck,2.75,.38,6.35,black,0,.78,0);
    part(truck,2.93,.22,3.95,bed,0,1.21,-1.19);
    for(const side of [-1,1]){
        part(truck,.12,.46,3.95,body,side*1.46,1.55,-1.19);
        part(truck,.08,.08,3.95,silver,side*1.46,1.81,-1.19,false);
        part(truck,.2,.4,.22,trim,side*1.44,1.56,-3.11,false);
    }
    part(truck,2.93,.46,.11,body,0,1.55,-3.15);
    part(truck,2.82,1.06,2.24,body,0,1.56,1.91);
    part(truck,2.79,1.11,1.98,body,0,2.42,1.91);
    part(truck,2.60,.12,1.89,body,0,3.03,1.91);
    part(truck,2.45,.72,.06,glass,0,2.51,2.94,false);
    part(truck,2.48,.72,.06,glass,0,2.51,.89,false);
    for(const side of [-1,1]){
        part(truck,.055,.71,1.49,glass,side*1.41,2.49,1.9,false);
        part(truck,.07,.12,.34,trim,side*1.43,1.87,1.87,false);
        part(truck,.46,.09,.09,trim,side*1.59,2.18,2.61,false);
        part(truck,.18,.36,.24,trim,side*1.83,2.26,2.61,false);
        part(truck,.53,.32,.09,lamp,side*.98,1.6,3.08,false);
        part(truck,.43,.25,.09,red,side*1.12,1.15,-3.22,false);
    }
    part(truck,1.33,.44,.10,black,0,1.64,3.09,false);
    for(let i=0;i<4;i++)part(truck,1.25,.034,.12,silver,0,1.49+i*.105,3.12,false);
    part(truck,2.98,.21,.29,trim,0,1.10,3.14);
    part(truck,2.98,.21,.23,trim,0,1.03,-3.21);
    const wheels=[];
    const tyreGeo=new THREE.CylinderGeometry(.66,.66,.43,20);
    const rimGeo=new THREE.CylinderGeometry(.31,.31,.46,16);
    for(const a of [-1,1])for(const b of [-2.15,2.05]){
        const wheel=new THREE.Group();wheel.position.set(a*1.46,.66,b);
        let t=new THREE.Mesh(tyreGeo,rubber);t.rotation.z=Math.PI/2;t.castShadow=true;wheel.add(t);
        let r=new THREE.Mesh(rimGeo,silver);r.rotation.z=Math.PI/2;wheel.add(r);
        truck.add(wheel);wheels.push(wheel);
    }
    const badge=texCanvas(160,80,(ctx)=>{ctx.fillStyle="#f3e5c6";ctx.fillRect(0,0,160,80);ctx.fillStyle="#263730";ctx.font="bold 43px Arial";ctx.textAlign="center";ctx.fillText("A"+id,80,55);});
    const plate=new THREE.Mesh(new THREE.PlaneGeometry(.7,.34),new THREE.MeshBasicMaterial({map:badge}));
    plate.position.set(0,1.19,-3.34);plate.rotation.y=Math.PI;truck.add(plate);
    truck.userData={type:"vehicle",id,status:"Available",wheels};
    truck.position.set(x,0,z);return truck;
}
