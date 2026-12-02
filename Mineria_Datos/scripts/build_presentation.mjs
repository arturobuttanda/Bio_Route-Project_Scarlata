import fs from "node:fs/promises";
import path from "node:path";
import { constants as fsConstants } from "node:fs";
import { createHash } from "node:crypto";
import { fileURLToPath, pathToFileURL } from "node:url";
import { resolvePresentationFont, finalizePresentation } from "../.tmp/presentation-skill/container_tools/artifact_tool_utils.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const runtimeModules = "C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules";
const { Presentation, PresentationFile } = await import(pathToFileURL(path.join(runtimeModules, "@oai", "artifact-tool", "dist", "artifact_tool.mjs")).href);
const buildDir = path.join(root, "tmp", "presentation_build");
const outputDir = path.join(root, "outputs", "presentacion_borrador");
const candidate = path.join(buildDir, "candidate.pptx");
const finalPath = path.join(outputDir, "presentacion_benito_juarez_borrador_v2.pptx");
const skillDir = path.join(root, ".tmp", "presentation-skill");
const runtimePython = "C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe";
const fontFamily = resolvePresentationFont();
const C = { navy: "#102334", ink: "#142838", teal: "#087E8B", aqua: "#25B8B2", amber: "#F1A83B", red: "#B42318", pale: "#E7F2F2", gray: "#526574", light: "#F6F8FA", white: "#FFFFFF", line: "#D6E0E6" };

await fs.mkdir(buildDir, { recursive: true });
await fs.mkdir(outputDir, { recursive: true });
const presentation = Presentation.create({ slideSize: { width: 1280, height: 720 } });

function text(slide, value, x, y, w, h, opts = {}) {
  const shape = slide.shapes.add({
    geometry: "textbox",
    position: { left: x, top: y, width: w, height: h },
    fill: "none",
    line: { style: "solid", fill: "none", width: 0 },
    text: value,
  });
  shape.text.style = {
    fontFamily,
    fontSize: opts.size ?? "20pt",
    bold: opts.bold ?? false,
    color: opts.color ?? C.ink,
    alignment: opts.align ?? "left",
    verticalAlignment: opts.valign ?? "middle",
    wrap: true,
    ...opts.style,
  };
  return shape;
}

function box(slide, x, y, w, h, fill, line = fill, radius = 14) {
  return slide.shapes.add({
    geometry: "roundRect",
    position: { left: x, top: y, width: w, height: h },
    fill,
    line: { style: "solid", fill: line, width: 1 },
    borderRadius: radius,
  });
}

function line(slide, x1, y1, x2, y2, color = C.line, width = 2) {
  slide.shapes.add({
    geometry: "line",
    position: { left: x1, top: y1, width: x2 - x1, height: y2 - y1 },
    line: { style: "solid", fill: color, width },
  });
}

function bodySlide(title, subtitle, source, pending = "") {
  const slide = presentation.slides.add();
  slide.background.fill = C.light;
  slide.shapes.add({ geometry: "rect", position: { left: 0, top: 0, width: 1280, height: 12 }, fill: C.teal, line: { fill: C.teal, width: 0 } });
  text(slide, title, 62, 42, 1155, 56, { size: "32pt", bold: true, color: C.navy });
  text(slide, subtitle, 64, 108, 1130, 50, { size: "17pt", color: C.gray, valign: "top" });
  line(slide, 64, 652, 1216, 652, C.line, 1);
  if (pending) text(slide, `[Validar ${pending}]`, 66, 632, 1120, 28, { size: "10pt", color: C.red, bold: true });
  const sourceLabel = source.replace(/^fuentes?\s*(?:local)?\s*:\s*/i, "");
  text(slide, `Sources: ${sourceLabel}`, 66, 660, 1050, 28, { size: "10pt", color: C.gray, valign: "top" });
  text(slide, `${String(presentation.slides.items.length).padStart(2, "0")} / 12`, 1134, 660, 82, 24, { size: "10pt", color: C.gray, align: "right" });
  return slide;
}

