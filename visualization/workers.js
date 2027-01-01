function createWorker(x,z,id){
    const g=new THREE.Group(), limbs=[];
    const suit=material("beeSuit",0xeee9d8,.92), seam=material("beeSeam",0xaeb3a4,.9);
    const veil=material("beeVeil",0x384441,.85), glove=material("beeGlove",0xe0ba59,.9);
    const boot=material("beeBoot",0x363b35,.9);
    function sphere(r,mat,p,x,y,z,scale=[1,1,1]){
        const m=new THREE.Mesh(new THREE.SphereGeometry(r,12,10),mat);
        m.position.set(x,y,z);m.scale.set(...scale);m.castShadow=true;p.add(m);return m;
    }
    function cylinder(r1,r2,h,mat,p,x,y,z){
        const m=new THREE.Mesh(new THREE.CylinderGeometry(r1,r2,h,10),mat);
        m.position.set(x,y,z);m.castShadow=true;p.add(m);return m;
    }
    cylinder(.31,.28,.75,suit,g,0,1.15,0);
    part(g,.09,.64,.025,seam,0,1.18,.30,false);
    sphere(.31,suit,g,0,1.83,0,[1.12,1.1,1.1]);
    cylinder(.40,.40,.07,suit,g,0,2.01,0);
    part(g,.45,.35,.09,veil,0,1.81,.31,false);
    part(g,.43,.055,.11,seam,0,1.61,.31,false);
    for(const s of [-1,1]){
        const arm=new THREE.Group();arm.position.set(s*.33,1.44,0);
        cylinder(.12,.10,.52,suit,arm,0,-.24,0);
        sphere(.125,glove,arm,0,-.53,0,[.8,1.1,.9]);
        g.add(arm);limbs.push({o:arm,side:s,kind:"arm"});
        const leg=new THREE.Group();leg.position.set(s*.15,.77,0);
        cylinder(.13,.105,.62,suit,leg,0,-.29,0);
        part(leg,.24,.16,.36,boot,0,-.64,.07,false);
        g.add(leg);limbs.push({o:leg,side:s,kind:"leg"});
    }
    g.userData={type:"worker",id,status:"Available",limbs};
    g.position.set(x,0,z);return g;
}
