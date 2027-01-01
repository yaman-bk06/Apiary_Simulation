function formatClock(minutes){
    const m=Math.max(0,Math.floor(minutes));
    return String(Math.floor(m/60)).padStart(2,"0")+":"+String(m%60).padStart(2,"0");
}
function setupPlayer(model,data,objects,camera,controls,renderer,atmosphere){
    const el=id=>document.getElementById(id),{hives,vehicles,workers}=objects,total=data.total_time;
    const seek=el("seek"),play=el("playBtn"),followChoice=el("followChoice"),lighting=el("lighting"),weather=el("weather");
    seek.max=total||1;
    weather.value=data.weather || "clear";
    let time=0,playing=false,selected=null,following=null,last=performance.now(),notice="";
    const lastFollow=new THREE.Vector3();
    for(const vehicle of vehicles){const option=document.createElement("option");option.value=vehicle.userData.id;option.textContent="Truck #"+vehicle.userData.id;followChoice.appendChild(option);}
    function setPlaying(value){playing=value;play.textContent=playing?"❚❚ Pause":"▶ Play";}
    function showInspector(){
        if(!selected)return;
        const d=selected.userData;
        let info=d.type.toUpperCase()+" #"+d.id+"\n"+d.status;
        if(d.type==="hive"&&d.arrival!==undefined)info+="\nDelivered at "+formatClock(d.arrival)+(d.arrival<=data.deadline?" • on time":" • late");
        el("entityInfo").textContent=info;
    }
    function paintHUD(){
        const m=model.metrics(time);
        el("clock").textContent=formatClock(time);
        el("deadlineState").textContent="Deadline +"+formatClock(data.deadline)+(time>data.deadline?" • exceeded":"");
        el("deadlineState").classList.toggle("late",time>data.deadline);
        el("deliveredCount").textContent=m.delivered+" / "+data.total_hives;
        el("queueCount").textContent=m.queued;el("vehicleCount").textContent=m.active+" / "+data.total_vehicles;el("workerCount").textContent=m.busy+" / "+data.total_workers;
        el("deliveredBar").style.width=(100*m.delivered/data.total_hives)+"%";
        el("timeRange").textContent=formatClock(time)+" / "+formatClock(total);seek.value=time;
        el("sceneClock").textContent=lighting.value==="auto"?"Scene time "+formatClock((((data.start_hour ?? 6)*60+time)%1440+1440)%1440):lighting.value==="night"?"Night preview":"Daylight preview";
        el("statusHint").textContent=notice || (weather.value!=="clear"?weather.options[weather.selectedIndex].text+" • visual only":"");
        if(m.event){
            const e=m.event;
            el("eventInfo").textContent=e.type.replaceAll("_"," ")+(e.vehicle_id?" · Truck #"+e.vehicle_id:"")+"\n"+formatClock(e.time);
        }
        showInspector();
    }
    function update(){applyReplayFrame(model,time,hives,vehicles,workers);paintHUD();}
    function markView(id){for(const name of ["overviewBtn","originBtn","rajibBtn","followBtn"])el(name).classList.toggle("selected",name===id);}
    function stopFollow(){following=null;el("followBtn").textContent="Follow";}
    function cameraView(position,target,id){stopFollow();camera.position.set(...position);controls.target.set(...target);controls.update();markView(id);}
    function startFollow(){
        following=vehicles.find(v=>v.userData.id===Number(followChoice.value))||null;
        if(!following)return;
        lastFollow.copy(following.position);controls.target.copy(following.position).add(new THREE.Vector3(0,1.6,0));
        camera.position.copy(controls.target).add(new THREE.Vector3(13,9,15));
        controls.update();selected=following;showInspector();el("followBtn").textContent="Stop";markView("followBtn");
    }
    play.onclick=()=>{if(time>=total){time=0;setPlaying(false);}setPlaying(!playing);update();};
    el("resetBtn").onclick=()=>{setPlaying(false);time=0;update();if(following)startFollow();};
    seek.oninput=()=>{setPlaying(false);time=Math.min(total,Number(seek.value));update();};
    el("overviewBtn").onclick=()=>cameraView([66,81,111],[0,0,-16],"overviewBtn");
    el("originBtn").onclick=()=>cameraView([-15,34,13],[-52,0,-27],"originBtn");
    el("rajibBtn").onclick=()=>cameraView([88,34,13],[52,0,-27],"rajibBtn");
    el("followBtn").onclick=()=>{if(following){stopFollow();markView("");}else startFollow();};
    followChoice.onchange=()=>{if(following)startFollow();};
    weather.onchange=lighting.onchange=()=>{notice="";paintHUD();};
    el("fullscreenBtn").onclick=async()=>{
        try{
            if(document.fullscreenElement)await document.exitFullscreen();
            else if(document.documentElement.requestFullscreen)await document.documentElement.requestFullscreen();
            else throw new Error("Unavailable");
            notice="";
        }catch(error){notice="Fullscreen blocked by browser. Use F11 and collapse the sidebar.";}
        paintHUD();
    };
    const raycaster=new THREE.Raycaster(),pointer=new THREE.Vector2(),canvas=renderer.domElement;
    let down=null;
    canvas.addEventListener("pointerdown",e=>{if(e.button===0)down=[e.clientX,e.clientY];});
    canvas.addEventListener("pointerup",e=>{
        if(!down)return;
        const moved=Math.hypot(e.clientX-down[0],e.clientY-down[1]);down=null;if(moved>5)return;
        const r=canvas.getBoundingClientRect();
        pointer.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);
        raycaster.setFromCamera(pointer,camera);
        const hit=raycaster.intersectObjects([...hives,...vehicles,...workers.filter(w=>w.visible)],true)[0];
        if(hit){
            let o=hit.object;while(o&&!o.userData.type)o=o.parent;
            if(o){selected=o;showInspector();if(o.userData.type==="vehicle")followChoice.value=o.userData.id;}
        }
    });
    update();
    return {tick(now){
        const dt=Math.max(0,Math.min((now-last)/1000,.15));last=now;
        if(playing){time=Math.min(total,time+dt*Number(el("speed").value));if(time>=total)setPlaying(false);update();}
        if(following){
            const delta=new THREE.Vector3().subVectors(following.position,lastFollow);
            camera.position.add(delta);controls.target.add(delta);lastFollow.copy(following.position);
        }
        atmosphere.tick(time,dt,weather.value,lighting.value);
    }};
}
