from collections import defaultdict
import numpy as np
from scipy.signal import correlate

from app.config import TOLERANCIA_DE_TIMING
from app.schemas.responses import NoteEvent, NoteComparison


PESOS_COMPONENTES = {
    "bumbo": 2.0,
    "caixa": 2.0,
    "prato": 1.5,
    "tom": 1.5,
    "chimbal": 1.0,
}


def _notas_para_sinal(notas: list[NoteEvent], duracao_ms: float, resolucao_ms: float = 10.0) -> np.ndarray:  
    num_bins = int(duracao_ms / resolucao_ms) + 1
    sinal = np.zeros(num_bins)

    for nota in notas:
        idx = int(round(nota.tempo / resolucao_ms))
        if 0 <= idx < num_bins:
            sinal[idx] += PESOS_COMPONENTES.get(nota.componente, 1.0)

    kernel = np.hanning(7) 
    sinal_suavizado = np.convolve(sinal, kernel, mode="same")

    return sinal_suavizado


def _contar_hits_rapido(
    referencia: list[NoteEvent],
    performance: list[NoteEvent],
    tolerancia_ms: float,
) -> int:
    """Contagem rápida de hits para validação de offsets candidatos."""
    refs_usadas = set()
    perfs_usadas = set()
    hits = 0

    candidatos = []
    for i, nr in enumerate(referencia):
        for j, np_ in enumerate(performance):
            if np_.componente != nr.componente:
                continue
            desvio = abs(np_.tempo - nr.tempo)
            if desvio <= tolerancia_ms:
                candidatos.append((desvio, i, j))

    candidatos.sort()

    for desvio, i, j in candidatos:
        if i not in refs_usadas and j not in perfs_usadas:
            refs_usadas.add(i)
            perfs_usadas.add(j)
            hits += 1

    return hits


def _encontrar_picos(correlacao: np.ndarray, n_picos: int, dist_minima: int) -> list[int]:
    """Encontra os N maiores picos da correlação, respeitando distância mínima entre eles."""
    picos = []
    corr_trabalho = correlacao.copy()

    for _ in range(n_picos):
        idx = int(np.argmax(corr_trabalho))
        if corr_trabalho[idx] <= 0:
            break
        picos.append(idx)

        inicio = max(0, idx - dist_minima)
        fim = min(len(corr_trabalho), idx + dist_minima + 1)
        corr_trabalho[inicio:fim] = 0

    return picos


def alinhar_offset(
    referencia: list,
    performance: list,
    resolucao_ms: float = 10.0,
    n_candidatos: int = 10,
    tolerancia_validacao_ms: float = TOLERANCIA_DE_TIMING,
) -> float:
    if not referencia or not performance:
        return 0.0

    max_tempo_ref = max(n.tempo for n in referencia)
    max_tempo_perf = max(n.tempo for n in performance)
    duracao_total = max(max_tempo_ref, max_tempo_perf)

    sinal_ref = _notas_para_sinal(referencia, duracao_total, resolucao_ms)
    sinal_perf = _notas_para_sinal(performance, duracao_total, resolucao_ms)

    correlacao = correlate(sinal_perf, sinal_ref, mode="full", method="fft")
    centro = len(sinal_ref) - 1

    # Encontrar os N melhores picos (distância mínima de 100ms entre picos)
    dist_minima_bins = max(1, int(100.0 / resolucao_ms))
    picos = _encontrar_picos(correlacao, n_candidatos, dist_minima_bins)

    if not picos:
        return 0.0

    # Se só tiver 1 pico, usar direto (sem custo extra de validação)
    if len(picos) == 1:
        offset_bins = picos[0] - centro
        return offset_bins * resolucao_ms

    # Validar cada candidato contando hits reais
    melhor_offset_ms = 0.0
    melhor_hits = -1

    for pico_idx in picos:
        offset_bins = pico_idx - centro
        offset_ms = offset_bins * resolucao_ms

        notas_ajustadas = [
            NoteEvent(componente=n.componente, tempo=round(n.tempo - offset_ms, 2))
            for n in performance
        ]

        hits = _contar_hits_rapido(referencia, notas_ajustadas, tolerancia_validacao_ms)

        if hits > melhor_hits:
            melhor_hits = hits
            melhor_offset_ms = offset_ms

    return melhor_offset_ms


def _calcular_ioi_por_nota(referencia: list[NoteEvent]) -> dict[int, float]:
    por_componente = defaultdict(list)
    for i, nota in enumerate(referencia):
        por_componente[nota.componente].append(i)

    ioi_map = {}

    for comp, indices in por_componente.items():
        for pos, idx in enumerate(indices):
            if pos < len(indices) - 1:
                proximo_idx = indices[pos + 1]
                ioi = referencia[proximo_idx].tempo - referencia[idx].tempo
                ioi_map[idx] = ioi
            elif pos > 0:
                anterior_idx = indices[pos - 1]
                ioi_map[idx] = ioi_map.get(anterior_idx, float("inf"))
            else:
                ioi_map[idx] = float("inf")

    return ioi_map


