"""Perfiles anuales de afluencia por línea y estación del Metro CDMX."""

import argparse
import csv
from pathlib import Path

import duckdb
import numpy as np
from pydantic import BaseModel, Field
from scipy.cluster.vq import ClusterError, kmeans2
from scipy.spatial.distance import cdist


class ProfileConfig(BaseModel):
    snapshot: str
    year: int = Field(ge=2000, le=2099)
    min_days: int = Field(default=300, ge=1, le=366)
    seed: int = 42


class Profile(BaseModel):
    group: int
    members: int
    mean_daily: float
    mean_weekend_ratio: float
    mean_variation: float


class ProfileReport(BaseModel):
    config: ProfileConfig
    source_scope: str = "Red del Metro CDMX; unidad: par línea–estación"
    observed_pairs: int
    eligible_pairs: int
    tested_silhouette: dict[int, float]
    profiles: list[Profile]


def _silhouette(distances: np.ndarray, labels: np.ndarray) -> float:
    scores = np.zeros(len(labels))
    groups = np.unique(labels)
    for group in groups:
        members = np.flatnonzero(labels == group)
        if len(members) < 2:
            continue
        within = distances[np.ix_(members, members)].sum(axis=1) / (len(members) - 1)
        nearest = np.minimum.reduce(
            [
                distances[np.ix_(members, np.flatnonzero(labels == other))].mean(axis=1)
                for other in groups
                if other != group
            ]
        )
        denom = np.maximum(within, nearest)
        scores[members] = np.divide(
            nearest - within, denom, out=np.zeros_like(denom), where=denom > 0
        )
    return float(scores.mean())


def cluster_year(database: Path, config: ProfileConfig, output: Path) -> ProfileReport:
    with duckdb.connect(str(database), read_only=True) as db:
        records = db.execute(
            """
            SELECT line, station, days, months, mean_daily, weekend_ratio, variation
            FROM station_year WHERE snapshot=? AND year=? ORDER BY line, station
        """,
            [config.snapshot, config.year],
        ).fetchall()
    rows = [
        r
        for r in records
        if r[2] >= config.min_days
        and r[3] == 12
        and all(x is not None and np.isfinite(x) for x in r[4:])
    ]
    raw = np.asarray([r[4:] for r in rows], dtype=float).reshape(-1, 3)
    scores, solutions = {}, {}
    profiles = []
    if len(raw) >= 4:
        features = raw.copy()
        features[:, 0] = np.log1p(features[:, 0])
        scale = features.std(axis=0)
        features = (features - features.mean(axis=0)) / np.where(scale > 0, scale, 1.0)
        distances = cdist(features, features)
        distinct = len(np.unique(features, axis=0))
        for k in range(2, min(6, len(rows) - 1, distinct) + 1):
            best_cost = float("inf")
            best_labels = None
            for restart in range(8):
                try:
                    centers, labels = kmeans2(
                        features,
                        k,
                        iter=60,
                        minit="++",
                        missing="raise",
                        seed=config.seed + restart,
                    )
                except ClusterError:
                    continue
                cost = float(((features - centers[labels]) ** 2).sum())
                if len(np.unique(labels)) == k and cost < best_cost:
                    best_cost, best_labels = cost, labels
            if best_labels is not None:
                scores[k] = _silhouette(distances, best_labels)
                solutions[k] = best_labels
    output.mkdir(parents=True, exist_ok=True)
    with (output / "station_profiles.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                "line",
                "station",
                "days",
                "months",
                "mean_daily",
                "weekend_ratio",
                "variation",
                "cluster",
            )
        )
        if scores:
            labels = solutions[max(scores, key=scores.get)]
            order = sorted(np.unique(labels), key=lambda group: raw[labels == group, 0].mean())
            ids = {group: index + 1 for index, group in enumerate(order)}
            for group in order:
                values = raw[labels == group]
                profiles.append(
                    Profile(
                        group=ids[group],
                        members=len(values),
                        mean_daily=values[:, 0].mean(),
                        mean_weekend_ratio=values[:, 1].mean(),
                        mean_variation=values[:, 2].mean(),
                    )
                )
            writer.writerows((*row, ids[label]) for row, label in zip(rows, labels, strict=True))
    report = ProfileReport(
        config=config,
        observed_pairs=len(records),
        eligible_pairs=len(rows),
        tested_silhouette=scores,
        profiles=profiles,
    )
    (output / "profiles_summary.json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--year", type=int, required=True)
    args = parser.parse_args()
    report = cluster_year(
        args.database, ProfileConfig(snapshot=args.snapshot, year=args.year), args.output
    )
    print(report.model_dump_json())


if __name__ == "__main__":
    main()
