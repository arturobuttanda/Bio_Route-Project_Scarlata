// En cada consulta se usa el intervalo configurado para la hora elegida.
const fixedHours = Array.from({length:19}, (_,i) => 300+i*60);
const networkStorageKey = 'bj-fixed-lines-v1:' + data.version;
const fixedMap = L.layerGroup();
const itineraryMap = L.layerGroup();
const demoColors = ['#7048a4','#087b83','#9b3e65','#2462a7','#86622e'];

function defaultLines(){
  return data.demos.flatMap(([name,start,end,requirements],i)=>{
    const base=shortest(start,end,[]);
    const route=base&&shortest(start,end,requirements,1.5*base.cost,0);
    return route ? [{
      name,color:demoColors[i],edges:route.edges,scenario:0,
      headways:fixedHours.map(h=>h>=360&&h<=540||h>=1020&&h<=1140?10:18),
      capacity:100,cycle:2*route.cost/60+5
    }] : [];
  });
}

function validFixedLine(line){
  return typeof line.name==='string' && /^#[a-f\d]{6}$/i.test(line.color) &&
    Number.isInteger(line.scenario) && line.scenario>=0 && line.scenario<data.scenarios.length &&
    Array.isArray(line.edges) && line.edges.length>0 &&
    line.edges.every((id,i)=>{
      const edge=data.edges[id];
      return Number.isInteger(id) && edge && edge[4][line.scenario]!==null &&
        (!i || data.edges[line.edges[i-1]][1]===edge[0]);
    }) &&
    (line.edge_seconds===undefined || Array.isArray(line.edge_seconds) &&
      line.edge_seconds.length===line.edges.length &&
      line.edge_seconds.every(value=>Number.isFinite(value)&&value>=0)) &&
    Array.isArray(line.headways) && line.headways.length===19 &&
    line.headways.every(h=>h===null||Number.isFinite(h)&&h>=1&&h<=120) &&
    Number.isFinite(line.cycle) && line.cycle>0 &&
    Number.isInteger(line.capacity) && line.capacity>0;
}

let fixedLines;
try{
  const saved=JSON.parse(localStorage.getItem(networkStorageKey));
  if(Array.isArray(saved)&&saved.every(validFixedLine))fixedLines=saved;
}catch{}
if(!fixedLines)fixedLines=defaultLines();

function saveFixedLines(message){
  try{
    localStorage.setItem(networkStorageKey,JSON.stringify(fixedLines));
    el('network-status').textContent=message;
  }catch{
    el('network-status').textContent=message+' Exporta la red para conservar los cambios.';
  }
  renderFixedNetwork();
}

function lineStops(line){
  const stops=[];
  let travel=0;
  line.edges.forEach((id,i)=>{
    const edge=data.edges[id];
    travel+=line.edge_seconds?.[i]??edge[4][line.scenario];
    const access={...data.passenger_access[id]};
    for(const requirement of edge[3]){
      if(!requirement.startsWith('propuesta:poi:osm-medical:'))continue;
      const point=requirement.slice('propuesta:'.length);
      const [x,y]=data.metric_points[point], [a,b]=data.metric_nodes[edge[1]];
      const seconds=Math.hypot(x-a,y-b)/1.25;
      access[point]=[seconds,seconds];
    }
    if(Object.keys(access).length)stops.push({node:edge[1],access,travel,pathIndex:i+1});
  });
  return stops;
}

function findJourney(lines,origin,destination,hour){
  const states=[], transfers=new Map();
  lines.forEach((line,index)=>{
    const headway=line.headways[hour];
    if(!headway)return;
    const stops=lineStops(line);
    let previous=null;
    for(const entry of stops){
      const n=states.length;
      states.push({...entry,index,wait:headway*30,next:null});
      if(previous!==null)states[previous].next=n;
      previous=n;
      if(!transfers.has(entry.node))transfers.set(entry.node,[]);
      transfers.get(entry.node).push(n);
    }
  });
  const best=new Map(), history=new Map(), queue=new Heap();
  const relax=(id,cost,previous,action,seconds)=>{
    if(cost>=(best.get(id)??Infinity))return;
    best.set(id,cost);history.set(id,{previous,action,seconds});queue.push([cost,id]);
  };
  states.forEach((state,id)=>{
    const walk=state.access[origin]?.[0];
    if(walk!=null && state.next!==null)relax(id*2,walk+state.wait,null,'board',walk);
  });
  let end=null,total=Infinity;
  while(queue.items.length){
    const [cost,id]=queue.pop();
    if(cost!==best.get(id))continue;
    if(cost>=total)break;
    const state=states[Math.floor(id/2)], off=state.access[destination]?.[1];
    const hasRidden=id%2===1;
    if(off!=null && hasRidden && cost+off<total){
      total=cost+off;end=id;
    }
    if(state.next!==null){
      const seconds=states[state.next].travel-state.travel;
      relax(state.next*2+1,cost+seconds,id,'ride',seconds);
    }
    for(const other of transfers.get(state.node)){
      const target=states[other];
      if(target.index!==state.index && target.next!==null && hasRidden){
        relax(other*2,cost+target.wait,id,'transfer',0);
      }
    }
  }
  if(end===null)return null;
  const steps=[];
  for(let id=end;id!==null;id=history.get(id).previous){
    steps.push({...history.get(id),state:states[Math.floor(id/2)]});
  }
  steps.reverse();
  const legs=[];
  for(const step of steps){
    if(step.action!=='ride')legs.push({
      index:step.state.index, from:step.state.pathIndex, to:step.state.pathIndex,
      wait:step.state.wait, travel:0
    });
    else{
      const leg=legs[legs.length-1];
      leg.to=step.state.pathIndex;leg.travel+=step.seconds;
    }
  }
  return {total,walkIn:steps[0].seconds,walkOut:states[Math.floor(end/2)].access[destination][1],legs};
}

