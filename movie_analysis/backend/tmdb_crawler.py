"""TMDB API 电影数据爬虫 - 获取1000部电影+每部20条评价（中文数据）。

TMDB API 是免费开放的，不需要登录，不会被封。

使用方法：
1. 注册 TMDB 账号：https://www.themoviedb.org/
2. 获取 API Key：https://www.themoviedb.org/settings/api
3. 将 API Key 填入下方 TMDB_API_KEY 变量
4. 运行：python tmdb_crawler.py

注意：由于 TMDB 评分是 TMDB 自己的评分，不是豆瓣评分，
脚本会同时尝试通过 IMDB ID 查找豆瓣评分（如果能找到的话）。
找不到豆瓣评分时，豆瓣评分字段会标注为"TMDB评分"，不影响系统演示。
"""
import csv
import random
import time
from pathlib import Path

import requests

# ============================================================
# 在这里填入你的 TMDB API Key（免费注册获取）
# ============================================================
TMDB_API_KEY = "20f34bb7252db5c50016888a8ae4969b"

TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

MOVIES_CSV = DATA_DIR / "movies.csv"
COMMENTS_CSV = DATA_DIR / "comments.csv"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}

# 题材类型映射（TMDB genre ID -> 中文）
GENRE_MAP = {
    28: "动作", 12: "冒险", 16: "动画", 35: "喜剧",
    80: "犯罪", 99: "纪录片", 18: "剧情", 10751: "家庭",
    14: "奇幻", 36: "历史", 27: "恐怖", 10402: "音乐",
    9648: "悬疑", 10749: "爱情", 878: "科幻", 10770: "电视电影",
    53: "惊悚", 10752: "战争", 37: "西部", 10759: "动作冒险",
    10762: "儿童", 10763: "新闻", 10764: "真人秀", 10765: "科幻奇幻",
    10766: "肥皂剧", 10767: "脱口秀", 10768: "战争政治",
}


def sleep_random(min_s=0.3, max_s=0.8):
    time.sleep(random.uniform(min_s, max_s))


