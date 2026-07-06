"""Build Markdown and JSONL knowledge files for a movie-master agent."""
import json
import re
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_INPUT = ROOT_DIR / "data" / "raw" / "movies_merged.jsonl"
PROCESSED_OUTPUT = ROOT_DIR / "data" / "processed" / "movies_for_agent.jsonl"
DOCS_DIR = ROOT_DIR / "data" / "knowledge_docs"


KEYWORDS = [
    "自由",
    "希望",
    "亲情",
    "爱情",
    "命运",
    "时代",
    "历史",
    "科幻",
    "现实",
    "讽刺",
    "成长",
    "表演",
    "经典",
    "悬疑",
    "犯罪",
    "动作",
    "动画",
    "喜剧",
    "战争",
    "音乐",
    "节奏",
    "剪辑",
    "配乐",
    "影像",
    "情感",
]


def slugify(title):
    """Create a Windows-friendly file name."""
    cleaned = re.sub(r'[\\/:*?"<>|]', "_", title).strip()
    return cleaned or "unknown_movie"


def read_jsonl(path):
    """Read JSONL records."""
    if not path.exists():
        return []
    records = []
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                records.append(json.loads(line))
    return records


def heat_level(vote_count):
    """Map vote count to a simple popularity label."""
    if vote_count >= 1_000_000:
        return "超高热度"
    if vote_count >= 500_000:
        return "高热度"
    if vote_count >= 100_000:
        return "中等热度"
    return "小众关注"


def rating_level(rating):
    """Map rating to a recommendation label."""
    if rating >= 9.0:
        return "大师级高分电影"
    if rating >= 8.0:
        return "高口碑电影"
    if rating >= 7.0:
        return "值得一看"
    return "争议或普通作品"


def extract_comment_keywords(comments):
    """Extract simple keyword frequencies from comments."""
    text = " ".join(comment.get("content", "") for comment in comments)
    counts = {}
    for keyword in KEYWORDS:
        count = text.count(keyword)
        if count:
            counts[keyword] = count
    return [
        {"keyword": key, "count": value}
        for key, value in sorted(counts.items(), key=lambda item: item[1], reverse=True)
    ]


def collect_analysis_points(reviews):
    """Collect normalized analysis labels from professional review rows."""
    points = []
    for review in reviews:
        for point in review.get("analysis_points", []):
            if point and point not in points:
                points.append(point)
    return points


def build_evidence_notes(movie, reviews):
    """Build citation-style evidence notes for safer agent answers."""
    notes = []
    if movie.get("rating"):
        notes.append(
            {
                "claim": f"评分为{movie.get('rating')}，评价人数约{movie.get('vote_count')}。",
                "source": "课程项目电影数据",
                "url": movie.get("douban_url", ""),
                "confidence": "high",
            }
        )
    for review in reviews:
        notes.append(
            {
                "claim": review.get("viewpoint_summary", ""),
                "source": f"{review.get('source_name', '')}：{review.get('title', '')}",
                "url": review.get("url", ""),
                "confidence": review.get("confidence", "medium"),
            }
        )
    return [note for note in notes if note["claim"]]


def build_agent_record(movie):
    """Build an agent-friendly structured record."""
    comments = movie.get("comments", [])
    professional_reviews = movie.get("professional_reviews", [])
    rating = float(movie.get("rating") or 0)
    vote_count = int(movie.get("vote_count") or 0)
    tags = [
        movie.get("genre", ""),
        movie.get("country", ""),
        f"{movie.get('year', 0)}年代",
        rating_level(rating),
        heat_level(vote_count),
    ]
    tags = [tag for tag in tags if tag]

    return {
        "title": movie.get("title", ""),
        "summary": (
            f"《{movie.get('title', '')}》是{movie.get('year', '')}年"
            f"{movie.get('country', '')}{movie.get('genre', '')}电影，"
            f"导演是{movie.get('director', '')}，评分{rating:.1f}。"
        ),
        "facts": movie,
        "tags": tags,
        "rating_level": rating_level(rating),
        "heat_level": heat_level(vote_count),
        "comment_keywords": extract_comment_keywords(comments),
        "analysis_points": collect_analysis_points(professional_reviews),
        "evidence_notes": build_evidence_notes(movie, professional_reviews),
        "anti_hallucination_policy": {
            "answer_with_sources": True,
            "avoid_unsourced_claims": True,
            "unknown_rule": "知识库没有的奖项、票房、幕后细节不要编造，应回答“当前知识库未收录”。",
        },
        "retrieval_text": " ".join(
            [
                movie.get("title", ""),
                movie.get("genre", ""),
                movie.get("country", ""),
                movie.get("director", ""),
                movie.get("writer", ""),
                movie.get("actors", ""),
                " ".join(comment.get("content", "") for comment in comments),
                " ".join(
                    [
                        review.get("viewpoint_summary", "")
                        + " "
                        + " ".join(review.get("analysis_points", []))
                        for review in professional_reviews
                    ]
                ),
            ]
        ),
    }


