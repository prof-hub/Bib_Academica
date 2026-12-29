"""Artifact Exporter — converte conhecimento purificado em artifacts TURBOCODE.

Namespaces de conhecimento (Caverninha):
  - finance_knowledge
  - academic_knowledge
  - cyber_knowledge
  - geopolitics_knowledge

Regras:
  - rating = peso auxiliar, NÃO filtro eliminatório
  - bibliographic_consensus ≠ market_validated
  - artifacts são consultivos, não decisórios
"""
import json
import os
import time
from datetime import datetime


# Map categories to knowledge domains
DOMAIN_MAP = {
    "Análise Técnica": "finance_knowledge",
    "Análise Estatística": "finance_knowledge",
    "Gestão de Risco": "finance_knowledge",
    "Economia": "finance_knowledge",
    "Finanças": "finance_knowledge",
    "Comportamental": "finance_knowledge",
    "Criptomoedas": "finance_knowledge",
    "Matemática Financeira": "finance_knowledge",
    "Cybersecurity": "cyber_knowledge",
    "Metodologia": "academic_knowledge",
    "Geopolítica": "geopolitics_knowledge",
}


def consensus_to_artifacts(consensus_report, domain=None):
    """Convert consensus report to TURBOCODE-compatible artifacts.

    Args:
        consensus_report: list of consensus items from analyzer.compare_ideas()
        domain: force specific domain (otherwise auto-detect from category)

    Returns:
        list of artifact dicts ready for ArtifactStore
    """
    artifacts = []

    for item in consensus_report:
        category = item.get("category", "")
        auto_domain = DOMAIN_MAP.get(category, "academic_knowledge")

        artifact = {
            "type": "book_knowledge",
            "domain": domain or auto_domain,
            "idea": item["idea"],
            "description": item.get("description", ""),
            "category": category,
            "bibliographic_consensus": item.get("bibliographic_consensus", f"{item['count']} sources"),
            "consensus_percentage": item.get("percentage", 0),
            "market_validated": False,
            "confidence": "HIGH" if item.get("percentage", 0) >= 70 else (
                "MEDIUM" if item.get("percentage", 0) >= 40 else "LOW"),
            "sources": item.get("sources", []),
            "source_count": item.get("count", 0),
            "relevance": item.get("relevance", ""),
            "timestamp": datetime.utcnow().isoformat(),
            "usage": "consultive",  # Caverninha: nunca decisório automático
        }
        artifacts.append(artifact)

    return artifacts


def export_to_jsonl(artifacts, output_path):
    """Export artifacts as JSONL (TURBOCODE ArtifactStore format)."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        for art in artifacts:
            f.write(json.dumps(art, ensure_ascii=False) + "\n")
    return output_path


def export_to_turbocode(artifacts, turbocode_root=None):
    """Export directly to TURBOCODE artifact store.

    Writes to:
      ~/TURBOCODE/artifacts/book_knowledge/
    """
    if turbocode_root is None:
        turbocode_root = os.path.expanduser("~/TURBOCODE")

    for domain in set(a["domain"] for a in artifacts):
        domain_dir = os.path.join(turbocode_root, "artifacts", "book_knowledge", domain)
        os.makedirs(domain_dir, exist_ok=True)

        domain_artifacts = [a for a in artifacts if a["domain"] == domain]
        index_path = os.path.join(domain_dir, "index.jsonl")

        with open(index_path, "a") as f:
            for art in domain_artifacts:
                f.write(json.dumps(art, ensure_ascii=False) + "\n")

        print(f"  {domain}: {len(domain_artifacts)} artifacts → {index_path}")

    return True


def generate_summary(artifacts):
    """Generate human-readable summary of exported artifacts."""
    by_domain = {}
    by_confidence = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}

    for art in artifacts:
        domain = art.get("domain", "unknown")
        if domain not in by_domain:
            by_domain[domain] = []
        by_domain[domain].append(art)
        conf = art.get("confidence", "LOW")
        by_confidence[conf] = by_confidence.get(conf, 0) + 1

    lines = [
        f"KNOWLEDGE EXPORT SUMMARY",
        f"  Total artifacts: {len(artifacts)}",
        f"  Domains: {', '.join(by_domain.keys())}",
        f"  Confidence: HIGH={by_confidence['HIGH']} MEDIUM={by_confidence['MEDIUM']} LOW={by_confidence['LOW']}",
        "",
    ]

    for domain, arts in by_domain.items():
        lines.append(f"  [{domain}] ({len(arts)} artifacts)")
        for art in arts[:5]:
            lines.append(f"    {art['consensus_percentage']}% | {art['idea']}")
        if len(arts) > 5:
            lines.append(f"    ... +{len(arts)-5} more")

    return "\n".join(lines)
