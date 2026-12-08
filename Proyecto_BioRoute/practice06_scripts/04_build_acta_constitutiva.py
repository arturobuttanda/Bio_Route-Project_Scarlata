"""Práctica 6 - Entregable 2: Acta Constitutiva Final del Proyecto (DOCX + PDF)."""
from __future__ import annotations

from pathlib import Path

from docx_builder import C_BLUE, C_NAVY, C_PURPLE, DocxBuilder

P06_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = P06_DIR / "entregables" / "02_Acta_Constitutiva"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main() -> None:
    doc = DocxBuilder(
        doc_title="Acta Constitutiva Final — Proyecto Integrador de Minería de Datos",
        header_text="Práctica 6 · Entregable 2 — Acta Constitutiva Final (Equipo 5AV1)",
    )

    doc.add_para("ACTA CONSTITUTIVA FINAL DEL PROYECTO", bold=True, size_pt=20, color=C_NAVY, align="center", space_after=50)
    doc.add_para("Arquitectura de Minería de Datos para Planeación de Movilidad Urbana en Benito Juárez, CDMX",
                 bold=True, size_pt=13, color=C_BLUE, align="center", space_after=120)

    doc.add_heading("1. Datos Generales del Proyecto", level=1)
    doc.add_table(
        ["Campo", "Descripción"],
        [
            ["Nombre del Proyecto", "Gemelo Digital de Movilidad Urbana, Cubos OLAP, Optimización Bioinspirada y Clustering en Benito Juárez (CDMX)"],
            ["Asignatura / Grupo", "Minería de Datos · Grupo 5AV1 · ESCOM-IPN"],
            ["Profesor / Patrocinador", "Zagal Flores Roberto Eswart"],
            ["Integrantes", "Sáenz Buttanda Héctor Arturo · Hernández Espinoza Ricardo"],
            ["Fecha de Cierre / Versión", "7 de diciembre de 2026 · Versión Final 2.1"],
            ["Metodología", "CRISP-DM con trazabilidad auditable (SHA-256, pruebas unitarias y control de calidad)"],
        ],
        widths_cm=[5.2, 11.99], font_size=9.2,
    )

    doc.add_heading("2. Justificación y Objetivos", level=1)
    doc.add_para(
        "El proyecto responde a la necesidad de contar con una plataforma reproducible de minería de datos que "
        "evalúe rutas de transporte público más allá del camino mínimo, integrando cobertura caminable a "
        "equipamientos prioritarios (escuelas, hospitales, nodos Metro/Metrobús), restricciones duras de tiempo "
        "(≤1.5× Dijkstra nominal) y análisis histórico de demanda del Metro CDMX."
    )
    doc.add_bullet("Objetivo General: ", "Integrar un ecosistema analítico reproducible (ETL, Data Warehouse, Lattice OLAP, Optimización NSGA-II/SPEA2, Clustering K-Means/DBSCAN, Tableros y RAG) sobre datos públicos de movilidad en Benito Juárez.")
    doc.add_bullet("Criterios de éxito verificados: ", "100% de pruebas unitarias aprobadas (42/42 pytest), 0 errores de linter (ruff), 0 excesos >1.5× en la corrida oficial (run_id 8060b0ba42bb1775), 12/12 consultas RAG en PASS, 100% convergencia multi-semilla y separación auditable de dominios.")

    doc.add_heading("3. Alcance, Exclusiones y Supuestos", level=1)
    doc.add_bullet("Dentro del alcance: ", "Ingesta y auditoría de 415,350 registros del Metro CDMX (2021–2026), catálogo geoespacial BJ (427 puntos), red peatonal OSM (23,334 nodos / 58,258 aristas), 112 planes optimizados, lattice histórica 3D, 3 cubos piloto, clustering K-Means vs DBSCAN, dashboards locales, planificador offline y propuesta de arquitectura en Google Cloud.")
    doc.add_bullet("Fuera del alcance actual: ", "Validación física en campo de los 427 accesos peatonales, levantamiento de aforos vehiculares/encuestas OD propias y despliegue productivo con facturación en la nube.")

    doc.add_heading("4. Organización del Equipo y Matriz de Responsabilidades", level=1)
    doc.add_table(
        ["Rol", "Responsable", "Funciones y Entregables Principales"],
        [
            ["Líder del Proyecto", "Sáenz Buttanda Héctor Arturo", "Dirección del proyecto, cumplimiento de rúbrica, control de versiones y cierre documental."],
            ["Responsable ETL", "Sáenz Buttanda Héctor Arturo", "Extracción, limpieza de codificación, reproyección EPSG:32614 y auditoría SHA-256."],
            ["Responsable Machine Learning", "Sáenz Buttanda Héctor Arturo", "Optimización multiobjetivo (NSGA-II/SPEA2), baseline Dijkstra y clustering K-Means/DBSCAN."],
            ["Responsable Base de Datos", "Hernández Espinoza Ricardo", "Diseño e integridad de bases DuckDB (historico, bj_catalog, pilot, servicio) y SQLite FTS5."],
            ["Responsable OLAP", "Hernández Espinoza Ricardo", "Construcción de lattice 3D, cubos analíticos (coverage, feasibility, methods) y 13 consultas SQL."],
            ["Responsable Dashboard y RAG", "Hernández Espinoza Ricardo", "Tablero OLAP interactivo, planificador Leaflet offline, evaluación RAG y soporte visual."],
        ],
        widths_cm=[4.2, 4.5, 8.49], font_size=8.6,
    )

    doc.add_heading("5. Cronograma de Hitos y Entregables Obligatorios", level=1)
    doc.add_table(
        ["Hito / Entregable", "Descripción", "Estado Final"],
        [
            ["Prácticas 1–2 (Definición y ETL)", "Definición del caso, ingesta, limpieza y auditoría de calidad", "Completado"],
            ["Prácticas 3–4 (DWH y Lattice)", "Esquema estrella/constelación, cubos OLAP y tableros", "Completado"],
            ["Práctica 5–6 (ML, Clustering e Integración)", "Modelado predictivo, NSGA-II/SPEA2, K-Means/DBSCAN y RAG 12/12", "Completado"],
            ["Entregables 1–4 + Extra 24 GCP", "Reporte Final (DOCX/PDF), Acta (DOCX/PDF), 3 ZIP separados y Presentación", "Completado"],
            ["Entregable 5 (Video Pecha Kucha)", "Guion cronometrado listo para grabación final MP4 (≤7 min)", "Guion listo"],
        ],
        widths_cm=[5.0, 9.0, 3.19], font_size=8.5,
    )

    doc.add_heading("6. Gestión de Riesgos y Acuerdos de Cierre", level=1)
    doc.add_table(
        ["Riesgo identificado", "Impacto", "Mitigación aplicada"],
        [
            ["Mezcla indebida de afluencia metropolitana con cobertura local", "Alto", "Bases separadas (historico.duckdb vs pilot.duckdb) y etiquetas explícitas de alcance."],
            ["Componentes desconectados en red OSM (84 componentes)", "Medio", "Identificación de componente mayor (95.54% nodos) y herramienta access_review_bj.html."],
            ["Regla estricta de plataforma (NO subir un solo ZIP)", "Crítico", "Empaquetado modular en archivos separados: Datos, BD Histórica, Código, Reporte, Acta y PPT."],
        ],
        widths_cm=[5.6, 2.2, 9.39], font_size=8.4,
    )

    doc.add_heading("7. Firmas de Conformidad", level=1)
    doc.add_table(
        ["Integrante / Rol", "Firma de conformidad", "Fecha"],
        [
            ["Sáenz Buttanda Héctor Arturo\nLíder · ETL · Machine Learning", "\n______________________________", "07/12/2026"],
            ["Hernández Espinoza Ricardo\nBase de Datos · OLAP · Dashboard", "\n______________________________", "07/12/2026"],
            ["Zagal Flores Roberto Eswart\nProfesor Titular — Minería de Datos", "\n______________________________", "07/12/2026"],
        ],
        widths_cm=[6.8, 7.2, 3.19], font_size=8.8,
    )

    out_docx = OUT_DIR / "Practica06_Acta_Constitutiva_Final.docx"
    out_pdf = doc.save_and_pdf(out_docx)
    print(f"==> Entregable 2 generado: {out_docx.name} ({out_docx.stat().st_size:,} B) y {out_pdf.name} ({out_pdf.stat().st_size:,} B)")


if __name__ == "__main__":
    main()
