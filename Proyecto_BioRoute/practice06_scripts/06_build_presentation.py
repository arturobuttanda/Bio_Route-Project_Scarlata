"""Práctica 6 - Entregable 4: Presentación Final (15 diapositivas 16:9 en PPTX y PDF)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

P06_DIR = Path(__file__).resolve().parent.parent
CHARTS = P06_DIR / "evidence" / "charts"
OUT_DIR = P06_DIR / "entregables" / "04_Presentacion"
OUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = RGBColor(0x1F, 0x3B, 0x57)
BLUE = RGBColor(0x2A, 0x6F, 0x97)
PURPLE = RGBColor(0x6A, 0x4C, 0x93)
ORANGE = RGBColor(0xE7, 0x6F, 0x51)
DARK = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x5A, 0x65, 0x70)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_BG = RGBColor(0xF8, 0xFA, 0xFC)


def add_header(slide, title: str, subtitle: str, num: int, total: int = 15) -> None:
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.05))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(11.3), Inches(0.5))
    tf = tb.text_frame
    p = tf.paragraphs[0]
    p.text = title
    p.font.name = "Calibri"
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = WHITE

    tb2 = slide.shapes.add_textbox(Inches(0.55), Inches(0.62), Inches(11.3), Inches(0.35))
    p2 = tb2.text_frame.paragraphs[0]
    p2.text = subtitle
    p2.font.name = "Calibri"
    p2.font.size = Pt(12.5)
    p2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.12), Inches(12.2), Inches(0.3))
    pf = ft.text_frame.paragraphs[0]
    pf.text = f"Práctica 6 · Proyecto Integrador Final · Equipo 5AM1 (Hernández Espinoza · Sáenz Buttanda)          {num} / {total}"
    pf.font.name = "Calibri"
    pf.font.size = Pt(10)
    pf.font.color.rgb = MUTED


def add_bullets(slide, items: list[tuple[str, str]], left=0.65, top=1.35, width=12.0, height=5.4, fs=16):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(11)
        r1 = p.add_run()
        r1.text = "• " + lead
        r1.font.name = "Calibri"
        r1.font.size = Pt(fs)
        r1.font.bold = True
        r1.font.color.rgb = NAVY
        r2 = p.add_run()
        r2.text = body
        r2.font.name = "Calibri"
        r2.font.size = Pt(fs)
        r2.font.color.rgb = DARK


def add_picture_fit(slide, img_path: Path, left: float, top: float, max_w: float, max_h: float):
    from PIL import Image
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    aspect = w_px / h_px
    w = max_w
    h = w / aspect
    if h > max_h:
        h = max_h
        w = h * aspect
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # 1. Portada
    s1 = prs.slides.add_slide(blank)
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()

    accent = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(5.35), Inches(13.333), Inches(0.12))
    accent.fill.solid()
    accent.fill.fore_color.rgb = ORANGE
    accent.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.9), Inches(1.2), Inches(11.5), Inches(3.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "PRÁCTICA 6 · PROYECTO INTEGRADOR FINAL"
    p.font.name = "Calibri"; p.font.size = Pt(18); p.font.bold = True; p.font.color.rgb = RGBColor(0x93, 0xC5, 0xFD)

    p2 = tf.add_paragraph()
    p2.space_before = Pt(14)
    p2.text = "Arquitectura de Minería de Datos para Planeación de Movilidad Urbana en Benito Juárez, CDMX"
    p2.font.name = "Calibri"; p2.font.size = Pt(34); p2.font.bold = True; p2.font.color.rgb = WHITE

    p3 = tf.add_paragraph()
    p3.space_before = Pt(16)
    p3.text = "ETL Auditable · Modelo Multidimensional · Lattice OLAP · NSGA-II / K-Means / DBSCAN · RAG · Propuesta Google Cloud"
    p3.font.name = "Calibri"; p3.font.size = Pt(15); p3.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    meta = s1.shapes.add_textbox(Inches(0.9), Inches(5.7), Inches(11.5), Inches(1.4))
    pm = meta.text_frame.paragraphs[0]
    pm.text = "Integrantes: Hernández Espinoza Ricardo · Sáenz Buttanda Héctor Arturo (Grupo 5AM1)\nProfesor: Zagal Flores Roberto Eswart  |  ESCOM-IPN  |  6 de diciembre de 2026"
    pm.font.name = "Calibri"; pm.font.size = Pt(14); pm.font.color.rgb = WHITE

    # 2. Problema y Objetivos
    s = prs.slides.add_slide(blank)
    add_header(s, "1. Planteamiento del Problema y Objetivos", "Equilibrio entre tiempo de recorrido, cobertura peatonal y factibilidad operativa", 2)
    add_bullets(s, [
        ("Problema central: ", "El camino más rápido (Dijkstra) minimiza tiempo pero deja sin servicio a escuelas, hospitales y estaciones."),
        ("Objetivo general: ", "Integrar una arquitectura reproducible de minería de datos para optimizar planes de rutas en Benito Juárez bajo el límite estricto ≤ 1.5× Dijkstra nominal."),
        ("Preguntas clave: ", "¿Qué rutas cubren más POIs sin exceder 1.5×? ¿Dónde están las brechas? ¿Qué patrones atípicos presenta el Metro CDMX?"),
        ("Organización del equipo: ", "Sáenz Buttanda (Líder, ETL, ML/Optimización) · Hernández Espinoza (Base de Datos, OLAP, Dashboard y RAG)."),
    ], fs=17)

    # 3. Fuentes de Datos y Calidad
    s = prs.slides.add_slide(blank)
    add_header(s, "2. Fuentes de Datos y Auditoría de Calidad", "Integración de fuentes abiertas CDMX, INEGI y OpenStreetMap con trazabilidad SHA-256", 3)
    add_bullets(s, [
        ("Afluencia Metro CDMX (CSV, 21.3 MB): ", "415,350 registros diarios (2021–2026), 12 líneas, 449 pares línea–estación tras reparar mojibake UTF-8/Latin-1."),
        ("Catálogo Espacial Benito Juárez: ", "427 puntos — 76 escuelas públicas, 294 privadas, 1 hospital (Xoco) y 56 paradas candidatas Metro/Metrobús en buffer +500 m."),
        ("Red Peatonal OpenStreetMap (Geofabrik): ", "PBF nacional 650 MB recortado a 15.8 MB → 23,334 nodos y 58,258 aristas en EPSG:32614 (95.54% en componente mayor)."),
        ("Controles QA: ", "0 nulos/duplicados en Metro; exclusión de 76 geometrías no puntuales; separación estricta entre histórico metropolitano y piloto local."),
    ], fs=16)

    # 4. Metodología CRISP-DM
    s = prs.slides.add_slide(blank)
    add_header(s, "3. Aplicación de la Metodología CRISP-DM", "Flujo iterativo desde comprensión del negocio hasta despliegue prototipo y propuesta cloud", 4)
    add_picture_fit(s, CHARTS / "01_crisp_dm.png", 0.5, 1.25, 12.3, 5.7)

    # 5. Arquitectura General
    s = prs.slides.add_slide(blank)
    add_header(s, "4. Arquitectura General del Sistema de Minería de Datos", "Resultado principal de la Práctica 6: 6 capas integradas y verificables", 5)
    add_picture_fit(s, CHARTS / "02_arquitectura_general.png", 0.4, 1.15, 12.5, 5.85)

    # 6. Flujo ETL
    s = prs.slides.add_slide(blank)
    add_header(s, "5. Flujo ETL e Infraestructura Tecnológica", "Python 3.11 · DuckDB · NetworkX · DEAP · SciPy · SQLite FTS5 · Leaflet (31/31 pytest PASS)", 6)
    add_picture_fit(s, CHARTS / "03_flujo_etl.png", 0.5, 1.35, 12.3, 4.7)
    add_bullets(s, [
        ("Ejecución verificada en Linux Fedora (12 hilos, 15 GB RAM): ", "Pruebas 31/31 en 4.92 s · ruff check 0 errores · consultas DuckDB en < 0.1 s."),
    ], top=6.15, height=0.8, fs=13.5)

    # 7. Modelo Multidimensional
    s = prs.slides.add_slide(blank)
    add_header(s, "6. Modelo Multidimensional", "Constelación de hechos del piloto de rutas + esquema estrella del histórico Metro", 7)
    add_picture_fit(s, CHARTS / "04_modelo_multidimensional.png", 0.45, 1.2, 12.4, 5.75)

    # 8. Lattice de Cubos
    s = prs.slides.add_slide(blank)
    add_header(s, "7. Lattice de Cubos y Diseño de 3 Cubos Analíticos", "2³ = 8 cuboides en ridership_lattice + cube_coverage, cube_feasibility y cube_methods", 8)
    add_picture_fit(s, CHARTS / "05_lattice_cubos.png", 0.45, 1.25, 12.4, 5.65)

    # 9. Exploración Temporal y Espacial
    s = prs.slides.add_slide(blank)
    add_header(s, "8. Hallazgos Exploratorios: Tendencia Metro y Mapa de BJ", "Serie histórica metropolitana (2021–2026) y distribución de los 427 puntos en Benito Juárez", 9)
    add_picture_fit(s, CHARTS / "06_exploratorio_metro_y_bj.png", 0.45, 1.25, 12.4, 5.65)

    # 10. Optimización NSGA-II vs Dijkstra
    s = prs.slides.add_slide(blank)
    add_header(s, "9. Resultados de Optimización Multiobjetivo (corrida_final_bj)", "run_id = 8060b0ba42bb1775 · 112 planes · 0 excesos > 1.5× Dijkstra nominal", 10)
    add_picture_fit(s, CHARTS / "07_optimizacion_nsga2_vs_dijkstra.png", 0.45, 1.25, 12.4, 4.95)
    add_bullets(s, [
        ("Salto clave: ", "NSGA-II cubre 55/427 puntos (12.88%, 689.2 s, incluyendo Hospital Xoco) frente a 17/427 de Dijkstra (3.98%, 549.2 s)."),
    ], top=6.25, height=0.75, fs=14)

    # 11. Clustering K-Means vs DBSCAN
    s = prs.slides.add_slide(blank)
    add_header(s, "10. Análisis de Clustering: K-Means vs DBSCAN (Metro 2025)", "195 pares línea–estación · Detección consistente de anomalías operativas", 11)
    add_picture_fit(s, CHARTS / "08_clustering_kmeans_dbscan.png", 0.45, 1.25, 12.4, 4.85)
    add_bullets(s, [
        ("Hallazgo real: ", "K-Means (k=2, Sil=0.796) aísla 3 estaciones extremas; DBSCAN (eps=1.2) confirma 188 regulares y 7 atípicas (obras Línea 1 + Ciudad Deportiva)."),
    ], top=6.2, height=0.8, fs=13.5)

    # 12. Dashboards, Planificador y RAG
    s = prs.slides.add_slide(blank)
    add_header(s, "11. Dashboards Interactivos y Asistente RAG (12/12 PASS)", "Evidencia de ejecución real y consumo para toma de decisiones", 12)
    add_bullets(s, [
        ("Tablero OLAP local (make dashboard, puerto 8765): ", "Expone las 13 consultas parametrizadas sobre pilot.duckdb y oferta/demanda por hora."),
        ("Planificador interactivo offline (planificador_rutas_bj.html): ", "Mapa Leaflet sin dependencias externas, importación/exportación JSON de redes y perfiles horarios ida/vuelta."),
        ("Asistente RAG híbrido (SQLite FTS5 + SQL parametrizado): ", "12/12 pruebas en verde en evaluacion_rag_12.json (incluye itinerario Miguel Laurent → Hospital Xoco en 10.2 min y rechazo seguro ante preguntas sin evidencia)."),
        ("Trazabilidad completa: ", "Cada corrida guarda manifest.json con checksums SHA-256, semilla y métricas reproducibles."),
    ], fs=16)

    # 13. Actividad Extra 24: Google Cloud
    s = prs.slides.add_slide(blank)
    add_header(s, "12. Actividad Extra 24: Propuesta en Google Cloud Platform", "Migración serverless auditable sin administración de infraestructura", 13)
    add_picture_fit(s, CHARTS / "09_arquitectura_gcp_extra24.png", 0.45, 1.2, 12.4, 5.75)

    # 14. Costos y Seguridad GCP
    s = prs.slides.add_slide(blank)
    add_header(s, "13. Plan de Despliegue, Seguridad y Costos en GCP (Extra 24)", "Equivalencia directa de servicios con control IAM y presupuesto acotado", 14)
    add_bullets(s, [
        ("Ingesta y ETL: ", "Cloud Storage (versionado + Lifecycle) → Cloud Run Jobs activados por Cloud Scheduler (~USD $3–$8/mes)."),
        ("Data Warehouse y OLAP: ", "BigQuery particionado por fecha con vistas CUBE/ROLLUP nativas (1 TB/mes en capa gratuita; ~USD $0–$10/mes)."),
        ("ML y Asistente: ", "Vertex AI Custom Jobs para NSGA-II / DBSCAN + Gemini API sobre resúmenes agregados (~USD $5–$15/mes)."),
        ("Seguridad y Consumo: ", "Cloud Run + Looker Studio protegidos con Identity-Aware Proxy (IAP), Service Accounts de mínimo privilegio y Secret Manager. Total piloto estimado: USD $15–$45/mes."),
    ], fs=16)

    # 15. Conclusiones y Aplicaciones
    s = prs.slides.add_slide(blank)
    add_header(s, "14. Conclusiones, Limitaciones y Escalabilidad", "Transformando datos públicos crudos en conocimiento accionable", 15)
    add_bullets(s, [
        ("Hallazgo principal: ", "La optimización bioinspirada (NSGA-II) sobre la red peatonal real triplica la cobertura (12.88% vs 3.98%) sin violar el límite 1.5×."),
        ("Valor del contraste de clustering: ", "Combinar K-Means con DBSCAN detectó automáticamente anomalías reales de infraestructura (Línea 1) y eventos masivos (Ciudad Deportiva)."),
        ("Limitaciones reconocidas: ", "Accesos peatonales por validar en campo y pesos uniformes pendientes de calibrar con encuestas OD/aforos reales."),
        ("Escalabilidad: ", "Listo para escalar a toda la CDMX y migrar a Google Cloud (BigQuery + Cloud Run + Vertex AI) para planeación en SEMOVI y alcaldías."),
    ], fs=16)

    out_pptx = OUT_DIR / "Practica06_Presentacion_Final.pptx"
    prs.save(str(out_pptx))
    print(f"==> Entregable 4 PPTX generado: {out_pptx.name} ({out_pptx.stat().st_size:,} B)")

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        lo_profile = Path("/tmp/lo_profile_p06_ppt")
        lo_profile.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [soffice, f"-env:UserInstallation={lo_profile.as_uri()}", "--headless", "--convert-to", "pdf", "--outdir", str(OUT_DIR), str(out_pptx)],
            check=True,
        )
        out_pdf = out_pptx.with_suffix(".pdf")
        print(f"==> Entregable 4 PDF generado: {out_pdf.name} ({out_pdf.stat().st_size:,} B)")


if __name__ == "__main__":
    main()
