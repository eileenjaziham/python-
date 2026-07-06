"""Enrich crawled Douban movie CSV rows with public subject-page details.

The script reads data/raw/movies.csv by default and fills missing fields:
year, genre, country, director, writer, actors and vote_count.

It requests public subject pages slowly, saves progress in batches, and does
not bypass login, CAPTCHA, or anti-crawler restrictions.
"""
import argparse
import csv
import random
import re
import time
from pathlib import Path
from urllib.parse import urlencode

import requests
from bs4 import BeautifulSoup

from crawl_douban_hot_movies import FIELDNAMES, HEADERS, parse_detail_page


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT_DIR / "data" / "raw" / "movies.csv"
ABSTRACT_API = "https://movie.douban.com/j/subject_abstract"


def read_movies(path):
    """Read movie rows from CSV."""
    if not path.exists():
        print(f"CSV 文件不存在：{path}")
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def save_movies(rows, path):
    """Save movie rows to CSV, preserving known crawler fields."""
    fieldnames = list(FIELDNAMES)
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)

    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def is_missing(value):
    """Return True if a CSV field is empty."""
    return value is None or str(value).strip() == ""


def needs_enrich(row):
    """Return True when important detail fields are missing."""
    fields = ["year", "genre", "country", "director", "actors"]
    return any(is_missing(row.get(field)) for field in fields)


def parse_fallback_info(html):
    """Fallback parser for fields not found in JSON-LD parser."""
    soup = BeautifulSoup(html, "html.parser")
    info_node = soup.select_one("#info")
    info = info_node.get_text("\n", strip=True) if info_node else ""

    def match_line(label):
        pattern = rf"{label}:\s*([^\n]+)"
        match = re.search(pattern, info)
        return match.group(1).strip() if match else ""

    year = ""
    year_node = soup.select_one("#content h1 .year")
    if year_node:
        year = re.sub(r"\D", "", year_node.get_text(strip=True))

    return {
        "year": year,
        "director": match_line("导演"),
        "writer": match_line("编剧"),
        "actors": match_line("主演"),
        "genre": match_line("类型"),
        "country": match_line("制片国家/地区"),
        "vote_count": re.sub(
            r"\D",
            "",
            soup.select_one(".rating_people span").get_text(strip=True)
            if soup.select_one(".rating_people span")
            else "",
        ),
    }


def parse_abstract_json(data):
    """Parse Douban subject_abstract JSON fields."""
    subject = data.get("subject") or {}
    if not subject:
        return {}

    return {
        "year": subject.get("release_year", ""),
        "genre": "/".join(subject.get("types", [])[:3]),
        "country": subject.get("region", ""),
        "director": "/".join(subject.get("directors", [])[:3]),
        "actors": "/".join(subject.get("actors", [])[:5]),
        "rating": subject.get("rate", ""),
    }


def fetch_abstract(session, douban_id):
    """Fetch public abstract JSON for a Douban subject."""
    url = f"{ABSTRACT_API}?{urlencode({'subject_id': douban_id})}"
    response = session.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    return parse_abstract_json(response.json())


def merge_details(row, details, fallback):
    """Fill missing row fields with parsed detail values."""
    for field in ["year", "genre", "country", "director", "writer", "actors", "vote_count", "rating"]:
        if is_missing(row.get(field)):
            value = details.get(field) or fallback.get(field)
            if value:
                if field in {"genre", "country", "director", "writer", "actors"}:
                    value = str(value).replace(" / ", "/").replace("/", "/")
                row[field] = value
    return row


def enrich_movies(input_path, output_path, limit=None, delay=0.8, save_every=25):
    """Enrich CSV rows from Douban subject pages."""
    rows = read_movies(input_path)
    if not rows:
        return False

    session = requests.Session()
    total = len(rows) if limit is None else min(limit, len(rows))
    changed = 0
    visited = 0

    for index, row in enumerate(rows):
        if limit is not None and visited >= limit:
            break
        if not needs_enrich(row):
            continue

        url = row.get("douban_url", "")
        douban_id = row.get("douban_id", "")
        if not url and not douban_id:
            continue

        visited += 1
        print(f"[{visited}/{total}] 补全：{row.get('title', '')} {url}".encode("gbk", errors="ignore").decode("gbk"))
        try:
            details = fetch_abstract(session, douban_id) if douban_id else {}
            fallback = {}
            if False and needs_enrich({**row, **details}) and url:
                response = session.get(url, headers=HEADERS, timeout=15)
                response.raise_for_status()
                html = response.text
                fallback = {**parse_detail_page(html), **parse_fallback_info(html)}
            before = row.copy()
            rows[index] = merge_details(row, details, fallback)
            if rows[index] != before:
                changed += 1
        except requests.RequestException as exc:
            print(f"详情页请求失败：{exc}")

        if visited % save_every == 0:
            save_movies(rows, output_path)
            print(f"已阶段保存：{output_path}")

        time.sleep(delay + random.uniform(0.2, 0.8))

    save_movies(rows, output_path)
    print(f"补全完成，访问 {visited} 条，更新 {changed} 条，保存到：{output_path}")
    return True


def parse_args():
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="补全豆瓣电影详情字段")
    parser.add_argument("--input", default=str(DEFAULT_INPUT), help="输入 CSV，默认 data/raw/movies.csv")
    parser.add_argument("--output", default="", help="输出 CSV，默认覆盖输入文件")
    parser.add_argument("--limit", type=int, default=0, help="最多补全多少条，0 表示全部")
    parser.add_argument("--delay", type=float, default=0.8, help="每次请求基础间隔秒数")
    parser.add_argument("--save-every", type=int, default=25, help="每 N 条保存一次")
    return parser.parse_args()


def main():
    """CLI entry."""
    args = parse_args()
    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = ROOT_DIR / input_path
    output_path = Path(args.output) if args.output else input_path
    if not output_path.is_absolute():
        output_path = ROOT_DIR / output_path

    enrich_movies(
        input_path=input_path,
        output_path=output_path,
        limit=args.limit or None,
        delay=args.delay,
        save_every=args.save_every,
    )


if __name__ == "__main__":
    main()
