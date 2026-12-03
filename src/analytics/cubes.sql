-- El manifiesto versiona las dimensiones que podrían cambiar entre corridas.
CREATE OR REPLACE VIEW dim_poi AS
SELECT r.run_id, j.value->>'poi_id' AS poi_id, j.value->>'name' AS name,
       j.value->>'kind' AS kind, j.value->>'zone' AS zone, j.value->>'source' AS source
FROM dim_run r, json_each(r.manifest, '$.config.pois') j;

CREATE OR REPLACE VIEW dim_corridor AS
SELECT r.run_id, j.value->>'corridor_id' AS corridor,
       (j.value->>'origin_node')::BIGINT AS origin_node,
       (j.value->>'destination_node')::BIGINT AS destination_node,
       COALESCE((j.value->>'demand_weight')::DOUBLE, 1.0) AS demand_weight
FROM dim_run r, json_each(r.manifest, '$.config.corridors') j;

CREATE OR REPLACE VIEW dim_scenario AS
SELECT r.run_id, j.value->>'scenario_id' AS scenario,
       j.value->'restrictions' AS restrictions
FROM dim_run r, json_each(r.manifest, '$.config.scenarios') j;

CREATE OR REPLACE VIEW dim_method AS SELECT DISTINCT method FROM fact_plan;
CREATE OR REPLACE VIEW dim_time_band AS SELECT DISTINCT time_band FROM fact_plan;

CREATE OR REPLACE VIEW selected_plans AS
SELECT * FROM comparison
QUALIFY row_number() OVER (
    PARTITION BY run_id, scenario, time_band, method, seed
    ORDER BY (feasible = expected) DESC, coverage DESC, mean_time_s ASC NULLS LAST,
             overlap_m ASC, plan_id ASC
) = 1;

CREATE OR REPLACE VIEW cube_coverage AS
SELECT c.*, p.scenario, p.time_band, p.method, p.seed
FROM coverage_rollup c JOIN fact_plan p USING (run_id, plan_id);

CREATE OR REPLACE VIEW cube_feasibility AS
SELECT r.*, p.scenario, p.time_band, p.method, p.seed,
       (r.limit_s - r.scenario_s) / 60 AS margin_min,
       r.scenario_s / NULLIF(r.reference_s, 0) AS nominal_ratio
FROM fact_route r JOIN fact_plan p USING (run_id, plan_id);

-- Una observación por semilla. El frente con más candidatos no pesa más.
CREATE OR REPLACE VIEW cube_methods AS
SELECT run_id, scenario, time_band, method, count(*) AS selected_count,
       count(*) FILTER (WHERE feasible = expected) AS complete_count,
       median(100 * coverage) FILTER (WHERE feasible = expected) AS median_coverage_pct,
       min(100 * coverage) FILTER (WHERE feasible = expected) AS min_coverage_pct,
       max(100 * coverage) FILTER (WHERE feasible = expected) AS max_coverage_pct,
       median(mean_time_s) FILTER (WHERE feasible = expected) AS median_time_s,
       median(overlap_m) FILTER (WHERE feasible = expected) AS median_overlap_m
FROM selected_plans GROUP BY ALL;
