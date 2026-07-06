"""TMDB API 爬虫 - 优化版获取1000部电影+评论（重点热门电影）。

策略：
1. 获取TMDB热门电影（popular = 评论更多）
2. 分页获取，确保多样性
3. 实时保存进度
4. 每完成10部显示一次进度
"""
import csv
import sys
import time
from pathlib import Path

import requests

# API Key
TMDB_API_KEY = "20f34bb7252db5c50016888a8ae4969b"
TMDB_BASE_URL = "https://api.themoviedb.org/3"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

MOVIES_CSV = DATA_DIR / "movies.csv"
COMMENTS_CSV = DATA_DIR / "comments.csv"

# 题材类型映射
GENRE_MAP = {
    28: "动作", 12: "冒险", 16: "动画", 35: "喜剧",
    80: "犯罪", 99: "纪录片", 18: "剧情", 10751: "家庭",
    14: "奇幻", 36: "历史", 27: "恐怖", 10402: "音乐",
    9648: "悬疑", 10749: "爱情", 878: "科幻", 10770: "电视电影",
    53: "惊悚", 10752: "战争", 37: "西部",
}

# 国家代码映射
COUNTRY_MAP = {
    "CN": "中国", "HK": "中国香港", "TW": "中国台湾",
    "US": "美国", "JP": "日本", "KR": "韩国",
    "GB": "英国", "FR": "法国", "DE": "德国",
    "IT": "意大利", "ES": "西班牙", "IN": "印度",
    "CA": "加拿大", "AU": "澳大利亚", "RU": "俄罗斯",
    "BR": "巴西", "MX": "墨西哥", "TH": "泰国",
    "SE": "瑞典", "NL": "荷兰", "NO": "挪威",
    "DK": "丹麦", "FI": "芬兰", "PL": "波兰",
    "AR": "阿根廷", "NZ": "新西兰", "IE": "爱尔兰",
}


def log(msg):
    print(msg, flush=True)


def tmdb_request(endpoint, params=None):
    if params is None:
        params = {}
    params["api_key"] = TMDB_API_KEY
    params["language"] = "zh-CN"
    try:
        resp = requests.get(f"{TMDB_BASE_URL}/{endpoint}", params=params, timeout=20)
        if resp.status_code == 200:
            return resp.json(), True
        log(f"  [错误] {endpoint} -> {resp.status_code}")
        return None, False
    except Exception as e:
        log(f"  [异常] {e}")
        return None, False


def get_popular_movies(pages=20):
    """获取热门电影列表"""
    all_movies = []
    log(f"\n[阶段1] 获取TMDB热门电影 (共{pages}页)...")
    for page in range(1, pages + 1):
        data, ok = tmdb_request("movie/popular", {"page": page})
        if ok and data.get("results"):
            all_movies.extend(data["results"])
            log(f"  第{page}页: 累计 {len(all_movies)} 部电影")
        time.sleep(0.3)
    return all_movies


def get_top_rated_movies(pages=10):
    """获取高分电影"""
    all_movies = []
    log(f"\n[阶段2] 获取TMDB高分电影 (共{pages}页)...")
    for page in range(1, pages + 1):
        data, ok = tmdb_request("movie/top_rated", {"page": page})
        if ok and data.get("results"):
            all_movies.extend(data["results"])
            log(f"  第{page}页: 累计 {len(all_movies)} 部电影")
        time.sleep(0.3)
    return all_movies


def get_now_playing_movies(pages=3):
    """获取正在上映的电影"""
    all_movies = []
    log("\n[阶段3] 获取正在上映的电影...")
    for page in range(1, pages + 1):
        data, ok = tmdb_request("movie/now_playing", {"page": page})
        if ok and data.get("results"):
            all_movies.extend(data["results"])
            log(f"  第{page}页: 累计 {len(all_movies)} 部电影")
        time.sleep(0.3)
    return all_movies


def get_movie_details(movie_id):
    """获取电影详细信息"""
    data, ok = tmdb_request(f"movie/{movie_id}", {"append_to_response": "credits"})
    return data if ok else None


def get_movie_reviews(movie_id, limit=20):
    """获取电影评论"""
    all_reviews = []
    for page in range(1, 4):
        data, ok = tmdb_request(f"movie/{movie_id}/reviews", {"page": page})
        if not ok or not data.get("results"):
            break
        for r in data["results"]:
            rating = 0
            if r.get("author_details") and r["author_details"].get("rating"):
                rating = r["author_details"]["rating"]
            all_reviews.append({
                "author": r.get("author", "TMDB用户"),
                "content": r.get("content", "")[:500],
                "rating": rating,
                "created_at": r.get("created_at", "")[:10],
            })
        if page >= data.get("total_pages", 1):
            break
        time.sleep(0.2)
    return all_reviews[:limit]


