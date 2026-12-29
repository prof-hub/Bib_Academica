#!/usr/bin/env python3
"""audit_books.py — CLI de auditoria de livros acadêmicos.

Comandos:
  audit --books names <pasta>    Taxonomia + organização em pastas temáticas
  audit --books themes <pasta>   Bibliotecas com temas e subtemas
  audit --books ideas <pasta>    Ideias recorrentes + contagem de consenso

Mantém rigor de referenciação científica (ISBN + OpenLibrary + taxonomia).
"""
import os
import sys
import json
import glob
import time
import shutil
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.pdf_extractor import extract_text, extract_summary
from interfaces.openlibrary import search_by_isbn, search_by_title, classify_subjects
from organizacao.analyzer import extract_ideas, extract_themes, compare_ideas

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "ARQUIVOS")
LIBRARIES_DIR = os.path.join(OUTPUT_DIR, "_BIBLIOTECAS")
TMP_DIR = os.path.join(OUTPUT_DIR, "tmp")
REPORTS_DIR = os.path.join(os.path.dirname(__file__), "reports")


def _find_pdfs(folder):
    """Find all PDFs in folder."""
    pdfs = glob.glob(os.path.join(folder, "**/*.pdf"), recursive=True)
    pdfs += glob.glob(os.path.join(folder, "**/*.PDF"), recursive=True)
    return sorted(set(pdfs))