function notes(slide, cue, sources = "") {
  slide.speakerNotes.text = `${cue}${sources ? `\n\nFuentes: ${sources}` : ""}`;
}

// 1 · Cover
{
  const slide = presentation.slides.add();
  slide.shapes.add({ geometry: "rect", position: { left: 0, top: 0, width: 1280, height: 720 }, fill: C.navy, line: { fill: C.navy, width: 0 } });
  const coverBytes = await fs.readFile(path.join(root, "assets", "presentation", "cover_mobility_concept.png"));
  slide.images.add({ blob: coverBytes.buffer.slice(coverBytes.byteOffset, coverBytes.byteOffset + coverBytes.byteLength), contentType: "image/png", alt: "Ilustración conceptual de una cuadrícula urbana con rutas de movilidad, sin ubicaciones geográficas verificadas.", fit: "cover", position: { left: 560, top: 0, width: 720, height: 720 } });
  text(slide, "Planeación urbana y\nmovilidad en Benito Juárez", 64, 170, 535, 188, { size: "38pt", bold: true, color: C.white, valign: "top" });
  text(slide, "ETL, cubos analíticos y optimización de rutas", 68, 386, 490, 70, { size: "20pt", color: "#D2E0E9", valign: "top" });
  text(slide, "Borrador de trabajo · Práctica 6", 70, 502, 490, 38, { size: "16pt", bold: true, color: C.amber });
  text(slide, "Integrantes, grupo y profesor: PENDIENTE", 70, 550, 500, 34, { size: "14pt", color: "#F8C977" });
  text(slide, "Ilustración conceptual; no muestra una red geográfica real", 70, 668, 680, 26, { size: "11pt", color: "#C0CFD9" });
  notes(slide, "Presentar el objetivo académico y aclarar que esta versión documenta un piloto analítico. La ilustración de portada es conceptual, no un mapa de Benito Juárez.");
}

// 2 · Problem and question
{
  const slide = bodySlide("El camino más corto no siempre cubre mejor", "La planeación debe equilibrar tiempo, cobertura y traslape entre rutas.", "Fuente: alcance y objetivos del piloto documentados en docs/ARQUITECTURA_CUBO_RAG.md");
  const cards = [
    ["Tiempo", "Dijkstra da una referencia mínima para cada corredor."],
    ["Cobertura", "Una alternativa puede atender más puntos priorizados."],
    ["Movilidad", "Tráfico, cierres y accesos pueden cambiar la factibilidad."],
  ];
  cards.forEach(([head, body], i) => {
    const x = 64 + i * 390;
    box(slide, x, 220, 350, 220, C.white, C.line);
    text(slide, head, x + 24, 246, 302, 42, { size: "24pt", bold: true, color: i === 0 ? C.teal : i === 1 ? C.amber : C.navy });
    text(slide, body, x + 24, 306, 302, 96, { size: "18pt", color: C.ink, valign: "top" });
  });
  box(slide, 64, 480, 1140, 90, C.pale, C.pale);
  text(slide, "Pregunta: ¿qué conjunto de rutas cubre más puntos sin exceder el límite de tiempo acordado?", 88, 496, 1090, 62, { size: "21pt", bold: true, color: C.navy });
  notes(slide, "Explicar por qué se evalúan soluciones multiobjetivo. El peso uniforme de POI es una aproximación y todavía no representa demanda observada.");
}

