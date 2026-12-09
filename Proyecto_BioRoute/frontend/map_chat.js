(() => {
  const get=id=>document.getElementById(id);
  const orb=get('chat-orb'), panel=get('map-chat'), input=get('chat-question'), log=get('chat-log');
  const show=open=>{
    panel.hidden=!open;
    orb.setAttribute('aria-expanded',String(open));
    (open?input:orb).focus();
  };
  const message=(text,sender='assistant')=>{
    const bubble=document.createElement('p');
    bubble.className='bio-bubble '+sender;
    bubble.textContent=text;
    log.append(bubble);
    log.scrollTop=log.scrollHeight;
    return bubble;
  };
  orb.onclick=()=>show(panel.hidden);
  get('chat-close').onclick=()=>show(false);
  panel.onkeydown=event=>{if(event.key==='Escape')show(false);};
  get('chat-examples').onclick=event=>{
    const question=event.target.dataset.question;
    if(question){input.value=question;input.focus();}
  };
  const activate=()=>{
    const simulation=location.hash==='#simular';
    get(simulation?'tab-operation':'tab-route').click();
    if(simulation)get('demand-simulation').open=true;
    for(const link of document.querySelectorAll('.bio-shell a[data-view]')){
      if(link.dataset.view===(simulation?'simular':'sandbox'))link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    }
  };
  for(const link of document.querySelectorAll('.bio-shell a[data-view="sandbox"], .bio-shell a[data-view="simular"]')){
    link.addEventListener('click',event=>{
      if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
      event.preventDefault();
      const next=link.dataset.view==='simular'?'#simular':'';
      if(location.hash===next)activate();
      else location.hash=next;
    });
  }
  if(location.hash==='#simular')activate();
  window.addEventListener('hashchange',activate);
  const normalize=text=>text.split(/[\u00b7\u2022]/)[0].normalize('NFD').replace(/\p{Diacritic}/gu,'').toLowerCase()
    .replace(/^\s*\d+\.\s*/,'').replace(/[^a-z0-9 ]/g,' ').replace(/\s+/g,' ').trim();
  const stationKey=text=>normalize(text).replace(/^(?:estacion )?(?:metro|metrobus) (?:de )?/,'');
  function resolvePlace(text){
    const name=normalize(text);
    const mode=name.match(/^(?:estacion )?(metrobus|metro) /)?.[1] || (/[\u00b7\u2022]\s*hospital$/i.test(text)?'hospital':null);
    const key=mode?stationKey(text):name;
    const candidates=catalogPoints.filter(point=>{
      if(mode && point[2]!==mode)return false;
      const label=mode?stationKey(point[1]):normalize(point[1]);
      return key.length>=3&&(label===key||label.includes(key));
    });
    const exact=candidates.filter(point=>(mode?stationKey(point[1]):normalize(point[1]))===key);
    const unique=[];
    for(const candidate of exact.length?exact:candidates){
      const [,label,kind,lat,lon]=candidate;
      if(!unique.some(point=>normalize(point[1])===normalize(label)&&point[2]===kind
        &&L.latLng(lat,lon).distanceTo([point[3],point[4]])<60))unique.push(candidate);
    }
    if(!unique.length)throw Error('No encontré «'+text+'» en el catálogo de Benito Juárez. Prueba con el nombre del lugar o una referencia cercana.');
    if(unique.length>1)throw Error('Encontré varias opciones para «'+text+'»: '+unique.slice(0,4)
      .map(point=>point[1]+' ('+point[2]+')').join(', ')+'. Indica el nombre completo.');
    const [,label,,lat,lon]=unique[0], location=L.latLng(lat,lon);
    const access=nearestTerminal(location);
    if(access.distance>data.budget)throw Error('Encontré «'+label+'», pero queda a '+Math.round(access.distance)
      +' m del nodo vial más cercano y supera el alcance del mapa.');
    return {label,location,...access};
  }
  function mapRequest(question){
    if(!/\b(?:lleg(?:ar|o)|ir|voy|ruta|itinerario|traza|dibuja)\b/i.test(question))return null;
    const match=question.match(/\b(?:desde|de)\s+(.+?)\s+(?:hasta\s+(?!las\b)|hacia\s+|al\s+|a\s+)(.+?)(?=\s+(?:antes de|a mas tardar|a más tardar|a las|saliendo|dime)\b|[?!;,]|$)/i);
    if(!match)return null;
    return {origin:match[1],destination:match[2]};
  }
  async function drawChatRoute(request){
    if(get('calculate').disabled)throw Error('Hay un cálculo en curso. Envía la solicitud cuando termine.');
    const origin=resolvePlace(request.origin),destination=resolvePlace(request.destination);
    if(origin.id===destination.id)throw Error('Los dos lugares se conectan al mismo punto de la red vial.');
    if(activeJourney)get('journey-end').click();
    get('tab-route').click();
    picking=null;map.getContainer().style.cursor='';
    for(const field of ['start','end'])get('pick-'+field).setAttribute('aria-pressed','false');
    setTerminal('start',origin.id,origin.label);
    setTerminal('end',destination.id,destination.label);
    selected.clear();list();chatAccess.clearLayers();
    const departure=get('route-hour').value;
    await calculate();
    for(const [place,color] of [[origin,'#168447'],[destination,'#173045']]){
      L.polyline([place.location,data.nodes[place.id]],{color,weight:2,dashArray:'4 5',interactive:false}).addTo(chatAccess);
      const label=document.createElement('span');label.textContent=place.label;
      L.circleMarker(place.location,{radius:5,color,fillOpacity:1}).bindTooltip(label).addTo(chatAccess);
    }
    if(currentRoute){
      map.fitBounds(L.latLngBounds(currentRoute.path.map(id=>data.nodes[id]))
        .extend(origin.location).extend(destination.location),{padding:[30,30],maxZoom:17});
    }
    const duration=get('route-cost').textContent;
    const connectors='Los tramos punteados indican la conexión con la red vial: origen '
      +Math.round(origin.distance)+' m y destino '+Math.round(destination.distance)+' m.';
    return (currentRoute?'Tracé la ruta':'Ubico ambos lugares, pero no encontré un trayecto vial')+' de '
      +origin.label+' a '+destination.label+'. '+(currentRoute?'Salida simulada ['+departure+']. '+duration+'. ':'')+connectors;
  }
  let menu;
  const history=[];
  const remember=(role,text)=>{
    if(!text)return;
    history.push({role,text:String(text).slice(0,480)});
    if(history.length>8)history.splice(0,history.length-8);
  };
  async function runAction(action){
    if(action.type==='route'){
      if(action.hour)get('route-hour').value=action.hour;
      const summary=await drawChatRoute({origin:action.origin,destination:action.destination});
      const b=message(summary,'assistant');
      remember('assistant',summary);
      return b;
    }
    if(action.type==='traffic_step'){
      get('tab-route').click();
      get('traffic-step').click();
      const t=get('route-hour').value;
      const msg='Avancé el tráfico simulado 5 minutos (hora actual: '+t+').';
      remember('assistant',msg);
      return message(msg,'assistant');
    }
    if(action.type==='simulate_fleet'){
      get('tab-operation').click();
      get('demand-simulation').open=true;
      if(action.fleet!=null)get('request-fleet').value=String(action.fleet);
      get('simulate-requests').click();
      const msg='Ejecuté la simulación de demanda y despacho con flota de '+get('request-fleet').value+' unidades.';
      remember('assistant',msg);
      return message(msg,'assistant');
    }
    if(action.type==='navigate'&&action.href){
      location.href=action.href;
    }
  }
  function directMapCommand(question){
    const q=normalize(question);
    if(/\b(?:avanza|simula|ejecuta)\b.*\b(?:trafico|5 min|cinco min)\b/.test(q))return {type:'traffic_step'};
    if(/\b(?:simula|ejecuta|corre)\b.*\b(?:flota|demanda|cola)\b/.test(q)){
      const m=q.match(/\b(\d+)\s*(?:unidades|bus|buses)?\b/);
      return {type:'simulate_fleet',fleet:m?Number(m[1]):30};
    }
    return null;
  }
  function attachActions(bubble,actions){
    if(!Array.isArray(actions)||!actions.length)return;
    const row=document.createElement('div');
    row.className='bio-actions';
    for(const action of actions){
      const btn=document.createElement('button');
      btn.type='button';
      btn.className='bio-action-btn';
      btn.textContent=action.label;
      btn.onclick=async ()=>{
        btn.disabled=true;
        try{await runAction(action);}
        catch(err){message(err.message,'assistant');}
        finally{btn.disabled=false;log.scrollTop=log.scrollHeight;}
      };
      row.append(btn);
    }
    bubble.append(row);
  }
  get('chat-form').onsubmit=async event=>{
    event.preventDefault();
    const question=input.value.trim(), send=get('chat-send');
    if(!question||send.disabled)return;
    message(question,'user');remember('user',question);input.value='';
    const reply=message('Consultando BioRoute…');
    send.disabled=true;
    try{
      const cmd=directMapCommand(question);
      if(cmd){
        reply.remove();
        await runAction(cmd);
        return;
      }
      const request=mapRequest(question);
      if(request){
        const text=await drawChatRoute(request);
        reply.textContent=text;
        remember('assistant',text);
        return;
      }
      if(location.protocol==='file:'){
        reply.textContent='Abre el mapa desde el servidor local para usar Ollama. ';
        const link=document.createElement('a');
        link.href='http://127.0.0.1:8765/sandbox';
        link.textContent='Abrir BioRoute';
        reply.append(link);
        return;
      }
      if(!menu){
        const response=await fetch('/api/menu');
        if(!response.ok)throw Error('El catálogo local no está disponible.');
        menu=await response.json();
      }
      const run=menu.runs.at(-1)?.[0];
      if(!run)throw Error('No hay una corrida disponible.');
      const scenario=data.scenarios[Number(get('scenario').value)]||'nominal';
      const plans=menu.plans.filter(row=>row[0]===run&&row[2]===scenario);
      const plan=plans.find(row=>row[3]==='nsga2'&&row[1].endsWith(':1-1'))||plans[0];
      const filters={run_id:run,scenario,plan_id:plan?.[1]??null};
      const response=await fetch('/api/assistant',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({question,filters,history:history.slice(0,-1)})});
      const result=await response.json();
      if(!response.ok)throw Error(result.error||'No se pudo completar la consulta.');
      const fullReply=[result.interpretation,result.note].filter(Boolean).join(' ');
      reply.textContent=fullReply;
      remember('assistant',fullReply);
      attachActions(reply,result.actions);
      if(result.route?.stops?.length){
        const details=document.createElement('details');
        const summary=document.createElement('summary');summary.textContent='Ver paradas del itinerario';
        const list=document.createElement('ol');
        for(const stop of result.route.stops){
          const item=document.createElement('li');
          item.textContent=stop.line+' · parada '+stop.stop_number+' · '+stop.action;
          list.append(item);
        }
        details.append(summary,list);reply.append(details);
      }
    }catch(error){reply.textContent=error.message;}
    finally{send.disabled=false;log.scrollTop=log.scrollHeight;input.focus();}
  };
})();