def _tolerancia_dinamica(
    ioi_ms: float,
    fracao: float = 0.25,
    teto_ms: float = TOLERANCIA_DE_TIMING,
    piso_ms: float = 30.0
) -> float:
    return min(teto_ms, max(piso_ms, ioi_ms * fracao))


def aplicar_offset_alinhado(notas: list, offset_ms: float) -> list:
    return [
        NoteEvent(
            componente=nota.componente,
            tempo=round(nota.tempo - offset_ms, 2),
        )
        for nota in notas
    ]


def comparar_notas(
    referencia: list[NoteEvent],
    performance: list[NoteEvent],
    tolerancia_ms: float = TOLERANCIA_DE_TIMING,
) -> list[NoteComparison]:

    ioi_map = _calcular_ioi_por_nota(referencia)

    candidatos = []

    for idx_ref, nota_ref in enumerate(referencia):
        ioi = ioi_map.get(idx_ref, float("inf"))
        tolerancia = _tolerancia_dinamica(ioi, teto_ms=tolerancia_ms)

        for idx_perf, nota_perf in enumerate(performance):
            if nota_perf.componente != nota_ref.componente:
                continue

            desvio = nota_perf.tempo - nota_ref.tempo

            if abs(desvio) <= tolerancia:
                candidatos.append((abs(desvio), desvio, idx_ref, idx_perf))

    candidatos.sort(key=lambda c: c[0])

    refs_usadas = set()
    perfs_usadas = set()
    comparacoes = []

    for abs_desvio, desvio, idx_ref, idx_perf in candidatos:
        if idx_ref in refs_usadas or idx_perf in perfs_usadas:
            continue

        refs_usadas.add(idx_ref)
        perfs_usadas.add(idx_perf)

        comparacoes.append(NoteComparison(
            referencia=referencia[idx_ref],
            performance=performance[idx_perf],
            desvio_de_timing=round(desvio, 2),
            status="hit",
        ))


    FRACAO_IOI_RECONCILIACAO = 0.4 
    TETO_RECONCILIACAO_MS = 150.0

    hits_por_componente = defaultdict(list)
    for comp in comparacoes:
        if comp.status == "hit":
            hits_por_componente[comp.referencia.componente].append(comp.referencia.tempo)

    candidatos_reconciliacao = []

    for idx_ref in range(len(referencia)):
        if idx_ref in refs_usadas:
            continue

        nota_ref = referencia[idx_ref]
        ioi = ioi_map.get(idx_ref, float("inf"))

        tol_reconciliacao = min(TETO_RECONCILIACAO_MS, ioi * FRACAO_IOI_RECONCILIACAO)

        for idx_perf in range(len(performance)):
            if idx_perf in perfs_usadas:
                continue

            nota_perf = performance[idx_perf]

            if nota_perf.componente != nota_ref.componente:
                continue

            desvio = nota_perf.tempo - nota_ref.tempo

            if abs(desvio) <= tol_reconciliacao:
                candidatos_reconciliacao.append((abs(desvio), desvio, idx_ref, idx_perf))

    candidatos_reconciliacao.sort(key=lambda c: c[0])

    for abs_desvio, desvio, idx_ref, idx_perf in candidatos_reconciliacao:
        if idx_ref in refs_usadas or idx_perf in perfs_usadas:
            continue

        nota_ref = referencia[idx_ref]
        nota_perf = performance[idx_perf]

        t_min = min(nota_ref.tempo, nota_perf.tempo)
        t_max = max(nota_ref.tempo, nota_perf.tempo)

        tem_hit_no_meio = any(
            t_min < t_hit < t_max
            for t_hit in hits_por_componente.get(nota_ref.componente, [])
        )

        if tem_hit_no_meio:
            continue

        refs_usadas.add(idx_ref)
        perfs_usadas.add(idx_perf)

        comparacoes.append(NoteComparison(
            referencia=nota_ref,
            performance=nota_perf,
            desvio_de_timing=round(desvio, 2),
            status="hit",
        ))


    for idx_ref, nota_ref in enumerate(referencia):
        if idx_ref not in refs_usadas:
            comparacoes.append(NoteComparison(
                referencia=nota_ref,
                performance=None,
                desvio_de_timing=None,
                status="missed",
            ))


    for idx_perf, nota_perf in enumerate(performance):
        if idx_perf not in perfs_usadas:
            comparacoes.append(NoteComparison(
                referencia=None,
                performance=nota_perf,
                desvio_de_timing=None,
                status="extra",
            ))

    comparacoes.sort(
        key=lambda c: (c.referencia or c.performance).tempo
    )

    return comparacoes