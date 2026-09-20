import os
import shutil
from pathlib import Path
import mido

from app.database import SessionLocal
from app.models import Referencia
from app.services.transcription import transcrever_audio_para_midi
from app.services.midi_parser import parse_midi
from app.services.alignment import alinhar_offset, aplicar_offset_alinhado, comparar_notas
from app.services.metrics import (
    calcular_metricas_por_componente,
    calcular_scores_gerais,
    identificar_padroes_de_erro,
)
from app.config import TOLERANCIA_DE_TIMING

ID_REFERENCIA = 1

CAMINHO_AUDIO_PERFORMANCE = "../performances/batida-simples-perf.mp3"

PASTA_TEMPORARIA_SAIDA_MIDIS = "./midis_temp"


def extrair_bpm(midi_path: str) -> float:
    mid = mido.MidiFile(midi_path)
    for track in mid.tracks:
        for msg in track:
            if msg.type == "set_tempo":
                return round(mido.tempo2bpm(msg.tempo), 2)
    return 120.0


def main():
    print("TESTE COMPLETO: ÁUDIO ➔ TRANSCRIÇÃO ➔ ANÁLISE COM BANCO")

    db = SessionLocal()
    try:
        ref_banco = db.query(Referencia).filter(
            Referencia.id == ID_REFERENCIA, 
            Referencia.ativo == True
        ).first()

        if not ref_banco:
            print(f"Erro: Referência com ID {ID_REFERENCIA} não encontrada no banco de dados.")
            return

        print(f"REFERÊNCIA CARREGADA DO BANCO:")
        print(f"   ID:          {ref_banco.id}")
        print(f"   Título:      {ref_banco.titulo}")
        print(f"   BPM Oficial: {ref_banco.bpm} BPM | Compasso: {ref_banco.compasso}")
        print(f"   Dificuldade: {ref_banco.dificuldade}")
        print(f"   Arquivo MID: {ref_banco.caminho_midi}")
        print(f"   Áudio Performance: {CAMINHO_AUDIO_PERFORMANCE}")

        caminho_midi_referencia = ref_banco.caminho_midi

    finally:
        db.close()

    try:
        print("\nETAPA 1: TRANSCREVENDO ÁUDIO PARA MIDI...")
        midi_perf_path = transcrever_audio_para_midi(
            caminho_audio=CAMINHO_AUDIO_PERFORMANCE,
            pasta_saida=PASTA_TEMPORARIA_SAIDA_MIDIS,
            is_mix=False
        )
        print(f"Transcrição concluída! MIDI temporário em: {midi_perf_path}")


        print("\nETAPA 2: PARSING DOS ARQUIVOS MIDI")
        bpm_ref = extrair_bpm(caminho_midi_referencia)
        bpm_perf = extrair_bpm(midi_perf_path)
        print(f"  BPM no arquivo Ref:  {bpm_ref}")
        print(f"  BPM no arquivo Perf: {bpm_perf}")

        notas_ref = parse_midi(caminho_midi_referencia)
        notas_perf = parse_midi(midi_perf_path)
        print(f"  Notas na Referência:  {len(notas_ref)}")
        print(f"  Notas na Performance: {len(notas_perf)}")


        print("\nETAPA 3: SINCRONIZAÇÃO GLOBAL DE FAIXAS (OFFSET)")
        offset_ms = alinhar_offset(notas_ref, notas_perf)
        print(f"  Deslocamento inicial detectado: {offset_ms:+.1f} ms")
        notas_perf_ajustadas = aplicar_offset_alinhado(notas_perf, offset_ms)


        print(f"\nETAPA 4: COMPARAÇÃO NOTA A NOTA (Tolerância base: {TOLERANCIA_DE_TIMING}ms)")
        comparacoes = comparar_notas(notas_ref, notas_perf_ajustadas, TOLERANCIA_DE_TIMING)

        metricas = calcular_metricas_por_componente(comparacoes)
        scores = calcular_scores_gerais(metricas, comparacoes)
        padroes = identificar_padroes_de_erro(metricas, comparacoes)

        print(f"  Acurácia Geral:    {scores['overall_acuracia_pct']}%")
        print(f"  Score de Timing:   {scores['overall_timing_score']} / 100")
        print(f"  SCORE FINAL GERAL: {scores['overall_score']} / 100")

        print("\nETAPA 5: DESEMPENHO POR COMPONENTE")
        for m in metricas:
            print(f"\n  [{m.componente.upper()}]")
            print(f"    Esperadas: {m.notas_totais} | Hits: {m.hits} | Misses: {m.misses} | Extras: {m.extras}")
            print(f"    Acurácia: {m.acuracia_pct}%")
            print(f"    Timing:   Média: {m.avg_desvio_de_timing:+.1f}ms | Consistência (Std): {m.std_desvio_de_timing:.1f}ms | Tendência: {m.tendencia_temporal}")

        print("ETAPA 6: DIAGNÓSTICO E PADRÕES DE ERRO")
        if padroes:
            for i, p in enumerate(padroes, 1):
                print(f"  [{p.gravidade.upper()}] Padrão {i}:")
                print(f"     {p.descricao}")
                print(f"     Ocorrências: {p.frequencia} vezes | Peças: {', '.join(p.componentes_afetados)}")
                print()
        else:
            print("Nenhum padrão recorrente de erro detectado! Execução consistente.")
    finally:
        if os.path.exists(PASTA_TEMPORARIA_SAIDA_MIDIS):
            shutil.rmtree(PASTA_TEMPORARIA_SAIDA_MIDIS)


if __name__ == "__main__":
    main()