import sys
from pathlib import Path
import mido

from app.services.midi_parser import parse_midi
from app.services.alignment import alinhar_offset, aplicar_offset_alinhado, comparar_notas
from app.services.metrics import (
    calcular_metricas_por_componente,
    calcular_scores_gerais,
    identificar_padroes_de_erro,
)
from app.config import TOLERANCIA_DE_TIMING

CAMINHO_REFERENCIA = "..\\referencias\\batida-simples\\batida-simples-ref.mid"

CAMINHO_PERFORMANCE = "..\\referencias\\batida-simples\\batida-simples-perf.mid"


def extrair_bpm(midi_path: str) -> float:
    mid = mido.MidiFile(midi_path)
    for track in mid.tracks:
        for msg in track:
            if msg.type == "set_tempo":
                return round(mido.tempo2bpm(msg.tempo), 2)
    return 120.0


def main():
    if len(sys.argv) == 3:
        midi_ref_path = sys.argv[1]
        midi_perf_path = sys.argv[2]
    else:
        midi_ref_path = CAMINHO_REFERENCIA
        midi_perf_path = CAMINHO_PERFORMANCE

    print("=" * 60)
    print("ARQUIVOS SELECIONADOS:")
    print(f"  Referência:  {midi_ref_path}")
    print(f"  Performance: {midi_perf_path}")
    print("=" * 60)

    print("\n1. PARSING DOS ARQUIVOS MIDI")
    print("-" * 60)

    bpm_ref = extrair_bpm(midi_ref_path)
    bpm_perf = extrair_bpm(midi_perf_path)
    print(f"  Referência:  BPM = {bpm_ref}")
    print(f"  Performance: BPM = {bpm_perf}")

    notas_ref = parse_midi(midi_ref_path)
    notas_perf = parse_midi(midi_perf_path)

    print(f"  Notas extraídas (Referência):  {len(notas_ref)}")
    print(f"  Notas extraídas (Performance): {len(notas_perf)}")
    print()

    print("2. SINCRONIZAÇÃO GLOBAL DE FAIXAS (OFFSET)")
    print("-" * 60)

    offset_ms = alinhar_offset(notas_ref, notas_perf)
    print(f"  Deslocamento inicial detectado: {offset_ms:+.1f} ms")
    if abs(offset_ms) > 0:
        print(f"  -> Ajustando o relógio da performance em {offset_ms:+.1f} ms...")
    notas_perf_ajustadas = aplicar_offset_alinhado(notas_perf, offset_ms)
    print()

    print(f"3. COMPARAÇÃO NOTA A NOTA (Tolerância base: {TOLERANCIA_DE_TIMING}ms)")
    print("-" * 60)

    comparacoes = comparar_notas(notas_ref, notas_perf_ajustadas, TOLERANCIA_DE_TIMING)

    metricas = calcular_metricas_por_componente(comparacoes)
    scores = calcular_scores_gerais(metricas, comparacoes)
    padroes = identificar_padroes_de_erro(metricas, comparacoes)

    print(f"  Acurácia Geral:    {scores['overall_acuracia_pct']}%")
    print(f"  Score de Timing:   {scores['overall_timing_score']} / 100")
    print(f"  SCORE FINAL GERAL: {scores['overall_score']} / 100")
    print()

    print("4. DESEMPENHO POR COMPONENTE")
    print("-" * 60)
    for m in metricas:
        print(f"\n  [{m.componente.upper()}]")
        print(f"    Notas esperadas: {m.notas_totais} | Acertos (Hits): {m.hits} | Perdidas (Misses): {m.misses} | Extras: {m.extras}")
        print(f"    Acurácia: {m.acuracia_pct}%")
        print(f"    Timing:   Média: {m.avg_desvio_de_timing:+.1f}ms | Consistência (Std): {m.std_desvio_de_timing:.1f}ms | Tendência: {m.tendencia_temporal}")
        # print(f"    Dinâmica: Média: {m.avg_desvio_de_intensidade:+.1f} | RMS: {m.rms_desvio_de_intensidade:.1f} | Tendência: {m.tendencia_da_dinamica}")

    print()
    print("5. DIAGNÓSTICO E PADRÕES DE ERRO IDENTIFICADOS")
    print("-" * 60)
    if padroes:
        for i, p in enumerate(padroes, 1):
            tag_gravidade = f"[{p.gravidade.upper()}]"
            print(f"  {tag_gravidade} Padrão {i}:")
            print(f"     {p.descricao}")
            print(f"     Ocorrências: {p.frequencia} vezes | Peças: {', '.join(p.componentes_afetados)}")
            print()
    else:
        print("  Nenhum padrão recorrente de erro detectado! Execução muito consistente.")
    print("=" * 60)


if __name__ == "__main__":
    main()