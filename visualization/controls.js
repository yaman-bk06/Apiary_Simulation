function setupControls(camera,renderer){
    const controls=new OrbitControls(camera,renderer.domElement);
    controls.enableDamping=true;controls.dampingFactor=.075;controls.minDistance=4;
    controls.maxDistance=260;controls.maxPolarAngle=Math.PI/2.04;
    controls.target.set(0,0,-16);controls.update();
    return controls;
}
