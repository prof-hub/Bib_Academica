"""Book Analyzer — usa TURBOCODE (LLM local) pra extrair ideias de livros."""
import json
import urllib.request


TURBOCODE_URL = "http://127.0.0.1:8088/v1/chat/completions"


def _ask_llm(prompt, max_tokens=2000):
    """Send prompt to TURBOCODE local LLM. Returns response text."""
    try:
        payload = json.dumps({
            "model": "local",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.3,
        }).encode()
        req = urllib.request.Request(
            TURBOCODE_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read())
            return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"LLM_ERROR: {e}"


def extract_ideas(text, title="", category=""):
    """Extract key ideas/strategies from book text using LLM."""
    prompt = f"""Você é um analista acadêmico rigoroso. Analise o seguinte texto extraído de um livro{f' chamado "{title}"' if title else ''}{f' da categoria {category}' if category else ''}.

Extraia TODAS as ideias, conceitos, estratégias e metodologias mencionadas.
Para cada ideia, forneça:
1. Nome/título da ideia
2. Descrição breve (1-2 frases)
3. Categoria (ex: Análise Técnica, Gestão de Risco, Estatística)
4. Relevância para trading/investimento (ALTA/MEDIA/BAIXA)

Responda em JSON assim:
{{"ideas": [
    {{"name": "...", "description": "...", "category": "...", "relevance": "..."}},
    ...
]}}

TEXTO DO LIVRO:
{text[:6000]}"""

    response = _ask_llm(prompt)

    # Try to parse JSON from response
    try:
        # Find JSON in response
        start = response.find('{')
        end = response.rfind('}') + 1
        if start >= 0 and end > start:
            return json.loads(response[start:end])
    except json.JSONDecodeError:
        pass

    return {"raw_response": response, "ideas": []}


def extract_themes(text, title=""):
    """Extract main themes and sub-themes from book text."""
    prompt = f"""Analise o texto do livro{f' "{title}"' if title else ''} e identifique:

1. TEMA PRINCIPAL do livro
2. SUBTEMAS (lista de 3-10)
3. ÁREA DO CONHECIMENTO (Dewey-like classification)
4. PALAVRAS-CHAVE (10-20 termos técnicos)

Responda em JSON:
{{"main_theme": "...", "sub_themes": ["..."], "knowledge_area": "...", "keywords": ["..."]}}

TEXTO:
{text[:5000]}"""

    response = _ask_llm(prompt)
    try:
        start = response.find('{')
        end = response.rfind('}') + 1
        if start >= 0 and end > start:
            return json.loads(response[start:end])
    except json.JSONDecodeError:
        pass

    return {"raw_response": response}


def compare_ideas(all_ideas):
    """Count recurring ideas across multiple books. Returns consensus report."""
    idea_counts = {}
    idea_sources = {}

    for book_title, ideas in all_ideas.items():
        for idea in ideas:
            name = idea.get("name", "").lower().strip()
            if not name:
                continue
            if name not in idea_counts:
                idea_counts[name] = 0
                idea_sources[name] = {
                    "description": idea.get("description", ""),
                    "category": idea.get("category", ""),
                    "relevance": idea.get("relevance", ""),
                    "sources": [],
                }
            idea_counts[name] += 1
            idea_sources[name]["sources"].append(book_title)

    # Sort by count (most recurring first)
    sorted_ideas = sorted(idea_counts.items(), key=lambda x: -x[1])

    consensus = []
    for name, count in sorted_ideas:
        info = idea_sources[name]
        consensus.append({
            "idea": name,
            "count": count,
            "percentage": round(count / len(all_ideas) * 100, 1) if all_ideas else 0,
            "description": info["description"],
            "category": info["category"],
            "relevance": info["relevance"],
            "sources": info["sources"],
            "bibliographic_consensus": f"{count}/{len(all_ideas)} sources",
            "market_validated": False,  # Caverninha: consenso ≠ edge real
        })

    return consensus
