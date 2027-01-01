function createLandscape(scene){
    const rand=seededRandom(339);
    function groundTexture(base,colors,repeat){
        const t=texCanvas(512,512,(ctx,w,h)=>{
            ctx.fillStyle=base;ctx.fillRect(0,0,w,h);
            for(let i=0;i<26000;i++){
                ctx.fillStyle=colors[i%colors.length];const x=rand()*w,y=rand()*h;
                ctx.fillRect(x,y,1+rand()*3,1+rand()*3);
            }
        });
        t.repeat.set(repeat,repeat);return t;
    }
    const earth=new THREE.MeshStandardMaterial({map:groundTexture("#788d53",["#809654","#6c814a","#8a9c61","#9a9f62"],24),roughness:1});
    const gravel=new THREE.MeshStandardMaterial({map:groundTexture("#b6ac91",["#a99e84","#c6bda6","#8f8b79"],9),roughness:1});
    const asphalt=new THREE.MeshStandardMaterial({map:groundTexture("#444c4a",["#4a5451","#555a55","#393e3e"],11),roughness:.96});
    function height(x,z){
        // Keep both apiaries, warehouse and roadway perfectly flat.
        const distance=Math.max(Math.abs(x)-88,Math.abs(z)-49,0);
        const fade=Math.min(1,distance/58);
        return fade*fade*(8+11*Math.sin(x*.018)*Math.cos(z*.026)+7*Math.cos(x*.038+z*.018));
    }
    const groundGeo=new THREE.PlaneGeometry(660,660,110,110);
    groundGeo.rotateX(-Math.PI/2);
    let positions=groundGeo.getAttribute("position");
    for(let i=0;i<positions.count;i++)positions.setY(i,height(positions.getX(i),positions.getZ(i)));
    groundGeo.computeVertexNormals();
    const ground=new THREE.Mesh(groundGeo,earth);ground.receiveShadow=true;scene.add(ground);
    function surface(w,d,x,z,y,mat){
        const o=new THREE.Mesh(new THREE.PlaneGeometry(w,d),mat);
        o.rotation.x=-Math.PI/2;o.position.set(x,y,z);o.receiveShadow=true;scene.add(o);return o;
    }
    const concrete=material("concrete",0xb5b2a2,.91);
    const paint=material("roadMark",0xe5e1cd,.85);
    surface(48,43,-52,-29,.035,gravel);surface(48,43,52,-29,.035,gravel);
    surface(46,12,-52,-7,.045,concrete);surface(46,12,52,-7,.045,concrete);
    surface(160,12,0,0,.050,gravel);surface(160,10,0,0,.065,asphalt);
    for(let x=-76;x<=76;x+=8)surface(4,.16,x,0,.075,paint);
    surface(160,.13,0,-4.7,.075,paint);surface(160,.13,0,4.7,.075,paint);
    for(let i=1;i<=SIM_DATA.total_vehicles;i++)for(const dest of [false,true]){
        const [x,,z]=bayPosition(i,dest);
        surface(7,.12,x,z-3,.078,paint);
        surface(.12,5,x-3.5,z-.3,.078,paint);surface(.12,5,x+3.5,z-.3,.078,paint);
    }
    function sign(title,subtitle,x,z,y=5.4){
        const map=texCanvas(768,192,(ctx)=>{
            ctx.fillStyle="#1e3d32";ctx.fillRect(0,0,768,192);
            ctx.fillStyle="#d9b677";ctx.fillRect(0,0,10,192);
            ctx.fillStyle="#f7f3e7";ctx.font="bold 55px Arial";ctx.textAlign="center";ctx.fillText(title,386,77);
            ctx.fillStyle="#dce7de";ctx.font="28px Arial";ctx.fillText(subtitle,386,133);
        });
        const o=new THREE.Sprite(new THREE.SpriteMaterial({map}));
        o.scale.set(17,4.25,1);o.position.set(x,y,z);scene.add(o);
    }
    sign("MAIN APIARY","Dispatch site",-52,-52);sign("RAJIB","Receiving site",52,-52);
    const world=new THREE.Group();scene.add(world);
    const stone=material("stone",0xd1c7ad,.93);
    const roof=material("buildingRoof",0x6c786b,.72,.16);
    const garage=material("garage",0x5a6c66,.76);
    const glass=material("warehouseGlass",0x314c54,.25,.35);
    const wood=material("fenceWood",0x887354,.94);
    part(world,19,.20,15,concrete,-54,.10,30);
    part(world,17,5.4,13,stone,-54,2.9,30);
    part(world,18,.23,14,roof,-54,5.7,30);
    for(const s of [-1,1]){
        const r=part(world,9.3,.24,14.3,roof,-54+s*4.5,7.03,30);
        r.rotation.z=-s*.21;
    }
    part(world,5.4,4.1,.12,garage,-54,2.25,36.58,false);
    for(let j=0;j<10;j++)part(world,5.25,.045,.07,roof,-54,.43+j*.39,36.67,false);
    for(const x of [-60,-48]){
        part(world,2.1,1.6,.12,garage,x,4,36.58,false);
        part(world,1.83,1.33,.14,glass,x,4,36.67,false);
        part(world,.08,1.33,.15,garage,x,4,36.76,false);
    }
    // Storage crates and a concrete apron in front of the warehouse.
    surface(24,10,-54,41,.038,concrete);
    for(let i=0;i<5;i++)part(world,1.35,1.2,1.35,wood,-62+i*1.5,.60,39);
    sign("WAREHOUSE","Feed and frames",-54,42,6.4);
    for(const center of [-52,52]){
        for(let i=-22;i<=22;i+=4)part(world,.22,1.1,.22,wood,center+i,.55,-51,false);
        part(world,44,.10,.10,wood,center,1,-51,false);part(world,44,.10,.10,wood,center,.5,-51,false);
    }
    // Realistic agricultural landscape represented with instanced orchard foliage.
    const orchard=[];
    for(const centerX of [-119,3,116]){
        for(let row=0;row<5;row++)for(let col=0;col<6;col++){
            const x=centerX+col*6.7-17+(rand()-.5)*1.1,z=-72-row*7+(rand()-.5)*1.1;
            orchard.push([x,z,.75+rand()*.45]);
        }
    }
    for(let i=0;i<36;i++){
        const x=-142+rand()*284,z=52+rand()*50;
        orchard.push([x,z,.65+rand()*.7]);
    }
    const trunkMesh=new THREE.InstancedMesh(new THREE.CylinderGeometry(.13,.29,3.0,8),material("trunk",0x71523a),orchard.length);
    const leafMesh=new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1.8,2),material("leaf",0x56713b),orchard.length*3);
    const twigMesh=new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1.0,1),material("lightLeaf",0x7e9652),orchard.length);
    const dummy=new THREE.Object3D();
    orchard.forEach(([x,z,s],i)=>{
        const y=height(x,z);
        dummy.position.set(x,y+1.5*s,z);dummy.scale.setScalar(s);dummy.rotation.set(0,0,0);dummy.updateMatrix();trunkMesh.setMatrixAt(i,dummy.matrix);
        for(let a=0;a<3;a++){
            const angle=a*Math.PI*2/3+i;
            dummy.position.set(x+Math.cos(angle)*s,y+(3.0+a*.23)*s,z+Math.sin(angle)*s);
            dummy.scale.set(s*1.05,s*.78,s*1.05);dummy.rotation.y=angle;dummy.updateMatrix();leafMesh.setMatrixAt(i*3+a,dummy.matrix);
        }
        dummy.position.set(x,y+4.0*s,z);dummy.scale.setScalar(s);dummy.updateMatrix();twigMesh.setMatrixAt(i,dummy.matrix);
    });
    trunkMesh.castShadow=true;leafMesh.castShadow=true;twigMesh.castShadow=true;
    trunkMesh.receiveShadow=leafMesh.receiveShadow=true;scene.add(trunkMesh,leafMesh,twigMesh);
    // Small meadow flower patches and roadside shrubs.
    const flowers=new THREE.InstancedMesh(new THREE.SphereGeometry(.14,5,3),material("flower",0xe9c25d),1800);
    const grass=new THREE.InstancedMesh(new THREE.ConeGeometry(.20,.48,4),material("grass",0x688448),1200);
    function scatter(mesh,count,yOffset){
        for(let i=0;i<count;i++){
            let x=-145+rand()*290,z=(i%2?-1:1)*(53+rand()*38);
            dummy.position.set(x,height(x,z)+yOffset,z);dummy.scale.setScalar(.5+rand());
            dummy.rotation.y=rand()*Math.PI;dummy.updateMatrix();mesh.setMatrixAt(i,dummy.matrix);
        }
    }
    scatter(flowers,1800,.22);scatter(grass,1200,.22);scene.add(flowers,grass);
    // Small groups of olive-green hedges along the roadway outside loading pads.
    for(let x=-115;x<=115;x+=5){
        if(Math.abs(x+52)<25||Math.abs(x-52)<25)continue;
        const o=new THREE.Mesh(new THREE.IcosahedronGeometry(.73,1),material("hedge",0x638450));
        o.position.set(x,height(x,9)+.38,9);o.scale.set(1.4,.65,.8);scene.add(o);
    }
    return {height};
}
function createAtmosphere(scene,sun,hemi,renderer){
    const clearDay=new THREE.Color(0xa8c9de),sunset=new THREE.Color(0xcb977f),night=new THREE.Color(0x263c59),rainSky=new THREE.Color(0x7c919e);
    const fogColor=new THREE.Color();
    const rng=seededRandom(872);
    const rainCount=1700;const coords=new Float32Array(rainCount*6);
    for(let i=0;i<rainCount;i++){
        coords[i*6]=rng()*230-115;coords[i*6+1]=rng()*45;coords[i*6+2]=rng()*130-65;
    }
    const rainGeo=new THREE.BufferGeometry();rainGeo.setAttribute("position",new THREE.BufferAttribute(coords,3).setUsage(THREE.DynamicDrawUsage));
    const rain=new THREE.LineSegments(rainGeo,new THREE.LineBasicMaterial({color:0xb6d5e6,opacity:.48,transparent:true,depthWrite:false}));
    rain.frustumCulled=false;rain.visible=false;scene.add(rain);
    const clouds=new THREE.Group(); const cloudMat=new THREE.MeshStandardMaterial({color:0xf2f4f0,roughness:1,transparent:true,opacity:.78,depthWrite:false});
    const cloudGeo=new THREE.SphereGeometry(1,12,8);
    for(let i=0;i<8;i++){
        const c=new THREE.Group();
        for(let j=0;j<5;j++){
            const puff=new THREE.Mesh(cloudGeo,cloudMat);
            puff.position.set(j*5,Math.sin(j*1.5)*1.5,(j%2)*2.3);puff.scale.set(8,2.3+rng()*2,5);
            c.add(puff);
        }
        c.position.set(-180+i*44,37+rng()*15,-96+rng()*75);clouds.add(c);
    }
    scene.add(clouds);
    const dustCount=170,dustArray=new Float32Array(dustCount*3);
    for(let i=0;i<dustCount;i++){dustArray[i*3]=rng()*230-115;dustArray[i*3+1]=rng()*2+.3;dustArray[i*3+2]=rng()*130-65;}
    const dustGeo=new THREE.BufferGeometry();dustGeo.setAttribute("position",new THREE.BufferAttribute(dustArray,3).setUsage(THREE.DynamicDrawUsage));
    const dust=new THREE.Points(dustGeo,new THREE.PointsMaterial({color:0xe4d5ad,size:.17,transparent:true,opacity:.55,depthWrite:false}));
    dust.frustumCulled=false;dust.visible=false;scene.add(dust);
    let previousTime=null,previousWeather=null,previousLighting=null;
    function tick(time,dt,weather,lighting){
        // Visual time-of-day only: simulated shift starts at 06:00.
        const hour=((SIM_DATA.start_hour ?? 6)+time/60+24)%24;
        const daylight=lighting==="day"?1:lighting==="night"?0:Math.max(0,Math.sin((hour-6)/12*Math.PI));
        const twilight=lighting==="auto"?Math.max(0,1-Math.abs(daylight-.25)*4):0;
        const isRain=weather==="rain",isWind=weather==="wind";
        if(previousTime===null||Math.abs(previousTime-time)>.3||previousWeather!==weather||previousLighting!==lighting){
            fogColor.copy(night).lerp(clearDay,daylight).lerp(sunset,twilight*.5);
            if(isRain)fogColor.lerp(rainSky,.75);
            scene.background.copy(fogColor);scene.fog.color.copy(fogColor);scene.fog.density=isRain?.009:.0039;
            hemi.intensity=(.45+daylight*1.55)*(isRain?.7:1);
            sun.intensity=(.18+daylight*3.1)*(isRain?.24:1);
            sun.color.setRGB(1,.79+daylight*.15,.62+daylight*.31);
            renderer.toneMappingExposure=.94+daylight*.13;
            const lamp=materialCache.get("truckLamp");if(lamp)lamp.emissiveIntensity=(1-daylight)*2.4;
            cloudMat.color.copy(isRain?rainSky:new THREE.Color(0xf2f4f0));
            cloudMat.opacity=isRain?.95:.73;
            previousTime=time;previousWeather=weather;previousLighting=lighting;
        }
        rain.visible=isRain;dust.visible=isWind;
        if(isRain){
            for(let i=0;i<rainCount;i++){
                const k=i*6;
                coords[k]+=dt*3;coords[k+1]-=dt*26;
                if(coords[k+1]<0)coords[k+1]+=45;
                if(coords[k]>115)coords[k]-=230;
                coords[k+3]=coords[k]-.22;coords[k+4]=coords[k+1]+1.3;coords[k+5]=coords[k+2];
            }
            rainGeo.attributes.position.needsUpdate=true;
        }
        if(isWind){
            for(let i=0;i<dustCount;i++){let k=i*3;dustArray[k]+=dt*9;if(dustArray[k]>115)dustArray[k]-=230;}
            dustGeo.attributes.position.needsUpdate=true;
        }
        for(const c of clouds.children){c.position.x+=dt*(isWind?3:isRain?1.5:.33);if(c.position.x>200)c.position.x=-200;}
        return hour;
    }
    return {tick};
}
