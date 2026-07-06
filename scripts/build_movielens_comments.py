"""Build website comment rows from MovieLens 10M tags.

MovieLens 10M has ratings and tags, but no long-form review text. This script
matches local website movies to MovieLens titles when possible, otherwise falls
back to genre-neighbor matches and writes short tag-based comment rows.
"""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ML_DIR = ROOT / "ml-10M100K"
WEB_MOVIES = ROOT / "movie_analysis" / "data" / "movies.csv"
OUT_FILE = ROOT / "movie_analysis" / "data" / "movielens_comments.csv"


GENRE_MAP = {
    "动作": "Action",
    "冒险": "Adventure",
    "动画": "Animation",
    "儿童": "Children",
    "喜剧": "Comedy",
    "犯罪": "Crime",
    "纪录": "Documentary",
    "剧情": "Drama",
    "家庭": "Children",
    "奇幻": "Fantasy",
    "黑色": "Film-Noir",
    "恐怖": "Horror",
    "音乐": "Musical",
    "歌舞": "Musical",
    "悬疑": "Mystery",
    "爱情": "Romance",
    "科幻": "Sci-Fi",
    "惊悚": "Thriller",
    "战争": "War",
    "西部": "Western",
}


def normalize_title(title: str) -> str:
    title = title.strip().lower()
    title = re.sub(r"\s*\(\d{4}\)$", "", title)
    title = re.sub(r",\s*(the|a|an)$", r" \1", title)
    title = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", title)
    return " ".join(title.split())


def parse_year(title: str) -> int | None:
    match = re.search(r"\((\d{4})\)\s*$", title)
    return int(match.group(1)) if match else None


def web_genres_to_ml(genre_text: str) -> set[str]:
    result = set()
    for zh, ml in GENRE_MAP.items():
        if zh in genre_text:
            result.add(ml)
    return result


def read_ml_movies():
    movies = {}
    by_title = {}
    by_genre = defaultdict(list)

    with (ML_DIR / "movies.dat").open("r", encoding="latin-1", errors="replace") as file:
        for line in file:
            parts = line.rstrip("\n").split("::")
            if len(parts) < 3:
                continue
            movie_id, title, genres = parts[0], parts[1], parts[2]
            genre_set = set(genres.split("|")) if genres else set()
            record = {
                "movie_id": movie_id,
                "title": title,
                "year": parse_year(title),
                "genres": genre_set,
            }
            movies[movie_id] = record
            by_title[normalize_title(title)] = movie_id
            for genre in genre_set:
                by_genre[genre].append(movie_id)

    return movies, by_title, by_genre


def read_ml_tags():
    tags = defaultdict(Counter)
    with (ML_DIR / "tags.dat").open("r", encoding="latin-1", errors="replace") as file:
        for line in file:
            parts = line.rstrip("\n").split("::")
            if len(parts) < 4:
                continue
            _user_id, movie_id, tag, _timestamp = parts[:4]
            tag = tag.strip()
            if tag:
                tags[movie_id][tag] += 1
    return tags


def read_web_movies():
    with WEB_MOVIES.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def choose_candidates(row, movies, by_title, by_genre, tags):
    title = row.get("title", "")
    exact_id = by_title.get(normalize_title(title))
    if exact_id and exact_id in tags:
        return [(exact_id, "title")]

    target_genres = web_genres_to_ml(str(row.get("genre", "")))
    target_year = None
    try:
        target_year = int(float(row.get("year", 0)))
    except (TypeError, ValueError):
        pass

    scored = Counter()
    for genre in target_genres:
        for movie_id in by_genre.get(genre, []):
            if movie_id in tags:
                scored[movie_id] += 3

    for movie_id in list(scored):
        movie_year = movies[movie_id].get("year")
        if target_year and movie_year:
            gap = abs(target_year - movie_year)
            if gap <= 3:
                scored[movie_id] += 3
            elif gap <= 10:
                scored[movie_id] += 1

    if not scored:
        return []

    return [(movie_id, "genre") for movie_id, _score in scored.most_common(5)]


def build_comment_rows():
    movies, by_title, by_genre = read_ml_movies()
    tags = read_ml_tags()
    web_movies = read_web_movies()
    today = datetime.now().strftime("%Y-%m-%d")
    rows = []

    for row in web_movies:
        title = row.get("title", "").strip()
        candidates = choose_candidates(row, movies, by_title, by_genre, tags)
        for index, (movie_id, match_type) in enumerate(candidates[:5], 1):
            tag_values = [tag for tag, _count in tags[movie_id].most_common(5)]
            if not tag_values:
                continue
            ml_movie = movies[movie_id]
            star = 5 if match_type == "title" else 4
            content = (
                f"MovieLens 用户标签：{'、'.join(tag_values)}。"
                f"匹配方式：{match_type}；参考片：{ml_movie['title']}。"
            )
            rows.append(
                {
                    "movie_title": title,
                    "username": f"MovieLens用户{index}",
                    "star": star,
                    "content": content,
                    "source": "movielens-tags",
                    "comment_url": "",
                    "created_at": today,
                    "useful_count": "",
                    "useless_count": "",
                    "reply_count": "",
                }
            )

    return rows


def main():
    rows = build_comment_rows()
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "movie_title",
        "username",
        "star",
        "content",
        "source",
        "comment_url",
        "created_at",
        "useful_count",
        "useless_count",
        "reply_count",
    ]
    with OUT_FILE.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    matched_titles = len({row["movie_title"] for row in rows})
    print(f"Wrote {len(rows)} MovieLens tag comments for {matched_titles} website movies.")
    print(f"Output: {OUT_FILE}")


if __name__ == "__main__":
    main()
