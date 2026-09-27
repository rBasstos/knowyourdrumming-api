import os
import numpy as np
from collections import defaultdict
from google import genai
from google.genai import types

from app.schemas.responses import NoteComparison, ComponenteMetrics, ErrorPattern


def _analisar_segmentos_temporais(comparacoes: list[NoteComparison]) -> dict: 
    hits_e_misses = [c for c in comparacoes if c.status in ("hit", "missed")]
    if not hits_e_misses:
        return {}

    tempo_max = max(
        (c.referencia.tempo for c in hits_e_misses if c.referencia), 
        default=0.0
    )
    if tempo_max == 0:
        return {}

    t1 = tempo_max / 3.0
    t2 = (tempo_max / 3.0) * 2.0

    blocos = {
        "Início (primeiro terço)": [],
        "Meio (desenvolvimento)": [],
        "Final (último terço)": []
    }

    for c in comparacoes:
        t = (c.referencia.tempo if c.referencia else c.performance.tempo)
        if t <= t1:
            blocos["Início (primeiro terço)"].append(c)
        elif t <= t2:
            blocos["Meio (desenvolvimento)"].append(c)
        else:
            blocos["Final (último terço)"].append(c)

    resumo_blocos = {}
    for nome_bloco, lista in blocos.items():
        hits = [c for c in lista if c.status == "hit" and c.desvio_de_timing is not None]
        misses = len([c for c in lista if c.status == "missed"])
        extras = len([c for c in lista if c.status == "extra"])

        if hits:
            desvios = [c.desvio_de_timing for c in hits]
            media_timing = float(np.mean(desvios))
            
            por_peca = defaultdict(list)
            for c in hits:
                por_peca[c.referencia.componente].append(c.desvio_de_timing)
            
            detalhes_pecas = []
            for peca, desv_peca in por_peca.items():
                m_peca = float(np.mean(desv_peca))
                if m_peca > 20:
                    detalhes_pecas.append(f"{peca} atrasando ({m_peca:+.0f}ms)")
                elif m_peca < -20:
                    detalhes_pecas.append(f"{peca} adiantando ({m_peca:+.0f}ms)")
                else:
                    detalhes_pecas.append(f"{peca} estável")
            
            resumo_blocos[nome_bloco] = {
                "media_geral_timing_ms": round(media_timing),
                "tendencia_pecas": ", ".join(detalhes_pecas),
                "notas_perdidas": misses,
                "notas_extras": extras
            }
        else:
            resumo_blocos[nome_bloco] = {
                "status": "sem dados suficientes",
                "notas_perdidas": misses,
                "notas_extras": extras
            }

    return resumo_blocos