function fixedHour(){
  return (Number(el('network-hour').value)-300)/60;
}
function fixedLabel(hour){
  return String(5+hour).padStart(2,'0')+':00';
}
function populateNetworkMenu(id,options){
  const picker=el(id), before=picker.value;
  picker.replaceChildren(...options.map(([value,label])=>new Option(label,value)));
  if(options.some(([value])=>String(value)===before))picker.value=before;
}
function showFixedHour(){
  const hour=fixedHour(), line=fixedLines[Number(el('line-choice').value)];
  el('network-clock').textContent=fixedLabel(hour);
  el('line-headway').disabled=hour>=19||!line;
  el('line-headway').value=line?.headways[hour]??'';
  const active=fixedLines.filter(item=>item.headways[hour]!=null);
  const fleet=active.reduce((sum,item)=>sum+Math.ceil(item.cycle/item.headways[hour]),0);
  el('network-offer').textContent=active.length+' líneas con servicio · '+fleet+' unidades activas estimadas';
}
function renderFixedNetwork(){
  const served=new Set();
  fixedMap.clearLayers();
  itineraryMap.clearLayers();
  el('journey-result').textContent='';
  for(const line of fixedLines){
    const positions=[data.edges[line.edges[0]][0],...line.edges.map(id=>data.edges[id][1])];
    L.polyline(positions.map(id=>data.nodes[id]),{color:line.color,weight:4,opacity:.68})
      .bindTooltip(tooltip(line.name)).addTo(fixedMap);
    for(const stop of lineStops(line)){
      for(const id of Object.keys(stop.access))served.add(id);
      L.circleMarker(data.nodes[stop.node],{color:line.color,radius:3,fillOpacity:.9})
        .bindTooltip(tooltip(line.name)).addTo(fixedMap);
    }
  }
  const options=[['','Selecciona un lugar'],...[...served]
    .map(id=>[id,pointById.get(id)[1]]).sort((a,b)=>a[1].localeCompare(b[1],'es'))];
  populateNetworkMenu('journey-origin',options);
  populateNetworkMenu('journey-destination',options);
  populateNetworkMenu('line-choice',fixedLines.map((line,i)=>[i,line.name]));
  showFixedHour();
}

