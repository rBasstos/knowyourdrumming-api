from pydantic import BaseModel

class NoteEvent(BaseModel):
    componente: str 
    tempo: float #ms
    intensidade: int #(0-127)

class NoteComparison(BaseModel):
    referencia: NoteEvent | None
    performance: NoteEvent | None
    desvio_de_timing: float | None
    desvio_de_intensidade: float | None
    status: str # "hit", "missed", "extra"

class ComponenteMetrics(BaseModel):
    componente: str
    notas_totais: int
    hits: int
    misses: int
    extras: int
    acuracia_pct: float
    avg_desvio_de_timing: float #ms
    std_desvio_de_timing: float #ms (Consistência)
    avg_desvio_de_intensidade: float 
    rms_desvio_de_intensidade: float
    tendencia_temporal: str # "levemente adiantando", "levemente atrasando", "estavel"
    tendencia_da_dinamica: str #"forte", "fraco", "consistente"

class ErrorPattern(BaseModel):
    descricao: str
    frequencia: int
    gravidade: str  # "pequena", "media", "alta"
    componentes_afetados: list[str]

class AnaliseResponse(BaseModel):
    overall_acuracia_pct: float #(%)
    overall_timing_score: float #(0-100)
    overall_dinamica_score: float #(0-100)
    overall_dinamica_rms: float
    overall_score: float
    total_notas_referencia: int
    total_notas_performance: int
    metricas_por_componente: list[ComponenteMetrics]
    padroes_de_erro: list[ErrorPattern]
    comparacoes_notas: list[NoteComparison]
    feedback: str

