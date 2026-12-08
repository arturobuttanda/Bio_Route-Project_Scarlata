"""Práctica 6 - Paso 2: Genera 9 diagramas arquitectónicos y gráficas analíticas (300 DPI)."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

P06_DIR = Path(__file__).resolve().parent.parent
EVID = P06_DIR / "evidence"
CHARTS = EVID / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)

NAVY = "#1F3B57"
BLUE = "#2A6F97"
TEAL = "#2A9D8F"
PURPLE = "#6A4C93"
ORANGE = "#E76F51"
GOLD = "#E9C46A"
SLATE = "#475569"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def box(ax, x, y, w, h, title, lines, color, fill="#F8FAFC", fs_title=9.2, fs_body=7.8):
    rect = mpatches.FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.35,rounding_size=1.2",
        linewidth=1.3, edgecolor=color, facecolor=fill,
    )
    ax.add_patch(rect)
    hh = min(4.8, h * 0.30)
    hdr = mpatches.FancyBboxPatch(
        (x, y + h - hh), w, hh, boxstyle="round,pad=0.35,rounding_size=1.0",
        linewidth=0, facecolor=color,
    )
    ax.add_patch(hdr)
    ax.text(x + w / 2, y + h - hh / 2, title, ha="center", va="center",
            fontsize=fs_title, fontweight="bold", color="white")
    top = y + h - hh - 1.6
    step = (h - hh - 2.2) / max(len(lines), 1)
    for i, ln in enumerate(lines):
        ax.text(x + 1.1, top - i * step, ln, ha="left", va="top", fontsize=fs_body, color="#1E293B")


def arrow(ax, x1, y1, x2, y2, label=""):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>,head_width=0.45,head_length=0.7", lw=1.6, color=NAVY),
    )
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 1.5, label, ha="center", va="center",
                fontsize=7.4, fontweight="bold", color=NAVY,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.88))


def make_01_crisp_dm() -> None:
    fig, ax = plt.subplots(figsize=(12.8, 5.6), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.text(50, 94, "Ciclo CRISP-DM Aplicado al Proyecto de Movilidad Benito Juárez", ha="center",
            fontsize=13.5, fontweight="bold", color=NAVY)

    phases = [
        (3, 56, 28, 30, "1. Business Understanding", ["• Cobertura de servicios vs tiempo", "• Límite inclusivo ≤ 1.5× Dijkstra", "• Equilibrio cobertura/tiempo/traslape"], NAVY),
        (36, 56, 28, 30, "2. Data Understanding", ["• Metro CDMX: 415,350 filas (2021–26)", "• Catálogo BJ: 371 POI + 56 paradas", "• Red OSM: 23,334 nodos / 58,258 aristas"], BLUE),
        (69, 56, 28, 30, "3. Data Preparation (ETL)", ["• SHA-256, reparación UTF-8/Latin-1", "• Reproyección métrica EPSG:32614", "• DuckDB histórico, catálogo y piloto"], TEAL),
        (69, 14, 28, 30, "4. Modeling (ML & Opt.)", ["• Dijkstra (baseline determinista)", "• NSGA-II / SPEA2 / Búsqueda exacta", "• Clustering Metro: K-Means y DBSCAN"], PURPLE),
        (36, 14, 28, 30, "5. Evaluation", ["• 112 planes (run 8060b0ba42bb1775)", "• NSGA-II 12.88% vs Dijkstra 3.98%", "• 0 excesos >1.5× · 31/31 pytest · 12/12 RAG"], ORANGE),
        (3, 14, 28, 30, "6. Deployment (Propuesto)", ["• Tablero OLAP local (13 consultas)", "• Planificador Leaflet offline", "• Arquitectura propuesta en Google Cloud"], "#0F172A"),
    ]
    for x, y, w, h, t, lns, c in phases:
        box(ax, x, y, w, h, t, lns, c)
    arrow(ax, 31.4, 71, 35.6, 71)
    arrow(ax, 64.4, 71, 68.6, 71)
    arrow(ax, 83, 55.5, 83, 44.6)
    arrow(ax, 68.6, 29, 64.4, 29)
    arrow(ax, 35.6, 29, 31.4, 29)
    ax.annotate("", xy=(17, 55.5), xytext=(17, 44.6),
                arrowprops=dict(arrowstyle="-|>,head_width=0.45,head_length=0.7", lw=1.5, ls="--", color=SLATE))
    ax.text(17, 50, "Iteración", ha="center", va="center", fontsize=7.8, color=SLATE,
            bbox=dict(fc="white", ec="none"))
    plt.tight_layout()
    plt.savefig(CHARTS / "01_crisp_dm.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_02_arquitectura_general() -> None:
    fig, ax = plt.subplots(figsize=(13.6, 7.6), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.text(50, 95.5, "Arquitectura General del Sistema de Minería de Datos — Benito Juárez, CDMX",
            ha="center", fontsize=14, fontweight="bold", color=NAVY)
    ax.text(50, 91.5, "Integración de Fuentes Públicas, ETL Auditable, Modelo Multidimensional, Lattice OLAP, Optimización/Clustering y Tableros + RAG",
            ha="center", fontsize=9.0, color=SLATE)

    box(ax, 2, 62, 21, 25, "1. Fuentes de Datos", [
        "• Metro CDMX (CSV, 415k filas)",
        "• INEGI Alcaldías 2020 (SHP)",
        "• Escuelas pub/priv (370 POI)",
        "• Hospitales CDMX (1 en BJ)",
        "• Metro/Metrobús (56 paradas)",
        "• Geofabrik OSM PBF (650 MB)",
    ], "#334155")

    box(ax, 27, 62, 22, 25, "2. Capa ETL (src/etl/)", [
        "• Checksums SHA-256",
        "• Reparación mojibake UTF-8",
        "• Reproyección EPSG:32614",
        "• Recorte BJ + buffer 500 m",
        "• Red peatonal (23,334 nodos)",
        "• Validación accesos y QA",
    ], BLUE)

    box(ax, 53, 62, 21, 25, "3. Almacenamiento & DWH", [
        "• historico.duckdb (133 MB)",
        "• bj_catalog.duckdb (427 pts)",
        "• pilot.duckdb (112 planes)",
        "• servicio.duckdb (horarios)",
        "• Parquet hechos + manifest",
        "• corpus.sqlite (FTS5 RAG)",
    ], NAVY)

    box(ax, 78, 62, 20, 25, "4. Lattice & Cubos OLAP", [
        "• ridership_lattice (2³ = 8)",
        "• cube_coverage (zona/tipo)",
        "• cube_feasibility (1.5×)",
        "• cube_methods (semillas)",
        "• 13 consultas SQL seguras",
        "• 106 celdas de brechas",
    ], TEAL)

    box(ax, 6, 28, 42, 25, "5. Motor de Optimización y Machine Learning (src/core/ & src/etl/)", [
        "• Línea base determinista: Dijkstra nominal por corredor (549.25 s, 17/427 POI)",
        "• Metaheurísticas bioinspiradas (DEAP): NSGA-II (55/427, 12.88%, 689.23 s) y SPEA2",
        "• Restricción dura verificada: 0 excesos > 1.5× Dijkstra en nominal y demora simulada",
        "• Clustering no supervisado (SciPy/NumPy): K-Means (k=2..6, Sil=0.796) vs DBSCAN (7 atípicos)",
    ], PURPLE, fill="#FAF5FF")

    box(ax, 53, 28, 45, 25, "6. Consumo, Visualización y Asistente RAG (src/web/ & src/analytics/)", [
        "• Dashboard OLAP local (make dashboard, :8765): 13 consultas + oferta/demanda por hora",
        "• Planificador interactivo offline (planificador_rutas_bj.html): Leaflet + JSON ida/vuelta",
        "• Mapas geoespaciales: mapa_catalogos_bj.html · mapa_brechas.html · access_review_bj.html",
        "• Asistente RAG SQLite FTS5 + SQL parametrizado: 12/12 pruebas PASS (evaluacion_rag_12.json)",
    ], ORANGE, fill="#FFF7ED")

    box(ax, 6, 4, 92, 16, "7. Calidad, Gobernanza y Proyección Cloud (Actividad Extra 24)", [
        "• Verificación automatizada: 31/31 pruebas pytest en verde · ruff check 0 errores · manifiestos con SHA-256",
        "• Evolución propuesta a Google Cloud Platform: Cloud Storage → Cloud Run Jobs → BigQuery → Vertex AI → Cloud Run + Looker Studio",
    ], "#0F172A", fill="#F1F5F9")

    arrow(ax, 23.4, 74.5, 26.6, 74.5, "Ingesta")
    arrow(ax, 49.4, 74.5, 52.6, 74.5, "Carga")
    arrow(ax, 74.4, 74.5, 77.6, 74.5, "OLAP")
    arrow(ax, 63, 61.5, 32, 53.5, "Datasets")
    arrow(ax, 88, 61.5, 76, 53.5, "Vistas SQL")
    arrow(ax, 48.5, 40.5, 52.5, 40.5, "Planes/Clústeres")
    arrow(ax, 50, 27.5, 50, 20.5, "Auditoría")
    plt.tight_layout()
    plt.savefig(CHARTS / "02_arquitectura_general.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_03_flujo_etl() -> None:
    fig, ax = plt.subplots(figsize=(13.2, 5.2), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.text(50, 93, "Flujo ETL Multi-Fuente: Extracción, Transformación, Validación y Carga",
            ha="center", fontsize=13.5, fontweight="bold", color=NAVY)

    cols = [
        (2, 22, 17, 60, "1. Extracción", ["• Descarga oficial", "• Cálculo SHA-256", "• Detección encoding", "• Lectura CSV/SHP/PBF"], "#334155"),
        (22, 22, 17, 60, "2. Limpieza", ["• Fix mojibake UTF-8", "• 450 → 449 pares", "• Filtro geometrías", "• Exclusión no-punto"], BLUE),
        (42, 22, 17, 60, "3. Transformación", ["• EPSG:4326 → 32614", "• Recorte polígono BJ", "• Buffer +500 m", "• Grafo 23,334 nodos"], TEAL),
        (62, 22, 17, 60, "4. Validación QA", ["• 0 nulos/duplicados", "• 0 conflictos llave", "• 337/427 pts ≤50 m", "• Revisión accesos"], PURPLE),
        (82, 22, 16, 60, "5. Carga", ["• historico.duckdb", "• bj_catalog.duckdb", "• pilot.duckdb", "• Parquet + JSON"], ORANGE),
    ]
    for x, y, w, h, t, lns, c in cols:
        box(ax, x, y, w, h, t, lns, c, fs_title=9.0, fs_body=7.8)
    for x1, x2 in [(19.3, 21.7), (39.3, 41.7), (59.3, 61.7), (79.3, 81.7)]:
        arrow(ax, x1, 52, x2, 52)
    plt.tight_layout()
    plt.savefig(CHARTS / "03_flujo_etl.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_04_modelo_multidimensional() -> None:
    fig, ax = plt.subplots(figsize=(13.5, 6.8), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.text(50, 94.5, "Modelo Multidimensional: Constelación de Hechos (Piloto BJ) + Estrella Histórica (Metro)",
            ha="center", fontsize=13, fontweight="bold", color=NAVY)

    # Izquierda: Constelación Piloto
    box(ax, 2, 70, 19, 18, "dim_run / dim_scenario", ["• run_id (8060b0ba...)", "• nominal / demora"], BLUE, fs_title=8.2, fs_body=7.3)
    box(ax, 2, 42, 19, 18, "dim_method / time_band", ["• dijkstra, exact,", "• nsga2, spea2"], BLUE, fs_title=8.2, fs_body=7.3)
    box(ax, 2, 14, 19, 18, "dim_poi / dim_corridor", ["• 427 POI/paradas", "• 2 corredores BJ"], BLUE, fs_title=8.2, fs_body=7.3)

    box(ax, 26, 60, 24, 24, "HECHOS: fact_plan & fact_route", [
        "• Grano: plan / corredor",
        "• 112 planes · 0 excesos >1.5×",
        "• Medidas: coverage, mean_time_s,",
        "  overlap_m, nominal_ratio, margin",
    ], NAVY, fill="#EBF5FB", fs_title=8.4, fs_body=7.4)

    box(ax, 26, 20, 24, 24, "HECHO: fact_coverage + bridge", [
        "• Grano: plan × POI (427)",
        "• bridge_stop_poi (≤400 m)",
        "• Medidas: covered_weight,",
        "  eligible_weight, coverage_pct",
    ], NAVY, fill="#EBF5FB", fs_title=8.4, fs_body=7.4)

    for (x1, y1, x2, y2) in [(21.3, 78, 25.6, 74), (21.3, 52, 25.6, 66), (21.3, 24, 25.6, 30), (21.3, 48, 25.6, 36)]:
        arrow(ax, x1, y1, x2, y2)

    # Derecha: Estrella Histórica
    box(ax, 57, 68, 17, 18, "Dim Tiempo", ["• day → month → year", "• 2021-01 a 2026-10"], TEAL, fs_title=8.4, fs_body=7.4)
    box(ax, 80, 68, 18, 18, "Dim Red Metro", ["• line → station", "• 12 líneas · 449 pares"], TEAL, fs_title=8.4, fs_body=7.4)
    box(ax, 66, 35, 25, 24, "HECHO: fact_ridership", [
        "• Grano: snapshot × día × estación",
        "• 415,350 registros válidos",
        "• Medida aditiva: riders",
        "• Roll-ups: station_month / year",
    ], PURPLE, fill="#FAF5FF", fs_title=8.6, fs_body=7.5)
    box(ax, 66, 10, 25, 16, "Dim Snapshot (Auditoría)", ["• SHA-256 357c406c...", "• Carga idempotente"], TEAL, fs_title=8.2, fs_body=7.4)

    arrow(ax, 66, 67.5, 74, 59.5)
    arrow(ax, 88, 67.5, 82, 59.5)
    arrow(ax, 78.5, 26.5, 78.5, 34.5)
    plt.tight_layout()
    plt.savefig(CHARTS / "04_modelo_multidimensional.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_05_lattice_cubos() -> None:
    lat = pd.read_csv(EVID / "lattice_levels.csv")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4), dpi=300, gridspec_kw={"width_ratios": [1.15, 1.0]})
    ax1.set_xlim(0, 100)
    ax1.set_ylim(0, 100)
    ax1.axis("off")
    ax1.set_title("Lattice de Cubos Histórica (2³ = 8 Cuboides, CUBE)", fontsize=10.8, fontweight="bold", color=NAVY)

    nodes = {
        "all": (50, 86, "0D: Total (all)"),
        "month": (20, 62, "1D: month"),
        "line": (50, 62, "1D: line"),
        "station": (80, 62, "1D: station"),
        "month_line": (20, 36, "2D: month × line"),
        "month_station": (50, 36, "2D: month × station"),
        "line_station": (80, 36, "2D: line × station"),
        "detail": (50, 12, "3D: month × line × station"),
    }
    edges = [
        ("all", "month"), ("all", "line"), ("all", "station"),
        ("month", "month_line"), ("month", "month_station"),
        ("line", "month_line"), ("line", "line_station"),
        ("station", "month_station"), ("station", "line_station"),
        ("month_line", "detail"), ("month_station", "detail"), ("line_station", "detail"),
    ]
    for a, b in edges:
        x1, y1, _ = nodes[a]
        x2, y2, _ = nodes[b]
        ax1.plot([x1, x2], [y1 - 4, y2 + 4], color="#94A3B8", lw=1.1, zorder=1)
    for k, (x, y, lbl) in nodes.items():
        col = NAVY if k == "all" else (BLUE if "1D" in lbl else (TEAL if "2D" in lbl else PURPLE))
        ax1.text(x, y, lbl, ha="center", va="center", fontsize=8.0, fontweight="bold", color="white",
                 bbox=dict(boxstyle="round,pad=0.45", fc=col, ec="none"), zorder=2)

    y = np.arange(len(lat))
    bars = ax2.barh(y, lat["rows"], color=BLUE)
    ax2.set_yticks(y)
    ax2.set_yticklabels(lat["grouping_level"], fontsize=8.5)
    ax2.invert_yaxis()
    ax2.set_xscale("log")
    ax2.set_xlabel("Filas del cuboide (escala logarítmica)", fontsize=9)
    ax2.set_title("Cardinalidad Real por Nivel en DuckDB", fontsize=10.8, fontweight="bold", color=NAVY)
    ax2.grid(axis="x", linestyle="--", alpha=0.35)
    for b, r in zip(bars, lat["rows"]):
        ax2.text(b.get_width() * 1.15, b.get_y() + b.get_height() / 2, f"{int(r):,}", va="center", fontsize=8)
    ax2.set_xlim(1, lat["rows"].max() * 4.5)
    plt.tight_layout()
    plt.savefig(CHARTS / "05_lattice_cubos.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_06_exploratorio_metro_y_bj() -> None:
    monthly = pd.read_csv(EVID / "monthly_trend.csv")
    pts = pd.read_csv(EVID / "bj_points.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.2), dpi=300)
    x = np.arange(len(monthly))
    ax1.plot(x, monthly["total_riders"] / 1e6, color=NAVY, lw=2.0)
    ax1.fill_between(x, monthly["total_riders"] / 1e6, color=BLUE, alpha=0.18)
    step = max(len(monthly) // 8, 1)
    ax1.set_xticks(x[::step])
    ax1.set_xticklabels(monthly["month"].iloc[::step], rotation=35, fontsize=8)
    ax1.set_ylabel("Millones de viajes mensuales", fontsize=9)
    ax1.set_title("Tendencia Mensual de Afluencia Metro CDMX (2021–2026)", fontsize=10.5, fontweight="bold", color=NAVY)
    ax1.grid(alpha=0.3)

    colors = {"escuela": BLUE, "hospital": ORANGE, "metro": PURPLE, "metrobus": TEAL}
    for kind, grp in pts.groupby("kind"):
        sz = 95 if kind == "hospital" else (32 if kind in ("metro", "metrobus") else 12)
        mk = "*" if kind == "hospital" else ("s" if kind in ("metro", "metrobus") else "o")
        ax2.scatter(grp["longitude"], grp["latitude"], s=sz, marker=mk,
                    color=colors.get(kind, SLATE), alpha=0.78, label=f"{kind} ({len(grp)})")
    ax2.set_xlabel("Longitud (EPSG:4326)", fontsize=9)
    ax2.set_ylabel("Latitud (EPSG:4326)", fontsize=9)
    ax2.set_title("Distribución Espacial de 427 POIs y Paradas — Benito Juárez", fontsize=10.5, fontweight="bold", color=NAVY)
    ax2.legend(loc="lower right", fontsize=8.2, frameon=True)
    ax2.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(CHARTS / "06_exploratorio_metro_y_bj.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_07_optimizacion() -> None:
    meth = pd.read_csv(EVID / "pilot_methods.csv")
    cov = pd.read_csv(EVID / "coverage_by_kind.csv")
    nom = meth[meth["scenario"] == "nominal"].copy()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.0), dpi=300)
    x = np.arange(len(nom))
    bars = ax1.bar(x, nom["max_cov_pct"], color=[ORANGE if m == "nsga2" else (PURPLE if m == "spea2" else (TEAL if m == "exact" else SLATE)) for m in nom["method"]])
    ax1.set_xticks(x)
    ax1.set_xticklabels([m.upper() for m in nom["method"]], fontsize=9.5)
    ax1.set_ylabel("Cobertura máxima (% de 427 puntos)", fontsize=9)
    ax1.set_title("Comparativa de Métodos en Escenario Nominal (run 8060b0ba)", fontsize=10.5, fontweight="bold", color=NAVY)
    ax1.set_ylim(0, nom["max_cov_pct"].max() * 1.25)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    for b, r in zip(bars, nom.itertuples()):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.35,
                 f"{r.max_cov_pct:.2f}%\n({r.median_time_s:.0f}s)", ha="center", fontsize=8.2)

    y = np.arange(len(cov))
    ax2.barh(y, cov["cubiertos"], color=TEAL, label="Cubiertos (≤400 m)")
    ax2.barh(y, cov["sin_cobertura"], left=cov["cubiertos"], color="#CBD5E1", label="Sin cobertura")
    ax2.set_yticks(y)
    ax2.set_yticklabels([f"{r.kind} ({r.cov_pct:.1f}%)" for r in cov.itertuples()], fontsize=9)
    ax2.invert_yaxis()
    ax2.set_xlabel("Cantidad de puntos elegibles en Benito Juárez", fontsize=9)
    ax2.set_title("Brechas de Cobertura por Tipo (Plan NSGA-II: 55/427)", fontsize=10.5, fontweight="bold", color=NAVY)
    ax2.legend(loc="lower right", fontsize=8.5)
    ax2.grid(axis="x", linestyle="--", alpha=0.35)
    plt.tight_layout()
    plt.savefig(CHARTS / "07_optimizacion_nsga2_vs_dijkstra.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_08_clustering() -> None:
    cl = json.loads((EVID / "clustering_comparison.json").read_text(encoding="utf-8"))
    st = pd.read_csv(EVID / "station_clusters.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.0), dpi=300)
    ks = [int(k) for k in cl["kmeans_tested_silhouette"].keys()]
    sils = [float(v) for v in cl["kmeans_tested_silhouette"].values()]
    ax1.plot(ks, sils, marker="o", color=NAVY, lw=2.2, markersize=8)
    for k, s in zip(ks, sils):
        ax1.text(k, s + 0.025, f"{s:.3f}", ha="center", fontsize=8.5, fontweight="bold")
    ax1.set_xticks(ks)
    ax1.set_ylim(0, 0.95)
    ax1.set_xlabel("Número de clústeres (k)", fontsize=9.2)
    ax1.set_ylabel("Índice Silhouette", fontsize=9.2)
    ax1.set_title("Selección de k en K-Means (195 pares Metro 2025)", fontsize=10.5, fontweight="bold", color=NAVY)
    ax1.grid(alpha=0.35)

    norm = st[st["dbscan_eps12"] == 1]
    noise = st[st["dbscan_eps12"] == -1]
    ax2.scatter(norm["mean_daily"] / 1e3, norm["variation"], s=28, color=BLUE, alpha=0.72,
                label=f"DBSCAN Clúster Principal ({len(norm)})")
    ax2.scatter(noise["mean_daily"] / 1e3, noise["variation"], s=75, color=ORANGE, marker="D",
                label=f"DBSCAN Ruido / Atípicos ({len(noise)})")
    for r in noise.head(4).itertuples():
        ax2.annotate(f"{r.station} ({r.line.replace('Linea ', 'L')})",
                     (r.mean_daily / 1e3, r.variation), textcoords="offset points",
                     xytext=(6, 4), fontsize=7.4, color="#7C2D12")
    ax2.set_xlabel("Afluencia media diaria (miles de viajes)", fontsize=9.2)
    ax2.set_ylabel("Coeficiente de variación anual", fontsize=9.2)
    ax2.set_title("Contraste DBSCAN (eps=1.2) vs K-Means: Detección de Atípicos", fontsize=10.5, fontweight="bold", color=NAVY)
    ax2.legend(loc="upper right", fontsize=8.2)
    ax2.grid(alpha=0.35)
    plt.tight_layout()
    plt.savefig(CHARTS / "08_clustering_kmeans_dbscan.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_09_gcp_extra24() -> None:
    fig, ax = plt.subplots(figsize=(13.5, 6.4), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.text(50, 94.5, "Actividad Extra 24: Arquitectura Propuesta en Google Cloud Platform (GCP)",
            ha="center", fontsize=13.8, fontweight="bold", color=NAVY)
    ax.text(50, 90.2, "Migración del ecosistema local Benito Juárez a servicios administrados serverless (Región us-central1 / northamerica-south1)",
            ha="center", fontsize=8.9, color=SLATE)

    box(ax, 2, 56, 20, 26, "1. Cloud Storage (GCS)", [
        "• Bucket raw-cdmx-bj",
        "• Versionado + Lifecycle",
        "• CSV Metro, SHP, PBF",
        "• Checksums SHA-256",
    ], "#1A73E8", fill="#EFF6FF")

    box(ax, 27, 56, 21, 26, "2. Cloud Run Jobs + Scheduler", [
        "• Contenedor Python/ETL",
        "• Ejecución mensual/diaria",
        "• Reproyección y QA",
        "• Artifact Registry",
    ], TEAL, fill="#F0FDFA")

    box(ax, 53, 56, 21, 26, "3. BigQuery (DWH + OLAP)", [
        "• Dataset dwh_movilidad_bj",
        "• Partición por fecha",
        "• Vistas CUBE / ROLLUP",
        "• Consultas SQL en segs",
    ], NAVY, fill="#EBF5FB")

    box(ax, 78, 56, 20, 26, "4. Vertex AI / ML", [
        "• Custom Jobs NSGA-II",
        "• K-Means / DBSCAN",
        "• Gemini API sobre",
        "  resúmenes BigQuery",
    ], PURPLE, fill="#FAF5FF")

    box(ax, 12, 16, 36, 26, "5. Consumo: Cloud Run + Looker Studio", [
        "• App Web Planificador Leaflet + API OLAP en Cloud Run",
        "• Looker Studio conectado nativamente a BigQuery (0 mantenimiento)",
        "• Acceso protegido con Identity-Aware Proxy (IAP)",
    ], ORANGE, fill="#FFF7ED")

    box(ax, 53, 16, 45, 26, "6. Gobernanza, Seguridad y Costo Estimado", [
        "• IAM mínimo privilegio por Service Account + Secret Manager",
        "• Cloud Logging & Monitoring (alertas de fallos ETL y cuota)",
        "• Costo piloto académico estimado: ~USD $15–$45 / mes (capa gratuita + pago por uso)",
    ], "#0F172A", fill="#F1F5F9")

    arrow(ax, 22.4, 69, 26.6, 69, "Trigger")
    arrow(ax, 48.4, 69, 52.6, 69, "Load")
    arrow(ax, 74.4, 69, 77.6, 69, "Features")
    arrow(ax, 63, 55.5, 34, 42.5, "SQL / BI")
    arrow(ax, 88, 55.5, 45, 42.5, "Planes + RAG")
    plt.tight_layout()
    plt.savefig(CHARTS / "09_arquitectura_gcp_extra24.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    make_01_crisp_dm()
    make_02_arquitectura_general()
    make_03_flujo_etl()
    make_04_modelo_multidimensional()
    make_05_lattice_cubos()
    make_06_exploratorio_metro_y_bj()
    make_07_optimizacion()
    make_08_clustering()
    make_09_gcp_extra24()
    print(f"==> 9 gráficas y diagramas generados en {CHARTS}")


if __name__ == "__main__":
    main()
