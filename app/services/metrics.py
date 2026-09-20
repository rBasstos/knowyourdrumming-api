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

        acuracia = (num_hits / total_ref * 100) if total_ref > 0 else 0.0

        if hits_list:
            desvios_timing = np.array([c.desvio_de_timing for c in hits_list])
            desvios_intensidade = np.array([c.desvio_de_intensidade for c in hits_list])

            # métricas de Timing
            avg_timing = float(np.mean(desvios_timing))
            std_timing = float(np.std(desvios_timing))

            # métricas de Dinâmica
            avg_intensidade = float(np.mean(desvios_intensidade))
            rms_intensidade = float(np.sqrt(np.mean(np.square(desvios_intensidade))))
        else:
            avg_timing = 0.0
            std_timing = 0.0
            avg_intensidade = 0.0
            rms_intensidade = 0.0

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
            tendencia_temporal = "estavel"

        if avg_intensidade > 5:
            tendencia_dinamica = "forte"
        elif avg_intensidade < -5:
            tendencia_dinamica = "fraco"
        else:
            tendencia_dinamica = "consistente"

        metricas.append(ComponenteMetrics(
            componente=componente,
            notas_totais=total_ref,
            hits=num_hits,
            misses=num_misses,
            extras=num_extras,
            acuracia_pct=round(acuracia),
            avg_desvio_de_timing=round(avg_timing),
            std_desvio_de_timing=round(std_timing),
            avg_desvio_de_intensidade=round(avg_intensidade),
            rms_desvio_de_intensidade=round(rms_intensidade),
            tendencia_temporal=tendencia_temporal,
            tendencia_da_dinamica=tendencia_dinamica,
        ))

    return metricas


def calcular_scores_gerais(
    metricas: list[ComponenteMetrics],
    comparacoes: list[NoteComparison],
) -> dict:
    
    total_ref = sum(m.notas_totais for m in metricas)
    total_hits = sum(m.hits for m in metricas)

    overall_acuracia = (total_hits / total_ref * 100) if total_ref > 0 else 0.0


    desvios_timing = np.array([
        c.desvio_de_timing for c in comparacoes
        if c.status == "hit" and c.desvio_de_timing is not None
    ])

    if len(desvios_timing) > 0:
        abs_medio = float(np.mean(np.abs(desvios_timing)))
        std_timing = float(np.std(desvios_timing))

        score_timing = 100 * np.exp(-0.01 * (abs_medio + std_timing))
        score_timing = float(max(0, min(100, score_timing)))
    else:
        score_timing = 0.0

    desvios_intens = np.array([
        c.desvio_de_intensidade for c in comparacoes
        if c.status == "hit" and c.desvio_de_intensidade is not None
    ])

    if len(desvios_intens) > 0:
        rms_geral = float(np.sqrt(np.mean(np.square(desvios_intens))))

        score_dinamica = 100 * np.exp(-0.025 * rms_geral)
        score_dinamica = float(max(0, min(100, score_dinamica)))
    else:
        rms_geral = 0.0
        score_dinamica = 0.0

    overall_score = (
        overall_acuracia * 0.70 +
        score_timing * 0.30
    )

    return {
        "overall_acuracia_pct": round(overall_acuracia),
        "overall_timing_score": round(score_timing),
        "overall_dinamica_score": round(score_dinamica),
        "overall_dinamica_rms": round(rms_geral),
        "overall_score": round(overall_score),
        "total_notas_referencia": total_ref,
        "total_notas_performance": sum(m.hits + m.extras for m in metricas),
    }

def identificar_padroes_de_erro(
    metricas: list[ComponenteMetrics],
    comparacoes: list[NoteComparison],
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
                descricao=f"Suas batidas no(a) {m.componente} estão oscilando no tempo (algumas adiantadas e outras atrasadas).",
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

    # padrões entre peças
    # --------------------------------------------------------------------------------
    hits_ordenados = sorted(
        [c for c in comparacoes if c.status == "hit"],
        key=lambda c: c.referencia.tempo,
    )

    if len(hits_ordenados) >= 2:
        from collections import defaultdict
        pares = defaultdict(list)

        for i in range(1, len(hits_ordenados)):
            comp_anterior = hits_ordenados[i - 1].referencia.componente
            comp_atual = hits_ordenados[i].referencia.componente
            desvio = hits_ordenados[i].desvio_de_timing

            if comp_anterior != comp_atual:
                pares[(comp_anterior, comp_atual)].append(desvio)

        medias_gerais = {m.componente: m.avg_desvio_de_timing for m in metricas}

        for (comp_anterior, comp_atual), desvios in pares.items():
            if len(desvios) < 3:
                continue

            desvios_np = np.array(desvios)
            media_par = float(np.mean(desvios_np))
            media_geral = medias_gerais.get(comp_atual, 0.0)
            diferenca = media_par - media_geral

            if abs(diferenca) > 15.0:
                verbo = "atrasar" if diferenca > 0 else "adiantar"
                padroes.append(ErrorPattern(
                    descricao=f"Dificuldade de coordenação: você costuma {verbo} o(a) {comp_atual} logo após tocar o(a) {comp_anterior}.",
                    frequencia=len(desvios),
                    gravidade="media" if abs(diferenca) < 25 else "alta",
                    componentes_afetados=[comp_anterior, comp_atual],
                ))

    return padroes