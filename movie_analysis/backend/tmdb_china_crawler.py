"""TMDB API 中国电影爬虫 - 按评分从高到低获取100部中国电影。

用法：
    python tmdb_china_crawler.py --count 100
"""
import csv
import sys
import time
from pathlib import Path

import requests

TMDB_API_KEY = "20f34bb7252db5c50016888a8ae4969b"
TMDB_BASE_URL = "https://api.themoviedb.org/3"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

MOVIES_CSV = DATA_DIR / "movies.csv"
COMMENTS_CSV = DATA_DIR / "comments.csv"

GENRE_MAP = {
    28: "动作", 12: "冒险", 16: "动画", 35: "喜剧",
    80: "犯罪", 99: "纪录片", 18: "剧情", 10751: "家庭",
    14: "奇幻", 36: "历史", 27: "恐怖", 10402: "音乐",
    9648: "悬疑", 10749: "爱情", 878: "科幻",
    53: "惊悚", 10752: "战争", 37: "西部",
}

COUNTRY_MAP = {
    "CN": "中国", "HK": "中国香港", "TW": "中国台湾",
    "US": "美国", "JP": "日本", "KR": "韩国",
    "GB": "英国", "FR": "法国", "DE": "德国",
    "IT": "意大利", "ES": "西班牙", "IN": "印度",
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


def get_chinese_movies(count=100):
    """获取中国电影（含中国大陆、香港、台湾）"""
    all_movies = []
    seen_ids = set()
    
    # 中国大陆电影
    log("[阶段1] 获取中国大陆电影...")
    for page in range(1, 10):
        if len(all_movies) >= count:
            break
        data, ok = tmdb_request("discover/movie", {
            "sort_by": "vote_average.desc",
            "vote_count.gte": 50,
            "with_origin_country": "CN",
            "page": page,
        })
        if ok and data.get("results"):
            for m in data["results"]:
                if m["id"] not in seen_ids:
                    seen_ids.add(m["id"])
                    all_movies.append(m)
        log(f"  第{page}页: 累计 {len(all_movies)} 部")
        time.sleep(0.3)
    
    # 中国香港电影
    log("\n[阶段2] 获取中国香港电影...")
    for page in range(1, 6):
        if len(all_movies) >= count:
            break
        data, ok = tmdb_request("discover/movie", {
            "sort_by": "vote_average.desc",
            "vote_count.gte": 30,
            "with_origin_country": "HK",
            "page": page,
        })
        if ok and data.get("results"):
            for m in data["results"]:
                if m["id"] not in seen_ids:
                    seen_ids.add(m["id"])
                    all_movies.append(m)
        log(f"  第{page}页: 累计 {len(all_movies)} 部")
        time.sleep(0.3)
    
    # 中国台湾电影
    log("\n[阶段3] 获取中国台湾电影...")
    for page in range(1, 5):
        if len(all_movies) >= count:
            break
        data, ok = tmdb_request("discover/movie", {
            "sort_by": "vote_average.desc",
            "vote_count.gte": 20,
            "with_origin_country": "TW",
            "page": page,
        })
        if ok and data.get("results"):
            for m in data["results"]:
                if m["id"] not in seen_ids:
                    seen_ids.add(m["id"])
                    all_movies.append(m)
        log(f"  第{page}页: 累计 {len(all_movies)} 部")
        time.sleep(0.3)
    
    # 按评分排序
    all_movies.sort(key=lambda x: x.get("vote_average", 0), reverse=True)
    return all_movies[:count]


def get_movie_details(movie_id):
    data, ok = tmdb_request(f"movie/{movie_id}", {"append_to_response": "credits"})
    return data if ok else None


def build_movie_record(movie_id):
    details = get_movie_details(movie_id)
    if not details:
        return None

    title = details.get("title", "") or details.get("original_title", "")
    release_date = details.get("release_date", "")
    year = int(release_date.split("-")[0]) if release_date else None

    genres = details.get("genres", [])
    genre = "/".join([g["name"] for g in genres[:4]])

    countries = details.get("production_countries", [])
    country_list = []
    for c in countries[:3]:
        iso = c.get("iso_3166_1", "")
        country_list.append(COUNTRY_MAP.get(iso, c.get("name", iso)))
    country = "/".join(country_list) if country_list else ""

    crew = details.get("credits", {}).get("crew", []) if details.get("credits") else []
    directors = [p["name"] for p in crew if p.get("job") == "Director"]
    director = "/".join(directors[:3])

    writers = [p["name"] for p in crew if p.get("department") == "Writing"]
    writer = "/".join(writers[:3])

    cast = details.get("credits", {}).get("cast", []) if details.get("credits") else []
    actors = "/".join([a["name"] for a in cast[:5]])

    rating = details.get("vote_average", 0.0)
    rating = round(rating, 1) if rating else 0.0
    vote_count = details.get("vote_count", 0)

    return {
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


def crawl_chinese_movies(count=100):
    log(f"=" * 60)
    log(f"开始从TMDB爬取 {count} 部中国电影（按评分排序）...")
    log(f"=" * 60)

    movies_list = get_chinese_movies(count)
    log(f"\n共收集 {len(movies_list)} 部候选电影，开始获取详情...")

    records = []
    for idx, m in enumerate(movies_list, 1):
        title = m.get("title", f"Movie-{m['id']}")
        log(f"[{idx}/{len(movies_list)}] {title}")
        
        record = build_movie_record(m["id"])
        if record:
            records.append(record)
            log(f"  评分: {record['rating']}, 评价人数: {record['vote_count']}")
        time.sleep(0.4)

    # 按评分排序
    records.sort(key=lambda x: x["rating"], reverse=True)

    # 写入CSV
    headers = ["title", "year", "genre", "country", "director", "writer", "actors", "rating", "vote_count"]
    with MOVIES_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for r in records:
            writer.writerow({k: r.get(k, "") for k in headers})

    log(f"\n" + "=" * 60)
    log(f"爬取完成！")
    log(f"电影: {len(records)} 部 -> {MOVIES_CSV}")
    log(f"评分最高: {records[0]['title']} ({records[0]['rating']}分)")
    log(f"=" * 60)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=100)
    args = parser.parse_args()
    crawl_chinese_movies(count=args.count)
