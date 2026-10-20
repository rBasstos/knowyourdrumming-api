import numpy as np
from collections import defaultdict
from app.schemas.responses import NoteComparison, ComponenteMetrics
from app.schemas.responses import ErrorPattern



def calcular_metricas_por_componente(
    comparacoes: list[NoteComparison],
) -> list[ComponenteMetrics]:

    por_componente = defaultdict(lambda: {"hits": [], "misses": 0, "extras": 0, "total_ref": 0})

    for c in comparacoes:
        if c.status == "hit":
            comp = c.referencia.componente
            por_componente[comp]["hits"].append(c)
            por_componente[comp]["total_ref"] += 1
        elif c.status == "missed":
            comp = c.referencia.componente
            por_componente[comp]["misses"] += 1
            por_componente[comp]["total_ref"] += 1
        elif c.status == "extra":
            comp = c.performance.componente
            por_componente[comp]["extras"] += 1

    metricas = []

    for componente, dados in por_componente.items():
        hits_list = dados["hits"]
        total_ref = dados["total_ref"]
        num_hits = len(hits_list)
        num_misses = dados["misses"]
        num_extras = dados["extras"]

        denominador = total_ref + num_extras
        acuracia = (num_hits / denominador * 100) if denominador > 0 else 0.0

        if hits_list:
            desvios_timing = np.array([c.desvio_de_timing for c in hits_list])

            avg_timing = float(np.mean(desvios_timing))
            std_timing = float(np.std(desvios_timing))
        else:
            avg_timing = 0.0
            std_timing = 0.0

        # tendências
        if avg_timing > 30:
            tendencia_temporal = "atrasando"
        elif avg_timing > 18:
            tendencia_temporal = "atrasando levemente"
        elif avg_timing < -30:
            tendencia_temporal = "adiantando"
        elif avg_timing < -18:
            tendencia_temporal = "adiantando levemente"
        else:
            if std_timing > 30.0:
                tendencia_temporal = "oscilante"
            else:
                tendencia_temporal = "estavel"

        metricas.append(ComponenteMetrics(
            componente=componente,
            notas_totais=total_ref,
            hits=num_hits,
            misses=num_misses,
            extras=num_extras,
            acuracia_pct=round(acuracia),
            avg_desvio_de_timing=round(avg_timing),
            std_desvio_de_timing=round(std_timing),
            tendencia_temporal=tendencia_temporal,
        ))

    return metricas


def calcular_scores_gerais(
    metricas: list[ComponenteMetrics],
    comparacoes: list[NoteComparison],
) -> dict:
    
    total_ref = sum(m.notas_totais for m in metricas)
    total_hits = sum(m.hits for m in metricas)
    total_extras = sum(m.extras for m in metricas)

    denominador_geral = total_ref + total_extras
    overall_acuracia = (total_hits / denominador_geral * 100) if denominador_geral > 0 else 0.0


    desvios_timing = np.array([
        c.desvio_de_timing for c in comparacoes
        if c.status == "hit" and c.desvio_de_timing is not None
    ])

    if len(desvios_timing) > 0:
        rmse_timing = float(np.sqrt(np.mean(desvios_timing ** 2)))

        score_timing = 100 * np.exp(-((rmse_timing / 50.0) ** 2))

        if rmse_timing > 85.0:
            score_timing = 0.0

        score_timing = float(max(0, min(100, score_timing)))
    else:
        score_timing = 0.0

    overall_score = (
        overall_acuracia * 0.40 +
        score_timing * 0.60
    )

    return {
        "overall_acuracia_pct": round(overall_acuracia),
        "overall_timing_score": round(score_timing),
        "overall_score": round(overall_score),
        "total_notas_referencia": total_ref,
        "total_notas_performance": sum(m.hits + m.extras for m in metricas),
    }

