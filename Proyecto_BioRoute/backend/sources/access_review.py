"""Genera un mapa local para revisión humana de accesos POI/parada."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import networkx as nx

from backend.sources.access_candidates import AccessCandidateReport


def build_review_html(
    candidate_file: Path,
    output_file: Path,
    *,
    walk_file: Path = Path("data/processed/peatonal.graphml"),
    overwrite: bool = False,
) -> int:
    candidate_file = candidate_file.resolve()
    output_file = output_file.resolve()
    if output_file in {candidate_file, walk_file.resolve()}:
        raise ValueError("La salida HTML debe ser distinta del reporte JSON fuente.")
    if not candidate_file.is_file():
        raise FileNotFoundError(f"No se encontró el reporte de candidatos: {candidate_file}")
    if output_file.exists() and not overwrite:
        raise FileExistsError(f"Ya existe el mapa de revisión: {output_file}")

    report = AccessCandidateReport.model_validate_json(
        candidate_file.read_text(encoding="utf-8")
    )
    payload = json.dumps(
        report.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":")
    )
    # Evita que etiquetas o nombres de origen puedan cerrar el elemento script.
    payload = payload.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    graph = nx.read_graphml(walk_file)
    pairs = sorted({tuple(sorted((u, v))) for u, v in graph.edges()})
    streets = [
        [[round(float(graph.nodes[n][axis]), 6) for axis in ("y", "x")] for n in pair]
        for pair in pairs
    ]
    page = _HTML.replace("__WALK_SEGMENTS__", json.dumps(streets, separators=(",", ":")))
    output_file.write_text(page.replace("__ACCESS_REPORT__", payload), encoding="utf-8")
    return len(report.candidates)


_HTML = r'''<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Revisión de accesos · Benito Juárez</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin="">
<style>
:root{font-family:Inter,Segoe UI,Arial,sans-serif;color:#17202b;background:#f3f6f8}*{box-sizing:border-box}body{margin:0}
header{height:58px;background:#172b3a;color:white;padding:12px 20px;display:flex;align-items:center;justify-content:space-between}
header strong{font-size:17px}header span{font-size:12px;color:#cbd5dd}.layout{height:calc(100vh - 58px);display:grid;grid-template-columns:minmax(310px,390px) 1fr}
aside{overflow:auto;padding:16px;background:#fff;border-right:1px solid #d7e0e5}#map{height:100%;min-height:420px}
.counts{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;margin:10px 0 14px}.count{background:#f0f4f6;border-radius:8px;padding:8px;font-size:11px}.count b{display:block;font-size:17px;margin-top:3px}
label{display:block;font-size:12px;font-weight:650;margin:10px 0 4px}input,select,textarea,button{font:inherit}input[type=search],select,textarea{width:100%;padding:9px;border:1px solid #cbd5dc;border-radius:7px;background:white}textarea{min-height:74px;resize:vertical}
.filters{display:grid;grid-template-columns:1fr 1fr;gap:8px}.list{margin-top:10px;border-top:1px solid #e2e8ec}.item{padding:9px 5px;border-bottom:1px solid #e2e8ec;cursor:pointer}.item:hover,.item.active{background:#edf5f8}.item strong{display:block;font-size:12px}.item small{color:#5d6c77;font-size:11px}.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}
.card{margin-top:14px;padding:12px;background:#f5f8f9;border:1px solid #dce5e9;border-radius:9px}.card h2{font-size:15px;margin:0 0 8px}.meta{font-size:12px;line-height:1.55;color:#34444f}.warning{font-size:11px;line-height:1.45;background:#fff4d6;padding:8px;border-radius:6px;margin:9px 0;color:#604b13}
.actions{display:flex;flex-wrap:wrap;gap:7px;margin-top:10px}.actions button{border:0;border-radius:7px;padding:9px 10px;background:#145b76;color:white;cursor:pointer}.actions button.secondary{background:#e0e8ec;color:#1c3543}.actions button:disabled{opacity:.45;cursor:not-allowed}.hint{font-size:10px;color:#677781;line-height:1.45;margin-top:8px}
.legend{display:flex;flex-wrap:wrap;gap:8px;margin:9px 0;font-size:10px;color:#53636e}.legend span{white-space:nowrap}
.item-head{display:flex;align-items:center;justify-content:space-between;gap:8px}.include-check{width:18px;height:18px;accent-color:#168447;flex:none}.quick-toggle{margin-top:7px;padding:5px 8px;border:1px solid #aebdc5;border-radius:5px;background:#f3f7f8;cursor:pointer}
@media(max-width:760px){.layout{grid-template-columns:1fr;grid-template-rows:minmax(310px,45vh) 1fr;height:auto;min-height:calc(100vh - 58px)}#map{grid-row:1}aside{grid-row:2;border-right:0}.layout{display:flex;flex-direction:column}#map{height:45vh;flex:none}aside{overflow:visible}}
.comparison{display:grid;grid-template-rows:auto repeat(2,minmax(245px,1fr));min-width:0;overflow:auto;background:#fff}
.comparison form,.comparison h2,.comparison p{margin:8px 12px;font-size:13px}
.comparison section{display:grid;grid-template-rows:auto 1fr;border-top:1px solid #d7e0e5}
.comparison iframe{width:100%;height:100%;min-height:200px;border:0;background:#edf2f5}
@media(min-width:1000px){.layout{grid-template-columns:minmax(245px,24%) minmax(0,1fr) minmax(260px,38%)}}
@media(max-width:999px){.layout{height:auto;grid-template-rows:minmax(420px,65vh) auto}.comparison{grid-column:1/-1}}
.comparison .provider-view{width:100%;height:100%;min-height:200px;position:relative}.comparison pnx-photo-viewer{display:block;width:100%;height:100%}</style><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/maplibre-gl@4.7.1/dist/maplibre-gl.css"></head>
<body><header><strong>Revisión de accesos · Benito Juárez</strong><span>Decisiones locales en este navegador · no confirma accesos automáticamente</span></header>
<div class="layout"><aside>
<div class="meta">Marca los puntos que quieres conservar en la selección preliminar. Los no marcados se excluirán al guardar. El tipo esperado se muestra desde el catálogo; selección rápida no equivale a verificar una entrada real.</div>
<div class="legend"><span>🟢 POI</span><span>🔵 Transporte</span><span>🟠 &gt;50 m</span><span>🟣 Componente secundaria</span><span>🟩 Seleccionado temporal</span><span>✔ acceso verificado</span></div>
<div class="counts"><div class="count">Candidatos<b id="total">0</b></div><div class="count">Usar<b id="included">0</b></div><div class="count">Revisados<b id="reviewed">0</b></div><div class="count">Pendientes<b id="pending">0</b></div></div>
<div class="filters"><div><label for="role">Tipo</label><select id="role"><option value="all">Todos</option><option value="poi">Servicios (POI)</option><option value="stop">Transporte</option></select></div><div><label for="snap">Distancia al nodo</label><select id="snap"><option value="all">Todas</option><option value="within">≤ 50 m</option><option value="outside">&gt; 50 m</option></select></div></div>
<label for="query">Buscar por nombre o ID</label><input id="query" type="search" placeholder="Nombre o identificador">
<div class="actions"><button id="export-selected">Guardar selección temporal</button><button id="fit" class="secondary">Ver filtrados</button></div>
<div class="hint">Las líneas grises muestran la red peatonal del proyecto.</div>
<div class="list" id="list"></div>
<section class="card" id="review" hidden><h2 id="selected-name"></h2><div class="meta" id="selected-meta"></div>
<label><input id="include-selected" class="include-check" type="checkbox"> Incluir en selección temporal</label>
<div class="hint">Desmarcado = excluirlo de esta selección. El tipo esperado se toma del catálogo; corrígelo conceptualmente con la revisión si el lugar no coincide.</div>
<div class="warning">El anclaje es automático. Antes de marcar como verificado, comprueba en campo o con evidencia confiable la entrada, cruce, barrera y continuidad de la ruta.</div>
<label for="decision">Resultado de revisión</label><select id="decision"><option value="pending">Pendiente</option><option value="verified">Verificado con evidencia</option><option value="rejected">Rechazado / anclaje incorrecto</option></select>
<label for="reviewer">Revisor</label><input id="reviewer" placeholder="Nombre o iniciales">
<label for="evidence">Notas y referencia de evidencia</label><textarea id="evidence" placeholder="Ej.: entrada por calle…, foto/evidencia…, barrera encontrada…"></textarea>
<div class="filters"><div><label for="access-lon">Longitud del acceso confirmado</label><input id="access-lon" type="number" step="any" min="-180" max="180" placeholder="-99.16"></div><div><label for="access-lat">Latitud del acceso confirmado</label><input id="access-lat" type="number" step="any" min="-90" max="90" placeholder="19.38"></div></div>
<div class="actions"><button id="pick-access" class="secondary">Marcar acceso en mapa</button></div>
<div class="actions"><button id="save">Guardar decisión</button><button class="secondary" id="reset">Limpiar</button></div>
<div class="hint">Marcar “verificado” requiere revisor, evidencia y coordenadas reales del acceso. Usa “Marcar acceso en mapa” para registrar el punto; el anclaje a la red se recalculará después.</div></section>
<div class="actions"><button id="export">Exportar revisión detallada JSON</button></div>
<label for="import-file">Reanudar desde decisiones exportadas</label><input id="import-file" type="file" accept="application/json,.json">
<div class="hint" id="storage-hint">Exporta el JSON para conservar tus decisiones.</div>
</aside><div id="map" aria-label="Mapa de revisión de accesos"></div>
<div class="comparison">
<p id="comparison-status">Selecciona un punto para comparar.</p>
<section><h2>Mapa de calles · OpenFreeMap</h2><div class="provider-view" id="street-map"></div></section>
<section><h2>Fotos cercanas · Panoramax</h2><div class="provider-view" id="street-photos" aria-live="polite"></div></section>
</div></div>
<script src="https://cdn.jsdelivr.net/npm/maplibre-gl@4.7.1/dist/maplibre-gl.js"></script><script type="module" src="https://cdn.jsdelivr.net/npm/@panoramax/web-viewer@5.0.0/build/esm/index_photoviewer.js"></script><script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>
<script>
const report=__ACCESS_REPORT__;const candidates=report.candidates;const summary=report.summary;
const storageKey='bj-access-review-v1-'+summary.catalog_sha256.slice(0,16)+'-'+summary.walk_graph_sha256.slice(0,16);
let decisions={},storageAvailable=true;try{decisions=JSON.parse(localStorage.getItem(storageKey)||'{}')}catch{decisions={};storageAvailable=false}
const map=L.map('map',{maxZoom:20}).setView([19.38,-99.16],14);
map.attributionControl.addAttribution('© OpenStreetMap contributors · ODbL');
map.createPane('walkBase');
map.getPane('walkBase').style.zIndex=350;
L.polyline(__WALK_SEGMENTS__, {
  pane:'walkBase', renderer:L.canvas({pane:'walkBase'}), interactive:false,
  color:'#748690', weight:1.4, opacity:.75
}).addTo(map);
if(candidates.length)map.fitBounds(candidates.map(c=>[c.latitude,c.longitude]),{padding:[24,24],maxZoom:16});
let accessMarker=null,pickingAccess=false;
const markers=new Map();let selected=null;const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const decisionOf=c=>decisions[c.record_id]?.status||'pending';
function color(c){const d=decisionOf(c);if(decisions[c.record_id]?.selected_for_pilot)return '#20a66a';if(d==='verified')return '#168447';if(d==='rejected')return '#bd3540';if(!c.within_tolerance)return '#a45a12';if(!c.in_largest_component)return '#7651a8';return c.role==='stop'?'#1677a8':'#287c61'}
function filtered(){const role=document.querySelector('#role').value,snap=document.querySelector('#snap').value,q=document.querySelector('#query').value.trim().toLowerCase();return candidates.filter(c=>(role==='all'||c.role===role)&&(snap==='all'||(snap==='within'?c.within_tolerance:!c.within_tolerance))&&(!q||(c.name+' '+c.record_id).toLowerCase().includes(q)))}
function persist(){try{localStorage.setItem(storageKey,JSON.stringify(decisions))}catch{storageAvailable=false;document.querySelector('#storage-hint').textContent='El navegador no permite almacenamiento local: las decisiones viven solo en esta sesión. Exporta el JSON antes de cerrar.'}render()}
function expectedType(c){const value=String(c.kind||'').toLowerCase();if(c.role==='stop'){if(value.includes('metrobus')||value.includes('metrobús'))return 'Estación o parada de Metrobús';if(value.includes('metro'))return 'Estación o acceso del Metro';return 'Parada de transporte público'}if(value.includes('hospital')||value.includes('salud'))return 'Hospital o centro de salud';if(value.includes('escuela')||value.includes('school'))return value.includes('priv')?'Escuela privada':'Escuela pública';return c.kind||'Servicio público'}
function toggleCandidate(c,value){const previous=decisions[c.record_id]||{status:'pending',reviewer:'',evidence:'',access_longitude:null,access_latitude:null,reviewed_at:null};decisions[c.record_id]={...previous,selected_for_pilot:typeof value==='boolean'?value:!previous.selected_for_pilot};persist()}
let streetMap, streetPin, photoRequest;
let streetViewWindow;
function showPhotoFallback(panel,candidate,message){
  const note = document.createElement('p');
  note.textContent = message;
  const action = document.createElement('button');
  action.className = 'quick-toggle';
  action.textContent = 'Ver este punto en Street View';
  action.onclick = () => {
    if(!streetViewWindow || streetViewWindow.closed){
      streetViewWindow = window.open('about:blank','_blank');
      if(!streetViewWindow){
        note.textContent = 'El navegador bloqueó la ventana. Usa el enlace del punto en el mapa.';
        return;
      }
      streetViewWindow.opener = null;
    }
    const url = new URL('https://www.google.com/maps/@');
    url.search = new URLSearchParams({
      api:'1',map_action:'pano',viewpoint:[candidate.latitude,candidate.longitude].join(',')
    });
    streetViewWindow.location = url.href;
    streetViewWindow.focus();
  };
  panel.replaceChildren(note,action);
}
async function updateComparison(candidate){
  const {latitude:lat,longitude:lon} = candidate;
  const point = [lon,lat];
  document.querySelector('#comparison-status').textContent = (candidate.name || candidate.record_id)+' · '+lat+', '+lon;
  const mapPanel = document.querySelector('#street-map');
  try{
    if(!streetMap){
      streetMap = new maplibregl.Map({
        container:mapPanel,style:'https://tiles.openfreemap.org/styles/liberty',
        center:point,zoom:17
      });
      streetPin = new maplibregl.Marker({color:'#b62437'}).setLngLat(point).addTo(streetMap);
    }else{
      streetMap.jumpTo({center:point,zoom:17});
      streetPin.setLngLat(point);
    }
  }catch{
    mapPanel.textContent = 'No se pudo cargar el mapa de calles.';
  }

  photoRequest?.abort();
  const request = new AbortController();
  photoRequest = request;
  const photos = document.querySelector('#street-photos');
  photos.textContent = 'Buscando fotos cercanas…';
  const endpoint = 'https://api.panoramax.xyz/api';
  try{
    const url = new URL(endpoint+'/search');
    const bounds = [lon-.001,lat-.001,lon+.001,lat+.001];
    url.search = new URLSearchParams({bbox:bounds.join(','),limit:'50'});
    const response = await fetch(url,{signal:request.signal});
    if(!response.ok)throw Error('Panoramax no disponible');
    const result = await response.json();
    if(request.signal.aborted)return;
    const distance = feature => {
      const [x,y] = feature.geometry.coordinates;
      return ((x-lon)*Math.cos(lat*Math.PI/180))**2+(y-lat)**2;
    };
    const closest = result.features.filter(f=>f.geometry?.type==='Point' && f.id && f.collection)
      .sort((a,b)=>distance(a)-distance(b))[0];
    if(!closest){
      showPhotoFallback(photos,candidate,'Panoramax no encontró fotos en el área consultada.');
      return;
    }
    const viewer = document.createElement('pnx-photo-viewer');
    viewer.setAttribute('endpoint',endpoint);
    viewer.setAttribute('sequence',closest.collection);
    viewer.setAttribute('picture',closest.id);
    photos.replaceChildren(viewer);
  }catch(error){
    if(!request.signal.aborted)showPhotoFallback(photos,candidate,'No se pudo consultar Panoramax.');
  }
}
function googleLinks(c){
  const coordinates = [c.latitude,c.longitude].join(',');
  const location = encodeURIComponent(coordinates);
  const links = document.createElement('div');
  links.className = 'actions';
  for(const [label,url] of [
    ['Abrir en Google Maps','https://www.google.com/maps/search/?api=1&query='+location],
    ['Street View cercano','https://www.google.com/maps/@?api=1&map_action=pano&viewpoint='+location]
  ]){
    const link = document.createElement('a');
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = label;
    links.append(link);
  }
  const text = document.createElement('small');
  text.textContent = coordinates;
  links.append(text);
  return links;
}
function setAccessPoint(lat,lon){document.querySelector('#access-lat').value=lat.toFixed(7);document.querySelector('#access-lon').value=lon.toFixed(7);if(accessMarker)accessMarker.setLatLng([lat,lon]);else accessMarker=L.circleMarker([lat,lon],{radius:9,color:'#6d36a8',fillColor:'#9e6bd1',fillOpacity:.95,weight:3}).addTo(map).bindTooltip('Acceso confirmado por revisión')}
function select(c){selected=c;updateComparison(c);document.querySelector('#review').hidden=false;document.querySelector('#selected-name').textContent=c.name||c.record_id;document.querySelector('#selected-meta').innerHTML=`Esperado según catálogo: <b>${esc(expectedType(c))}</b><br>ID <b>${esc(c.record_id)}</b> · ${c.role==='poi'?'Servicio':'Transporte'} · ${esc(c.kind)}<br>Distancia al nodo: <b>${Number(c.snap_distance_m).toFixed(1)} m</b> · nodo candidato ${esc(c.candidate_walk_node)}<br>Componente ${esc(c.weak_component_id)} (${Number(c.weak_component_nodes).toLocaleString()} nodos) · ${c.in_largest_component?'componente mayor':'componente secundaria'}<br>Estado geográfico: ${c.within_tolerance?'dentro de 50 m':'fuera de 50 m'}`;const d=decisions[c.record_id]||{};document.querySelector('#decision').value=d.status||'pending';document.querySelector('#include-selected').checked=Boolean(d.selected_for_pilot);document.querySelector('#reviewer').value=d.reviewer||'';document.querySelector('#evidence').value=d.evidence||'';document.querySelector('#access-lon').value=d.access_longitude??'';document.querySelector('#access-lat').value=d.access_latitude??'';if(accessMarker)map.removeLayer(accessMarker);accessMarker=null;if(d.access_latitude!=null&&d.access_longitude!=null)setAccessPoint(Number(d.access_latitude),Number(d.access_longitude));map.setView([c.latitude,c.longitude],17);markers.get(c.record_id)?.openPopup()}
function render(){document.querySelector('#total').textContent=candidates.length;const reviewed=Object.values(decisions).filter(d=>d.status==='verified'||d.status==='rejected').length;document.querySelector('#reviewed').textContent=reviewed;document.querySelector('#pending').textContent=candidates.length-reviewed;document.querySelector('#included').textContent=Object.values(decisions).filter(d=>d.selected_for_pilot).length;const rows=filtered();const list=document.querySelector('#list');list.replaceChildren();for(const c of rows){const d=decisions[c.record_id]||{};const div=document.createElement('div');div.className='item'+(selected?.record_id===c.record_id?' active':'');const dot=d.status==='verified'?'#168447':d.status==='rejected'?'#bd3540':d.selected_for_pilot?'#20a66a':!c.within_tolerance?'#a45a12':!c.in_largest_component?'#7651a8':c.role==='stop'?'#1677a8':'#287c61';div.innerHTML=`<div class="item-head"><strong><i class="dot" style="background:${dot}"></i>${esc(c.name||c.record_id)}</strong><input class="include-check" type="checkbox" aria-label="Incluir ${esc(c.name||c.record_id)}"></div><small>${esc(expectedType(c))} · ${esc(c.record_id)} · ${Number(c.snap_distance_m).toFixed(1)} m</small><br><small>${d.status==='verified'?'acceso verificado':d.status==='rejected'?'acceso rechazado':d.selected_for_pilot?'seleccionado temporal':'sin seleccionar'}</small>`;const checkbox=div.querySelector('input');checkbox.checked=Boolean(d.selected_for_pilot);checkbox.onclick=event=>event.stopPropagation();checkbox.onchange=event=>toggleCandidate(c,event.target.checked);div.onclick=()=>select(c);list.append(div)}for(const c of candidates){const m=markers.get(c.record_id);if(rows.includes(c)){if(!map.hasLayer(m))m.addTo(map);m.setStyle({color:color(c),fillColor:color(c)})}else if(map.hasLayer(m))map.removeLayer(m)}}
for(const c of candidates){const m=L.circleMarker([c.latitude,c.longitude],{radius:c.role==='stop'?7:5,color:color(c),fillColor:color(c),fillOpacity:.8,weight:1});const popup=document.createElement('div');const title=document.createElement('strong');title.textContent=c.name||c.record_id;const details=document.createElement('div');details.textContent=`Esperado: ${expectedType(c)} · ${Number(c.snap_distance_m).toFixed(1)} m · ${c.in_largest_component?'componente mayor':'componente secundaria'}`;const button=document.createElement('button');button.className='quick-toggle';button.type='button';button.textContent=decisions[c.record_id]?.selected_for_pilot?'Quitar de selección':'Incluir en selección';button.addEventListener('click',event=>{event.stopPropagation();toggleCandidate(c);button.textContent=decisions[c.record_id]?.selected_for_pilot?'Quitar de selección':'Incluir en selección'});popup.append(title,details,googleLinks(c),button);m.bindPopup(popup);m.on('click',()=>select(c));markers.set(c.record_id,m)}
for(const id of ['role','snap'])document.querySelector('#'+id).addEventListener('change',render);document.querySelector('#query').addEventListener('input',render);
document.querySelector('#pick-access').onclick=()=>{if(!selected){alert('Selecciona primero un candidato.');return}pickingAccess=true;alert('Haz clic en el mapa sobre la entrada real. Evita usar el centro geométrico del edificio si la entrada está en otro punto.')};
map.on('click',event=>{if(!pickingAccess)return;pickingAccess=false;setAccessPoint(event.latlng.lat,event.latlng.lng)});
document.querySelector('#save').onclick=()=>{
if(!selected)return;
const status=document.querySelector('#decision').value;
const reviewer=document.querySelector('#reviewer').value.trim();
const evidence=document.querySelector('#evidence').value.trim();
const lonText=document.querySelector('#access-lon').value.trim();
const latText=document.querySelector('#access-lat').value.trim();
const lon=Number(lonText),lat=Number(latText);
if(status!=='pending'&&(!reviewer||evidence.length<8)){alert('Para cerrar la revisión indica revisor y una nota o referencia de evidencia (mínimo 8 caracteres).');return}
if(status==='verified'&&(!lonText||!latText||!Number.isFinite(lon)||!Number.isFinite(lat)||lon < -180||lon > 180||lat < -90||lat > 90)){alert('Para verificar indica las coordenadas geográficas del acceso real.');return}
decisions[selected.record_id]={status,reviewer,evidence,access_longitude:status==='verified'?lon:null,access_latitude:status==='verified'?lat:null,reviewed_at:status==='pending'?null:new Date().toISOString(),selected_for_pilot:Boolean(decisions[selected.record_id]?.selected_for_pilot)};persist()};
document.querySelector('#include-selected').onchange=event=>{if(selected)toggleCandidate(selected,event.target.checked)};
document.querySelector('#export-selected').onclick=()=>{const chosen=candidates.filter(c=>decisions[c.record_id]?.selected_for_pilot);if(!chosen.length){alert('No hay puntos marcados para guardar.');return}const payload={schema_version:1,selection_type:'temporary_candidate_selection',generated_at:new Date().toISOString(),note:'Selección preliminar; no significa acceso físico verificado ni es válida como manifiesto de ruteo.',candidate_source:{catalog_sha256:summary.catalog_sha256,walk_graph_sha256:summary.walk_graph_sha256,candidate_count:candidates.length},selected_count:chosen.length,excluded_count:candidates.length-chosen.length,selected:chosen.map(c=>({record_id:c.record_id,role:c.role,name:c.name,expected_type:expectedType(c),catalog_kind:c.kind,weight:c.weight,longitude:c.longitude,latitude:c.latitude,candidate_walk_node:c.candidate_walk_node,snap_distance_m:c.snap_distance_m,within_50m:c.within_tolerance,in_largest_component:c.in_largest_component,access_verified:false}))};const blob=new Blob([JSON.stringify(payload,null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='access_candidates_seleccionados.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
document.querySelector('#reset').onclick=()=>{if(!selected)return;delete decisions[selected.record_id];persist();select(selected)};
document.querySelector('#fit').onclick=()=>{const rows=filtered();if(rows.length){const bounds=L.latLngBounds(rows.map(c=>[c.latitude,c.longitude]));map.fitBounds(bounds.pad(.08))}};
document.querySelector('#export').onclick=()=>{const payload={schema_version:1,generated_at:new Date().toISOString(),candidate_source:{catalog_sha256:summary.catalog_sha256,walk_graph_sha256:summary.walk_graph_sha256,candidate_count:candidates.length},decisions:candidates.map(c=>({record_id:c.record_id,role:c.role,candidate_walk_node:c.candidate_walk_node,snap_distance_m:c.snap_distance_m,in_largest_component:c.in_largest_component,...(decisions[c.record_id]||{status:'pending',reviewer:'',evidence:'',access_longitude:null,access_latitude:null,reviewed_at:null}),selected_for_pilot:Boolean(decisions[c.record_id]?.selected_for_pilot)}))};const blob=new Blob([JSON.stringify(payload,null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='access_review_decisions.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
document.querySelector('#import-file').onchange=async event=>{const file=event.target.files?.[0];if(!file)return;try{const payload=JSON.parse(await file.text());if(payload.candidate_source?.catalog_sha256!==summary.catalog_sha256||payload.candidate_source?.walk_graph_sha256!==summary.walk_graph_sha256)throw Error('El archivo pertenece a otra versión de catálogo o red.');if(!Array.isArray(payload.decisions)||payload.decisions.length!==candidates.length)throw Error('El archivo está incompleto o no corresponde a este universo de candidatos.');const known=new Map(candidates.map(c=>[c.record_id,c.role])),next={};for(const d of payload.decisions){if(!known.has(d.record_id)||known.get(d.record_id)!==d.role||next[d.record_id]||!['pending','verified','rejected'].includes(d.status))throw Error('El archivo incluye un registro repetido/desconocido o un estado inválido.');if(d.status!=='pending'&&(!String(d.reviewer||'').trim()||String(d.evidence||'').trim().length<8))throw Error('Hay decisiones cerradas sin revisor o evidencia.');if(d.status==='verified'&&(d.access_longitude==null||d.access_latitude==null||!Number.isFinite(Number(d.access_longitude))||!Number.isFinite(Number(d.access_latitude))||Number(d.access_longitude)<-180||Number(d.access_longitude)>180||Number(d.access_latitude)<-90||Number(d.access_latitude)>90||!d.reviewed_at))throw Error('Un acceso verificado carece de coordenadas/fecha válidas.');next[d.record_id]={status:d.status,reviewer:d.reviewer||'',evidence:d.evidence||'',access_longitude:d.access_longitude??null,access_latitude:d.access_latitude??null,reviewed_at:d.reviewed_at||null,selected_for_pilot:Boolean(d.selected_for_pilot)}}decisions=next;persist();alert('Revisión importada. Revisa el conteo antes de continuar.')}catch(error){alert('No se pudo importar: '+error.message)}event.target.value=''};
if(!storageAvailable)document.querySelector('#storage-hint').textContent='El navegador no permite almacenamiento local: las decisiones viven solo en esta sesión. Exporta el JSON antes de cerrar.';
render();</script></body></html>'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--candidates", type=Path, default=Path("data/processed/access_candidates.json")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("outputs/access_review_bj.html")
    )
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--walk", type=Path, default=Path("data/processed/peatonal.graphml"))
    args = parser.parse_args()
    count = build_review_html(args.candidates, args.output, walk_file=args.walk, overwrite=args.overwrite)
    print(json.dumps({"status": "ready", "candidate_count": count, "output": str(args.output)}))


if __name__ == "__main__":
    main()