// 3 · CRISP-DM
{
  const slide = bodySlide("CRISP-DM organiza el ciclo de trabajo", "El proyecto ya ejecuta ETL, análisis y prototipos; falta cerrar validación local y entrega.", "Fuente: docs/ARQUITECTURA_CUBO_RAG.md, sección CRISP-DM");
  const phases = ["Entender\nel problema", "Entender\nlos datos", "Preparar\nlos datos", "Modelar\nrutas y perfiles", "Evaluar\nresultados", "Despliegue\ny entrega"];
  phases.forEach((p, i) => {
    const x = 52 + i * 202;
    box(slide, x, 268, 176, 140, i < 4 ? C.white : "#FFF5E4", i < 4 ? C.line : "#F2D8AA");
    text(slide, String(i + 1).padStart(2, "0"), x + 16, 283, 42, 32, { size: "15pt", bold: true, color: C.teal });
    text(slide, p, x + 16, 325, 146, 64, { size: "17pt", bold: true, color: C.navy, align: "center" });
  });
  text(slide, "El alcance de producción depende de contar con una red peatonal local y accesos revisados.", 74, 477, 1110, 56, { size: "19pt", bold: true, color: C.gray, align: "center" });
  notes(slide, "CRISP-DM resume las fases; no implica que todas estén cerradas. El pipeline de rutas se probó con una fixture sintética.");
}

// 4 · Inventory
{
  const slide = bodySlide("Las fuentes cubren servicios locales y afluencia metropolitana", "El periodo y el universo de cada dataset determinan qué preguntas puede responder.", "Fuentes: Portal de Datos Abiertos CDMX; resúmenes compactos del ETL local.");
  const rows = [
    ["Límite BJ", "INEGI 2020", "polígono de trabajo"],
    ["Escuelas", "370 puntos", "76 públicas, 294 privadas"],
    ["Salud", "1 unidad", "catálogo gubernamental local"],
    ["Metro + Metrobús", "56 candidatas", "dentro del límite + 500 m"],
    ["Afluencia Metro", "415,350 filas", "red CDMX, 2021–oct. 2026"],
  ];
  const xs = [76, 380, 632];
  ["Conjunto", "Volumen auditado", "Alcance"].forEach((h, i) => { box(slide, xs[i], 202, i === 0 ? 294 : i === 1 ? 230 : 500, 48, C.navy, C.navy, 5); text(slide, h, xs[i] + 12, 207, (i === 0 ? 270 : i === 1 ? 206 : 476), 38, { size: "15pt", bold: true, color: C.white }); });
  rows.forEach((row, r) => {
    const y = 252 + r * 57;
    const widths = [294, 230, 500];
    row.forEach((v, i) => { box(slide, xs[i], y, widths[i], 54, r % 2 ? C.white : "#EDF3F6", C.line, 4); text(slide, v, xs[i] + 12, y + 6, widths[i] - 24, 42, { size: "15pt", color: C.ink }); });
  });
  text(slide, "Afluencia Metro describe la ciudad; no se atribuye a la alcaldía.", 78, 550, 1100, 35, { size: "16pt", bold: true, color: C.red });
  notes(slide, "Explicar que una unidad de salud en el inventario no significa que Benito Juárez solo tenga una. El conjunto fuente solo devuelve un registro gubernamental localizado dentro de los filtros usados.", "https://datos.cdmx.gob.mx/dataset/alcaldias ; https://datos.cdmx.gob.mx/dataset/escuelas-publicas ; https://datos.cdmx.gob.mx/dataset/escuelas-privadas ; https://datos.cdmx.gob.mx/dataset/hospitales-y-centros-de-salud ; https://datos.cdmx.gob.mx/dataset/lineas-y-estaciones-del-metro ; https://datos.cdmx.gob.mx/dataset/geolocalizacion-metrobus ; https://datos.cdmx.gob.mx/dataset/afluencia-diaria-del-metro-cdmx/resource/0e8ffe58-28bb-4dde-afcd-e5f5b4de4ccb");
}