def build_movie_record(movie_id):
    """构建电影记录"""
    details = get_movie_details(movie_id)
    if not details:
        return None, None, None

    # 基本信息
    title = details.get("title", "") or details.get("original_title", "")

    # 年份
    release_date = details.get("release_date", "")
    year = int(release_date.split("-")[0]) if release_date else None

    # 类型
    genres = details.get("genres", [])
    genre = "/".join([g["name"] for g in genres[:4]])

    # 国家
    countries = details.get("production_countries", [])
    country_list = []
    for c in countries[:3]:
        iso = c.get("iso_3166_1", "")
        country_list.append(COUNTRY_MAP.get(iso, c.get("name", iso)))
    country = "/".join(country_list) if country_list else ""

    # 导演
    crew = details.get("credits", {}).get("crew", []) if details.get("credits") else []
    directors = [p["name"] for p in crew if p.get("job") == "Director"]
    director = "/".join(directors[:3])

    # 编剧
    writers = [p["name"] for p in crew if p.get("department") == "Writing"]
    writer = "/".join(writers[:3])

    # 演员
    cast = details.get("credits", {}).get("cast", []) if details.get("credits") else []
    actors = "/".join([a["name"] for a in cast[:5]])

    # 评分
    rating = details.get("vote_average", 0.0)
    rating = round(rating, 1) if rating else 0.0
    vote_count = details.get("vote_count", 0)

    record = {
        "title": title,
        "year": year,
        "genre": genre,
        "country": country,
        "director": director,
        "writer": writer,
        "actors": actors,
        "rating": rating,
        "vote_count": vote_count,
    }

    # 评论
    reviews = get_movie_reviews(movie_id, limit=20)
    comments = [{
        "movie_title": title,
        "username": r["author"],
        "star": r["rating"] or 0,
        "content": r["content"],
        "source": "tmdb",
        "comment_url": f"https://www.themoviedb.org/movie/{movie_id}",
        "created_at": r["created_at"],
        "useful_count": 0,
        "useless_count": 0,
        "reply_count": 0,
    } for r in reviews]

    return record, comments, details.get("id")


def save_partial(movies, comments, count):
    """保存部分结果"""
    headers = ["title", "year", "genre", "country", "director", "writer", "actors", "rating", "vote_count"]
    with MOVIES_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for m in movies:
            writer.writerow({k: m.get(k, "") for k in headers})

    c_headers = ["movie_title", "username", "star", "content", "source", "comment_url", "created_at", "useful_count", "useless_count", "reply_count"]
    with COMMENTS_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=c_headers)
        writer.writeheader()
        for c in comments:
            writer.writerow({k: c.get(k, "") for k in c_headers})

    log(f"  [进度保存] {len(movies)} 部电影, {len(comments)} 条评论")


def crawl_tmdb(target_count=1000):
    """主流程"""
    if not TMDB_API_KEY or len(TMDB_API_KEY) < 10:
        log("错误：API Key 未设置！")
        return

    log(f"=" * 60)
    log(f"开始从TMDB爬取 {target_count} 部电影...")
    log(f"=" * 60)

    # 收集电影列表
    all_list = []
    seen_ids = set()

    # 获取多种类型的电影
    for source_fn, pages in [
        (get_popular_movies, 20),
        (get_top_rated_movies, 10),
        (get_now_playing_movies, 3),
    ]:
        movies = source_fn(pages)
        for m in movies:
            if m["id"] not in seen_ids and m.get("vote_count", 0) > 10:
                seen_ids.add(m["id"])
                all_list.append(m)
        log(f"  当前共 {len(all_list)} 部候选")

    log(f"\n共收集 {len(all_list)} 部候选电影，开始获取详情...")

    # 取目标数量
    target_movies = all_list[:target_count]
    movie_records = []
    all_comments = []

    for idx, m in enumerate(target_movies, 1):
        title = m.get("title", f"Movie-{m['id']}")
        log(f"\n[{idx}/{len(target_movies)}] {title}...")

        record, comments, _ = build_movie_record(m["id"])

        if record:
            movie_records.append(record)
            all_comments.extend(comments)
            log(f"  评分: {record['rating']}, 评论: {len(comments)} 条")
        else:
            log(f"  获取详情失败")

        # 每50部保存一次
        if idx % 50 == 0:
            save_partial(movie_records, all_comments, idx)
            log(f"\n  *** 已完成 {idx}/{len(target_movies)} ({idx*100//len(target_movies)}%) ***")

        time.sleep(0.4)

    # 最终保存
    save_partial(movie_records, all_comments, len(movie_records))

    log(f"\n" + "=" * 60)
    log(f"爬取完成！")
    log(f"电影: {len(movie_records)} 部 -> {MOVIES_CSV}")
    log(f"评论: {len(all_comments)} 条 -> {COMMENTS_CSV}")
    log(f"=" * 60)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=1000)
    args = parser.parse_args()
    crawl_tmdb(target_count=args.count)
