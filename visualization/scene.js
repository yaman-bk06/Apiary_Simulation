function initScene(){
    const container=document.getElementById("viewport");
    const scene=new THREE.Scene();scene.background=new THREE.Color(0xa8c9de);scene.fog=new THREE.FogExp2(0xa8c9de,.0039);
    const camera=new THREE.PerspectiveCamera(46,container.clientWidth/container.clientHeight,.1,850);
    camera.position.set(66,81,111);
    const renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:"high-performance"});
    renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.4));
    renderer.setSize(container.clientWidth,container.clientHeight);
    renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
    renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1;
    container.appendChild(renderer.domElement);
    const hemi=new THREE.HemisphereLight(0xfff8e6,0x52623b,2);scene.add(hemi);
    const sun=new THREE.DirectionalLight(0xffe6c4,3);
    sun.position.set(-65,95,50);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
    Object.assign(sun.shadow.camera,{left:-105,right:105,top:98,bottom:-98,far:290});
    sun.shadow.camera.updateProjectionMatrix();sun.shadow.bias=-.00025;sun.shadow.normalBias=.035;scene.add(sun);
    createLandscape(scene);
    const hives=[],vehicles=[],workers=[];
    for(let i=1;i<=SIM_DATA.total_hives;i++){const p=originHivePosition(i),o=createHive(p[0],p[2],i);scene.add(o);hives.push(o);}
    for(let i=1;i<=SIM_DATA.total_vehicles;i++){const p=bayPosition(i),o=createVehicle(p[0],p[2],i);scene.add(o);vehicles.push(o);}
    for(let i=1;i<=SIM_DATA.total_workers;i++){const p=workerHome(i),o=createWorker(p[0],p[2],i);scene.add(o);workers.push(o);}
    const controls=setupControls(camera,renderer);
    const atmosphere=createAtmosphere(scene,sun,hemi,renderer);
    const model=makeReplayModel(SIM_DATA);
    const player=setupPlayer(model,SIM_DATA,{hives,vehicles,workers},camera,controls,renderer,atmosphere);
    const resize=()=>{const w=container.clientWidth,h=Math.max(1,container.clientHeight);camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h);};
    window.addEventListener("resize",resize);document.addEventListener("fullscreenchange",resize);
    function animate(now){requestAnimationFrame(animate);player.tick(now);controls.update();renderer.render(scene,camera);}
    requestAnimationFrame(animate);
}
