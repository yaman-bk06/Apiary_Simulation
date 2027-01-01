// Replay model: all operational states are derived from the SimPy event timeline.
function clamp01(n) { return Math.max(0, Math.min(1, n)); }
function progress(time, event) {
    return event.duration > 0 ? clamp01((time - event.time) / event.duration) : 1;
}
function originHivePosition(id) {
    const i = id - 1;
    return [-72 + (i % 15) * 2.8, 0, -47 + Math.floor(i / 15) * 3.5];
}
function rajibHivePosition(id) {
    const p = originHivePosition(id);
    return [p[0] + 104, 0, p[2]];
}
function bayPosition(id, destination = false) {
    return [(destination ? 42 : -62) + (id - 1) * 10, 0, -7];
}
function workerHome(id) { return [-72 + (id - 1) * 4, 0, 10]; }
function mixPoint(a,b,t){return a.map((v,i) => v+(b[i]-v)*t);}

function smooth(t){t=clamp01(t);return t*t*(3-2*t);}
function routePose(start,end,laneZ,fraction){
    const t=clamp01(fraction), merge=.17;
    function at(v){
        const x=start[0]+(end[0]-start[0])*v;
        const z=v<merge?start[2]+(laneZ-start[2])*smooth(v/merge):
            v>1-merge?laneZ+(end[2]-laneZ)*smooth((v-(1-merge))/merge):laneZ;
        return [x,0,z];
    }
    const p=at(t),a=at(Math.max(0,t-.001)),b=at(Math.min(1,t+.001));
    return {position:p,yaw:Math.atan2(b[0]-a[0],b[2]-a[2])};
}
function transferPose(a,b,t){
    const p=mixPoint(a,b,smooth(t));
    p[1]+=.35*Math.sin(Math.PI*t); // illustrated lifting motion
    return p;
}
function latestPhase(events,time){
    let result=null;
    for(const event of events){
        if(event.time>time) break;
        result=event;
    }
    return result;
}
function makeReplayModel(data){
    const events=[...data.timeline].sort((a,b)=>a.time-b.time || a.id-b.id);
    const trips=[];
    const tripByVehicle=new Map();
    const phaseTypes=new Set(["LOADING_START","TRANSPORT_START","UNLOADING_START","RETURN_START","RETURN_END"]);
    const phases=new Map();
    for(const e of events){
        if(e.type==="LOADING_START"){
            const trip={vehicle:e.vehicle_id,workers:e.worker_ids,hives:e.hive_ids,loading:e};
            trips.push(trip);tripByVehicle.set(e.vehicle_id,trip);
        }
        const trip=tripByVehicle.get(e.vehicle_id);
        if(trip){
            if(e.type==="TRANSPORT_START")trip.transport=e;
            if(e.type==="UNLOADING_START")trip.unloading=e;
            if(e.type==="UNLOADING_END")trip.delivered=e;
            if(e.type==="RETURN_START")trip.returning=e;
            if(e.type==="RETURN_END"){trip.done=e;tripByVehicle.delete(e.vehicle_id);}
        }
        if(phaseTypes.has(e.type)){
            if(!phases.has(e.vehicle_id))phases.set(e.vehicle_id,[]);
            phases.get(e.vehicle_id).push(e);
        }
    }
    for(const trip of trips){
        if(!trip.transport || !trip.unloading || !trip.delivered || !trip.returning || !trip.done){
            throw Error("Incomplete timeline for truck "+trip.vehicle);
        }
    }
    const hiveTrips=new Map();
    for(const trip of trips)trip.hives.forEach((id,i)=>hiveTrips.set(id,{trip,index:i}));

    function vehiclePose(id,time){
        const event=latestPhase(phases.get(id)||[],time);
        const start=bayPosition(id), end=bayPosition(id,true);
        if(!event || event.type==="RETURN_END") return {position:start,yaw:Math.PI/2,status:"Available"};
        if(event.type==="LOADING_START") return {position:start,yaw:Math.PI/2,status:"Loading"};
        if(event.type==="UNLOADING_START")return {position:end,yaw:Math.PI/2,status:"Unloading"};
        if(event.type==="TRANSPORT_START")return {...routePose(start,end,2.5,progress(time,event)),status:"Transporting"};
        return {...routePose(end,start,-2.5,progress(time,event)),status:"Returning"};
    }
    function cargoPose(pose,index){
        const x=(index%2===0 ? -.70 : .70);
        // Reduced cargo scale represents packing density; not a real dimensional model.
        const z=-2.75+Math.floor(index/2)*.72;
        const c=Math.cos(pose.yaw),s=Math.sin(pose.yaw);
        return [pose.position[0]+c*x+s*z,1.34,pose.position[2]-s*x+c*z];
    }
    function hivePose(id,time){
        const info=hiveTrips.get(id);
        const home=originHivePosition(id),dest=rajibHivePosition(id);
        if(!info || time<info.trip.loading.time)return {position:home,scale:1,status:"Waiting",yaw:0};
        const {trip,index}=info;
        if(time>=trip.delivered.time)return {position:dest,scale:1,status:"Delivered",yaw:0,arrival:trip.delivered.time};
        const vehicle=vehiclePose(trip.vehicle,time);
        const cargo=cargoPose(vehicle,index);
        const count=trip.hives.length;
        if(time<trip.transport.time){
            const t=clamp01(progress(time,trip.loading)*count-index);
            return {position:transferPose(home,cargo,t),scale:1-.57*t,yaw:vehicle.yaw*t,status:"Loading"};
        }
        if(time<trip.unloading.time)return {position:cargo,scale:.43,yaw:vehicle.yaw,status:"Transporting"};
        const t=clamp01(progress(time,trip.unloading)*count-index);
        return {position:transferPose(cargo,dest,t),scale:.43+.57*t,yaw:vehicle.yaw*(1-t),status:"Unloading"};
    }
    function workerPose(id,time){
        const trip=trips.find(t=>t.workers.includes(id)&&time>=t.loading.time&&time<t.done.time);
        if(!trip)return {position:workerHome(id),visible:true,status:"Available",yaw:0};
        const vehicle=vehiclePose(trip.vehicle,time);
        if(vehicle.status==="Transporting" || vehicle.status==="Returning"){
            return {position:vehicle.position,visible:false,status:"In truck "+trip.vehicle,yaw:0};
        }
        // Represent the currently transferred hive and its two assisting workers.
        // Individual worker walking paths are not independently simulated by SimPy.
        const phase=vehicle.status==="Loading"?trip.loading:trip.unloading;
        const index=Math.min(trip.hives.length-1,Math.floor(progress(time,phase)*trip.hives.length));
        const hive=hivePose(trip.hives[index],time);
        const side=trip.workers.indexOf(id)%2===0?-1:1;
        const target=vehicle.status==="Loading"?vehicle.position:rajibHivePosition(trip.hives[index]);
        const yaw=Math.atan2(target[0]-hive.position[0],target[2]-hive.position[2]);
        return {position:[hive.position[0]+Math.cos(yaw)*side*.85,0,hive.position[2]-Math.sin(yaw)*side*.85],
                visible:true,status:vehicle.status+" • Truck "+trip.vehicle,yaw};
    }
    function metrics(time){
        let delivered=0,active=0,busy=0,onTime=0;
        for(const trip of trips){
            if(time>=trip.delivered.time){
                delivered+=trip.hives.length;
                if(trip.delivered.time<=data.deadline)onTime+=trip.hives.length;
            }
            if(time>=trip.loading.time && time<trip.done.time){active++;busy+=trip.workers.length;}
        }
        const queued=events.filter(e=>e.type==="WAITING"&&e.time<=time).length-
                     trips.filter(t=>t.loading.time<=time).length;
        const event=latestPhase(events,time);
        return {delivered,active,busy,queued,onTime,event};
    }
    return {events,trips,vehiclePose,hivePose,workerPose,metrics};
}

function applyReplayFrame(model,time,hives,vehicles,workers){
    for(const object of vehicles){
        const v=model.vehiclePose(object.userData.id,time);
        object.position.set(...v.position);object.rotation.y=v.yaw;
        object.userData.status=v.status;
        const driving=v.status==="Transporting"||v.status==="Returning";
        for(const wheel of (object.userData.wheels||[]))wheel.rotation.x=driving?-time*.64:0;
    }
    for(const object of hives){
        const h=model.hivePose(object.userData.id,time);
        object.position.set(...h.position);object.scale.setScalar(h.scale);
        object.rotation.y=h.yaw;object.userData.status=h.status;
        object.userData.arrival=h.arrival;
    }
    for(const object of workers){
        const w=model.workerPose(object.userData.id,time);
        object.position.set(...w.position);object.visible=w.visible;
        object.rotation.y=w.yaw;object.userData.status=w.status;
        const working=w.visible&&w.status!=="Available";
        for(const limb of (object.userData.limbs||[])){
            const swing=working?Math.sin(time*1.9)*limb.side*.30:0;
            limb.o.rotation.x=limb.kind==="arm"?(working?-.66+swing*.45:0):swing;
        }
    }
}