def identificar_padroes_de_erro(
    metricas: list[ComponenteMetrics],
    comparacoes: list[NoteComparison],
    bpm: float = 120.0,
) -> list[ErrorPattern]:
    padroes = []

    # padrões por peça individual
    # --------------------------------------------------------------------------------
    for m in metricas:

        if m.notas_totais < 4:
            continue

        if m.tendencia_temporal in ("atrasando", "atrasando levemente"):
            padroes.append(ErrorPattern(
                descricao=f"Houve uma tendência consistente de tocar o(a) {m.componente} atrasado(a) em relação ao andamento.",
                frequencia=m.hits,
                gravidade="media" if abs(m.avg_desvio_de_timing) < 30 else "alta",
                componentes_afetados=[m.componente],
            ))
        elif m.tendencia_temporal in ("adiantando", "adiantando levemente"):
            padroes.append(ErrorPattern(
                descricao=f"Houve uma tendência consistente de de tocar o(a) {m.componente} adiantado(a) em relação ao andamento.",
                frequencia=m.hits,
                gravidade="media" if abs(m.avg_desvio_de_timing) < 30 else "alta",
                componentes_afetados=[m.componente],
            ))

        if m.std_desvio_de_timing > 30.0 and m.hits >= 4:
            padroes.append(ErrorPattern(
                descricao=f"Suas batidas no(a) {m.componente} estão oscilando no tempo.",
                frequencia=m.hits,
                gravidade="media" if m.std_desvio_de_timing < 45 else "alta",
                componentes_afetados=[m.componente],
            ))

        taxa_misses = m.misses / m.notas_totais
        if taxa_misses >= 0.20 and m.misses >= 3:
            pct_texto = f"{taxa_misses * 100:.0f}%"
            padroes.append(ErrorPattern(
                descricao=f"Muitas notas do(a) {m.componente} deixaram de ser tocadas ({m.misses} notas omitidas, cerca de {pct_texto} do esperado).",
                frequencia=m.misses,
                gravidade="pequena" if taxa_misses < 0.35 else ("media" if taxa_misses < 0.60 else "alta"),
                componentes_afetados=[m.componente],
            ))

        taxa_extras = m.extras / m.notas_totais
        if taxa_extras >= 0.20 and m.extras >= 3:
            pct_texto = f"{taxa_extras * 100:.0f}%"
            padroes.append(ErrorPattern(
                descricao=f"Foram detectados muitos toques extras no(a) {m.componente} ({m.extras} batidas a mais, equivalente a {pct_texto} do padrão esperado).",
                frequencia=m.extras,
                gravidade="pequena" if taxa_extras < 0.35 else ("media" if taxa_extras < 0.60 else "alta"),
                componentes_afetados=[m.componente],
            ))

    # padrões de coordenação entre peças
    # --------------------------------------------------------------------------------
    hits_ordenados = sorted(
        [c for c in comparacoes if c.status == "hit"],
        key=lambda c: c.referencia.tempo,
    )

    if len(hits_ordenados) >= 2:
        duracao_beat_ms = 60000.0 / bpm
        JANELA_COORDENACAO_MS = duracao_beat_ms * 0.5

        pares_desvio_seguinte = defaultdict(list)

        for i, h1 in enumerate(hits_ordenados):
            comp_Y = h1.referencia.componente
            tempo_Y = h1.referencia.tempo

            for h2 in hits_ordenados[i + 1:]:
                comp_X = h2.referencia.componente
                tempo_X = h2.referencia.tempo

                if comp_X == comp_Y:
                    continue

                dt = tempo_X - tempo_Y

                if dt <= 0:
                    continue

                if dt > JANELA_COORDENACAO_MS:
                    break

                pares_desvio_seguinte[(comp_Y, comp_X)].append(h2.desvio_de_timing)

        medias_gerais = {m.componente: m.avg_desvio_de_timing for m in metricas}

        for (comp_Y, comp_X), desvios in pares_desvio_seguinte.items():
            if len(desvios) < 2:
                continue

            desvios_np = np.array(desvios)

            mesmo_sentido = bool(np.all(desvios_np > 0) or np.all(desvios_np < 0))
            if not mesmo_sentido:
                continue

            media_desvio_X = float(np.mean(desvios_np))
            media_geral_X = medias_gerais.get(comp_X, 0.0)
            diferenca = media_desvio_X - media_geral_X

            if abs(media_desvio_X) > 18.0 and abs(diferenca) > 15.0:
                verbo = "atrasar" if media_desvio_X > 0 else "adiantar"
                padroes.append(ErrorPattern(
                    descricao=f"Você costuma {verbo} o(a) {comp_X} após tocar o(a) {comp_Y}.",
                    frequencia=len(desvios),
                    gravidade="media" if abs(media_desvio_X) < 35 else "alta",
                    componentes_afetados=[comp_Y, comp_X],
                ))

    return padroes