def _save_report(name, data):
    """Save report as JSON."""
    os.makedirs(REPORTS_DIR, exist_ok=True)
    path = os.path.join(REPORTS_DIR, f"{name}.json")
    with open(path, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Report saved: {path}")
    return path


def cmd_names(folder):
    """audit --books names: Taxonomia + referenciação + organização."""
    pdfs = _find_pdfs(folder)
    if not pdfs:
        print(f"Nenhum PDF encontrado em {folder}")
        return

    print(f"Found {len(pdfs)} PDFs in {folder}")
    print("=" * 60)

    catalog = []

    for i, pdf_path in enumerate(pdfs):
        print(f"\n[{i+1}/{len(pdfs)}] {os.path.basename(pdf_path)}")

        # 1. Extract metadata from PDF
        info = extract_text(pdf_path, max_pages=5)  # Only first 5 pages for metadata
        if "error" in info:
            print(f"  ERROR: {info['error']}")
            catalog.append({"path": pdf_path, "status": "error", "error": info["error"]})
            continue

        title = info.get("title", "")
        author = info.get("author", "")
        isbn = info.get("isbn")

        print(f"  Title: {title[:80]}")
        print(f"  Author: {author}")
        print(f"  ISBN: {isbn or 'not found'}")

        # 2. Query OpenLibrary
        ol_data = None
        if isbn:
            print(f"  OpenLibrary (ISBN)...", end=" ", flush=True)
            ol_data = search_by_isbn(isbn)
            if ol_data and ol_data.get("referenced"):
                print(f"FOUND — rating: {ol_data.get('rating_average', 'N/A')}")
            else:
                print(f"not found")
            time.sleep(1)  # Rate limit

        if not ol_data or not ol_data.get("referenced"):
            if title:
                print(f"  OpenLibrary (title)...", end=" ", flush=True)
                results = search_by_title(title, author)
                if results and not results[0].get("error"):
                    ol_data = results[0]
                    ol_data["referenced"] = True
                    print(f"FOUND — {ol_data.get('title', '')[:50]}")
                else:
                    print("not found")
                time.sleep(1)

        # 3. Classify
        subjects = []
        categories = {}
        referenced = False
        if ol_data and ol_data.get("referenced"):
            referenced = True
            subjects = ol_data.get("subjects", ol_data.get("subject", []))
            if subjects:
                categories = classify_subjects(subjects)

        entry = {
            "path": pdf_path,
            "filename": os.path.basename(pdf_path),
            "title": ol_data.get("title", title) if ol_data else title,
            "author": ol_data.get("author_name", [author]) if ol_data else [author],
            "isbn": isbn,
            "referenced": referenced,
            "rating": ol_data.get("rating_average", ol_data.get("ratings_average")) if ol_data else None,
            "rating_count": ol_data.get("rating_count", ol_data.get("ratings_count")) if ol_data else None,
            "subjects": subjects[:15] if subjects else [],
            "categories": categories,
            "pages": info.get("total_pages", 0),
            "status": "cataloged",
        }
        catalog.append(entry)

        if categories:
            print(f"  Categories: {', '.join(categories.keys())}")
        if not referenced:
            print(f"  ⚠ NOT REFERENCED in OpenLibrary")

    # Summary
    print("\n" + "=" * 60)
    print(f"CATALOG SUMMARY")
    print(f"  Total PDFs: {len(pdfs)}")
    print(f"  Referenced: {sum(1 for c in catalog if c.get('referenced'))}")
    print(f"  Not referenced: {sum(1 for c in catalog if not c.get('referenced'))}")
    print(f"  Errors: {sum(1 for c in catalog if c.get('status') == 'error')}")

    # Category distribution
    all_cats = {}
    for entry in catalog:
        for cat in entry.get("categories", {}):
            all_cats[cat] = all_cats.get(cat, 0) + 1
    if all_cats:
        print(f"\n  TAXONOMY:")
        for cat, count in sorted(all_cats.items(), key=lambda x: -x[1]):
            print(f"    {cat}: {count} books")

    _save_report("catalog_names", {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "folder": folder,
        "total": len(pdfs),
        "catalog": catalog,
        "taxonomy": all_cats,
    })


def cmd_themes(folder):
    """audit --books themes: Extrai temas e subtemas via LLM."""
    pdfs = _find_pdfs(folder)
    if not pdfs:
        print(f"Nenhum PDF encontrado em {folder}")
        return

    print(f"Analyzing themes in {len(pdfs)} PDFs...")
    print("=" * 60)

    themes_data = {}

    for i, pdf_path in enumerate(pdfs):
        filename = os.path.basename(pdf_path)
        print(f"\n[{i+1}/{len(pdfs)}] {filename}")

        info = extract_summary(pdf_path, max_chars=5000)
        if "error" in info:
            print(f"  ERROR: {info['error']}")
            continue

        text = info.get("summary_text", info.get("text", ""))
        title = info.get("title", filename)

        print(f"  Analyzing with TURBOCODE...", end=" ", flush=True)
        themes = extract_themes(text, title)
        print("done")

        if themes.get("main_theme"):
            print(f"  Main theme: {themes['main_theme']}")
            print(f"  Sub-themes: {', '.join(themes.get('sub_themes', []))}")
            print(f"  Area: {themes.get('knowledge_area', '?')}")

        themes_data[filename] = {
            "title": title,
            "path": pdf_path,
            **themes,
        }

    # Aggregate themes
    print("\n" + "=" * 60)
    print("THEME LIBRARIES:")
    theme_groups = {}
    for filename, data in themes_data.items():
        main = data.get("main_theme", "Uncategorized")
        if main not in theme_groups:
            theme_groups[main] = []
        theme_groups[main].append({
            "title": data.get("title", filename),
            "sub_themes": data.get("sub_themes", []),
        })

    for theme, books in sorted(theme_groups.items(), key=lambda x: -len(x[1])):
        print(f"\n  [{theme}] ({len(books)} books)")
        for book in books:
            print(f"    - {book['title'][:60]}")

    _save_report("catalog_themes", {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "folder": folder,
        "total": len(pdfs),
        "themes": themes_data,
        "libraries": {k: len(v) for k, v in theme_groups.items()},
    })


def cmd_ideas(folder):
    """audit --books ideas: Extrai ideias recorrentes + consenso."""
    pdfs = _find_pdfs(folder)
    if not pdfs:
        print(f"Nenhum PDF encontrado em {folder}")
        return

    print(f"Extracting ideas from {len(pdfs)} PDFs...")
    print("=" * 60)

    all_ideas = {}

    for i, pdf_path in enumerate(pdfs):
        filename = os.path.basename(pdf_path)
        print(f"\n[{i+1}/{len(pdfs)}] {filename}")

        info = extract_summary(pdf_path, max_chars=6000)
        if "error" in info:
            print(f"  ERROR: {info['error']}")
            continue

        text = info.get("summary_text", info.get("text", ""))
        title = info.get("title", filename)

        print(f"  Extracting ideas with TURBOCODE...", end=" ", flush=True)
        result = extract_ideas(text, title)
        ideas = result.get("ideas", [])
        print(f"{len(ideas)} ideas found")

        for idea in ideas[:5]:  # Show top 5
            print(f"    [{idea.get('relevance', '?')}] {idea.get('name', '?')}: {idea.get('description', '')[:60]}")

        all_ideas[title] = ideas

    # Consensus analysis
    print("\n" + "=" * 60)
    print("CONSENSUS ANALYSIS")
    print(f"Books analyzed: {len(all_ideas)}")

    consensus = compare_ideas(all_ideas)

    if consensus:
        print(f"\nRECURRING IDEAS (sorted by frequency):\n")
        for item in consensus[:20]:
            bar = "█" * item["count"]
            print(f"  {item['count']}x ({item['percentage']}%) | {item['idea']}")
            print(f"       {item['description'][:80]}")
            print(f"       Category: {item['category']} | Relevance: {item['relevance']}")
            print(f"       Sources: {', '.join(item['sources'][:3])}")
            print()
    else:
        print("  No recurring ideas found (need more books)")

    _save_report("catalog_ideas", {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "folder": folder,
        "total_books": len(all_ideas),
        "total_ideas": sum(len(v) for v in all_ideas.values()),
        "books": {k: len(v) for k, v in all_ideas.items()},
        "consensus": consensus[:50],
    })


def main():
    parser = argparse.ArgumentParser(description="Audit Books — Gestão Acadêmica de Livros")
    parser.add_argument("--books", required=True, choices=["names", "themes", "ideas"],
                        help="Tipo de auditoria")
    parser.add_argument("folder", help="Pasta com PDFs para auditar")

    args = parser.parse_args()

    folder = os.path.abspath(args.folder)
    if not os.path.isdir(folder):
        print(f"Pasta não encontrada: {folder}")
        sys.exit(1)

    if args.books == "names":
        cmd_names(folder)
    elif args.books == "themes":
        cmd_themes(folder)
    elif args.books == "ideas":
        cmd_ideas(folder)


if __name__ == "__main__":
    main()
