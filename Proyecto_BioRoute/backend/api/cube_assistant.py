"""Select and explain approved pilot queries using a local Ollama model."""

import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Literal
from urllib.error import URLError
from urllib.request import Request, urlopen

import duckdb
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.analytics.queries import SQL, Filters, query_cube
from backend.analytics.service_query import (
    ServiceNetwork,
    itinerary_details,
    itinerary_request,
    latest_departure,
    normalize,
)

MODEL = "qwen2.5:3b"
DESCRIPTIONS = {
    "brechas_tipo": "conteo cubierto y sin cobertura agrupado por tipo de equipamiento",
    "servicios_criticos": "lista de hospitales y estaciones con su estado de cobertura",
    "auditoria_limite": "auditar excesos del límite 1.5 veces Dijkstra por método",
    "cobertura": "cobertura en porcentaje por método y semilla",
    "comparacion": "diferencias de cobertura y tiempo contra Dijkstra",
    "sin_servicio": "lista de puntos individuales sin servicio",
    "factibilidad": "tiempo, estado y tope de cada corredor del plan",
    "margen": "minutos de margen y razón nominal de cada corredor",
    "cambio_cobertura": "puntos ganados o perdidos entre dos planes del mismo método y franja",
    "traslape": "traslape en metros de los planes factibles",
    "paradas": "paradas que dan acceso al punto de interés seleccionado",
    "mas_rapido": "plan más rápido que cumple un umbral mínimo de cobertura",
    "estabilidad": "estabilidad entre semillas de NSGA-II y SPEA2",
}
CHARTS = {
    "brechas_tipo": [("kind", "cubiertos"), ("kind", "sin_cobertura")],
    "auditoria_limite": [("method", "excesos")],
    "cobertura": [("method", "coverage_pct")],
    "comparacion": [("method", "delta_coverage_pp"), ("method", "delta_time_min")],
    "factibilidad": [("corridor", "scenario_s"), ("corridor", "limit_s")],
    "margen": [("corridor", "margin_min")],
    "traslape": [("plan_id", "overlap_m")],
    "mas_rapido": [("plan_id", "mean_time_s")],
    "estabilidad": [("method", "median_coverage_pct")],
}
QUERY_TERMS = {
    "brechas_tipo": ("tipo de equipamiento", "agrupados por tipo", "brechas por tipo"),
    "servicios_criticos": ("servicios criticos", "hospitales y estaciones"),
    "auditoria_limite": ("excesos", "audita"),
    "cobertura": ("cobertura por metodo", "porcentaje de cobertura"),
    "comparacion": ("frente a dijkstra", "contra dijkstra"),
    "sin_servicio": ("sin servicio", "puntos individuales sin cobertura"),
    "factibilidad": ("tope de cada corredor", "factibilidad"),
    "margen": ("minutos de margen", "margen de tiempo"),
    "cambio_cobertura": ("ganaron o perdieron", "plan y su referencia"),
    "traslape": ("traslape", "solapamiento"),
    "paradas": ("que paradas", "paradas dan acceso"),
    "mas_rapido": ("mas rapido", "menor tiempo con"),
    "estabilidad": ("estabilidad", "variabilidad entre semillas"),
}
METRICS = {
    "cubiertos": "Puntos cubiertos",
    "sin_cobertura": "Puntos sin cobertura",
    "excesos": "Excesos del límite",
    "coverage_pct": "Cobertura (%)",
    "delta_coverage_pp": "Diferencia de cobertura (puntos porcentuales)",
    "delta_time_min": "Diferencia de tiempo (min)",
    "scenario_s": "Tiempo en el escenario (s)",
    "limit_s": "Límite de tiempo (s)",
    "margin_min": "Margen (min)",
    "overlap_m": "Traslape (m)",
    "mean_time_s": "Tiempo medio (s)",
    "median_coverage_pct": "Cobertura mediana (%)",
}


class ChatTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=500)


class AssistantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=500)
    filters: Filters
    history: list[ChatTurn] = Field(default_factory=list, max_length=10)


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str
    scenario: str | None
    min_coverage: float | None = Field(ge=0, le=1, allow_inf_nan=False)


class Insights(BaseModel):
    model_config = ConfigDict(extra="forbid")
    indices: list[int] = Field(min_length=1, max_length=2)


class ModelUnavailable(RuntimeError):
    pass


def generate(
    prompt: str,
    *,
    schema: dict | None = None,
    max_tokens: int = 120,
    temperature: float = 0.0,
) -> str:
    payload: dict[str, Any] = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": temperature, "seed": 42, "num_predict": max_tokens},
    }
    if schema is not None:
        payload["format"] = schema
    request = Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=60) as response:
            result = json.load(response)
        return result["response"].strip()
    except (URLError, TimeoutError, ValueError, KeyError) as exc:
        raise ModelUnavailable(
            f"Ollama no respondió. Comprueba que esté abierto y que {MODEL} esté instalado."
        ) from exc


def observations(name: str, rows: list[dict]) -> list[str]:
    """Generate claims from complete SQL results, preserving their units and scope."""
    facts = []
    categories = {"kind": "tipo", "status": "estado", "covered": "cobertura", "after": "cobertura posterior"}
    for key, title in categories.items():
        if key in rows[0] and (name, key) != ("brechas_tipo", "kind"):
            counts = Counter(row[key] for row in rows)
            labels = {True: "cubierto", False: "sin cobertura"}
            breakdown = ", ".join(f"{labels.get(value, value)}: {count}" for value, count in counts.most_common())
            facts.append(f"Distribución por {title}: {breakdown}.")
    for category, metric in CHARTS.get(name, []):
        valid = [row for row in rows if isinstance(row.get(metric), (int, float))]
        if not valid:
            continue
        minimum = min(valid, key=lambda row: row[metric])
        maximum = max(valid, key=lambda row: row[metric])
        low, high = minimum[metric], maximum[metric]
        label = METRICS[metric]
        if low == high:
            facts.append(f"{label}: {low:.3f} en todas las filas con valor.")
        else:
            facts.append(
                f"{label}: mínimo de {low:.3f} ({minimum[category]}) "
                f"y máximo de {high:.3f} ({maximum[category]})."
            )
    if name == "paradas":
        corridors = ", ".join(sorted({row["corridor"] for row in rows}))
        facts.append(f"El punto seleccionado tiene {len(rows)} vínculos con paradas en los corredores {corridors}.")
    return facts or [f"La consulta devolvió {len(rows)} filas para los filtros aplicados."]


def explain(question: str, facts: list[str]) -> str:
    """Send computed metrics to Ollama and render only the observations it selects."""
    schema = Insights.model_json_schema()
    schema["properties"]["indices"]["items"].update(minimum=0, maximum=len(facts) - 1)
    try:
        selected = Insights.model_validate_json(generate(
            "Eres el analista del piloto de movilidad. Selecciona los índices de una o dos "
            "observaciones que mejor expliquen el resultado a la persona. Prioriza el objetivo "
            "de su pregunta, menciona el criterio si pregunta por optimalidad, y omite hechos "
            "irrelevantes. Solo puedes escoger observaciones calculadas por el sistema.\n"
            f"Pregunta: {json.dumps(question, ensure_ascii=False)}\n"
            f"Observaciones: {json.dumps(dict(enumerate(facts)), ensure_ascii=False)}",
            schema=schema,
            max_tokens=35,
        ))
        response = " ".join(facts[index] for index in dict.fromkeys(selected.indices)
                            if 0 <= index < len(facts))
        if response:
            return response
    except (ModelUnavailable, ValidationError):
        pass
    return " ".join(facts[-2:])


