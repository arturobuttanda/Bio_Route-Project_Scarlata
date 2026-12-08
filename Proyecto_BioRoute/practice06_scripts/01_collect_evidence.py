"""Práctica 6 - Paso 1: Recopilación de evidencia real (Hardware/SO, DuckDB OLAP, Catálogo BJ, K-Means vs DBSCAN)."""
from __future__ import annotations

import csv
import json
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path

import duckdb
import numpy as np
from scipy.spatial.distance import cdist

P06_DIR = Path(__file__).resolve().parent.parent
EVID_DIR = P06_DIR / "evidence"
EVID_DIR.mkdir(parents=True, exist_ok=True)
PROJ_DIR = P06_DIR.parent.parent / "Data_Mining_Project" / "Mineria_Datos"


def get_hardware_specs() -> dict:
    cpu_model = platform.processor() or "Desconocido"
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass

    ram_total_gb = 0.0
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                ram_total_gb = round(int(line.split()[1]) / (1024 * 1024), 2)
                break
    except OSError:
        pass

    disk = shutil.disk_usage(PROJ_DIR)
    os_pretty = platform.platform()
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                os_pretty = line.split("=", 1)[1].strip().strip('"')
                break
    except OSError:
        pass

    return {
        "os": os_pretty,
        "kernel": platform.release(),
        "arch": platform.machine(),
        "cpu_model": cpu_model,
        "cpu_cores": os.cpu_count() or 1,
        "ram_total_gb": ram_total_gb,
        "disk_total_gb": round(disk.total / (1024**3), 1),
        "disk_free_gb": round(disk.free / (1024**3), 1),
        "python_version": platform.python_version(),
        "duckdb_version": duckdb.__version__,
        "numpy_version": np.__version__,
    }


