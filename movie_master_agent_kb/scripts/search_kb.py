"""Simple local keyword search for the movie master knowledge base."""
import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
KB_PATH = ROOT_DIR / "data" / "processed" / "movies_for_agent.jsonl"


def read_records():
    """Read processed knowledge records."""
    if not KB_PATH.exists():
        print("知识库不存在，请先运行 scripts\\build_knowledge_base.py")
        return []

    records = []
    with KB_PATH.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                records.append(json.loads(line))
    return records


def score_record(record, terms):
    """Calculate a simple keyword score."""
    text = record.get("retrieval_text", "").lower()
    title = record.get("title", "").lower()
    score = 0
    for term in terms:
        term = term.lower()
        if term in title:
            score += 8
        score += text.count(term)
    return score


def search(query, limit=8):
    """Search records by keyword."""
    terms = [term for term in query.split() if term.strip()]
    if not terms:
        return []

    results = []
    for record in read_records():
        score = score_record(record, terms)
        if score > 0:
            results.append((score, record))
    results.sort(key=lambda item: item[0], reverse=True)
    return results[:limit]


def main():
    """CLI entry."""
    query = " ".join(sys.argv[1:]).strip()
    if not query:
        print('用法：python scripts\\search_kb.py "科幻 亲情 诺兰"')
        return

    for score, record in search(query):
        facts = record["facts"]
        print(f"[{score}] 《{record['title']}》 {facts.get('year')} {facts.get('genre')} {facts.get('country')}")
        print(f"    {record['summary']}")
        print(f"    标签：{', '.join(record['tags'])}")


if __name__ == "__main__":
    main()
