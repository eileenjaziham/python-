"""Seed the movie master knowledge base from the course project CSV files."""
import csv
import json
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT_DIR.parent
MOVIES_CSV = PROJECT_ROOT / "movie_analysis" / "data" / "movies.csv"
COMMENTS_CSV = PROJECT_ROOT / "movie_analysis" / "data" / "comments.csv"
REVIEWS_CSV = ROOT_DIR / "data" / "raw" / "professional_reviews.csv"
RAW_OUTPUT = ROOT_DIR / "data" / "raw" / "movies.jsonl"


def read_csv(path):
    """Read a UTF-8 CSV file as dictionaries, handling BOM."""
    if not path.exists():
        print(f"文件不存在：{path}")
        return []

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def group_comments(rows):
    """Group comment rows by movie title."""
    grouped = {}
    for row in rows:
        title = row.get("movie_title", "").strip()
        if not title:
            continue
        grouped.setdefault(title, []).append(
            {
                "username": row.get("username", ""),
                "star": int(row.get("star") or 0),
                "content": row.get("content", ""),
                "source": row.get("source", "douban"),
                "comment_url": row.get("comment_url", ""),
                "created_at": row.get("created_at", ""),
            }
        )
    return grouped


def group_professional_reviews(rows):
    """Group professional review and analysis rows by movie title."""
    grouped = {}
    for row in rows:
        title = row.get("movie_title", "").strip()
        if not title:
            continue
        grouped.setdefault(title, []).append(
            {
                "source_name": row.get("source_name", ""),
                "source_type": row.get("source_type", ""),
                "author": row.get("author", ""),
                "title": row.get("title", ""),
                "url": row.get("url", ""),
                "publish_date": row.get("publish_date", ""),
                "viewpoint_summary": row.get("viewpoint_summary", ""),
                "analysis_points": [
                    item.strip()
                    for item in row.get("analysis_points", "").split("/")
                    if item.strip()
                ],
                "usable_quote": row.get("usable_quote", ""),
                "confidence": row.get("confidence", "medium"),
            }
        )
    return grouped


def main():
    """Convert course CSV data to raw JSONL for the knowledge-base pipeline."""
    movies = read_csv(MOVIES_CSV)
    comments = group_comments(read_csv(COMMENTS_CSV))
    professional_reviews = group_professional_reviews(read_csv(REVIEWS_CSV))

    RAW_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with RAW_OUTPUT.open("w", encoding="utf-8") as file:
        for movie in movies:
            title = movie.get("title", "").strip()
            record = {
                "source": "course_project",
                "title": title,
                "year": int(movie.get("year") or 0),
                "genre": movie.get("genre", ""),
                "country": movie.get("country", ""),
                "director": movie.get("director", ""),
                "writer": movie.get("writer", ""),
                "actors": movie.get("actors", ""),
                "rating": float(movie.get("rating") or 0),
                "vote_count": int(movie.get("vote_count") or 0),
                "douban_url": f"https://www.douban.com/search?q={title}",
                "comments": comments.get(title, []),
                "professional_reviews": professional_reviews.get(title, []),
            }
            file.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"已生成原始知识数据：{RAW_OUTPUT}")
    print(f"电影数量：{len(movies)}，带评论电影：{len(comments)}")
    print(f"带专业影评/解析电影：{len(professional_reviews)}")


if __name__ == "__main__":
    main()