def render_markdown(record):
    """Render one movie knowledge document."""
    facts = record["facts"]
    comments = facts.get("comments", [])
    professional_reviews = facts.get("professional_reviews", [])
    keyword_text = "、".join(item["keyword"] for item in record["comment_keywords"]) or "暂无"
    analysis_text = "、".join(record["analysis_points"]) or "暂无"
    comment_lines = []
    for comment in comments[:5]:
        stars = "★" * int(comment.get("star") or 0)
        comment_lines.append(f"- {stars} {comment.get('content', '')}")
    if not comment_lines:
        comment_lines.append("- 暂无评论数据，可通过爬虫或人工整理补充。")

    review_lines = []
    for review in professional_reviews:
        points = "、".join(review.get("analysis_points", [])) or "未标注"
        review_lines.append(
            f"- 来源：{review.get('source_name', '')}｜类型：{review.get('source_type', '')}｜"
            f"标题：{review.get('title', '')}\n"
            f"  - 观点摘要：{review.get('viewpoint_summary', '')}\n"
            f"  - 解析维度：{points}\n"
            f"  - 可引用短句：{review.get('usable_quote', '')}\n"
            f"  - 链接：{review.get('url', '')}"
        )
    if not review_lines:
        review_lines.append("- 暂无专业影评/解析数据，可在 `data/raw/professional_reviews.csv` 中补充。")

    evidence_lines = []
    for note in record["evidence_notes"]:
        evidence_lines.append(
            f"- {note.get('claim', '')} 来源：{note.get('source', '')} "
            f"可信度：{note.get('confidence', '')} 链接：{note.get('url', '')}"
        )

    return f"""# 《{record['title']}》知识卡片

## Agent 摘要

{record['summary']}

## 基础信息

- 年份：{facts.get('year', '')}
- 类型：{facts.get('genre', '')}
- 地区：{facts.get('country', '')}
- 导演：{facts.get('director', '')}
- 编剧：{facts.get('writer', '')}
- 主演：{facts.get('actors', '')}
- 评分：{facts.get('rating', '')}
- 评价人数：{facts.get('vote_count', '')}
- 豆瓣相关链接：{facts.get('douban_url', '')}

## 推荐标签

{', '.join(record['tags'])}

## 评论关键词

{keyword_text}

## 专业解析维度

{analysis_text}

## 专业影评与解析

{chr(10).join(review_lines)}

## 可引用依据

{chr(10).join(evidence_lines)}

## 反幻觉回答规则

- 回答评分、年份、导演、演员等事实时，优先依据“基础信息”。
- 回答主题、视听语言、人物分析时，优先依据“专业影评与解析”。
- 如果知识卡片没有收录奖项、票房、幕后轶事，不要编造，应说明“当前知识库未收录”。
- 引用影评观点时只使用摘要和短句，不输出长篇原文。

## 优质评论

{chr(10).join(comment_lines)}

## 适合回答的问题

- 有哪些{facts.get('genre', '')}电影值得推荐？
- 想看{facts.get('country', '')}电影时可以推荐什么？
- 《{record['title']}》为什么值得看？
- 《{record['title']}》的观众评论集中在哪些关键词？
"""


def main():
    """Build processed JSONL and Markdown docs."""
    records = read_jsonl(RAW_INPUT)
    if not records:
        print(f"没有找到原始数据，请先运行：python scripts\\seed_from_course_project.py")
        return

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with PROCESSED_OUTPUT.open("w", encoding="utf-8") as output:
        for movie in records:
            record = build_agent_record(movie)
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            doc_path = DOCS_DIR / f"{slugify(record['title'])}.md"
            doc_path.write_text(render_markdown(record), encoding="utf-8")

    print(f"已生成结构化知识库：{PROCESSED_OUTPUT}")
    print(f"已生成 Markdown 知识文档目录：{DOCS_DIR}")
    print(f"电影文档数量：{len(records)}")


if __name__ == "__main__":
    main()
