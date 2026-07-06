"""Optional Douban short-comment crawler.

Usage:
    python crawl_comments.py "星际穿越" "https://movie.douban.com/subject/1889243/comments?status=P"

The script saves high-quality comments to data/comments.csv. Douban may require
login or block frequent requests, so keep requests slow and use it only for
course demonstration data collection.
"""
import csv
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup


BASE_DIR = Path(__file__).resolve().parent
COMMENTS_CSV_PATH = BASE_DIR.parent / "data" / "comments.csv"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}


def parse_star(class_names, title):
    """Parse Douban allstarXX class or rating title into a 1-5 star number."""
    class_text = " ".join(class_names or [])
    match = re.search(r"allstar(\d+)", class_text)
    if match:
        return int(match.group(1)) // 10

    title_map = {
        "力荐": 5,
        "推荐": 4,
        "还行": 3,
        "较差": 2,
        "很差": 1,
    }
    return title_map.get(title, 0)


def crawl_comments(movie_title, comments_url, limit=20, min_star=4):
    """Fetch and parse high-quality comments from a Douban comments page."""
    response = requests.get(comments_url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    comments = []
    for item in soup.select(".comment-item"):
        username_node = item.select_one(".comment-info a")
        rating_node = item.select_one(".comment-info .rating")
        content_node = item.select_one(".comment-content .short")
        time_node = item.select_one(".comment-time")

        if not content_node:
            continue

        star = parse_star(
            rating_node.get("class", []) if rating_node else [],
            rating_node.get("title", "") if rating_node else "",
        )
        if star < min_star:
            continue

        comments.append(
            {
                "movie_title": movie_title,
                "username": username_node.get_text(strip=True) if username_node else "豆瓣用户",
                "star": star,
                "content": content_node.get_text(strip=True),
                "source": "douban",
                "comment_url": comments_url,
                "created_at": time_node.get_text(strip=True) if time_node else "",
            }
        )

        if len(comments) >= limit:
            break

    return comments


def append_comments(comments):
    """Append crawled comments to data/comments.csv."""
    if not comments:
        print("没有抓取到符合条件的优质评论。")
        return

    fieldnames = [
        "movie_title",
        "username",
        "star",
        "content",
        "source",
        "comment_url",
        "created_at",
    ]
    file_exists = COMMENTS_CSV_PATH.exists()
    with COMMENTS_CSV_PATH.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerows(comments)

    print(f"已保存 {len(comments)} 条评论到：{COMMENTS_CSV_PATH}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print('用法：python crawl_comments.py "电影名" "豆瓣短评页URL"')
        sys.exit(1)

    title = sys.argv[1]
    url = sys.argv[2]
    print(f"开始爬取：{title}")
    rows = crawl_comments(title, url)
    append_comments(rows)
    time.sleep(1)