// 5 · ETL
{
  const slide = bodySlide("El ETL conserva procedencia y reglas espaciales", "Fuentes originales pasan por validación antes de entrar a los almacenes analíticos.", "Fuente local: src/ingestion/ridership.py y src/ingestion/cdmx_catalog.py", "completar el ETL con red peatonal local y sus controles");
  const steps = [["Fuente", "CSV / SHP ZIP"], ["Auditoría", "checksum y licencia"], ["Validación", "fechas, claves, CRS"], ["Transformar", "limpieza y UTM 14N"], ["Almacén", "DuckDB + resumen"]];
  steps.forEach(([h, b], i) => {
    const x = 56 + i * 238;
    box(slide, x, 258, 202, 132, C.white, C.line);
    text(slide, h, x + 12, 278, 178, 36, { size: "18pt", bold: true, color: C.teal, align: "center" });
    text(slide, b, x + 16, 326, 170, 42, { size: "15pt", color: C.ink, align: "center" });
    if (i < steps.length - 1) line(slide, x + 203, 324, x + 232, 324, C.amber, 4);
  });
  box(slide, 80, 452, 1100, 96, C.pale, C.pale);
  text(slide, "Las distancias y buffers usan EPSG:32614. La visualización e intercambio geográfico usan EPSG:4326.", 104, 470, 1050, 58, { size: "18pt", bold: true, color: C.navy, align: "center" });
  notes(slide, "Describir la carga de afluencia y el catálogo geoespacial. La red peatonal real no está disponible, así que esa etapa no aparece como ETL completado.");
}

// 6 · Data architecture
{
  const slide = bodySlide("El esquema estrella vincula hechos y dimensiones", "Cada tabla de hechos conserva su grano. El histórico Metro se mantiene en su propio esquema.", "docs/ARQUITECTURA_CUBO_RAG.md, esquema estrella y dominios de datos", "conectar el catálogo a una red peatonal validada");
  const dims = [["Dimensión tiempo", 70], ["Dimensión método", 365], ["Dimensión escenario", 660], ["Dimensión espacio", 955]];
  dims.forEach(([label, x]) => {
    box(slide, x, 214, 250, 76, C.white, C.teal, 8);
    text(slide, label, x + 12, 228, 226, 46, { size: "16pt", bold: true, color: C.teal, align: "center" });
    box(slide, x + 123, 290, 3, 42, C.line, C.line, 0);
  });
  box(slide, 193, 329, 892, 3, C.line, C.line, 0);
  box(slide, 638, 329, 3, 32, C.amber, C.amber, 0);
  box(slide, 425, 360, 430, 100, C.navy, C.navy, 12);
  text(slide, "Hechos del piloto", 449, 373, 382, 34, { size: "21pt", bold: true, color: C.white, align: "center" });
  text(slide, "plan · ruta · cobertura", 449, 414, 382, 32, { size: "16pt", color: "#D2E0E9", align: "center" });
  box(slide, 345, 460, 3, 24, C.amber, C.amber, 0);
  box(slide, 932, 460, 3, 24, C.amber, C.amber, 0);
  box(slide, 346, 482, 588, 3, C.line, C.line, 0);
  box(slide, 638, 482, 3, 28, C.amber, C.amber, 0);
  box(slide, 215, 510, 270, 70, C.white, C.teal, 8);
  text(slide, "Dimensión POI", 231, 523, 238, 40, { size: "16pt", bold: true, color: C.teal, align: "center" });
  box(slide, 795, 510, 270, 70, C.white, C.teal, 8);
  text(slide, "Dimensión parada", 811, 523, 238, 40, { size: "16pt", bold: true, color: C.teal, align: "center" });
  notes(slide, "El piloto agrupa medidas por plan, ruta/corredor y cobertura. Dimensiones de tiempo, método, escenario, espacio, POI y parada permiten filtrar y agregar. La afluencia histórica usa otro grano y permanece en una base separada. El catálogo local todavía no está conectado a una red peatonal.");
}

