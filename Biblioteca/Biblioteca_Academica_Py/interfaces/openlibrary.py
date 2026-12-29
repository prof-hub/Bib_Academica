"""OpenLibrary Interface — busca metadados, ratings, categorias via API."""
import json
import urllib.request
import urllib.parse
import time


def search_by_isbn(isbn):
    """Search OpenLibrary by ISBN. Returns metadata dict."""
    if not isbn:
        return None
    try:
        url = f"https://openlibrary.org/isbn/{isbn}.json"
        req = urllib.request.Request(url, headers={"User-Agent": "BibAcademica/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())

        # Get work info for ratings and subjects
        work_key = None
        if data.get("works"):
            work_key = data["works"][0].get("key")

        work_data = {}
        if work_key:
            work_url = f"https://openlibrary.org{work_key}.json"
            req2 = urllib.request.Request(work_url, headers={"User-Agent": "BibAcademica/1.0"})
            with urllib.request.urlopen(req2, timeout=10) as resp2:
                work_data = json.loads(resp2.read())

        # Get ratings
        ratings = {}
        if work_key:
            try:
                rate_url = f"https://openlibrary.org{work_key}/ratings.json"
                req3 = urllib.request.Request(rate_url, headers={"User-Agent": "BibAcademica/1.0"})
                with urllib.request.urlopen(req3, timeout=10) as resp3:
                    ratings = json.loads(resp3.read())
            except:
                pass

        return {
            "isbn": isbn,
            "title": data.get("title", ""),
            "authors": [a.get("key", "") for a in data.get("authors", [])],
            "publishers": data.get("publishers", []),
            "publish_date": data.get("publish_date", ""),
            "number_of_pages": data.get("number_of_pages"),
            "subjects": work_data.get("subjects", []),
            "subject_places": work_data.get("subject_places", []),
            "subject_people": work_data.get("subject_people", []),
            "description": work_data.get("description", {}).get("value", "")
                           if isinstance(work_data.get("description"), dict)
                           else work_data.get("description", ""),
            "covers": data.get("covers", []),
            "lc_classifications": data.get("lc_classifications", []),
            "dewey_decimal_class": data.get("dewey_decimal_class", []),
            "rating_average": ratings.get("summary", {}).get("average"),
            "rating_count": ratings.get("summary", {}).get("count"),
            "work_key": work_key,
            "referenced": True,
        }
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"isbn": isbn, "referenced": False, "error": "not found in OpenLibrary"}
        return {"isbn": isbn, "referenced": False, "error": str(e)}
    except Exception as e:
        return {"isbn": isbn, "referenced": False, "error": str(e)}


def search_by_title(title, author=None):
    """Search OpenLibrary by title (+author). Returns list of results."""
    try:
        query = title
        if author:
            query += f" {author}"
        params = urllib.parse.urlencode({"q": query, "limit": 5})
        url = f"https://openlibrary.org/search.json?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": "BibAcademica/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())

        results = []
        for doc in data.get("docs", [])[:5]:
            results.append({
                "title": doc.get("title", ""),
                "author_name": doc.get("author_name", []),
                "isbn": doc.get("isbn", [None])[0] if doc.get("isbn") else None,
                "first_publish_year": doc.get("first_publish_year"),
                "subject": doc.get("subject", [])[:10],
                "ratings_average": doc.get("ratings_average"),
                "ratings_count": doc.get("ratings_count"),
                "edition_count": doc.get("edition_count"),
                "key": doc.get("key"),
            })
        return results
    except Exception as e:
        return [{"error": str(e)}]


def classify_subjects(subjects):
    """Classify subjects into academic taxonomy categories."""
    # Domains separados (Caverninha: modularizar por domínio de uso)
    categories = {
        # finance_knowledge
        "Análise Técnica": ["technical analysis", "candlestick", "chart pattern",
                            "trading", "stock market", "forex"],
        "Análise Estatística": ["statistics", "probability", "regression",
                                "quantitative", "econometrics", "stochastic"],
        "Gestão de Risco": ["risk management", "portfolio", "hedging",
                            "diversification", "asset allocation"],
        "Economia": ["economics", "macroeconomics", "microeconomics",
                     "monetary", "fiscal policy", "market"],
        "Finanças": ["finance", "investment", "capital market", "derivatives",
                     "options", "futures", "bonds"],
        "Comportamental": ["behavioral", "psychology", "cognitive bias",
                           "decision making", "heuristic"],
        "Criptomoedas": ["cryptocurrency", "bitcoin", "blockchain",
                         "digital currency", "defi"],
        "Matemática Financeira": ["mathematical finance", "calculus",
                                  "differential equations", "optimization"],
        # cyber_knowledge
        "Cybersecurity": ["security", "penetration testing", "vulnerability",
                          "malware", "forensics", "encryption"],
        # academic_knowledge
        "Metodologia": ["research methodology", "scientific method",
                        "academic writing", "thesis"],
        # geopolitics_knowledge
        "Geopolítica": ["geopolitics", "international relations", "conflict",
                        "intelligence", "strategy"],
    }

    matched = {}
    subjects_lower = [s.lower() for s in subjects]

    for category, keywords in categories.items():
        score = 0
        matched_keywords = []
        for kw in keywords:
            for subj in subjects_lower:
                if kw in subj:
                    score += 1
                    matched_keywords.append(kw)
                    break
        if score > 0:
            matched[category] = {
                "score": score,
                "keywords": matched_keywords,
            }

    # Sort by score
    return dict(sorted(matched.items(), key=lambda x: -x[1]["score"]))
