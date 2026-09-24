from pydantic import BaseModel, ConfigDict
from app.schemas.responses import NoteEvent



class ReferenciaResponse(BaseModel):
    id: int
    titulo: str
    bpm: float
    compasso: str
    dificuldade: str

    model_config = ConfigDict(from_attributes=True)

class ReferenciaTimelineResponse(BaseModel):
    id: int
    titulo: str
    bpm: float
    compasso: str
    duracao_ms: float
    total_notas: int
    caminho_audio: str | None = None
    notas: list[NoteEvent]
    model_config = ConfigDict(from_attributes=True)