// 7 · Cubes
{
  const slide = bodySlide("Los cubos resumen cobertura, factibilidad y métodos", "El cubo histórico agrega mes, línea y estación en ocho niveles del lattice.", "Fuente: src/simulation/cubes.sql, src/ingestion/ridership.py y docs/ARQUITECTURA_CUBO_RAG.md", "interpretar los resultados sobre una ejecución local y capturar la consulta");
  const cubes = [["Cobertura", "POI servidos por plan"], ["Factibilidad", "tiempo frente a 1.5×"], ["Métodos", "tiempo, cobertura, traslape"]];
  cubes.forEach(([h, b], i) => {
    const x = 70 + i * 390;
    box(slide, x, 210, 350, 118, C.white, C.line);
    text(slide, h, x + 20, 226, 310, 36, { size: "20pt", bold: true, color: i === 1 ? C.amber : C.teal });
    text(slide, b, x + 20, 274, 310, 36, { size: "16pt", color: C.ink });
  });
  text(slide, "Lattice de afluencia: mes · línea · estación", 90, 382, 1080, 38, { size: "19pt", bold: true, color: C.navy, align: "center" });
  const levels = ["3 dims", "mes + línea", "mes + estación", "línea + estación", "mes", "línea", "estación", "total"];
  levels.forEach((label, i) => { const x = 77 + i * 143; box(slide, x, 442, 124, 66, i === 7 ? C.navy : C.pale, i === 7 ? C.navy : C.line, 6); text(slide, label, x + 8, 450, 108, 48, { size: "12pt", bold: true, color: i === 7 ? C.white : C.ink, align: "center" }); });
  notes(slide, "La agregación CUBE sobre tres dimensiones produce ocho combinaciones. La consulta del piloto debe conservar el mismo run_id y un universo compatible de corredores/POI.");
}

// 8 · Routing
{
  const slide = bodySlide("La búsqueda conserva el límite de 1.5× Dijkstra", "NSGA-II y SPEA2 comparan alternativas de cobertura y traslape en los mismos escenarios.", "Fuente local: src/simulation/; corrida sintética 197e7e563be0e248", "sustituir la red de demostración por red vial y peatonal local");
  box(slide, 82, 236, 290, 120, C.white, C.teal);
  text(slide, "Dijkstra", 106, 254, 242, 38, { size: "22pt", bold: true, color: C.teal, align: "center" });
  text(slide, "tiempo mínimo de referencia", 104, 300, 248, 38, { size: "15pt", color: C.ink, align: "center" });
  line(slide, 378, 296, 488, 296, C.amber, 4);
  box(slide, 500, 218, 310, 158, C.white, C.amber);
  text(slide, "Máximo 1.5×", 524, 240, 262, 38, { size: "22pt", bold: true, color: C.amber, align: "center" });
  text(slide, "límite por corredor y escenario", 524, 290, 262, 48, { size: "15pt", color: C.ink, align: "center" });
  line(slide, 818, 296, 928, 296, C.teal, 4);
  box(slide, 940, 236, 258, 120, C.white, C.navy);
  text(slide, "NSGA-II / SPEA2", 954, 255, 230, 36, { size: "19pt", bold: true, color: C.navy, align: "center" });
  text(slide, "alternativas multiobjetivo", 956, 302, 226, 36, { size: "14pt", color: C.ink, align: "center" });
  text(slide, "Cobertura caminable a 400 m · cada POI se cuenta una sola vez", 96, 432, 1080, 46, { size: "18pt", bold: true, color: C.ink, align: "center" });
  box(slide, 220, 508, 840, 60, C.navy, C.navy, 8);
  text(slide, "Ejecución disponible: 2 corredores · 12 POI · 3 escenarios · fixture sintética", 246, 516, 790, 42, { size: "16pt", bold: true, color: C.white, align: "center" });
  notes(slide, "El piloto permite reproducir operadores y consultas, no demuestra rutas útiles en BJ. El límite 1.5× se aplica a referencia por corredor según el contrato actual y debe confirmarse con el equipo.");
}