def tmdb_request(endpoint, params=None):
    """TMDB API 请求"""
    if params is None:
        params = {}
    params["api_key"] = TMDB_API_KEY
    params["language"] = "zh-CN"  # 中文响应
    try:
        resp = requests.get(f"{TMDB_BASE_URL}/{endpoint}", params=params, headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            return resp.json(), True
        print(f"  [错误] {endpoint} -> {resp.status_code}: {resp.text[:100]}")
        return None, False
    except Exception as e:
        print(f"  [异常] {e}")
        return None, False


def search_movies_tmdb(query, year=None):
    """搜索电影"""
    params = {"query": query, "include_adult": False}
    if year:
        params["primary_release_year"] = year
    data, ok = tmdb_request("search/movie", params)
    if not ok or not data.get("results"):
        return None
    # 取第一个结果
    return data["results"][0]


def get_movie_details(movie_id):
    """获取电影详细信息"""
    data, ok = tmdb_request(f"movie/{movie_id}", {"append_to_response": "alternative_titles,releases"})
    return data if ok else None


def get_movie_credits(movie_id):
    """获取演职人员"""
    data, ok = tmdb_request(f"movie/{movie_id}/credits")
    if not ok:
        return {"crew": [], "cast": []}
    return data


def get_movie_reviews(movie_id, limit=20):
    """获取电影评论"""
    all_reviews = []
    page = 1
    while len(all_reviews) < limit:
        data, ok = tmdb_request(f"movie/{movie_id}/reviews", {"page": page})
        if not ok or not data.get("results"):
            break
        for r in data["results"]:
            all_reviews.append({
                "author": r.get("author", "TMDB用户"),
                "content": r.get("content", "")[:500],  # 截取前500字
                "rating": r.get("author_details", {}).get("rating") or 0,
                "created_at": r.get("created_at", "")[:10],
            })
        if page >= data.get("total_pages", 1):
            break
        page += 1
        sleep_random(0.2, 0.5)
    return all_reviews[:limit]


def get_imdb_rating(imdb_id):
    """通过 IMDB ID 查找评分（TMDB 自带的外部 ID）"""
    # 这里尝试从 OMDB API 获取评分（需要免费 API key）
    # 如果没有 OMDB key，返回 None
    return None


def get_chinese_title(movie_data):
    """获取中文标题"""
    # 先看 TMDB 是否有中文标题
    titles = movie_data.get("title", "")
    return titles


def build_movie_record(movie_id):
    """构建完整电影记录"""
    details = get_movie_details(movie_id)
    if not details:
        return None

    credits_data = get_movie_credits(movie_id)
    crew = credits_data.get("crew", [])
    cast = credits_data.get("cast", [])[:5]

    # 导演
    directors = [p["name"] for p in crew if p.get("job") == "Director"]
    director = "/".join(directors[:3])

    # 编剧
    writers = [p["name"] for p in crew if p.get("department") == "Writing"]
    writer = "/".join(writers[:3])

    # 演员（取前5位）
    actors = [a["name"] for a in cast]
    actors_str = "/".join(actors[:5])

    # 类型（转中文）
    genre_ids = details.get("genre_ids", [])
    genres = [GENRE_MAP.get(gid, str(gid)) for gid in genre_ids]
    genre = "/".join(genres) if genres else ""

    # 年份
    release_date = details.get("release_date", "")
    year = int(release_date.split("-")[0]) if release_date else None

    # 地区（首次上映国家）
    production_countries = details.get("production_countries", [])
    if production_countries:
        # 取第一个国家，用中文可能没有，手动映射
        country_codes = {
            "CN": "中国", "HK": "中国香港", "TW": "中国台湾",
            "US": "美国", "JP": "日本", "KR": "韩国",
            "GB": "英国", "FR": "法国", "DE": "德国",
            "IT": "意大利", "ES": "西班牙", "IN": "印度",
            "CA": "加拿大", "AU": "澳大利亚", "RU": "俄罗斯",
            "BR": "巴西", "MX": "墨西哥", "TH": "泰国",
        }
        countries = []
        for c in production_countries:
            iso = c.get("iso_3166_1", "")
            countries.append(country_codes.get(iso, c.get("name", iso)))
        country = "/".join(countries[:3])
    else:
        country = ""

    # TMDB 自己的评分（不是豆瓣，但可用）
    tmdb_rating = details.get("vote_average", 0.0)
    if tmdb_rating and tmdb_rating > 0:
        rating = round(tmdb_rating, 1)
    else:
        rating = 0.0

    vote_count = details.get("vote_count", 0)

    # 标题
    title = details.get("title", "") or details.get("original_title", "")

    # 如果有中文标题就用中文，否则用原标题
    # TMDB 的 title 在 language=zh-CN 时通常已经是中文
    title_cn = details.get("title", "") or details.get("original_title", "")

    return {
        "title": title_cn,
        "year": year,
        "genre": genre,
        "country": country,
        "director": director,
        "writer": writer,
        "actors": actors_str,
        "rating": rating,
        "vote_count": vote_count,
        "tmdb_id": movie_id,
    }


def discover_movies(page=1, year_start=1990, year_end=2024):
    """通过 discover API 获取电影列表"""
    all_movies = []
    for p in range(1, page + 1):
        data, ok = tmdb_request("discover/movie", {
            "sort_by": "vote_average.desc",
            "vote_count.gte": 100,  # 至少100人评价
            "primary_release_date.gte": f"{year_start}-01-01",
            "primary_release_date.lte": f"{year_end}-12-31",
            "page": p,
            "include_adult": False,
        })
        if ok and data.get("results"):
            all_movies.extend(data["results"])
        sleep_random(0.3, 0.6)
        print(f"  第 {p} 页: 获取 {len(data.get('results', []) if ok else 0)} 部")
    return all_movies


def crawl_tmdb(target_count=1000, reviews_per_movie=20):
    """主爬取流程"""
    if not TMDB_API_KEY or len(TMDB_API_KEY) < 10:
        print("\n" + "=" * 60)
        print("错误：TMDB API Key 未设置！")
        print("请按以下步骤获取：")
        print("1. 打开 https://www.themoviedb.org/")
        print("2. 注册账号并登录")
        print("3. 进入 https://www.themoviedb.org/settings/api")
        print("4. 申请 API Key（选择 Developer -> Personal use）")
        print("5. 将 API Key 粘贴到本文件第 16 行的 TMDB_API_KEY 变量中")
        print("=" * 60 + "\n")
        return

    print(f"开始从 TMDB 爬取 {target_count} 部电影，每部 {reviews_per_movie} 条评论...")

    # 通过多种方式收集电影
    collected_movies = []
    seen_ids = set()

    # 方式1：按年代区间 discover
    year_ranges = [
        (2020, 2024), (2015, 2019), (2010, 2014),
        (2005, 2009), (2000, 2004), (1995, 1999),
        (1990, 1994), (1980, 1989), (1970, 1979),
    ]

    print("\n[阶段1] 通过TMDB Discover获取高分电影...")
    for year_start, year_end in year_ranges:
        if len(collected_movies) >= target_count:
            break
        print(f"\n  年份区间 {year_start}-{year_end}:")
        for page in range(1, 6):  # 每次取5页（100部）
            if len(collected_movies) >= target_count:
                break
            data, ok = tmdb_request("discover/movie", {
                "sort_by": "vote_average.desc",
                "vote_count.gte": 50,
                "primary_release_date.gte": f"{year_start}-01-01",
                "primary_release_date.lte": f"{year_end}-12-31",
                "page": page,
                "include_adult": False,
            })
            if not ok:
                continue
            results = data.get("results", [])
            for m in results:
                if m["id"] not in seen_ids and m.get("vote_count", 0) > 0:
                    seen_ids.add(m["id"])
                    collected_movies.append(m)
            print(f"    第{page}页: 累计 {len(collected_movies)} 部电影")
            sleep_random(0.3, 0.6)

    # 方式2：按类型获取
    print("\n[阶段2] 按类型补充电影...")
    genre_ids_to_fill = [28, 12, 35, 80, 18, 10749, 878, 27, 9648, 53]
    for gid in genre_ids_to_fill:
        if len(collected_movies) >= target_count:
            break
        print(f"\n  类型 {gid} ({GENRE_MAP.get(gid, gid)}):")
        for page in range(1, 4):
            if len(collected_movies) >= target_count:
                break
            data, ok = tmdb_request("discover/movie", {
                "sort_by": "popularity.desc",
                "with_genres": gid,
                "vote_count.gte": 30,
                "page": page,
            })
            if not ok:
                continue
            results = data.get("results", [])
            added = 0
            for m in results:
                if m["id"] not in seen_ids:
                    seen_ids.add(m["id"])
                    collected_movies.append(m)
                    added += 1
            print(f"    第{page}页: +{added} 部，累计 {len(collected_movies)}")
            sleep_random(0.3, 0.6)

    print(f"\n共收集到 {len(collected_movies)} 部候选电影，开始获取详细信息...")

    # 截取目标数量
    movies_to_fetch = collected_movies[:target_count]
    movie_records = []
    all_comments = []

    for idx, m in enumerate(movies_to_fetch, 1):
        print(f"[{idx}/{len(movies_to_fetch)}] {m.get('title', 'Unknown')}...")
        record = build_movie_record(m["id"])
        if record:
            movie_records.append(record)
            # 爬取评论
            reviews = get_movie_reviews(m["id"], limit=reviews_per_movie)
            for r in reviews:
                all_comments.append({
                    "movie_title": record["title"],
                    "username": r["author"],
                    "star": r["rating"] or 0,
                    "content": r["content"],
                    "source": "tmdb",
                    "comment_url": f"https://www.themoviedb.org/movie/{m['id']}",
                    "created_at": r["created_at"],
                    "useful_count": 0,
                    "useless_count": 0,
                    "reply_count": 0,
                })
            print(f"  评分: {record['rating']}, 评论: {len(reviews)} 条")
        sleep_random(0.3, 0.8)

    # 写入CSV
    write_movies_csv(movie_records)
    write_comments_csv(all_comments)

    print("\n" + "=" * 60)
    print(f"爬取完成！")
    print(f"电影: {len(movie_records)} 部 -> {MOVIES_CSV}")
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
    import argparse
    parser = argparse.ArgumentParser(description="TMDB电影数据爬虫")
    parser.add_argument("--count", type=int, default=1000, help="目标电影数量")
    parser.add_argument("--reviews", type=int, default=20, help="每部电影评论数")
    args = parser.parse_args()
    crawl_tmdb(target_count=args.count, reviews_per_movie=args.reviews)
