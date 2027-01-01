/* Adds one reference-check panel to the current V5 scenario page.
   Existing scene, state, listeners, and calculations are preserved. */
(()=>{
 const host=document.createElement('section');host.id='python-reference';host.style.cssText='margin:16px 0;padding:16px;border:1px solid #94a3b855;border-radius:14px;background:var(--card,transparent)';
 const dock=document.getElementById('clean-scenarios');if(!dock)return;(document.getElementById('overview3d')||dock).insertAdjacentElement('afterend',host);
 host.style.gridColumn='1/-1';
 const L=(en,ar)=>document.documentElement.lang==='ar'||document.documentElement.dir==='rtl'?ar:en;
 const fmt=v=>Number(v).toLocaleString(undefined,{maximumFractionDigits:2});
 let seq=0,latest=null,result=null,demoResult=null,error='',demoBusy=false,pending=false;
 const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
 const payload=s=>({y:s.y,decisions:s.decisions,warm:s.warm,incident:s.incident,winter:s.winter,frameCount:s.frameCount,queueYear:s.queueYear,queueKgs:s.process?.queue?.rows?.map(r=>r.kg)});
 const same=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<1e-6;
 function verified(r,s){const a=r.selected,b=r.baseline;
  return ['cost','staff','max','juneLost','storageCapacity','activeFill','openingStaff','tankCount','batchFrames','batchMin','team'].every(k=>same(a[k],s[k]))&&Object.keys(a.hours).every(k=>same(a.hours[k],s.hours[k]))&&(!s.baseline||same(b.juneLost,s.baseline.juneLost))&&(!s.process?.queue||same(r.queue.avg,s.process.queue.avg)&&same(r.queue.max,s.process.queue.max));
 }
 const btn=(id,name,disabled=false)=>'<button class="btn" id="'+id+'" '+(disabled?'disabled':'')+'>'+name+'</button>';
 function render(){
  host.hidden=document.body.dataset.view!=='scenarios';host.style.display=host.hidden?'none':'block';if(host.hidden)return;
  const a=result?.selected,b=result?.baseline;
  host.innerHTML='<h3>'+L('Python calculation check','الربط والتحقق من حسابات Python')+'</h3>'+
    '<p class="clean-note">'+L('The latest HTML is the reference. The server independently recomputes the same inputs. Annual SimPy results are not available here.','ملف HTML الأخير هو المرجع. يعيد محرك Python حساب المدخلات نفسها بشكل مستقل. نتائج SimPy السنوية غير متاحة هنا.')+'</p>'+
    (error?'<p role="alert">'+esc(error)+'</p>':'')+
    (pending?'<p>'+L('Checking…','جاري التحقق…')+'</p>':a&&latest?'<p><b style="color:'+(verified(result,latest)?'#198754':'#c2410c')+'">'+(verified(result,latest)?L('MATCH · UI and Python values','مطابقة · الواجهة وPython') :L('Mismatch · review values','عدم تطابق · راجع القيم'))+'</b></p>'+
      '<div class="clean-table"><table><thead><tr><th>'+L('Metric (computed)','المؤشر (محسوب)')+'</th><th>S0</th><th>'+L('Selected','المختار')+'</th></tr></thead><tbody>'+
      [[L('Equipment cost (JD)','كلفة المعدات (د.أ)'),b.cost,a.cost],[L('Slowest June stage (h)','أبطأ مرحلة بحزيران (ساعة)'),b.max,a.max],[L('June loss (JD)','خسارة حزيران (د.أ)'),b.juneLost,a.juneLost],[L('Storage frames','سعة البراويز'),b.storageCapacity,a.storageCapacity]].map(([l,x,y])=>'<tr><td>'+l+'</td><td>'+fmt(x)+'</td><td>'+fmt(y)+'</td></tr>').join('')+'</tbody></table></div>':'')+
    '<p>'+L('Illustrative demo, not the final model. Matched random draws for both plans; no estimates of annual moth infestation or sorting delay.','عرض توضيحي وليس النموذج النهائي. نفس السحبات العشوائية للخُطتين؛ لا تقديرات سنوية لتلف البراويز أو تأخير الفرز.')+'</p>'+
    '<div style="display:flex;gap:8px;flex-wrap:wrap">'+btn('py-run-one',L('Run one year','شغّل سنة واحدة'),demoBusy||!latest)+btn('py-run-many',L('Run 300 years','شغّل 300 سنة'),demoBusy||!latest)+'</div>'+
    (demoResult?'<p><b>'+demoResult.count+' · '+L('Mean honey lost (kg):','متوسط خسارة العسل (كغ):')+'</b> S0 '+fmt(demoResult.baseline_avg_kg)+' / '+L('Selected','المختار')+' '+fmt(demoResult.selected_avg_kg)+' · '+L('Saved','الوفر')+' '+fmt(demoResult.avg_saved_kg)+'</p><p class="clean-note">'+L('Includes June, zero warm days, and January snow only; transport incidents do not feed the loss equation. Seed 42.','يشمل حزيران، وصفر أيام دافئة، وثلوج يناير فقط؛ حوادث النقل لا تدخل معادلة الخسارة. البذرة 42.')+'</p>':'');
 }
 async function post(path,p){const res=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)});const j=await res.json();if(!res.ok)throw Error(j.error||res.status);return j;}
 let timer;
 function accept(s){
  latest=s;result=null;demoResult=null;demoBusy=false;pending=true;error='';let token=++seq;clearTimeout(timer);render();
  timer=setTimeout(async()=>{try{let r=await post('/api/calculate',payload(s));if(token!==seq)return;result=r;}catch(e){if(token!==seq)return;error=L('Python unavailable: ','تعذر الاتصال بـ Python: ')+e.message;}finally{if(token===seq){pending=false;render()}}},100);
 }
 window.addEventListener('message',ev=>{if(ev.source===document.getElementById('source-frame')?.contentWindow&&ev.data?.type==='honey-report-state')accept(ev.data.state)});
 host.addEventListener('click',async ev=>{let b=ev.target.closest('button');if(!b||!latest||demoBusy)return;
 if(!['py-run-one','py-run-many'].includes(b.id))return;let token=seq;demoBusy=true;error='';render();
 try{let r=await post('/api/demo',{...payload(latest),count:b.id==='py-run-one'?1:300,seed:42});if(token===seq)demoResult=r;}
 catch(e){if(token===seq)error=e.message;}finally{if(token===seq){demoBusy=false;render()}}
 });
 new MutationObserver(render).observe(document.body,{attributes:true,attributeFilter:['data-view']});
 document.getElementById('langBtn')?.addEventListener('click',()=>setTimeout(render,0));
 if(window.honeyReportState)accept(window.honeyReportState);else render();
})();
