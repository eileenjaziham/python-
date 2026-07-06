"""RAG retrieval module for the 姜文 AI movie assistant.

Lightweight pure-Python keyword + TF-IDF style scoring.
No external ML dependencies required.

NOTE: All helper functions are fully defensive - they accept any input type
(dict / list / str / int / float / None / bool) and never raise on bad data.
"""

import json
import math
import re
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
KB_DIR = BASE_DIR.parent.parent / "movie_master_agent_kb" / "data"
KB_FILE = KB_DIR / "processed" / "movies_for_agent.jsonl"


STOPWORDS_EN = {
    "the", "a", "an", "is", "are", "was", "were", "of", "to", "in",
    "on", "and", "or", "for", "with", "that", "this", "it", "by",
    "as", "be", "has", "have", "had", "do", "does", "did",
    "not", "but", "from", "about", "you", "i", "we", "he", "she",
    "they", "his", "her", "their", "will", "would", "can",
    "could", "should", "shall", "may", "might", "must", "at",
    "movie", "film", "story", "plot", "character", "characters",
}

STOPWORDS_ZH = {
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人",
    "都", "一", "一个", "上", "也", "很", "到", "说", "要", "去",
    "你", "会", "着", "没有", "看", "好", "自己", "这", "那", "与",
    "他", "她", "它", "们", "把", "被", "让", "给", "为", "以",
    "而", "及", "于", "或", "但", "并", "还", "却", "只", "更",
    "如果", "因为", "所以", "虽然", "但是", "吗", "呢", "啊", "吧",
    "电影", "影片", "故事", "剧情", "片",
}

STOPWORDS = STOPWORDS_EN | STOPWORDS_ZH


# ---------------------------------------------------------------------------
# Defensive type-normalisation helpers
# ---------------------------------------------------------------------------

