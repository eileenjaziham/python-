"""豆瓣电影爬虫 - 使用Cookie绕过反爬。

使用方法：
1. 在浏览器打开 https://www.douban.com 并登录
2. 按 F12 打开开发者工具 -> Network -> 刷新页面 -> 点击任意请求 -> Headers -> 复制 Cookie 值
3. 将 Cookie 粘贴到下面的 DOUBAN_COOKIE 变量中
4. 运行: python douban_crawler_with_cookie.py
"""
import csv
import json
import random
import re
import time
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ============================================================
# 在这里粘贴你的豆瓣Cookie（登录后从浏览器复制）
# ============================================================
DOUBAN_COOKIE = """
# 把你的Cookie粘贴在这里，例如：
# bid=xxxxxx; dbcl2="xxxxxx"; ck=xxxxxx; ...
# 登录豆瓣后，F12 -> Network -> 任意请求 -> Headers -> Cookie
""".strip()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

MOVIES_CSV = DATA_DIR / "movies.csv"
COMMENTS_CSV = DATA_DIR / "comments.csv"

# 构建请求头
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
    "Referer": "https://movie.douban.com/",
    "Cookie": DOUBAN_COOKIE,
}


def sleep_random(min_s=1.5, max_s=3.0):
    time.sleep(random.uniform(min_s, max_s))


def http_get(url, timeout=15):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        if resp.status_code == 200:
            return resp.text, True
        print(f"  [错误] {url} -> 状态码 {resp.status_code}")
        return None, False
    except Exception as e:
        print(f"  [异常] {url} -> {e}")
        return None, False


def parse_top250_page(html):
    """解析Top250列表页"""
    movies = []
    soup = BeautifulSoup(html, "html.parser")
    for item in soup.select(".item"):
        title_node = item.select_one(".info .title")
        if not title_node:
            continue
        title = title_node.get_text(strip=True)
        # 去除副标题（如 "肖申克的救赎 / The Shawshank Redemption"）
        title = title.split("/")[0].strip()

        # 年份
        year_node = item.select_one(".info .bd p")
        year_match = re.search(r"(\d{4})", year_node.get_text()) if year_node else None
        year = int(year_match.group(1)) if year_match else None

        # 评分
        rating_node = item.select_one(".rating_num")
        rating = float(rating_node.get_text(strip=True)) if rating_node else 0.0

        # 评价人数
        count_node = item.select_one(".star span:last-child")
        count_text = count_node.get_text(strip=True) if count_node else "0"
        count_match = re.search(r"(\d+)", count_text)
        vote_count = int(count_match.group(1)) if count_match else 0

        # 详情页链接
        link_node = item.select_one(".info .hd a")
        detail_url = link_node.get("href") if link_node else ""

        movies.append({
            "title": title,
            "year": year,
            "rating": rating,
            "vote_count": vote_count,
            "detail_url": detail_url,
        })
    return movies


def parse_movie_detail(html, title):
    """解析电影详情页，获取完整信息"""
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    # 类型
    genres = [n.get_text(strip=True) for n in soup.select("#info span[property='v:genre']")]
    genre = "/".join(genres) if genres else ""

    # 国家/地区
    info_text = soup.select_one("#info").get_text() if soup.select_one("#info") else ""
    country_match = re.search(r"制片国家/地区:\s*([^\n]+)", info_text)
    country = country_match.group(1).strip().split("/")[0] if country_match else ""

    # 导演
    directors = [n.get_text(strip=True) for n in soup.select("#info a[rel='v:directedBy']")]
    director = "/".join(directors[:3])

    # 编剧
    writers = []
    info_html = str(soup.select_one("#info") or "")
    writer_match = re.search(r"编剧</span>:\s*([^<]+(?:<a[^>]*>[^<]*</a>[^<]*)*)", info_html)
    if writer_match:
        writer_text = writer_match.group(1)
        writers = re.findall(r'<a[^>]*>([^<]*)</a>', writer_text)
    writer = "/".join(writers[:3])

    # 主演
    actors = [n.get_text(strip=True) for n in soup.select("#info a[rel='v:starring']")][:5]
    actors_str = "/".join(actors)

    # 评分和人数（从详情页再次确认）
    rating_node = soup.select_one("strong.rating_num, .rating_num")
    rating = float(rating_node.get_text(strip=True)) if rating_node else 0.0

    vote_node = soup.select_one("a.rating_people span, .rating_people")
    vote_text = vote_node.get_text(strip=True) if vote_node else "0"
    vote_match = re.search(r"(\d+)", vote_text)
    vote_count = int(vote_match.group(1)) if vote_match else 0

    # 年份
    year_node = soup.select_one("#content h1 span.year, h1 span.year")
    year_match = re.search(r"(\d{4})", year_node.get_text()) if year_node else None
    year = int(year_match.group(1)) if year_match else None

    return {
        "title": title,
        "year": year,
        "genre": genre,
        "country": country,
        "director": director,
        "writer": writer,
        "actors": actors_str,
        "rating": rating,
        "vote_count": vote_count,
    }