// 9 · K-means
{
  const slide = bodySlide("K-Means encontró dos perfiles metropolitanos", "El análisis usa estaciones con doce meses y al menos 300 días reportados en 2025.", "Fuente local: outputs/perfiles_metro_2025/profiles_summary.json", "interpretar estos grupos solo como perfiles de toda la red Metro");
  const bars = [["Grupo pequeño", 3, C.amber], ["Grupo mayor", 192, C.teal]];
  bars.forEach(([label, n, color], i) => {
    const x = 112 + i * 530;
    text(slide, label, x, 242, 410, 38, { size: "20pt", bold: true, color: C.navy });
    box(slide, x, 300, i === 0 ? 28 : 410, 64, color, color, 6);
    text(slide, `${n} pares línea–estación`, x, 382, 410, 40, { size: "18pt", bold: true, color: C.ink });
  });
  box(slide, 112, 472, 1060, 78, C.pale, C.pale);
  text(slide, "Silhouette más alto ≈ 0.796 con k=2; no identifica causas ni demanda local.", 136, 486, 1010, 48, { size: "18pt", bold: true, color: C.navy, align: "center" });
  notes(slide, "Variables: media diaria en escala log, razón de fin de semana a días entre semana y coeficiente de variación, con normalización previa. El grupo de tres perfiles debe investigarse y no se le atribuye una causa.");
}

// 10 · RAG and dashboards
{
  const slide = bodySlide("El RAG responde cifras con consultas controladas", "La recuperación documental y las consultas OLAP alimentan tableros locales.", "Fuente local: src/simulation/analytics.py, src/ingestion/ridership_queries.py y tableros HTML", "capturar los tableros desde el navegador del equipo");
  const nodes = [["Pregunta", "intención"], ["SQL", "consulta parametrizada"], ["Respuesta", "cifra + alcance"], ["Tablero", "tendencia / mapa"]];
  nodes.forEach(([h, b], i) => {
    const x = 72 + i * 295;
    box(slide, x, 240, 252, 125, C.white, i === 1 ? C.amber : C.teal);
    text(slide, h, x + 14, 260, 224, 34, { size: "19pt", bold: true, color: C.navy, align: "center" });
    text(slide, b, x + 14, 306, 224, 38, { size: "14pt", color: C.gray, align: "center" });
    if (i < nodes.length - 1) line(slide, x + 254, 302, x + 286, 302, C.amber, 3);
  });
  text(slide, "Tableros enlazados solo a 127.0.0.1", 86, 430, 1080, 44, { size: "18pt", bold: true, color: C.teal, align: "center" });
  text(slide, "La sesión inició el servidor, pero el sandbox bloqueó el GET local de extremo a extremo.", 104, 492, 1040, 44, { size: "15pt", color: C.gray, align: "center" });
  notes(slide, "Los conteos de catálogo se consultan sin exponer coordenadas. Para la evidencia de la rúbrica el equipo debe abrir los tableros localmente y guardar capturas verificables.");
}

// 11 · Findings / limitations
{
  const slide = bodySlide("Los ETL y cubos funcionan; la validación local sigue abierta", "El piloto actual separa lo observado de las hipótesis de planeación.", "Fuente: data/processed/*_summary.json y outputs/piloto_nocturno/pilot_summary.json", "reproducir la comparación de métodos con una red real y captura local");
  const rows = [
    ["Reproducible", "ETL Metro y catálogos, consultas SQL, perfiles y corrida sintética"],
    ["Local", "371 POI y 56 candidatas; accesos sin revisar, pesos iguales a 1"],
    ["Metropolitano", "Afluencia Metro; no se atribuye a Benito Juárez"],
    ["Pendiente", "red peatonal y vial local, demanda y captura de interfaz"],
  ];
  rows.forEach(([h, b], i) => {
    const y = 204 + i * 91;
    box(slide, 92, y, 1090, 78, i === 3 ? "#FFF3F0" : C.white, i === 3 ? "#EAB4A8" : C.line, 5);
    text(slide, h, 114, y + 14, 236, 44, { size: "17pt", bold: true, color: i === 3 ? C.red : C.teal });
    text(slide, b, 356, y + 14, 796, 46, { size: "15pt", color: C.ink });
  });
  notes(slide, "No presentar métricas heredadas de la red vial como resultado vigente. La fixture sintética sirve para validar estructura del algoritmo.");
}