def route_answer(network: ServiceNetwork, question: str) -> dict:
    text = normalize(question)
    arrival = re.search(r"(?:debo|tengo que|necesito)\s+(?:de\s+)?(?:llegar|estar).*?\b(\d{1,2}):([0-5]\d)\b|\b(?:antes de las|para las)\s+(\d{1,2}):([0-5]\d)\b", text)
    deadline = departure = None
    if arrival:
        deadline = int(arrival[1] or arrival[3]) * 60 + int(arrival[2] or arrival[4])
        endpoints = text[:arrival.start()].rstrip(" ,.;¿?")
        endpoints = re.sub(r"\s+y\s*$", "", endpoints)
        endpoints = re.sub(r"\by quiero llegar (?:al|a la|a)\s+", " hacia ", endpoints)
        origin, destination, _ = itinerary_request(network, endpoints + " a las 05:00")
        departure, route = latest_departure(network, origin, destination, deadline)
    else:
        route = itinerary_details(network, *itinerary_request(network, question))
    objective = (
        "Dijkstra minimizó la suma de caminata, espera estimada y tiempo a bordo "
        "entre las conexiones disponibles en la red de prueba para esa franja."
    )
    summary = (
        f"De {route.origin} a {route.destination}, en la franja de las {route.hour:02}:00, "
        f"el viaje estimado dura {route.total_s / 60:.1f} minutos con {route.transfers} transbordos."
    )
    timing = {}
    if deadline is not None and departure is not None:
        arrival_minute = departure + math.ceil(route.total_s / 60)
        timing = {"salida": f"{departure // 60:02}:{departure % 60:02}",
                  "llegada_estimada": f"{arrival_minute // 60:02}:{arrival_minute % 60:02}",
                  "hora_limite": f"{deadline // 60:02}:{deadline % 60:02}"}
        summary += (f" Para llegar a más tardar a las {timing['hora_limite']}, "
                    f"sal a más tardar a las {timing['salida']}. "
                    f"Llegada estimada: {timing['llegada_estimada']}.")
    facts = [
        f"El tiempo se compone de {route.access_s / 60:.1f} min de caminata, "
        f"{route.wait_s / 60:.1f} min de espera estimada y {route.travel_s / 60:.1f} min a bordo.",
        f"El itinerario recorre {len(route.stops)} registros de parada; un transbordo puede figurar en dos líneas.",
    ]
    return {
        "query": "itinerario", "filters": {"origen": route.origin, "destino": route.destination, "hora": route.hour, **timing},
        "rows": [stop.model_dump() for stop in route.stops], "charts": [],
        "interpretation": f"{summary} {objective} {explain(question, facts)}",
        "route": route.model_dump(),
    }


