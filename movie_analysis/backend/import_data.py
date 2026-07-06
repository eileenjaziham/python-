"""Import movie and comment CSV files into MySQL.

Supported comment CSV formats:
1. Standard project comments.csv:
   movie_title, username, star, content, source, comment_url, created_at,
   useful_count, useless_count, reply_count

2. Root douban_all_movies_generated_comments.csv:
   movie_id, title, username, comment_text, comment_index, generated_star,
   comment_tone, is_synthetic, source_note

Examples:
    python import_data.py
    python import_data.py --movies-only
    python import_data.py --comments-only
    python import_data.py --comments-only --comments-csv ../../douban_all_movies_generated_comments.csv
    python import_data.py --comments-only --append
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR.parent / "data"
ROOT_DIR = BASE_DIR.parent.parent
sys.path.insert(0, str(BASE_DIR))

from db import execute_query, execute_update, test_connection  # noqa: E402


DEFAULT_MOVIES_CSV = DATA_DIR / "movies.csv"
DEFAULT_COMMENTS_CSV = DATA_DIR / "comments.csv"
DEFAULT_DOUBAN_GENERATED_COMMENTS_CSV = ROOT_DIR / "douban_all_movies_generated_comments.csv"

MOVIE_FIELDS = ["title", "year", "genre", "country", "director", "writer", "actors", "rating", "vote_count"]


def empty_to_none(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    return text if text else None


def to_int_or_none(value):
    value = empty_to_none(value)
    if value is None:
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def to_float_or_none(value):
    value = empty_to_none(value)
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def resolve_path(path_value: str | Path) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    return (BASE_DIR / path).resolve()


def ensure_connection() -> bool:
    if test_connection():
        return True
    print("无法连接 MySQL，请检查 movie_analysis/backend/db.py 或 MYSQL_* 环境变量。")
    return False


def import_movies(csv_path: Path, truncate: bool = True) -> bool:
    if not ensure_connection():
        return False
    if not csv_path.exists():
        print(f"电影 CSV 不存在：{csv_path}")
        return False

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    missing = [field for field in MOVIE_FIELDS if field not in df.columns]
    if missing:
        print(f"电影 CSV 缺少字段：{', '.join(missing)}")
        return False

    rows = []
    for _, row in df.iterrows():
        title = str(row.get("title", "")).strip()
        if not title:
            continue
        rows.append(
            (
                title,
                to_int_or_none(row.get("year")),
                empty_to_none(row.get("genre")),
                empty_to_none(row.get("country")),
                empty_to_none(row.get("director")),
                empty_to_none(row.get("writer")),
                empty_to_none(row.get("actors")),
                to_float_or_none(row.get("rating")),
                to_int_or_none(row.get("vote_count")) or 0,
            )
        )

    if truncate:
        execute_update("TRUNCATE TABLE movie")

    sql = (
        "INSERT INTO movie "
        "(title, year, genre, country, director, writer, actors, rating, vote_count) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
    )
    affected = execute_update(sql, rows, many=True)
    if isinstance(affected, int) and affected >= 0:
        print(f"成功导入 {len(rows)} 条电影数据：{csv_path}")
        return True
    print("电影数据导入失败。")
    return False


def normalize_comment_rows(df: pd.DataFrame) -> list[tuple]:
    columns = set(df.columns)
    is_douban_generated = {"title", "comment_text", "generated_star"}.issubset(columns)
    rows = []

    for _, row in df.iterrows():
        if is_douban_generated:
            movie_title = str(row.get("title", "")).strip()
            username = str(row.get("username", "")).strip() or "豆瓣用户"
            star = to_int_or_none(row.get("generated_star")) or 0
            content = str(row.get("comment_text", "")).strip()
            source = "douban-generated-csv"
            comment_url = ""
            created_at = ""
            useful_count = 0
            useless_count = 0
            reply_count = 0
        else:
            movie_title = str(row.get("movie_title", "")).strip()
            username = str(row.get("username", "")).strip() or "豆瓣用户"
            star = to_int_or_none(row.get("star")) or 0
            content = str(row.get("content", "")).strip()
            source = str(row.get("source", "douban")).strip() or "douban"
            comment_url = str(row.get("comment_url", "")).strip()
            created_at = str(row.get("created_at", "")).strip()
            useful_count = to_int_or_none(row.get("useful_count")) or 0
            useless_count = to_int_or_none(row.get("useless_count")) or 0
            reply_count = to_int_or_none(row.get("reply_count")) or 0

        if not movie_title or not content:
            continue
        rows.append(
            (
                movie_title,
                username,
                star,
                content,
                source,
                comment_url,
                created_at,
                useful_count,
                useless_count,
                reply_count,
            )
        )
    return rows


def import_comments(csv_path: Path, truncate: bool = True) -> bool:
    if not ensure_connection():
        return False
    if not csv_path.exists():
        print(f"评论 CSV 不存在：{csv_path}")
        return False

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    rows = normalize_comment_rows(df)
    if not rows:
        print(f"没有可导入的评论：{csv_path}")
        return False

    if truncate:
        execute_update("TRUNCATE TABLE movie_comment")

    sql = (
        "INSERT INTO movie_comment "
        "(movie_title, username, star, content, source, comment_url, created_at, "
        "useful_count, useless_count, reply_count) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
    )
    affected = execute_update(sql, rows, many=True)
    if isinstance(affected, int) and affected >= 0:
        print(f"成功导入 {len(rows)} 条评论数据：{csv_path}")
        return True
    print("评论数据导入失败。")
    return False


def print_comment_count() -> None:
    row = execute_query("SELECT COUNT(*) AS count FROM movie_comment", fetch_one=True)
    if row:
        print(f"movie_comment 当前总数：{row.get('count', 0)}")
    top_rows = execute_query(
        """
        SELECT movie_title, COUNT(*) AS count
        FROM movie_comment
        GROUP BY movie_title
        ORDER BY count DESC
        LIMIT 10
        """
    )
    if top_rows:
        print("评论最多的电影：")
        for item in top_rows:
            print(f"  {item['movie_title']}: {item['count']}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="导入电影和评论 CSV 到 MySQL")
    parser.add_argument("--csv", default=str(DEFAULT_MOVIES_CSV), help="电影 CSV 路径")
    parser.add_argument("--comments-csv", "--comments_csv", default=str(DEFAULT_COMMENTS_CSV), help="评论 CSV 路径")
    parser.add_argument(
        "--douban-generated-comments",
        action="store_true",
        help="使用根目录 douban_all_movies_generated_comments.csv 作为评论源",
    )
    parser.add_argument("--movies-only", action="store_true", help="只导入电影")
    parser.add_argument("--comments-only", action="store_true", help="只导入评论")
    parser.add_argument("--append", action="store_true", help="追加导入，不清空目标表")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    movie_csv = resolve_path(args.csv)
    comments_csv = DEFAULT_DOUBAN_GENERATED_COMMENTS_CSV if args.douban_generated_comments else resolve_path(args.comments_csv)
    truncate = not args.append

    ok = True
    if args.movies_only and args.comments_only:
        print("--movies-only 和 --comments-only 不能同时使用。")
        return 2

    if args.movies_only or not args.comments_only:
        print("=" * 60)
        print("开始导入电影数据")
        ok = import_movies(movie_csv, truncate=truncate) and ok

    if args.comments_only or not args.movies_only:
        print("=" * 60)
        print("开始导入评论数据")
        ok = import_comments(comments_csv, truncate=truncate) and ok
        print_comment_count()

    print("=" * 60)
    print("导入完成" if ok else "导入存在失败项")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
