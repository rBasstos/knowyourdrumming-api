from pydantic import BaseModel

class NoteEvent(BaseModel):
    componente: str 
    tempo: float

class NoteComparison(BaseModel):
    referencia: NoteEvent | None
    performance: NoteEvent | None
    desvio_de_timing: float | None
    status: str

class ComponenteMetrics(BaseModel):
    componente: str
    notas_totais: int
    hits: int
    misses: int
    extras: int
    acuracia_pct: float
    avg_desvio_de_timing: float
    std_desvio_de_timing: float 
    tendencia_temporal: str

class ErrorPattern(BaseModel):
    descricao: str
    frequencia: int
    gravidade: str
    componentes_afetados: list[str]

class AnaliseResponse(BaseModel):
    overall_acuracia_pct: float 
    overall_timing_score: float 
    overall_score: float
    offset_ms: float                             
    total_notas_referencia: int
    total_notas_performance: int
    metricas_por_componente: list[ComponenteMetrics]
    padroes_de_erro: list[ErrorPattern]
    comparacoes_notas: list[NoteComparison]
    feedback: str