def parse_comments(html, movie_title, limit=20, min_star=4):
    """解析短评页面"""
    soup = BeautifulSoup(html, "html.parser")
    comments = []
    for item in soup.select(".comment-item"):
        user_node = item.select_one(".comment-info a")
        rating_node = item.select_one(".comment-info .rating")
        content_node = item.select_one(".short, .comment-content .short")
        time_node = item.select_one(".comment-time")

        if not content_node:
            continue

        content = content_node.get_text(strip=True)
        if len(content) < 5:
            continue

        # 星级
        star = 0
        if rating_node:
            class_text = " ".join(rating_node.get("class", []))
            match = re.search(r"allstar(\d+)", class_text)
            if match:
                star = int(match.group(1)) // 10

        if star < min_star:
            continue

        comments.append({
            "movie_title": movie_title,
            "username": user_node.get_text(strip=True) if user_node else "豆瓣用户",
            "star": star,
            "content": content,
            "source": "douban",
            "comment_url": "",
            "created_at": time_node.get_text(strip=True) if time_node else "",
            "useful_count": 0,
            "useless_count": 0,
            "reply_count": 0,
        })

        if len(comments) >= limit:
            break

    return comments


def crawl_top250(target=250, comments_per_movie=20):
    """爬取豆瓣Top250电影及评论"""
    print(f"开始爬取豆瓣Top250，目标 {target} 部电影...")
    print(f"Cookie 长度: {len(DOUBAN_COOKIE)} 字符")
    if len(DOUBAN_COOKIE) < 50:
        print("\n" + "=" * 60)
        print("警告：Cookie 未设置或太短！")
        print("请按以下步骤获取Cookie：")
        print("1. 浏览器打开 https://www.douban.com 并登录")
        print("2. 按 F12 -> Network -> 刷新页面")
        print("3. 点击任意请求 -> Headers -> 复制 Cookie 值")
        print("4. 粘贴到本文件开头的 DOUBAN_COOKIE 变量中")
        print("=" * 60 + "\n")
        return

    movies = []
    all_comments = []

    # Top250 分页
    for start in range(0, min(target, 250), 25):
        url = f"https://movie.douban.com/top250?start={start}"
        print(f"\n[列表页] {url}")
        html, ok = http_get(url)
        if not ok:
            continue

        list_items = parse_top250_page(html)
        print(f"  解析到 {len(list_items)} 部电影")

        for item in list_items:
            if len(movies) >= target:
                break

            print(f"  [{len(movies)+1}] {item['title']} -> 详情页...")
            detail_html, ok = http_get(item["detail_url"])
            if ok:
                detail = parse_movie_detail(detail_html, item["title"])
                if detail:
                    movies.append(detail)
                else:
                    movies.append({
                        "title": item["title"],
                        "year": item["year"],
                        "genre": "",
                        "country": "",
                        "director": "",
                        "writer": "",
                        "actors": "",
                        "rating": item["rating"],
                        "vote_count": item["vote_count"],
                    })
            else:
                movies.append({
                    "title": item["title"],
                    "year": item["year"],
                    "genre": "",
                    "country": "",
                    "director": "",
                    "writer": "",
                    "actors": "",
                    "rating": item["rating"],
                    "vote_count": item["vote_count"],
                })

            # 爬取评论
            if item["detail_url"]:
                subject_id = re.search(r"subject/(\d+)", item["detail_url"])
                if subject_id:
                    sid = subject_id.group(1)
                    comment_url = f"https://movie.douban.com/subject/{sid}/comments?status=P&sort=new_score"
                    comment_html, ok = http_get(comment_url)
                    if ok:
                        comments = parse_comments(comment_html, item["title"], limit=comments_per_movie)
                        all_comments.extend(comments)
                        print(f"    评论: {len(comments)} 条")

            sleep_random(1.5, 3.0)

        sleep_random(2.0, 4.0)

    # 写入CSV
    write_movies_csv(movies)
    write_comments_csv(all_comments)

    print("\n" + "=" * 60)
    print(f"爬取完成！")
    print(f"电影: {len(movies)} 部 -> {MOVIES_CSV}")
    print(f"评论: {len(all_comments)} 条 -> {COMMENTS_CSV}")
    print("=" * 60)


def write_movies_csv(movies):
    headers = ["title", "year", "genre", "country", "director", "writer", "actors", "rating", "vote_count"]
    with MOVIES_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for m in movies:
            writer.writerow({k: m.get(k, "") for k in headers})


def write_comments_csv(comments):
    headers = ["movie_title", "username", "star", "content", "source", "comment_url", "created_at", "useful_count", "useless_count", "reply_count"]
    with COMMENTS_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for c in comments:
            writer.writerow({k: c.get(k, "") for k in headers})


if __name__ == "__main__":
    crawl_top250(target=250, comments_per_movie=20)
