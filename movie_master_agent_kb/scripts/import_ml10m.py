"""Build RAG knowledge base from ml-10M100K dataset."""
import csv
import json
from pathlib import Path
from collections import defaultdict


ROOT_DIR = Path(__file__).resolve().parents[1]
ML_10M_DIR = ROOT_DIR.parent / "ml-10M100K"
OUTPUT_JSONL = ROOT_DIR / "data" / "raw" / "movies_ml10m.jsonl"


def parse_movies_dat(filepath):
    """Parse movies.dat file."""
    movies = {}
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("::")
            if len(parts) >= 3:
                movie_id = int(parts[0])
                title_year = parts[1]
                genres = parts[2]
                
                # Extract year from title (e.g., "Toy Story (1995)")
                year = 0
                if title_year.endswith(")"):
                    idx = title_year.rfind("(")
                    if idx > 0:
                        try:
                            year = int(title_year[idx+1:-1])
                            title = title_year[:idx].strip()
                        except ValueError:
                            title = title_year
                else:
                    title = title_year
                
                movies[movie_id] = {
                    "movie_id": movie_id,
                    "title": title,
                    "year": year,
                    "genres": genres.split("|")
                }
    return movies


def parse_ratings_dat(filepath):
    """Parse ratings.dat file and compute statistics."""
    ratings = defaultdict(list)
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("::")
            if len(parts) >= 4:
                user_id = int(parts[0])
                movie_id = int(parts[1])
                rating = float(parts[2])
                timestamp = int(parts[3])
                ratings[movie_id].append(rating)
    
    # Compute statistics
    stats = {}
    for movie_id, rating_list in ratings.items():
        n = len(rating_list)
        avg_rating = sum(rating_list) / n if n > 0 else 0
        stats[movie_id] = {
            "vote_count": n,
            "avg_rating": round(avg_rating, 1),
            "ratings": rating_list
        }
    return stats


def parse_tags_dat(filepath):
    """Parse tags.dat file."""
    tags = defaultdict(list)
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("::")
            if len(parts) >= 4:
                user_id = int(parts[0])
                movie_id = int(parts[1])
                tag = parts[2]
                timestamp = int(parts[3])
                tags[movie_id].append(tag)
    return tags


def heat_level(vote_count):
    """Map vote count to popularity label."""
    if vote_count >= 10000:
        return "超高热度"
    if vote_count >= 5000:
        return "高热度"
    if vote_count >= 1000:
        return "中等热度"
    return "小众关注"


def rating_level(rating):
    """Map rating to recommendation label."""
    if rating >= 4.5:
        return "大师级高分电影"
    if rating >= 4.0:
        return "高口碑电影"
    if rating >= 3.5:
        return "值得一看"
    return "争议或普通作品"


def main():
    """Process ml-10M100K dataset into RAG knowledge base format."""
    print("正在解析 ml-10M100K 数据集...")
    
    # Parse all data files
    movies = parse_movies_dat(ML_10M_DIR / "movies.dat")
    print(f"解析电影数据：{len(movies)} 部")
    
    ratings = parse_ratings_dat(ML_10M_DIR / "ratings.dat")
    print(f"解析评分数据：{len(ratings)} 部电影有评分")
    
    tags = parse_tags_dat(ML_10M_DIR / "tags.dat")
    print(f"解析标签数据：{len(tags)} 部电影有标签")
    
    # Build knowledge base records
    records = []
    for movie_id, movie in movies.items():
        rating_stats = ratings.get(movie_id, {})
        movie_tags = tags.get(movie_id, [])
        
        record = {
            "source": "ml-10M100K",
            "title": movie["title"],
            "year": movie["year"],
            "genre": ", ".join(movie["genres"]),
            "country": "未知",
            "director": "",
            "writer": "",
            "actors": "",
            "rating": rating_stats.get("avg_rating", 0),
            "vote_count": rating_stats.get("vote_count", 0),
            "douban_url": f"https://www.douban.com/search?q={movie['title']}",
            "tags": movie_tags,
            "comments": [],
            "professional_reviews": [],
            "rating_level": rating_level(rating_stats.get("avg_rating", 0)),
            "heat_level": heat_level(rating_stats.get("vote_count", 0)),
            "retrieval_text": f"{movie['title']} {', '.join(movie['genres'])} {' '.join(movie_tags)}"
        }
        records.append(record)
    
    # Write output
    OUTPUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSONL, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    
    print(f"\n处理完成！")
    print(f"输出文件：{OUTPUT_JSONL}")
    print(f"总电影数：{len(records)}")
    print(f"有评分的电影：{len([r for r in records if r['vote_count'] > 0])}")
    print(f"有标签的电影：{len([r for r in records if r['tags']])}")
    
    # Print some statistics
    avg_votes = sum(r["vote_count"] for r in records) / len([r for r in records if r["vote_count"] > 0])
    avg_rating = sum(r["rating"] for r in records) / len([r for r in records if r["rating"] > 0])
    print(f"\n统计信息：")
    print(f"平均评价人数：{int(avg_votes)}")
    print(f"平均评分：{avg_rating:.2f}/5.0")


if __name__ == "__main__":
    main()