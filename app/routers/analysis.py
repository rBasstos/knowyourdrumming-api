import os
import shutil
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.config import TOLERANCIA_DE_TIMING
from app.database import get_db
from app.models import Referencia
from app.schemas.responses import AnaliseResponse
from app.services.alignment import alinhar_offset, aplicar_offset_alinhado, comparar_notas
from app.services.metrics import (
    calcular_metricas_por_componente,
    calcular_scores_gerais,
    identificar_padroes_de_erro,
)
from app.services.midi_parser import parse_midi
from app.services.transcription import transcrever_audio_para_midi
from app.services.feedback import gerar_feedback_llm

router = APIRouter(prefix="/analise", tags=["Análise de Performance"])


def _executar_pipeline_comparacao(
    caminho_midi_ref: str, 
    caminho_midi_perf: str,
    bpm: float = 120.0,
) -> AnaliseResponse:
    notas_ref = parse_midi(caminho_midi_ref)
    notas_perf = parse_midi(caminho_midi_perf)

    offset_ms = alinhar_offset(notas_ref, notas_perf)
    notas_perf_ajustadas = aplicar_offset_alinhado(notas_perf, offset_ms)

    comparacoes = comparar_notas(notas_ref, notas_perf_ajustadas, TOLERANCIA_DE_TIMING)

    metricas = calcular_metricas_por_componente(comparacoes)
    scores = calcular_scores_gerais(metricas, comparacoes)
    padroes = identificar_padroes_de_erro(metricas, comparacoes, bpm=bpm)

    feedback_texto = gerar_feedback_llm(scores, metricas, padroes, comparacoes)

    return AnaliseResponse(
        overall_acuracia_pct=scores["overall_acuracia_pct"],
        overall_timing_score=scores["overall_timing_score"],
        overall_score=scores["overall_score"],
        offset_ms=round(offset_ms, 2),
        total_notas_referencia=scores["total_notas_referencia"],
        total_notas_performance=scores["total_notas_performance"],
        metricas_por_componente=metricas,
        padroes_de_erro=padroes,
        comparacoes_notas=comparacoes,
        feedback=feedback_texto,
    )


@router.post("", response_model=AnaliseResponse)
def analisar_performance_audio(
    referencia_id: int = Form(...),
    arquivo_audio: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    referencia = db.query(Referencia).filter(
        Referencia.id == referencia_id,
        Referencia.ativo == True
    ).first()

    if not referencia:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Referência com ID {referencia_id} não encontrada."
        )

    if not os.path.exists(referencia.caminho_midi):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Arquivo MIDI da referência não encontrado no servidor: {referencia.caminho_midi}"
        )

    extensao = Path(arquivo_audio.filename or "audio").suffix or ".wav"
    
    with tempfile.NamedTemporaryFile(suffix=extensao, delete=False) as temp_audio:
        shutil.copyfileobj(arquivo_audio.file, temp_audio)
        caminho_audio_temp = temp_audio.name

    pasta_temp_midi = f"./temp_midi_{uuid.uuid4().hex[:8]}"

    try:
        midi_gerado_path = transcrever_audio_para_midi(
            caminho_audio=caminho_audio_temp,
            pasta_saida=pasta_temp_midi,
            is_mix=False
        )

        resultado = _executar_pipeline_comparacao(
            caminho_midi_ref=referencia.caminho_midi,
            caminho_midi_perf=midi_gerado_path,
            bpm=referencia.bpm,
        )
        return resultado

    finally:
        if os.path.exists(caminho_audio_temp):
            os.remove(caminho_audio_temp)
        if os.path.exists(pasta_temp_midi):
            shutil.rmtree(pasta_temp_midi, ignore_errors=True)