// 12 · Next steps
{
  const slide = bodySlide("Antes de recomendar rutas, hay que fijar los supuestos", "El equipo debe documentar estas decisiones en la configuración de cada corrida.", "Fuente: docs/ARQUITECTURA_CUBO_RAG.md, parámetros operativos pendientes", "confirmar prioridades, demanda, horarios y accesibilidad");
  const items = [
    "¿El 1.5× aplica por corredor o al plan completo?",
    "¿Qué datos medirán demanda y en qué periodo?",
    "¿Qué accesos y cruces se consideran transitables?",
    "¿Qué horarios, congestión y cierres se modelan?",
    "¿Qué cobertura mínima y traslape se aceptan?",
  ];
  items.forEach((item, i) => {
    const y = 188 + i * 72;
    box(slide, 84, y, 1110, 58, C.white, C.line, 5);
    box(slide, 104, y + 13, 30, 30, i === 0 ? C.amber : C.teal, i === 0 ? C.amber : C.teal, 15);
    text(slide, String(i + 1), 108, y + 16, 22, 22, { size: "11pt", bold: true, color: C.white, align: "center" });
    text(slide, item, 154, y + 9, 1000, 40, { size: "17pt", color: C.ink });
  });
  notes(slide, "Cerrar la presentación con las decisiones de datos y operación. Estas decisiones no se resuelven automáticamente con el algoritmo.");
}

for (let i = 0; i < presentation.slides.items.length; i += 1) {
  const blob = await presentation.export({ slide: presentation.slides.getItem(i), format: "png", scale: 1 });
  await fs.writeFile(path.join(buildDir, `slide-${String(i + 1).padStart(2, "0")}.png`), new Uint8Array(await blob.arrayBuffer()));
}

const draft = await PresentationFile.exportPptx(presentation);
await draft.save(candidate);

const issueSlides = [5, 6, 7, 8, 9, 10, 11, 12];
const requirements = {
  requestedContentSlideCount: 11,
  requiredNativeTableOwnerSlides: [],
  requiredNativeChartOwnerSlides: [],
  layoutArgs: ["--cover-role", "cover", ...issueSlides.flatMap((n) => ["--require-data-issue-slide", String(n)])],
};
let finalized;
try {
  finalized = await finalizePresentation({
    ...requirements,
    workspaceDir: root,
    candidatePath: candidate,
    finalPath,
    pythonExecutable: runtimePython,
    integrityValidatorPath: path.join(skillDir, "container_tools", "inspect_presentation_package_integrity.py"),
    layoutValidatorPath: path.join(skillDir, "container_tools", "inspect_presentation_layout_geometry.py"),
    layoutArgs: [...requirements.layoutArgs, "--expected-slide-size-emu", "12192000,6858000", "--validate-bullet-geometry"],
    fontPolicy: { basis: "default" },
    verifyArtifactToolImport: true,
    receiptPath: path.join(buildDir, "validation.json"),
  });
} catch (error) {
  if (error?.code !== "EPERM" || error?.syscall !== "link") throw error;
  await fs.copyFile(candidate, finalPath, fsConstants.COPYFILE_EXCL);
  const candidateBytes = await fs.readFile(candidate);
  const finalBytes = await fs.readFile(finalPath);
  const hash = (bytes) => createHash("sha256").update(bytes).digest("hex");
  if (hash(candidateBytes) !== hash(finalBytes)) throw new Error("La copia PPTX difiere de la candidata validada");
  finalized = { publication: "copied after Windows denied hard links", sha256: hash(finalBytes), byteCount: finalBytes.byteLength };
}
console.log(JSON.stringify({ fontFamily, slides: presentation.slides.items.length, finalPath, finalized }, null, 2));