el('tab-network').addEventListener('click',()=>{
  overlay.remove();terminalOverlay.remove();bufferLine?.remove();
  fixedMap.addTo(map);itineraryMap.addTo(map);
  renderFixedNetwork();
});
for(const tab of ['route','operation']){
  el('tab-'+tab).addEventListener('click',()=>{
    fixedMap.remove();itineraryMap.remove();overlay.addTo(map);terminalOverlay.addTo(map);updateBuffer();
  });
}
el('network-hour').oninput=()=>{
  showFixedHour();
  itineraryMap.clearLayers();
  el('journey-result').textContent='';
};
el('line-choice').onchange=showFixedHour;
el('publish-line').onclick=()=>{
  const name=el('line-name').value.trim();
  if(!currentRoute?.eligible || !name){
    el('network-status').textContent='Calcula un trayecto dentro del tope y escribe un nombre para la línea.';return;
  }
  if(fixedLines.some(line=>line.name===name)){
    el('network-status').textContent='Ya existe una línea con ese nombre.';return;
  }
  const back=el('return-trip').value===''?currentRoute.cost/60:Number(el('return-trip').value);
  const capacity=Number(el('capacity').value);
  const headways=computedOperationHeadways();
  const demandByHour=exportHourlyDemandArrays();
  const hasDemand=demandByHour.ida.some(v=>v!==null)||demandByHour.vuelta.some(v=>v!==null);
  const line={
    name,color:el('line-color').value,edges:[...currentRoute.edges],
    scenario:currentRoute.scenario,edge_seconds:[...currentRoute.edgeSeconds],headways,
    capacity,cycle:currentRoute.cost/60+back+Number(el('layover').value),
    demand_by_hour:hasDemand?demandByHour:null,
  };
  if(!validFixedLine(line)){
    el('network-status').textContent='Revisa los tiempos y la capacidad en Operación por hora.';return;
  }
  fixedLines.push(line);
  saveFixedLines(hasDemand
    ? 'Línea guardada con los intervalos y demanda horaria de Operación por hora.'
    : 'Línea guardada con un intervalo inicial de 15 min.');
  el('line-choice').value=fixedLines.length-1;showFixedHour();
};
el('save-headway').onclick=()=>{
  const line=fixedLines[Number(el('line-choice').value)], hour=fixedHour();
  if(!line||hour>=19)return;
  const input=el('line-headway');
  if(!input.checkValidity()){input.reportValidity();return;}
  line.headways[hour]=input.value===''?null:Number(input.value);
  saveFixedLines('Intervalo guardado para '+fixedLabel(hour)+'.');
};
el('delete-line').onclick=()=>{
  const index=Number(el('line-choice').value);
  if(!fixedLines[index])return;
  fixedLines.splice(index,1);saveFixedLines('Línea retirada de la red.');
};
el('journey-search').onclick=()=>{
  const result=el('journey-result');
  const origin=el('journey-origin').value,destination=el('journey-destination').value;
  const hour=fixedHour();
  itineraryMap.clearLayers();
  if(hour>=19){result.textContent='24:00 es el cierre de la ventana de servicio.';return;}
  if(!origin||!destination||origin===destination){
    result.textContent='Elige dos lugares distintos.';return;
  }
  const trip=findJourney(fixedLines,origin,destination,hour);
  if(!trip){result.textContent='No hay conexión para estos puntos en la red piloto a esta hora.';return;}
  const names=trip.legs.map(leg=>fixedLines[leg.index].name);
  result.textContent='Viaje estimado de '+Math.ceil(trip.total/60)+' min · '+names.join(' → ')
    +' · '+(trip.legs.length-1)+' transbordos. Caminata: '
    +Math.round(trip.walkIn/60)+' min al inicio y '+Math.round(trip.walkOut/60)+' min al final.';
  for(const leg of trip.legs){
    const line=fixedLines[leg.index];
    const nodes=line.edges.slice(leg.from,leg.to).map(id=>data.edges[id][1]);
    nodes.unshift(data.edges[line.edges[leg.from-1]][1]);
    const positions=nodes.map(id=>data.nodes[id]);
    L.polyline(positions,{color:line.color,opacity:1,weight:7}).addTo(itineraryMap);
    L.circleMarker(positions[0],{color:'#183b49',radius:6}).bindTooltip(tooltip('Sube a '+line.name)).addTo(itineraryMap);
    L.circleMarker(positions.at(-1),{color:'#183b49',radius:6}).bindTooltip(tooltip('Baja de '+line.name)).addTo(itineraryMap);
  }
  const bounds=L.featureGroup(itineraryMap.getLayers()).getBounds();
  if(bounds.isValid())map.fitBounds(bounds,{padding:[30,30]});
};
function networkSnapshot(network){
  const lines=network.map(line=>({
    ...line,
    stops:lineStops(line),
    service:line.headways.map((interval,i)=>{
      const demandIda=line.demand_by_hour?.ida?.[i]??null;
      const demandVuelta=line.demand_by_hour?.vuelta?.[i]??null;
      const demandPeak=(demandIda!==null||demandVuelta!==null)
        ? Math.max(demandIda??0,demandVuelta??0) : null;
      return {
        hour:fixedLabel(i),interval_min:interval,
        units:interval===null?0:Math.ceil(line.cycle/interval),
        capacity_nominal_per_hour:interval===null?0:Math.floor(line.capacity*60/interval),
        demand_ida:demandIda,demand_vuelta:demandVuelta,demand_peak:demandPeak,
      };
    }),
  }));
  const referenced=new Set(lines.flatMap(line=>line.stops.flatMap(stop=>Object.keys(stop.access))));
  const places=Object.fromEntries([...referenced].map(id=>[id,pointById.get(id)[1]]));
  return {schema:1,version:data.version,lines,places};
}
el('export-network').onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(networkSnapshot(fixedLines),null,2)],{type:'application/json'}));
  const link=document.createElement('a');
  link.href=url;link.download='red_lineas_benito_juarez.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
};
el('import-network').onchange=async event=>{
  const input=event.target, file=input.files[0];
  if(!file)return;
  try{
    const saved=JSON.parse(await file.text());
    if(saved.schema!==1||saved.version!==data.version||!Array.isArray(saved.lines)
       || !saved.lines.every(validFixedLine)
       || new Set(saved.lines.map(line=>line.name)).size!==saved.lines.length){
      throw Error('La red tiene datos inválidos o corresponde a otra versión del mapa.');
    }
    fixedLines=saved.lines;
    saveFixedLines('Red restaurada · '+fixedLines.length+' líneas.');
  }catch(error){
    el('network-status').textContent='No se pudo abrir la red. '+error.message;
  }finally{input.value='';}
};
