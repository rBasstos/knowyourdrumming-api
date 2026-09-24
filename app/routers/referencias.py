import os
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Referencia
from app.schemas.referencias import ReferenciaResponse, ReferenciaTimelineResponse
from app.services.midi_parser import parse_midi


router = APIRouter(prefix="/referencias", tags=["Referências"])


@router.get("", response_model=list[ReferenciaResponse])
def listar_referencias(db: Session = Depends(get_db)):
    referencias = db.query(Referencia).filter(Referencia.ativo == True).all()
    return referencias


@router.get("/{referencia_id}", response_model=ReferenciaResponse)
def obter_referencia(referencia_id: int, db: Session = Depends(get_db)):
    referencia = db.query(Referencia).filter(
        Referencia.id == referencia_id, 
        Referencia.ativo == True
    ).first()

    if not referencia:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Referência com ID {referencia_id} não encontrada."
        )

    return referencia



@router.get("/{referencia_id}/timeline", response_model=ReferenciaTimelineResponse)
def obter_timeline_referencia(referencia_id: int, db: Session = Depends(get_db)):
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
    notas = parse_midi(referencia.caminho_midi)
    duracao_ms = max((n.tempo for n in notas), default=0.0)
    return ReferenciaTimelineResponse(
        id=referencia.id,
        titulo=referencia.titulo,
        bpm=referencia.bpm,
        compasso=referencia.compasso,
        duracao_ms=round(duracao_ms, 2),
        total_notas=len(notas),
        caminho_audio=referencia.caminho_audio,
        notas=notas,
    )