def gerar_feedback_llm(
    scores: dict,
    metricas: list[ComponenteMetrics],
    padroes: list[ErrorPattern],
    comparacoes: list[NoteComparison]
) -> str:
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return (
            f"Performance concluída com {scores['overall_acuracia_pct']}% de acurácia "
            f"e pontuação de timing de {scores['overall_timing_score']}/100. "
            "Consulte as métricas detalhadas por componente."
        )

    try:
        segmentos = _analisar_segmentos_temporais(comparacoes)

        dados_entrada = f"""
RELATÓRIO DE DESEMPENHO DA BATERIA:
- Acurácia Geral: {scores['overall_acuracia_pct']}%
- Pontuação de Timing: {scores['overall_timing_score']}/100
- Pontuação Final Consolidada: {scores['overall_score']}/100

COMPORTAMENTO POR ETAPA DA PERFORMANCE:
{segmentos}

PADRÕES DE ERRO DETECTADOS:
{[p.descricao for p in padroes] if padroes else "Nenhum padrão recorrente grave detectado."}
"""

        prompt_sistema = """
You are an objective, encouraging, and clear evaluator for drum performances in a music learning app.
Your task is to write an accessible, straightforward performance diagnosis based strictly on the provided data.

TARGET AUDIENCE AND TONE:
- Audience: Beginner and intermediate drum students (laypeople).
- Tone: Clear, accessible, and respectful, but serious and professional.
- NO academic jargon (STRICTLY AVOID terms like 'grade métrica', 'defasagem positiva', 'alinhamento ao pulso', 'métrica rigorosa', or 'drag/rush').
- NO informal slang. Write in plain, everyday language that any person can easily understand.

STRICTLY FORBIDDEN WORDS (NEVER USE):
- DO NOT use any words related to perfection: 'perfeito', 'perfeição', 'perfeitamente', 'impecável'.
- DO NOT use any words related to errors or faults: 'erro', 'erros', 'errou', 'falha', 'falhas', 'falhou', 'ruim', 'defeito'.
- Always use factual, neutral, and descriptive language instead.

FORMATTING AND BOLDING RULES (CLEAN TEXT):
- Keep the text clean, elegant, and natural. AVOID BOLD SPAM.
- DO NOT bold generic phrases, transitions, or adjectives (NEVER bold things like '**ritmo firme**', '**no tempo certo**', '**início e meio**', '**reta final**').
- Use bold EXTREMELY sparingly (at most 1 or 2 times in the entire text, only for a critical number like **35 ms** or a key piece name like **chimbal**). Prefer clean, plain text.
- Separate paragraphs with clean line breaks (\\n\\n).
- STRICTLY DO NOT include any titles, headings, subject lines, labels, or greetings. Start directly with the first sentence.

ACCESSIBLE VOCABULARY GUIDELINES:
- Instead of 'estabilidade temporal / alinhamento métrico': use terms like 'ritmo firme', 'no tempo certo', 'batidas regulares'.
- Instead of 'defasagem / flutuação métrica': use 'batidas atrasadas' or 'batidas adiantadas' in relation to the metronome/tempo.
- Instead of 'notas não computadas': use 'notas que deixaram de ser tocadas'.
- Instead of 'toques adicionais': use 'batidas a mais'.

CONTENT STRUCTURE (2 short paragraphs):
1. First Paragraph (Positive Highlights):
   - Highlight the parts of the song where the rhythm was steady and well-aligned.
   - Mention the specific drum pieces that stayed firm and on time.

2. Second Paragraph (Points of Attention and Location in Time):
   - State clearly where the rhythm oscillated (in the beginning, middle, or final part of the performance).
   - Identify which specific drum piece was rushing or dragging (and by how many milliseconds), and mention any extra hits or missing notes if relevant.

STRICT RESTRICTIONS:
- STRICTLY DO NOT include study tips, practice drills, metronome exercises, or pedagogical advice.
- Confine feedback strictly to describing the observed performance.
- Language: Write the final response in natural, clear Brazilian Portuguese (pt-BR).
"""
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=12000,
            )
        )

        modelos_disponiveis = [
            "gemini-flash-lite-latest",
            "gemini-3.5-flash-lite",
        ]
        resposta = None

        for modelo in modelos_disponiveis:
            try:
                resposta = client.models.generate_content(
                    model=modelo,
                    contents=dados_entrada,
                    config=types.GenerateContentConfig(
                        system_instruction=prompt_sistema,
                        temperature=0.1,
                        max_output_tokens=1000,
                    ),
                )
                if resposta and resposta.text:
                    texto = resposta.text.strip()
                    linhas = texto.splitlines()
                    if linhas and (linhas[0].startswith("#") or (linhas[0].startswith("**") and linhas[0].endswith("**"))):
                        texto = "\n".join(linhas[1:]).strip()
                    return texto
            except Exception as e_modelo:
                print(f"⚠️ Modelo {modelo} com instabilidade ({e_modelo}). Tentando alternativo...")
                continue

        raise RuntimeError("Todos os modelos de IA retornaram indisponibilidade temporária.")

    except Exception as e:
        print(f"Erro ao gerar feedback com Gemini: {e}")
        return (
            f"A performance atingiu {scores['overall_acuracia_pct']}% de acurácia "
            f"com pontuação de timing de {scores['overall_timing_score']}/100. "
            f"Consulte o relatório detalhado por peça abaixo."
        )