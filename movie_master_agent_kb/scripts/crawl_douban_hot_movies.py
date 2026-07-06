"""Crawl Douban hot movie metadata into movies.csv.

The crawler uses public movie search/tag pages conservatively. It does not
bypass login, CAPTCHA, or anti-crawler controls. If Douban blocks requests, the
script saves whatever has already been collected and exits with a clear message.

Examples:
    python scripts/crawl_douban_hot_movies.py --limit 1000
    python scripts/crawl_douban_hot_movies.py --limit 100 --no-detail
"""
import argparse
import csv
import json
import random
import re
import time
from pathlib import Path
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT_DIR / "data" / "raw" / "movies.csv"
SEARCH_API = "https://movie.douban.com/j/search_subjects"
DEFAULT_TAGS = [
    "热门",
    "豆瓣高分",
    "经典",
    "华语",
    "欧美",
    "韩国",
    "日本",
    "动作",
    "喜剧",
    "爱情",
    "科幻",
    "悬疑",
    "恐怖",
    "动画",
    "剧情",
    "纪录片",
]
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
    "hot_tag",
]
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    ),
    "Referer": "https://movie.douban.com/",
    "Accept": "application/json,text/html;q=0.9,*/*;q=0.8",
}


def request_json(session, url, params, timeout=15):
    """Request JSON and return parsed data."""
    response = session.get(url, params=params, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json()


def request_html(session, url, timeout=15):
    """Request HTML and return text."""
    response = session.get(url, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    if "text/html" not in response.headers.get("Content-Type", ""):
        return ""
    return response.text


def extract_douban_id(url):
    """Extract Douban subject id from a subject URL."""
    match = re.search(r"/subject/(\d+)/", url or "")
    return match.group(1) if match else ""


def clean_people(values, limit=5):
    """Normalize people list to the project CSV format."""
    if not values:
        return ""
    names = []
    for item in values:
        if isinstance(item, dict):
            name = item.get("name", "")
        else:
            name = str(item)
        if name and name not in names:
            names.append(name)
    return "/".join(names[:limit])


def parse_json_ld(soup):
    """Parse schema.org JSON-LD from a Douban subject page."""
    for script in soup.select('script[type="application/ld+json"]'):
        text = script.get_text(strip=True)
        if not text:
            continue
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            continue
    return {}


def parse_detail_page(html):
    """Parse optional detail fields from a Douban subject page."""
    if not html:
        return {}

    soup = BeautifulSoup(html, "html.parser")
    data = parse_json_ld(soup)
    info_text = soup.select_one("#info")
    info = info_text.get_text("\n", strip=True) if info_text else ""

    year = ""
    date_published = data.get("datePublished", "")
    if date_published:
        year_match = re.search(r"\d{4}", str(date_published))
        year = year_match.group(0) if year_match else ""

    country = ""
    country_match = re.search(r"制片国家/地区:\s*([^\n]+)", info)
    if country_match:
        country = country_match.group(1).split("/")[0].strip()

    writer = ""
    writer_match = re.search(r"编剧:\s*([^\n]+)", info)
    if writer_match:
        writer = "/".join(part.strip() for part in writer_match.group(1).split("/")[:5])

    vote_count = ""
    vote_node = soup.select_one(".rating_people span")
    if vote_node:
        vote_count = re.sub(r"\D", "", vote_node.get_text(strip=True))

    genre = data.get("genre", "")
    if isinstance(genre, list):
        genre = "/".join(str(item) for item in genre[:3])

    return {
        "year": year,
        "genre": genre,
        "country": country,
        "director": clean_people(data.get("director", []), limit=3),
        "writer": writer,
        "actors": clean_people(data.get("actor", []), limit=5),
        "vote_count": vote_count,
    }


def normalize_subject(subject, detail=None):
    """Normalize one Douban subject into movies.csv row."""
    url = subject.get("url", "")
    title = subject.get("title", "").strip()
    detail = detail or {}
    return {
        "title": title,
        "year": detail.get("year", ""),
        "genre": detail.get("genre", ""),
        "country": detail.get("country", ""),
        "director": detail.get("director", ""),
        "writer": detail.get("writer", ""),
        "actors": detail.get("actors", ""),
        "rating": subject.get("rate", "") or subject.get("rating", ""),
        "vote_count": detail.get("vote_count", ""),
        "douban_id": extract_douban_id(url),
        "douban_url": url or f"https://www.douban.com/search?q={quote(title)}",
        "cover_url": subject.get("cover", ""),
    }


def crawl_one_tag(session, tag, limit, seen, page_size=20, delay=1.2, with_detail=True):
    """Crawl one Douban tag sorted by recommendation/hotness."""
    rows = []
    page_start = 0

    while len(rows) < limit:
        params = {
            "type": "movie",
            "tag": tag,
            "sort": "recommend",
            "page_limit": page_size,
            "page_start": page_start,
        }
        print(f"正在采集标签「{tag}」：start={page_start}，本标签={len(rows)}")
        data = request_json(session, SEARCH_API, params)
        subjects = data.get("subjects", [])
        if not subjects:
            print(f"标签「{tag}」没有更多结果。")
            break

        new_count = 0
        for subject in subjects:
            url = subject.get("url", "")
            douban_id = extract_douban_id(url)
            if not douban_id or douban_id in seen:
                continue
            seen.add(douban_id)
            new_count += 1

            detail = {}
            if with_detail:
                try:
                    html = request_html(session, url)
                    detail = parse_detail_page(html)
                    time.sleep(delay + random.uniform(0.2, 0.8))
                except requests.RequestException as exc:
                    print(f"详情页采集失败，保留基础信息：{subject.get('title')}，原因：{exc}")

            row = normalize_subject(subject, detail)
            row["hot_tag"] = tag
            rows.append(row)
            if len(rows) >= limit:
                break

        if new_count == 0:
            print(f"标签「{tag}」当前页全部重复，切换下一个标签。")
            break

        page_start += page_size
        time.sleep(delay + random.uniform(0.5, 1.5))

    return rows


def crawl_hot_movies(limit=1000, page_size=20, delay=1.2, with_detail=True, tags=None):
    """Crawl hot movies sorted by Douban recommendation/hotness."""
    session = requests.Session()
    rows = []
    seen = set()
    tags = tags or DEFAULT_TAGS

    for tag in tags:
        if len(rows) >= limit:
            break
        need = limit - len(rows)
        tag_rows = crawl_one_tag(
            session=session,
            tag=tag,
            limit=need,
            seen=seen,
            page_size=page_size,
            delay=delay,
            with_detail=with_detail,
        )
        rows.extend(tag_rows)
        print(f"累计采集：{len(rows)} / {limit}")

    return rows[:limit]


def save_movies(rows, output_path):
    """Save rows to CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    print(f"已保存 {len(rows)} 条电影数据：{output_path}")


def parse_args():
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="按豆瓣热门程度采集电影数据")
    parser.add_argument("--limit", type=int, default=1000, help="采集数量，默认 1000")
    parser.add_argument("--page-size", type=int, default=20, help="每页数量，默认 20")
    parser.add_argument("--delay", type=float, default=1.2, help="请求间隔秒数，默认 1.2")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="输出 CSV 路径")
    parser.add_argument("--no-detail", action="store_true", help="只采集列表页字段，速度更快")
    parser.add_argument(
        "--tags",
        default=",".join(DEFAULT_TAGS),
        help="采集标签，英文逗号分隔，默认覆盖热门、高分、地区和类型",
    )
    return parser.parse_args()


def main():
    """CLI entry."""
    args = parse_args()
    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = ROOT_DIR / output_path

    try:
        rows = crawl_hot_movies(
            limit=args.limit,
            page_size=args.page_size,
            delay=args.delay,
            with_detail=not args.no_detail,
            tags=[tag.strip() for tag in args.tags.split(",") if tag.strip()],
        )
    except requests.RequestException as exc:
        print(f"采集被中断：{exc}")
        rows = []

    if rows:
        save_movies(rows, output_path)
    else:
        print("没有采集到数据，可能是网络不可用或目标站点限制访问。")


if __name__ == "__main__":
    main()
