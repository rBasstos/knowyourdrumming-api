from pydantic import BaseModel, ConfigDict


class ReferenciaResponse(BaseModel):
    id: int
    titulo: str
    bpm: float
    compasso: str
    dificuldade: str

    model_config = ConfigDict(from_attributes=True)