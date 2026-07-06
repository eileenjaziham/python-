"""Crawl Douban Top250 hot short comments only.

The script first reads public Douban Top250 list pages, then fetches short
comments for those Top250 subject IDs. It does not crawl non-Top250 movies and
does not bypass login, CAPTCHA, or Douban risk-control pages.

Examples:
    python scripts/crawl_douban_hot_comments.py --per-movie 10 --delay 4
    python scripts/crawl_douban_hot_comments.py --limit-movies 20 --per-movie 5
    python scripts/crawl_douban_hot_comments.py --dry-run

Optional:
    Set DOUBAN_COOKIE in the environment or .env file for normal logged-in
    browser requests. Do not hard-code cookies into this file.
"""

from __future__ import annotations

import argparse
import csv
import os
import random
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
COMMENTS_CSV = ROOT / "movie_analysis" / "data" / "comments.csv"
REPORT_CSV = ROOT / "movie_analysis" / "data" / "douban_top250_comment_report.csv"
ENV_FILE = ROOT / ".env"
TOP250_URL = "https://movie.douban.com/top250"

COMMENT_FIELDS = [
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

REPORT_FIELDS = ["rank", "movie_title", "douban_id", "douban_url", "comment_count", "status"]


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", "" if value is None else str(value)).strip()


def load_env_file() -> None:
    if not ENV_FILE.exists():
        return
    for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
            "Referer": "https://movie.douban.com/",
        }
    )
    cookie = os.environ.get("DOUBAN_COOKIE", "").strip()
    if cookie:
        session.headers["Cookie"] = cookie
    return session


def is_blocked_response(text: str, url: str) -> bool:
    lowered = (text or "").lower()
    return (
        "sec.douban.com" in lowered
        or "检测到有异常请求" in text
        or "访问过于频繁" in text
        or "captcha" in lowered
        or "risk" in lowered
        or "sec.douban.com" in url
    )


def request_html(session: requests.Session, url: str, timeout: int = 20) -> str:
    response = session.get(url, timeout=timeout)
    response.raise_for_status()
    if is_blocked_response(response.text, response.url):
        raise RuntimeError("Douban risk-control page returned; stop crawling and try later.")
    return response.text


def sleep_between_requests(delay: float) -> None:
    time.sleep(delay + random.uniform(0.5, 2.0))


def extract_douban_id(url: str) -> str:
    match = re.search(r"/subject/(\d+)/?", url or "")
    return match.group(1) if match else ""


def parse_top250_page(html: str, page_start: int) -> list[dict[str, object]]:
    soup = BeautifulSoup(html, "html.parser")
    movies = []
    for rank, item in enumerate(soup.select(".item"), start=page_start + 1):
        title_node = item.select_one(".info .hd .title")
        link_node = item.select_one(".info .hd a")
        title = clean_text(title_node.get_text(strip=True) if title_node else "")
        url = clean_text(link_node.get("href", "") if link_node else "")
        douban_id = extract_douban_id(url)
        if title and douban_id:
            movies.append(
                {
                    "rank": rank,
                    "movie_title": title.split("/")[0].strip(),
                    "douban_id": douban_id,
                    "douban_url": url,
                }
            )
    return movies


def get_top250_movies(session: requests.Session, delay: float) -> list[dict[str, object]]:
    movies = []
    seen_ids = set()
    for start in range(0, 250, 25):
        url = f"{TOP250_URL}?start={start}"
        print(f"[top250 list] start={start}")
        html = request_html(session, url)
        for movie in parse_top250_page(html, start):
            if movie["douban_id"] not in seen_ids:
                movies.append(movie)
                seen_ids.add(movie["douban_id"])
        sleep_between_requests(delay)
    return movies


def parse_star(class_names, title_text="") -> int:
    class_text = " ".join(class_names or [])
    match = re.search(r"allstar(\d+)", class_text)
    if match:
        return int(match.group(1)) // 10
    return {"力荐": 5, "推荐": 4, "还行": 3, "较差": 2, "很差": 1}.get(title_text, 0)


