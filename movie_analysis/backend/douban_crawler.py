"""Crawl Douban Top250 movie metadata only.

This crawler is intentionally limited to:
    https://movie.douban.com/top250

It writes movie metadata to ``movie_analysis/data/movies.csv`` by default. It
does not crawl tag pages, search pages, or non-Top250 movies. It also does not
bypass login, CAPTCHA, or Douban risk-control pages.

Examples:
    python douban_crawler.py --limit 250 --delay 3
    python douban_crawler.py --limit 50 --no-detail --output ../data/top250_sample.csv
    python douban_crawler.py --resume
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import requests
from bs4 import BeautifulSoup


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_OUTPUT = DATA_DIR / "movies.csv"
DEFAULT_CHECKPOINT = DATA_DIR / "douban_top250_movie_checkpoint.json"
TOP250_URL = "https://movie.douban.com/top250"

FIELDNAMES = [
    "title",
    "year",
    "genre",
    "country",
    "director",
    "writer",
    "actors",
    "rating",
    "vote_count",
    "douban_id",
    "douban_url",
    "cover_url",
    "summary",
    "rank",
]


@dataclass
class CrawlConfig:
    limit: int
    delay: float
    output: Path
    checkpoint: Path
    with_detail: bool
    resume: bool
    save_every: int


def build_headers() -> dict[str, str]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
        "Referer": "https://movie.douban.com/",
    }
    cookie = os.getenv("DOUBAN_COOKIE", "").strip()
    if cookie:
        headers["Cookie"] = cookie
    return headers


HEADERS = build_headers()


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", "" if value is None else str(value)).strip()


def safe_int(value: object, default: int = 0) -> int:
    match = re.search(r"\d+", clean_text(value))
    return int(match.group(0)) if match else default


def safe_float(value: object, default: float = 0.0) -> float:
    try:
        text = clean_text(value)
        return float(text) if text else default
    except (TypeError, ValueError):
        return default


def normalize_title(value: object) -> str:
    text = clean_text(value).lower()
    text = text.replace("《", "").replace("》", "")
    return re.sub(r"\s+", "", text)


def sleep_between_requests(delay: float) -> None:
    time.sleep(delay + random.uniform(0.4, 1.4))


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


def request_html(session: requests.Session, url: str, timeout: int = 15) -> str:
    response = session.get(url, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    if is_blocked_response(response.text, response.url):
        raise RuntimeError("Douban risk-control page returned; stop crawling and try later.")
    return response.text


def extract_douban_id(url: str) -> str:
    match = re.search(r"/subject/(\d+)/?", url or "")
    return match.group(1) if match else ""


def parse_json_ld(soup: BeautifulSoup) -> dict:
    for node in soup.select('script[type="application/ld+json"]'):
        text = re.sub(r"[\x00-\x1f]+", " ", node.get_text(strip=True))
        if not text:
            continue
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    return {}


def people_to_string(values: object, limit: int) -> str:
    if not values:
        return ""
    if not isinstance(values, list):
        values = [values]

    names: list[str] = []
    for item in values:
        name = clean_text(item.get("name", "")) if isinstance(item, dict) else clean_text(item)
        if name and name not in names:
            names.append(name)
    return "/".join(names[:limit])


def extract_info_line(info_text: str, label: str) -> str:
    match = re.search(rf"{re.escape(label)}:\s*([^\n]+)", info_text)
    return clean_text(match.group(1)) if match else ""


def parse_top250_page(html: str, page_start: int) -> list[dict[str, object]]:
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for index, item in enumerate(soup.select(".item"), start=page_start + 1):
        title_node = item.select_one(".info .hd .title")
        link_node = item.select_one(".info .hd a")
        rating_node = item.select_one(".rating_num")
        vote_node = item.select_one(".star span:last-child")
        cover_node = item.select_one(".pic img")
        info_node = item.select_one(".bd p")

        title = clean_text(title_node.get_text(strip=True) if title_node else "")
        if not title:
            continue
        url = clean_text(link_node.get("href", "") if link_node else "")
        info_text = info_node.get_text(" ", strip=True) if info_node else ""

        rows.append(
            {
                "title": title.split("/")[0].strip(),
                "year": safe_int(info_text, 0) or "",
                "genre": "",
                "country": "",
                "director": "",
                "writer": "",
                "actors": "",
                "rating": safe_float(rating_node.get_text(strip=True) if rating_node else "", 0.0),
                "vote_count": safe_int(vote_node.get_text(strip=True) if vote_node else "", 0),
                "douban_id": extract_douban_id(url),
                "douban_url": url,
                "cover_url": clean_text(cover_node.get("src", "") if cover_node else ""),
                "summary": "",
                "rank": index,
            }
        )
    return rows


def parse_detail_page(html: str) -> dict[str, object]:
    soup = BeautifulSoup(html, "html.parser")
    data = parse_json_ld(soup)
    info_node = soup.select_one("#info")
    info_text = info_node.get_text("\n", strip=True) if info_node else ""

    genre = data.get("genre", "")
    if isinstance(genre, list):
        genre = "/".join(clean_text(item) for item in genre[:4] if clean_text(item))
    if not genre:
        genre = "/".join(clean_text(node.get_text(strip=True)) for node in soup.select("#info span[property='v:genre']"))

    country = extract_info_line(info_text, "制片国家/地区")
    if country:
        country = country.replace(" / ", "/").split("/")[0].strip()

    writer = extract_info_line(info_text, "编剧").replace(" / ", "/")
    if writer:
        writer = "/".join(part.strip() for part in writer.split("/")[:5] if part.strip())

    summary_node = soup.select_one("#link-report-intra span[property='v:summary'], .related-info .indent span")
    year_node = soup.select_one("#content h1 .year, h1 .year")
    vote_node = soup.select_one(".rating_people span, a.rating_people span")
    rating_node = soup.select_one("strong.rating_num, .rating_num")

    return {
        "year": safe_int(year_node.get_text(" ", strip=True), 0) if year_node else "",
        "genre": clean_text(genre),
        "country": clean_text(country),
        "director": people_to_string(data.get("director", []), 3),
        "writer": writer,
        "actors": people_to_string(data.get("actor", []), 5),
        "rating": safe_float(rating_node.get_text(strip=True) if rating_node else "", 0.0),
        "vote_count": safe_int(vote_node.get_text(strip=True) if vote_node else "", 0),
        "summary": clean_text(summary_node.get_text(" ", strip=True)) if summary_node else clean_text(data.get("description", "")),
    }


def merge_detail(row: dict[str, object], detail: dict[str, object]) -> dict[str, object]:
    merged = dict(row)
    for key, value in detail.items():
        if value not in ("", None):
            merged[key] = value
    return merged


def read_existing_rows(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def save_rows(path: Path, rows: Iterable[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = list(rows)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows([{key: row.get(key, "") for key in FIELDNAMES} for row in rows])


def load_checkpoint(path: Path) -> dict:
    if not path.exists():
        return {"page_start": 0, "seen_ids": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"page_start": 0, "seen_ids": []}


def save_checkpoint(path: Path, page_start: int, seen_ids: set[str], rows_count: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "page_start": page_start,
                "seen_ids": sorted(seen_ids),
                "rows_count": rows_count,
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def crawl_movies(config: CrawlConfig) -> list[dict[str, object]]:
    session = requests.Session()
    rows = read_existing_rows(config.output) if config.resume else []
    seen_ids = {clean_text(row.get("douban_id", "")) for row in rows if clean_text(row.get("douban_id", ""))}
    seen_titles = {normalize_title(row.get("title", "")) for row in rows if clean_text(row.get("title", ""))}

    checkpoint = load_checkpoint(config.checkpoint) if config.resume else {}
    page_start = int(checkpoint.get("page_start", 0) or 0)
    seen_ids.update(str(item) for item in checkpoint.get("seen_ids", []) if item)

    print(f"Top250 only. Output: {config.output}")
    print(f"Target limit: {config.limit}; detail pages: {'on' if config.with_detail else 'off'}")
    print(f"Cookie from env: {'yes' if 'Cookie' in HEADERS else 'no'}")

    while len(rows) < config.limit and page_start < 250:
        url = f"{TOP250_URL}?start={page_start}"
        print(f"[top250] start={page_start} total={len(rows)}")
        try:
            html = request_html(session, url)
        except RuntimeError as exc:
            print(f"[blocked] {exc}")
            break
        except requests.RequestException as exc:
            print(f"[request failed] {exc}")
            break

        page_rows = parse_top250_page(html, page_start)
        if not page_rows:
            print("No movie rows parsed; stopping.")
            break

        for row in page_rows:
            douban_id = clean_text(row.get("douban_id", ""))
            title_key = normalize_title(row.get("title", ""))
            if not douban_id or douban_id in seen_ids or title_key in seen_titles:
                continue

            if config.with_detail and row.get("douban_url"):
                sleep_between_requests(config.delay)
                try:
                    detail_html = request_html(session, clean_text(row["douban_url"]))
                    row = merge_detail(row, parse_detail_page(detail_html))
                except RuntimeError as exc:
                    print(f"[blocked] {exc}")
                    save_rows(config.output, rows)
                    save_checkpoint(config.checkpoint, page_start, seen_ids, len(rows))
                    return rows
                except requests.RequestException as exc:
                    print(f"  [detail skipped] {row.get('title')} -> {exc}")

            rows.append(row)
            seen_ids.add(douban_id)
            seen_titles.add(title_key)
            print(f"  + {row.get('rank')} {row.get('title')} {row.get('year')} {row.get('rating')}")

            if len(rows) % config.save_every == 0:
                save_rows(config.output, rows)
                save_checkpoint(config.checkpoint, page_start, seen_ids, len(rows))
                print(f"  saved {len(rows)} rows")

            if len(rows) >= config.limit:
                break
            sleep_between_requests(config.delay)

        page_start += 25
        save_checkpoint(config.checkpoint, page_start, seen_ids, len(rows))
        sleep_between_requests(config.delay)

    save_rows(config.output, rows)
    save_checkpoint(config.checkpoint, page_start, seen_ids, len(rows))
    return rows


def parse_args() -> CrawlConfig:
    parser = argparse.ArgumentParser(description="Crawl Douban Top250 movie metadata only.")
    parser.add_argument("--limit", type=int, default=250, help="Target rows, max 250.")
    parser.add_argument("--delay", type=float, default=2.5, help="Base seconds between requests.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output CSV path.")
    parser.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT), help="Checkpoint JSON path.")
    parser.add_argument("--no-detail", action="store_true", help="Only use Top250 list page fields.")
    parser.add_argument("--resume", action="store_true", help="Resume from output and checkpoint.")
    parser.add_argument("--save-every", type=int, default=20, help="Save after every N new rows.")
    args = parser.parse_args()

    output = Path(args.output)
    if not output.is_absolute():
        output = BASE_DIR / output
    checkpoint = Path(args.checkpoint)
    if not checkpoint.is_absolute():
        checkpoint = BASE_DIR / checkpoint

    return CrawlConfig(
        limit=max(1, min(args.limit, 250)),
        delay=max(0.5, args.delay),
        output=output,
        checkpoint=checkpoint,
        with_detail=not args.no_detail,
        resume=args.resume,
        save_every=max(1, args.save_every),
    )


def main() -> int:
    config = parse_args()
    try:
        rows = crawl_movies(config)
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
        return 130

    print(f"Done. Saved {len(rows)} Top250 rows to {config.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