def safe_str(value) -> str:
    """Convert anything to a safe string. Never raises."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return ""
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        # Prefer well-known text keys, otherwise compact key-value dump.
        for key in ("zh", "en", "text", "summary", "content", "title"):
            sub = value.get(key)
            s = safe_str(sub)
            if s:
                return s
        parts = []
        for k, v in value.items():
            sv = safe_str(v)
            if sv:
                parts.append(f"{k}: {sv}")
        return "; ".join(parts)
    if isinstance(value, (list, tuple, set)):
        parts = [safe_str(item) for item in value]
        return "; ".join(p for p in parts if p)
    # Fallback - anything else
    try:
        return str(value)
    except Exception:
        return ""


def safe_list(value) -> list:
    """Normalise any value into a flat list of strings. Never raises."""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        result = []
        for item in value:
            s = safe_str(item)
            if s:
                result.append(s)
        return result
    if isinstance(value, dict):
        # Emit "key: value" rows for KB fields that used to be stored as
        # dicts (e.g. the facts field in movies_for_agent.jsonl).
        result = []
        for k, v in value.items():
            s = safe_str(v)
            if s:
                result.append(f"{k}: {s}")
        return result
    # Scalar / other: wrap into a single-item list if non-empty.
    s = safe_str(value)
    return [s] if s else []


def safe_slice(value, limit: int) -> list:
    """Take up to `limit` string items from any value. Never raises."""
    items = safe_list(value)
    if not items:
        return []
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 5
    if limit < 0:
        limit = 0
    return items[:limit]


def safe_substr(value, limit: int) -> str:
    """Take up to `limit` characters from any value as a string. Never raises."""
    s = safe_str(value)
    if not s:
        return ""
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 500
    if limit < 0:
        limit = 0
    return s[:limit]


# ---------------------------------------------------------------------------
# Tokenisation
# ---------------------------------------------------------------------------

def tokenize(text) -> list:
    text = safe_str(text).lower().strip()
    if not text:
        return []
    tokens = []
    parts = re.findall(r"[a-z]+(?:'[a-z]+)?|[\u4e00-\u9fff]", text)
    for p in parts:
        if p in STOPWORDS:
            continue
        if len(p) == 1 and p.isascii():
            continue
        tokens.append(p)
    return tokens


def bigrams(tokens: list) -> list:
    if not tokens or len(tokens) < 2:
        return []
    return [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]


# ---------------------------------------------------------------------------
# MovieRAG
# ---------------------------------------------------------------------------

class MovieRAG:
    VERSION = "rag-v2-safe-2026-06-11"

    def __init__(self, kb_path=KB_FILE, top_k: int = 5):
        self.kb_path = Path(kb_path)
        self.top_k = int(top_k) if top_k and top_k > 0 else 5
        self.records = []
        self.doc_tokens = []
        self.doc_bigrams = []
        self.titles = []
        self.idf = {}
        self.bigram_idf = {}
        self.doc_lengths = []
        print(f"[RAG] version: {self.VERSION}")
        self._load()
        self._build_index()

    # -- loading ---------------------------------------------------------------
    def _record_text(self, record) -> str:
        """Extract indexable text from a record regardless of field types."""
        if not isinstance(record, dict):
            return ""
        parts = []
        # Title
        parts.append(safe_str(record.get("title", "")))
        # Summary - can be str or dict
        parts.append(safe_str(record.get("summary", "")))
        # Facts - can be list or dict
        for item in safe_list(record.get("facts", [])):
            parts.append(item)
        # Tags - list[str]
        for item in safe_list(record.get("tags", [])):
            parts.append(item)
        # retrieval_text - str
        parts.append(safe_str(record.get("retrieval_text", "")))
        # comment_keywords - list[str]
        for item in safe_list(record.get("comment_keywords", [])):
            parts.append(item)
        # analysis_points - list[str]
        for item in safe_list(record.get("analysis_points", [])):
            parts.append(item)
        return " ".join(p for p in parts if p)

    def _load(self):
        if not self.kb_path.exists():
            print(f"[RAG] 知识库文件不存在: {self.kb_path}")
            return

        count = 0
        with open(self.kb_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                    if not isinstance(record, dict):
                        continue
                except (json.JSONDecodeError, ValueError):
                    continue
                self.records.append(record)
                self.titles.append(safe_str(record.get("title", "")))
                count += 1

        for record in self.records:
            full_text = self._record_text(record)
            toks = tokenize(full_text)
            self.doc_tokens.append(set(toks))
            self.doc_bigrams.append(set(bigrams(toks)))

        print(f"[RAG] 已加载 {count} 条知识库记录")

    # -- index building --------------------------------------------------------
    def _build_index(self):
        if not self.doc_tokens:
            return

        print("[RAG] 正在构建检索索引...")
        n_docs = len(self.doc_tokens)

        token_df = {}
        for toks in self.doc_tokens:
            for t in toks:
                token_df[t] = token_df.get(t, 0) + 1

        bigram_df = {}
        for bgs in self.doc_bigrams:
            for b in bgs:
                bigram_df[b] = bigram_df.get(b, 0) + 1

        self.idf = {
            t: math.log((n_docs + 1) / (df + 1)) + 1 for t, df in token_df.items()
        }
        self.bigram_idf = {
            b: math.log((n_docs + 1) / (df + 1)) + 1 for b, df in bigram_df.items()
        }

        for toks in self.doc_tokens:
            tf = Counter(toks)
            mag = 0.0
            for token, freq in tf.items():
                tf_idf = (1 + math.log(freq + 1)) * self.idf.get(token, 0)
                mag += tf_idf * tf_idf
            self.doc_lengths.append(math.sqrt(mag) or 1.0)

        print(
            f"[RAG] 索引构建完成，唯一词元: {len(self.idf)}, "
            f"双词: {len(self.bigram_idf)}"
        )

    # -- search ---------------------------------------------------------------
    def search(self, query, top_k=None):
        """Return top-k matching records with normalised fields."""
        if not self.doc_tokens:
            return []

        query_str = safe_str(query)
        if not query_str:
            return []

        requested_k = int(top_k) if top_k and top_k > 0 else self.top_k
        query_tokens = tokenize(query_str)
        query_tokens_set = set(query_tokens)
        query_bigrams = set(bigrams(query_tokens))

        if not query_tokens:
            return []

        query_lower = query_str.lower().strip()

        scores = []
        n = len(self.doc_tokens)
        for idx in range(n):
            score = 0.0

            title_lower = self.titles[idx].lower() if idx < len(self.titles) else ""
            if title_lower and (query_lower == title_lower or query_lower in title_lower):
                score += 50.0
            if title_lower:
                for qt in query_tokens:
                    if len(qt) >= 2 and qt in title_lower:
                        score += 20.0
                        break

            overlap = query_tokens_set & self.doc_tokens[idx]
            for token in overlap:
                score += self.idf.get(token, 0)

            bigram_overlap = query_bigrams & self.doc_bigrams[idx]
            for bg in bigram_overlap:
                score += self.bigram_idf.get(bg, 0) * 1.5

            # Tags (list of strings)
            tags_raw = self.records[idx].get("tags", [])
            if isinstance(tags_raw, (list, tuple, set)):
                try:
                    tag_set = {safe_str(t).lower() for t in tags_raw}
                    for qt in query_tokens_set:
                        if qt in tag_set:
                            score += 5.0
                except Exception:
                    pass

            rating_level = safe_str(self.records[idx].get("rating_level", "")).lower()
            if rating_level:
                for w in query_tokens_set:
                    if w in rating_level:
                        score += 3.0
                        break

            scores.append((idx, score))

        scores.sort(key=lambda x: x[1], reverse=True)

        results = []
        seen_titles = set()
        for idx, score in scores:
            if score <= 0:
                continue
            record = self.records[idx]
            title = safe_str(record.get("title", "Unknown"))
            if not title or title in seen_titles:
                continue
            seen_titles.add(title)

            summary = safe_str(record.get("summary", ""))
            facts_items = safe_list(record.get("facts", []))
            tags_items = safe_list(record.get("tags", []))
            comment_kw_items = safe_list(record.get("comment_keywords", []))
            analysis_items = safe_list(record.get("analysis_points", []))

            results.append({
                "title": title,
                "summary": safe_substr(summary, 500),
                "facts": safe_slice(facts_items, 5),
                "tags": safe_slice(tags_items, 8),
                "rating_level": safe_str(record.get("rating_level", "")),
                "heat_level": safe_str(record.get("heat_level", "")),
                "comment_keywords": safe_slice(comment_kw_items, 10),
                "analysis_points": safe_slice(analysis_items, 5),
                "relevance_score": round(float(score), 3),
                "source": "knowledge_base",
            })
            if len(results) >= requested_k:
                break

        return results

    # -- summarisation --------------------------------------------------------
    def summarize_context(self, records) -> str:
        if not records:
            return ""

        parts = ["【电影知识库检索结果】"]
        for i, r in enumerate(records, 1):
            if not isinstance(r, dict):
                continue
            title = safe_str(r.get("title", "未命名"))
            parts.append(f"\n[{i}] 《{title}》")

            rl = safe_str(r.get("rating_level", ""))
            if rl:
                parts.append(f"    评分等级: {rl}")

            hl = safe_str(r.get("heat_level", ""))
            if hl:
                parts.append(f"    热度等级: {hl}")

            tags = safe_list(r.get("tags", []))
            if tags:
                try:
                    parts.append("    标签: " + ", ".join(safe_str(t) for t in tags))
                except Exception:
                    pass

            summary = safe_str(r.get("summary", ""))
            if summary:
                parts.append(f"    简介: {safe_substr(summary, 500)}")

            facts = safe_list(r.get("facts", []))
            if facts:
                parts.append("    关键信息:")
                for fact in safe_slice(facts, 5):
                    parts.append(f"      - {safe_str(fact)}")

            analysis = safe_list(r.get("analysis_points", []))
            if analysis:
                parts.append("    分析要点:")
                for point in safe_slice(analysis, 5):
                    parts.append(f"      - {safe_str(point)}")

            ckw = safe_list(r.get("comment_keywords", []))
            if ckw:
                try:
                    parts.append(
                        "    评论关键词: " + ", ".join(safe_str(kw) for kw in safe_slice(ckw, 10))
                    )
                except Exception:
                    pass

            rel = r.get("relevance_score", 0)
            try:
                parts.append(f"    相关度: {float(rel):.3f}")
            except (TypeError, ValueError):
                parts.append(f"    相关度: {safe_str(rel)}")

        return "\n".join(parts)


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    rag = MovieRAG()

    test_queries = [
        "你好",
        "推荐几部高分科幻电影",
        "《阿甘正传》讲什么的？",
        "有哪些动画电影值得看？",
        "Toy Story",
    ]

    for q in test_queries:
        print(f"\n=== 查询: {q} ===")
        try:
            results = rag.search(q, top_k=3)
            print(f"  返回 {len(results)} 条结果")
            summary = rag.summarize_context(results)
            print(f"  摘要长度: {len(summary)} 字符")
            if results:
                print(f"  头条: {results[0].get('title')}")
        except Exception as exc:
            print(f"  崩溃: {type(exc).__name__}: {exc}")
            import traceback
            traceback.print_exc()