def parse_comment_items(html: str, movie_title: str, comments_url: str, limit: int) -> list[dict[str, object]]:
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for item in soup.select(".comment-item"):
        username_node = item.select_one(".comment-info a, .avatar a")
        rating_node = item.select_one(".comment-info .rating, span[class*='allstar']")
        content_node = item.select_one(".comment-content .short, .short")
        time_node = item.select_one(".comment-time")
        votes_node = item.select_one(".votes, .short-votes")

        content = clean_text(content_node.get_text(" ", strip=True) if content_node else "")
        if not content:
            continue

        star = parse_star(
            rating_node.get("class", []) if rating_node else [],
            rating_node.get("title", "") if rating_node else "",
        )
        useful_count = 0
        if votes_node:
            match = re.search(r"\d+", votes_node.get_text(strip=True))
            useful_count = int(match.group()) if match else 0

        rows.append(
            {
                "movie_title": movie_title,
                "username": clean_text(username_node.get_text(strip=True) if username_node else "豆瓣用户"),
                "star": star,
                "content": content,
                "source": "douban-top250-hot",
                "comment_url": comments_url,
                "created_at": clean_text(time_node.get("title") or time_node.get_text(strip=True)) if time_node else "",
                "useful_count": useful_count,
                "useless_count": "",
                "reply_count": "",
            }
        )
        if len(rows) >= limit:
            break
    return rows


def crawl_one_movie_comments(session: requests.Session, movie: dict[str, object], limit: int) -> tuple[list[dict[str, object]], str]:
    douban_id = movie["douban_id"]
    movie_title = movie["movie_title"]
    comments_url = f"https://movie.douban.com/subject/{douban_id}/comments?sort=new_score&status=P"
    try:
        html = request_html(session, comments_url)
    except RuntimeError as exc:
        return [], f"blocked: {exc}"
    except requests.RequestException as exc:
        return [], f"request_failed: {exc}"
    rows = parse_comment_items(html, str(movie_title), comments_url, limit)
    return rows, "ok"


def read_existing_keys() -> set[tuple[str, str, str]]:
    if not COMMENTS_CSV.exists():
        return set()
    keys = set()
    with COMMENTS_CSV.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            keys.add((str(row.get("movie_title", "")), str(row.get("username", "")), str(row.get("content", ""))))
    return keys


def append_comment_rows(rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    COMMENTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    file_exists = COMMENTS_CSV.exists()
    with COMMENTS_CSV.open("a", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=COMMENT_FIELDS)
        if not file_exists:
            writer.writeheader()
        writer.writerows(rows)


def write_report(rows: list[dict[str, object]]) -> None:
    REPORT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_CSV.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=REPORT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Crawl Douban Top250 hot short comments only.")
    parser.add_argument("--per-movie", type=int, default=10, help="Comments per Top250 movie.")
    parser.add_argument("--delay", type=float, default=3.0, help="Base delay between requests.")
    parser.add_argument("--limit-movies", type=int, default=0, help="Only crawl first N Top250 movies.")
    parser.add_argument("--start-index", type=int, default=0, help="Skip first N Top250 movies.")
    parser.add_argument("--dry-run", action="store_true", help="Only fetch Top250 list and write report.")
    return parser.parse_args()


def main() -> int:
    load_env_file()
    args = parse_args()
    session = build_session()
    if "Cookie" not in session.headers:
        print("[WARN] DOUBAN_COOKIE is not set. Douban may redirect to sec.douban.com.")

    try:
        movies = get_top250_movies(session, args.delay)
    except RuntimeError as exc:
        print(f"[blocked] {exc}")
        return 2
    except requests.RequestException as exc:
        print(f"[request failed] {exc}")
        return 2

    print(f"Top250 movies parsed: {len(movies)}")
    selected = movies[args.start_index:]
    if args.limit_movies:
        selected = selected[: args.limit_movies]

    report_rows = [
        {
            "rank": movie["rank"],
            "movie_title": movie["movie_title"],
            "douban_id": movie["douban_id"],
            "douban_url": movie["douban_url"],
            "comment_count": 0,
            "status": "pending",
        }
        for movie in selected
    ]

    if args.dry_run:
        for row in report_rows:
            row["status"] = "dry_run"
        write_report(report_rows)
        print(f"Dry run report: {REPORT_CSV}")
        return 0

    existing_keys = read_existing_keys()
    total_new = 0

    for index, movie in enumerate(selected, 1):
        rows, status = crawl_one_movie_comments(session, movie, args.per_movie)
        rows = [
            row for row in rows
            if (row["movie_title"], row["username"], row["content"]) not in existing_keys
        ]
        for row in rows:
            existing_keys.add((str(row["movie_title"]), str(row["username"]), str(row["content"])))
        append_comment_rows(rows)
        total_new += len(rows)

        report_rows[index - 1]["comment_count"] = len(rows)
        report_rows[index - 1]["status"] = status
        write_report(report_rows)

        print(f"[{index}/{len(selected)}] #{movie['rank']} {movie['movie_title']}: +{len(rows)} ({status})")
        if status.startswith("blocked"):
            print("Blocked by Douban. Stop crawling and keep saved rows.")
            break
        sleep_between_requests(args.delay)

    print(f"Done. Appended {total_new} Top250 comments to {COMMENTS_CSV}")
    print(f"Report: {REPORT_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
