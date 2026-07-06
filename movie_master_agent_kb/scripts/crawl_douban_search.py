"""Conservative Douban search collector for public movie result links.

This script does not bypass login or anti-crawler controls. It only requests a
public search page slowly and stores result titles/links for manual review.
"""
import csv
import sys
import time
from pathlib import Path
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup


ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT_DIR / "data" / "raw" / "douban_search_results.csv"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}


def crawl_search(keyword):
    """Fetch Douban public search results for one keyword."""
    url = f"https://www.douban.com/search?q={quote(keyword)}"
    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    results = []
    for item in soup.select(".result"):
        title_node = item.select_one(".title a")
        if not title_node:
            continue
        title = title_node.get_text(" ", strip=True)
        link = urljoin("https://www.douban.com", title_node.get("href", ""))
        snippet_node = item.select_one(".content")
        results.append(
            {
                "keyword": keyword,
                "title": title,
                "url": link,
                "snippet": snippet_node.get_text(" ", strip=True) if snippet_node else "",
            }
        )
    return results


def save_results(rows):
    """Append search rows to CSV."""
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    exists = OUTPUT_PATH.exists()
    with OUTPUT_PATH.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["keyword", "title", "url", "snippet"])
        if not exists:
            writer.writeheader()
        writer.writerows(rows)
    print(f"已保存 {len(rows)} 条搜索结果：{OUTPUT_PATH}")


def main():
    """CLI entry."""
    keywords = [arg.strip() for arg in sys.argv[1:] if arg.strip()]
    if not keywords:
        print('用法：python scripts\\crawl_douban_search.py "星际穿越" "霸王别姬"')
        return

    for keyword in keywords:
        print(f"正在采集豆瓣搜索：{keyword}")
        rows = crawl_search(keyword)
        save_results(rows)
        time.sleep(2)


if __name__ == "__main__":
    main()