def recommend_plan(database: Path, request: AssistantRequest, scenarios: list[str]) -> dict:
    text = normalize(request.question)
    scenario = next((s for s in scenarios if s.replace("_", " ") in text.replace("_", " ")),
                    request.filters.scenario)
    if scenario not in scenarios:
        raise ValueError("El escenario solicitado no existe en la corrida.")
    objective = next((label for words, label in (
        (("menor traslape", "minimo traslape"), "traslape"),
        (("menor tiempo", "mas rapido", "minimo tiempo"), "tiempo"),
    ) if any(word in text for word in words)), "cobertura")
    order = {
        "cobertura": "coverage DESC, mean_time_s, overlap_m",
        "tiempo": "mean_time_s, coverage DESC, overlap_m",
        "traslape": "overlap_m, coverage DESC, mean_time_s",
    }[objective]
    threshold = re.search(r"(?:al menos|minimo(?: de)?|como minimo)\s+(\d+(?:[.,]\d+)?)\s*%", text)
    minimum = float(threshold[1].replace(",", ".")) / 100 if threshold else 0.0
    if minimum > 1:
        raise ValueError("La cobertura mínima debe estar entre 0 y 100 %.")
    criterion = {
        "cobertura": "mayor cobertura, con desempate por menor tiempo y luego menor traslape",
        "tiempo": "menor tiempo, con desempate por mayor cobertura y luego menor traslape",
        "traslape": "menor traslape, con desempate por mayor cobertura y luego menor tiempo",
    }[objective]
    caveat = "La recomendación compara los planes factibles guardados en la corrida, con los supuestos exploratorios del piloto."
    with duckdb.connect(str(database), read_only=True) as db:
        plan = db.execute(
            f"""SELECT plan_id, method, 100 * coverage, mean_time_s, overlap_m
            FROM fact_plan WHERE run_id=? AND scenario=? AND feasible=expected
                  AND mean_time_s IS NOT NULL AND coverage>=?
            ORDER BY {order}, plan_id LIMIT 1""",
            [request.filters.run_id, scenario, minimum],
        ).fetchone()
        if plan is None:
            raise ValueError("La corrida no tiene planes factibles que cumplan los filtros solicitados.")
        cursor = db.execute(
            """SELECT r.corridor, r.scenario_s, r.reference_s, r.limit_s, r.stop_count,
                      coalesce(string_agg(DISTINCT b.stop_id, ', ' ORDER BY b.stop_id), '') AS stops_with_coverage
               FROM fact_route r LEFT JOIN bridge_stop_poi b USING (run_id, plan_id, corridor)
               WHERE r.run_id=? AND r.plan_id=?
               GROUP BY ALL ORDER BY r.corridor""",
            [request.filters.run_id, plan[0]],
        )
        columns = [column[0] for column in cursor.description]
        rows = [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    summary = (
        f"Se recomienda el plan {plan[0]} ({plan[1]}) por {criterion}. "
        f"cobertura de {plan[2]:.2f} %, tiempo medio de {plan[3] / 60:.2f} min "
        f"y traslape de {plan[4]:.1f} m."
    )
    facts = [
        f"En {row['corridor']}, el tiempo es {row['scenario_s']:.1f} s y el límite {row['limit_s']:.1f} s."
        for row in rows
    ]
    return {
        "query": "plan_recomendado",
        "filters": {"run_id": request.filters.run_id, "scenario": scenario, "criterio": objective,
                    "cobertura_minima_pct": 100 * minimum},
        "rows": rows, "charts": [("corridor", "scenario_s"), ("corridor", "limit_s")],
        "interpretation": f"{summary} {caveat} {explain(request.question, facts) if facts else ''}",
        "note": "Los ID de paradas del plan son los enlaces de cobertura que guarda el cubo; se muestran sin orden de paso.",
    }


def _contextual_actions(text: str) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    if any(k in text for k in ("xoco", "hospital", "ruta", "traza", "propon", "sugiere", "probar", "prueba", "empiezo")):
        actions.append({
            "label": "Trazar ruta Mixcoac → Hospital Xoco",
            "type": "route",
            "origin": "Mixcoac",
            "destination": "Hospital General Xoco",
            "hour": "08:00",
        })
    if any(k in text for k in ("trafico", "5 min", "congestion", "demora", "propon", "sugiere", "probar", "prueba")):
        actions.append({"label": "Avanzar tráfico (+5 min)", "type": "traffic_step"})
    if any(k in text for k in ("flota", "demanda", "cola", "unidades", "propon", "sugiere", "probar", "prueba")):
        actions.append({"label": "Simular demanda y flota (30 u.)", "type": "simulate_fleet", "fleet": 30})
    if any(k in text for k in ("peso", "ponderacion", "sensibilidad", "semilla")):
        actions.append({"label": "Ver sensibilidad urbana", "type": "navigate", "href": "/#sensitivity-section"})
    return actions[:3]


def guide_answer(question: str, history: list[ChatTurn]) -> dict:
    """Conversational guide backed by local Ollama with natural tone and memory."""
    text = normalize(question)
    actions = _contextual_actions(text)
    recent = "\n".join(f"{'Usuario' if t.role == 'user' else 'Asistente'}: {t.text}" for t in history[-6:])
    history_block = f"Conversación previa:\n{recent}\n\n" if recent else ""
    prompt = (
        "Eres el asistente conversacional de BioRoute, un sistema de movilidad urbana en Benito Juárez, CDMX.\n"
        "Habla de forma natural, cercana, clara y útil en español (como un colega técnico que conversa contigo).\n"
        "Reglas importantes:\n"
        "1. Responde DIRECTAMENTE a lo que el usuario acaba de preguntar o comentar, tomando en cuenta la conversación previa.\n"
        "2. No repitas un menú rígido ni suenes robótico. Explica en 2 a 4 oraciones fluidas.\n"
        "3. Datos reales que sí sabes (úsalos solo cuando vengan al caso):\n"
        "   - El piloto evaluó 112 planes y 427 puntos (370 escuelas, 26 Metro, 30 Metrobús, Hospital Xoco).\n"
        "   - NSGA-II y SPEA2 lograron 12.88% de cobertura (55/427, Hospital Xoco al 100%) vs 3.98% de Dijkstra, sin exceder 1.5x el tiempo base.\n"
        "   - En /sandbox se pueden trazar rutas con buffer de 400 m, simular tráfico por zonas cada 5 min y simular demanda/colas con flota limitada (ej. 30 unidades).\n"
        "   - La ponderación (Hospital 10x, Metro 3x, Metrobús 2x, Escuela 1x) es un ejercicio exploratorio de sensibilidad (da 16.80% vs 6.18% de Dijkstra), no aforos oficiales de SEMOVI.\n"
        "   - Si preguntan por datos exclusivos de histórico Metro por mes/estación, comenta amablemente que eso se consulta en la pestaña Metro (/metro).\n"
        f"{history_block}"
        f"Usuario dice: {question}\n"
        "Responde de forma natural:"
    )
    note = None
    try:
        reply = generate(prompt, max_tokens=260, temperature=0.35)
        if not reply:
            raise ValueError("Respuesta vacía")
    except (ModelUnavailable, ValueError):
        note = "Ollama no disponible; respuesta directa desde la guía integrada."
        if any(k in text for k in ("peso", "ponderacion", "sensibilidad")):
            reply = (
                "Esa ponderación (Hospital 10×, Metro 3×, Metrobús 2×, Escuela 1×) la definimos nosotros como prueba "
                "exploratoria de sensibilidad, no viene de aforos oficiales. Sirve para comprobar que al dar prioridad a "
                "puntos críticos como Hospital Xoco y Metro, NSGA-II sigue ganando por amplio margen (16.80% vs 6.18%)."
            )
        elif any(k in text for k in ("propon", "sugiere", "probar", "prueba")):
            reply = (
                "Claro, si quieres ver el sistema en acción te sugiero empezar trazando una ruta hacia Hospital Xoco "
                "a las 08:00 y luego avanzar el tráfico 5 minutos para ver cómo reacciona el tiempo de viaje. ¿Cuál te gustaría probar primero?"
            )
        else:
            reply = (
                "Con gusto te ayudo. Puedes preguntarme sobre cualquier resultado de BioRoute, pedirme que trace una ruta "
                "en el mapa o simular tráfico y flota de 5 en 5 minutos. ¿Qué parte te interesa revisar ahorita?"
            )
    result: dict[str, Any] = {
        "query": "guia_interactiva",
        "filters": {"modo": "conversacional", "turnos": len(history) + 1},
        "rows": [],
        "charts": [],
        "interpretation": reply,
        "actions": actions,
    }
    if note:
        result["note"] = note
    return result


def answer(
    database: Path, request: AssistantRequest, menu: dict, network: ServiceNetwork | None = None
) -> dict:
    filters = request.filters
    scenarios = sorted({row[2] for row in menu["plans"] if row[0] == filters.run_id})
    text = normalize(request.question)
    if re.search(
        r"\b(?:guia\w*|ayuda\w*|como funciona|como uso|como usar|que hace|que puedo|propon\w*|sugier\w*|explica\w*|ponderacion\w*|para que sirve|hola|buenos dias|buenas|por que|porque|entendi|significa)\b",
        text,
    ) and not re.search(r"\b(?:recomiend\w*|itinerario|desde .+ (?:a|hacia))\b", text):
        return guide_answer(request.question, request.history)
    if re.search(r"\b(?:desde\b|estoy en\b|como (?:voy|llego)|itinerario\b|ruta de .+ (?:a|hacia) )", text):
        if network is None:
            raise ValueError("El servidor no tiene configurada una red de líneas para calcular itinerarios.")
        return route_answer(network, request.question)
    if re.search(
        r"\b(?:recomiend\w*|disen\w*|elige|selecciona)\b.*\b(?:plan|ruta)\b"
        r"|\b(?:cual es el mejor|que plan recomiend\w*|mejor plan)\b",
        text,
    ):
        return recommend_plan(database, request, scenarios)
    schema = Selection.model_json_schema()
    normalized = "".join(
        c for c in unicodedata.normalize("NFD", request.question.lower())
        if not unicodedata.combining(c)
    )
    matches = [name for name, terms in QUERY_TERMS.items() if any(term in normalized for term in terms)]
    shortlist = matches if len(matches) == 1 else list(DESCRIPTIONS)
    schema["properties"]["query"]["enum"] = [*shortlist, "aclarar"]
    prompt = (
        "Selecciona exactamente una consulta del catálogo OLAP del piloto de Benito Juárez. "
        "Si la pregunta trata de histórico Metro, predicciones, otro tema o no encaja, elige aclarar. "
        "Solo indica escenario o cobertura mínima si se solicitan explícitamente. "
        "Convierte porcentajes a fracciones y usa null cuando no se pidan. "
        "Respeta nombres exactos del catálogo. "
        f"Escenarios disponibles: {json.dumps(scenarios)}.\n"
        f"Catálogo: {json.dumps({name: DESCRIPTIONS[name] for name in shortlist}, ensure_ascii=False)}\n"
        f"Pregunta: {json.dumps(request.question, ensure_ascii=False)}"
    )
    fallback_note: str | None = None
    try:
        choice = Selection.model_validate_json(generate(prompt, schema=schema, max_tokens=100))
    except ModelUnavailable:
        if not matches:
            raise
        choice = Selection(query=matches[0], scenario=None, min_coverage=None)
        fallback_note = "Ollama no disponible; consulta resuelta directamente desde el cubo DuckDB."
    except ValidationError as exc:
        raise ModelUnavailable("Ollama no devolvió una selección válida. Intenta reformular.") from exc
    if choice.query not in SQL:
        if request.history or not any(w in text for w in ("pasajero", "afluencia", "metro en 20")):
            return guide_answer(request.question, request.history)
        raise ValueError("Formula una pregunta sobre un cubo del piloto. El histórico Metro tiene su propio tablero.")
    required = set(re.findall(r"\$(\w+)", SQL[choice.query]))
    values = filters.model_dump()
    if "scenario" in required and choice.scenario is not None:
        if choice.scenario not in scenarios:
            raise ValueError("El escenario solicitado no existe en la corrida.")
        values["scenario"] = choice.scenario
    if "min_coverage" in required and choice.min_coverage is not None:
        values["min_coverage"] = choice.min_coverage
    effective = Filters(**values)
    rows = query_cube(database, choice.query, effective)
    applied = effective.model_dump(include=required)
    result = {
        "query": choice.query,
        "filters": applied,
        "rows": rows,
        "charts": CHARTS.get(choice.query, []),
        "interpretation": "",
    }
    if fallback_note:
        result["note"] = fallback_note
    if not rows:
        result["interpretation"] = "La consulta no devolvió filas para los filtros aplicados."
        return result
    result["interpretation"] = explain(request.question, observations(choice.query, rows))
    return result