def write_csv(path: Path, headers: list[str], rows: list[tuple | list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def run_dbscan(X: np.ndarray, eps: float, min_samples: int) -> np.ndarray:
    """Implementación exacta de DBSCAN (distancia euclidiana) sin dependencias externas."""
    dist = cdist(X, X, metric="euclidean")
    n = len(X)
    labels = np.full(n, -1, dtype=int)
    visited = np.zeros(n, dtype=bool)
    cluster_id = 0

    for i in range(n):
        if visited[i]:
            continue
        visited[i] = True
        neighbors = list(np.where(dist[i] <= eps)[0])
        if len(neighbors) < min_samples:
            labels[i] = -1
        else:
            cluster_id += 1
            labels[i] = cluster_id
            queue = list(neighbors)
            idx = 0
            while idx < len(queue):
                pt = queue[idx]
                idx += 1
                if not visited[pt]:
                    visited[pt] = True
                    pt_neighbors = list(np.where(dist[pt] <= eps)[0])
                    if len(pt_neighbors) >= min_samples:
                        for nb in pt_neighbors:
                            if nb not in queue:
                                queue.append(nb)
                if labels[pt] == -1:
                    labels[pt] = cluster_id
    return labels


def silhouette_score_np(X: np.ndarray, labels: np.ndarray) -> float:
    mask = labels >= 0
    Xm = X[mask]
    lm = labels[mask]
    uniq = np.unique(lm)
    if len(uniq) < 2 or len(Xm) < 3:
        return 0.0
    dist = cdist(Xm, Xm, metric="euclidean")
    s_vals = []
    for i in range(len(Xm)):
        c = lm[i]
        same = (lm == c)
        same[i] = False
        a = dist[i, same].mean() if same.any() else 0.0
        b = min(dist[i, lm == oc].mean() for oc in uniq if oc != c)
        s_vals.append((b - a) / max(a, b, 1e-12))
    return float(np.mean(s_vals))


def main() -> None:
    specs = get_hardware_specs()
    (EVID_DIR / "hardware_os.json").write_text(json.dumps(specs, indent=2, ensure_ascii=False), encoding="utf-8")

    # 1. Consultas reales en historico.duckdb
    t0 = time.perf_counter()
    con_h = duckdb.connect(str(PROJ_DIR / "data/processed/historico.duckdb"), read_only=True)
    h_stats = con_h.execute(
        "SELECT COUNT(*), MIN(day)::VARCHAR, MAX(day)::VARCHAR, "
        "COUNT(DISTINCT line), COUNT(DISTINCT line || '||' || station), SUM(riders) "
        "FROM fact_ridership"
    ).fetchone()

    monthly = con_h.execute(
        "SELECT month, SUM(riders) AS total_riders, COUNT(DISTINCT line || '||' || station) AS active_pairs "
        "FROM station_month GROUP BY month ORDER BY month"
    ).fetchall()
    write_csv(EVID_DIR / "monthly_trend.csv", ["month", "total_riders", "active_pairs"], monthly)

    top_lines = con_h.execute(
        "SELECT line, SUM(riders) AS total_riders, ROUND(AVG(riders), 1) AS avg_daily_station "
        "FROM fact_ridership GROUP BY line ORDER BY total_riders DESC"
    ).fetchall()
    write_csv(EVID_DIR / "top_lines.csv", ["line", "total_riders", "avg_daily_station"], top_lines)

    lattice_lvls = con_h.execute(
        "SELECT grouping_level, COUNT(*) AS cuboides_filas, SUM(riders) AS total_riders "
        "FROM ridership_lattice GROUP BY grouping_level ORDER BY cuboides_filas"
    ).fetchall()
    write_csv(EVID_DIR / "lattice_levels.csv", ["grouping_level", "rows", "total_riders"], lattice_lvls)
    con_h.close()
    t_hist = round(time.perf_counter() - t0, 3)

    # 2. Consultas reales en pilot.duckdb (corrida_final_bj)
    t0 = time.perf_counter()
    con_p = duckdb.connect(str(PROJ_DIR / "outputs/corrida_final_bj/pilot.duckdb"), read_only=True)
    methods_rows = con_p.execute(
        "SELECT scenario, method, selected_count, complete_count, "
        "ROUND(median_coverage_pct, 2), ROUND(max_coverage_pct, 2), "
        "ROUND(median_time_s, 2), ROUND(median_overlap_m, 2) "
        "FROM cube_methods ORDER BY scenario, max_coverage_pct DESC"
    ).fetchall()
    write_csv(
        EVID_DIR / "pilot_methods.csv",
        ["scenario", "method", "selected_count", "complete_count", "median_cov_pct", "max_cov_pct", "median_time_s", "median_overlap_m"],
        methods_rows,
    )

    cov_kind = con_p.execute(
        "SELECT kind, CAST(eligible_weight AS INT) AS elegibles, CAST(covered_weight AS INT) AS cubiertos, "
        "CAST(eligible_weight - covered_weight AS INT) AS sin_cobertura, ROUND(coverage * 100, 2) AS cov_pct "
        "FROM cube_coverage "
        "WHERE plan_id = 'nominal:nsga2:42:1-1' AND NOT all_kinds AND all_zones "
        "ORDER BY elegibles DESC"
    ).fetchall()
    write_csv(EVID_DIR / "coverage_by_kind.csv", ["kind", "elegibles", "cubiertos", "sin_cobertura", "cov_pct"], cov_kind)

    feas_rows = con_p.execute(
        "SELECT scenario, method, COUNT(*) AS rutas, "
        "SUM(CASE WHEN status = 'feasible' THEN 1 ELSE 0 END) AS factibles, "
        "SUM(CASE WHEN nominal_ratio > 1.5 THEN 1 ELSE 0 END) AS excesos, "
        "ROUND(MAX(nominal_ratio), 4) AS max_ratio "
        "FROM cube_feasibility GROUP BY scenario, method ORDER BY scenario, method"
    ).fetchall()
    write_csv(EVID_DIR / "feasibility_summary.csv", ["scenario", "method", "rutas", "factibles", "excesos", "max_ratio"], feas_rows)
    con_p.close()
    t_pilot = round(time.perf_counter() - t0, 3)

    # 3. Puntos espaciales de bj_catalog.duckdb
    con_c = duckdb.connect(str(PROJ_DIR / "data/processed/bj_catalog.duckdb"), read_only=True)
    pts = con_c.execute(
        "SELECT 'poi' AS layer, kind, name, longitude, latitude FROM dim_poi "
        "UNION ALL "
        "SELECT 'stop' AS layer, kind, name, longitude, latitude FROM dim_stop_candidate"
    ).fetchall()
    write_csv(EVID_DIR / "bj_points.csv", ["layer", "kind", "name", "longitude", "latitude"], pts)
    con_c.close()

    # 4. Comparativa K-Means (existente) vs DBSCAN sobre perfiles Metro 2025
    prof_path = PROJ_DIR / "outputs/perfiles_metro_2025/station_profiles.csv"
    with prof_path.open(encoding="utf-8") as f:
        prof_rows = list(csv.DictReader(f))
    X_raw = np.array(
        [
            [np.log1p(float(r["mean_daily"])), float(r["weekend_ratio"]), float(r["variation"])]
            for r in prof_rows
        ],
        dtype=float,
    )
    X_std = (X_raw - X_raw.mean(axis=0)) / np.where(X_raw.std(axis=0) == 0, 1.0, X_raw.std(axis=0))

    db_grid = []
    for eps in (0.6, 0.8, 1.0, 1.2, 1.5):
        lbl = run_dbscan(X_std, eps=eps, min_samples=5)
        n_clusters = len([c for c in set(lbl) if c > 0])
        n_noise = int((lbl == -1).sum())
        sil = silhouette_score_np(X_std, lbl)
        db_grid.append({"eps": eps, "min_samples": 5, "clusters": n_clusters, "noise_points": n_noise, "silhouette_non_noise": round(sil, 4)})

    # Configuración representativa: eps=1.2, min_samples=5
    lbl_best = run_dbscan(X_std, eps=1.2, min_samples=5)
    outliers_kmeans = [
        {
            "line": r["line"],
            "station": r["station"],
            "mean_daily": round(float(r["mean_daily"]), 1),
            "weekend_ratio": round(float(r["weekend_ratio"]), 3),
            "variation": round(float(r["variation"]), 3),
            "kmeans_cluster": int(r["cluster"]),
            "dbscan_label": int(lbl_best[i]),
        }
        for i, r in enumerate(prof_rows)
        if int(r["cluster"]) == 1 or int(lbl_best[i]) == -1
    ]

    with (EVID_DIR / "station_clusters.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["line", "station", "mean_daily", "log_mean_daily", "weekend_ratio", "variation", "kmeans_k2", "dbscan_eps12"])
        for i, r in enumerate(prof_rows):
            w.writerow([
                r["line"], r["station"], round(float(r["mean_daily"]), 2),
                round(float(X_raw[i, 0]), 4), round(float(r["weekend_ratio"]), 4),
                round(float(r["variation"]), 4), int(r["cluster"]), int(lbl_best[i]),
            ])

    km_summary = json.loads((PROJ_DIR / "outputs/perfiles_metro_2025/profiles_summary.json").read_text(encoding="utf-8"))
    clustering_out = {
        "n_pairs": len(prof_rows),
        "kmeans_tested_silhouette": km_summary["tested_silhouette"],
        "kmeans_profiles": km_summary["profiles"],
        "dbscan_grid": db_grid,
        "dbscan_selected": {"eps": 1.2, "min_samples": 5, "clusters": int(len([c for c in set(lbl_best) if c > 0])), "noise_points": int((lbl_best == -1).sum())},
        "anomalous_stations": outliers_kmeans,
    }
    (EVID_DIR / "clustering_comparison.json").write_text(json.dumps(clustering_out, indent=2, ensure_ascii=False), encoding="utf-8")

    olap_summary = {
        "historico": {
            "rows": int(h_stats[0]),
            "min_date": h_stats[1],
            "max_date": h_stats[2],
            "lines": int(h_stats[3]),
            "line_station_pairs": int(h_stats[4]),
            "total_riders": int(h_stats[5]),
            "lattice_levels": len(lattice_lvls),
            "query_seconds": t_hist,
        },
        "pilot_query_seconds": t_pilot,
        "bj_catalog_total_points": len(pts),
    }
    (EVID_DIR / "olap_evidence.json").write_text(json.dumps(olap_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("==> Evidencia recolectada con éxito en", EVID_DIR)
    print(f"    Histórico: {h_stats[0]:,} filas ({h_stats[1]} a {h_stats[2]}), {len(lattice_lvls)} niveles lattice ({t_hist}s)")
    print(f"    DBSCAN (eps=1.2): {clustering_out['dbscan_selected']['clusters']} clúster principal + {clustering_out['dbscan_selected']['noise_points']} puntos ruido/atípicos")
    print(f"    Estaciones atípicas detectadas ({len(outliers_kmeans)}): {[x['line'] + ' - ' + x['station'] for x in outliers_kmeans[:6]]}")


if __name__ == "__main__":
    main()
