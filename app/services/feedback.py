import os
import re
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
            por_peca = defaultdict(list)
            for c in hits:
                por_peca[c.referencia.componente].append(c.desvio_de_timing)
            
            detalhes_pecas = []
            for peca, desv_peca in por_peca.items():
                m_peca = float(np.mean(desv_peca))
                if m_peca > 20:
                    detalhes_pecas.append(f"{peca} com tendência a atrasar")
                elif m_peca < -20:
                    detalhes_pecas.append(f"{peca} com tendência a adiantar")
                else:
                    detalhes_pecas.append(f"{peca} firme e no tempo")
            
            resumo_blocos[nome_bloco] = {
                "comportamento_pecas": ", ".join(detalhes_pecas),
                "notas_omitidas": "houve notas não tocadas" if misses > 0 else "nenhuma nota omitida",
                "batidas_adicionais": "houve batidas adicionais" if extras > 0 else "nenhuma batida adicional"
            }
        else:
            resumo_blocos[nome_bloco] = {
                "comportamento_pecas": "sem dados suficientes",
                "notas_omitidas": "houve notas não tocadas" if misses > 0 else "nenhuma nota omitida",
                "batidas_adicionais": "houve batidas adicionais" if extras > 0 else "nenhuma batida adicional"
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
            "A performance apresentou boa regularidade e alinhamento rítmico. "
            "Consulte os gráficos e métricas detalhadas por componente para mais informações."
        )

    try:
        segmentos = _analisar_segmentos_temporais(comparacoes)

        # Converte segmentos em descrições qualitativas sem números
        linhas_segmentos = []
        for bloco, info in segmentos.items():
            linhas_segmentos.append(
                f"- {bloco}: {info.get('comportamento_pecas', '')}. "
                f"Notas omitidas: {info.get('notas_omitidas', '')}. "
                f"Batidas adicionais: {info.get('batidas_adicionais', '')}."
            )
        texto_segmentos = "\n".join(linhas_segmentos)

        # Prioridade de exibição:
        # 1. Padrão de coordenação entre peças (se houver)
        # 2. Caso não haja coordenação, o padrão mais frequente
        padroes_coordenacao = [
            p for p in padroes
            if len(p.componentes_afetados) > 1 or "coordenação" in p.descricao.lower()
        ]

        if padroes_coordenacao:
            padrao_selecionado = max(
                padroes_coordenacao,
                key=lambda p: (p.frequencia, 2 if p.gravidade == "alta" else 1)
            )
        elif padroes:
            padrao_selecionado = max(
                padroes,
                key=lambda p: (p.frequencia, 2 if p.gravidade == "alta" else (1 if p.gravidade == "media" else 0))
            )
        else:
            padrao_selecionado = None

        if padrao_selecionado:
            # Remove eventuais números ou porcentagens entre parênteses da descrição
            desc_limpa = re.sub(r"\s*\([^)]*\)", "", padrao_selecionado.descricao).strip()
            texto_padrao = desc_limpa
        else:
            texto_padrao = "Nenhum padrão recorrente grave detectado."

        dados_entrada = f"""
DIAGNÓSTICO DA PERFORMANCE POR ETAPAS:
{texto_segmentos}

PADRÃO PRINCIPAL A SER INTEGRADO (PRIORIDADE):
{texto_padrao}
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

ABSOLUTE PROHIBITION OF NUMERICAL DATA (NO NUMBERS):
- The generated text MUST NOT contain ANY numerical information, digits (0-9), percentages (%), milliseconds (ms), scores, or numerical counts (NEVER write '1', '2', '35 ms', '80%', 'dois toques', 'duas batidas', etc.).
- Express all evaluations in qualitative, accessible Portuguese (e.g. 'ligeiramente atrasado', 'com pouca folga', 'algumas batidas a mais', 'notas que deixaram de ser tocadas', 'ritmo firme').

PROTEÇÃO CONTRA REDUNDÂNCIA ENTRE PARÁGRAFOS (REGRA CRÍTICA):
- Os dois parágrafos DEVEM ter focos temáticos completamente diferentes. NUNCA repita no segundo parágrafo o que já foi dito no primeiro usando palavras diferentes ou sinônimos.
- Se HOUVER pontos de atenção (oscilações em alguma etapa ou padrão de erro detectado):
  * O 1º parágrafo trata EXCLUSIVAMENTE das seções firmes e peças alinhadas no tempo.
  * O 2º parágrafo trata EXCLUSIVAMENTE da etapa onde houve oscilação e do padrão integrado, sem re-elogiar as partes firmes. NUNCA repita o mesmo diagnóstico em frases consecutivas: funda o local da oscilação com o padrão em uma única frase natural.
- Se NÃO HOUVER pontos de atenção (execução com firmeza em todas as etapas, sem padrões de erro):
  * O 1º parágrafo foca no andamento e na sustentação do pulso temporal ao longo da música (início, meio e fim).
  * O 2º parágrafo NÃO DEVE repetir que o ritmo foi estável ou constante. Em vez disso, deve focar na sincronia e equilíbrio entre os membros e peças (o diálogo entre a condução no **chimbal** e a marcação no **bumbo** e **caixa**), ressaltando a coesão do conjunto.

MOST RECURRENT / PRIORITY ERROR PATTERN:
- If a pattern is provided under 'PADRÃO PRINCIPAL A SER INTEGRADO', you MUST explicitly integrate and mention this specific pattern in the second paragraph.
- Mention ONLY this pattern among any recurring issues. DO NOT mention or invent other recurring patterns.
- If it says 'Nenhum padrão recorrente grave detectado', do not mention any recurring pattern.

FORMATTING AND BOLDING RULES (CLEAN TEXT):
- Keep the text clean, elegant, and natural. AVOID BOLD SPAM.
- DO NOT bold generic phrases, transitions, or adjectives (NEVER bold things like '**ritmo firme**', '**no tempo certo**', '**início e meio**', '**reta final**').
- Use bold EXTREMELY sparingly (at most 1 or 2 times in the entire text, only for a key drum piece name like **chimbal** or **caixa**). Prefer clean, plain text.
- Separate paragraphs with clean line breaks (\\n\\n).
- STRICTLY DO NOT include any titles, headings, subject lines, labels, or greetings. Start directly with the first sentence.

CONTENT STRUCTURE (2 short paragraphs):
1. First Paragraph:
   - Highlight the steady pulse and alignment of the groove across the main sections, mentioning the specific drum pieces that anchored the tempo.

2. Second Paragraph:
   - When points of attention exist: State the section where the rhythm oscillated and seamlessly integrate the main error pattern as the cause, without redundant phrasing.
   - When NO points of attention exist: Do NOT repeat that it was steady or constant; describe the coordination, balance, and synergy among the different drum pieces (e.g. chimbal, bumbo, and caixa working together cohesively).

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
                        max_output_tokens=600,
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
            "A performance apresentou bom alinhamento temporal na maior parte da execução. "
            "Consulte o relatório detalhado por peça abaixo para acompanhar as métricas completas."
        )