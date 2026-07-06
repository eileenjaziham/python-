"""TMDB 数据合并工具 - 合并全球电影和中国电影。

用法：
    python merge_data.py
"""
import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

MOVIES_CSV = DATA_DIR / "movies.csv"

def read_movies():
    """读取现有电影数据"""
    if not MOVIES_CSV.exists():
        print("没有找到 movies.csv")
        return []
    
    movies = []
    with MOVIES_CSV.open("r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            movies.append(row)
    return movies

def write_movies(movies):
    """写入电影数据"""
    headers = ["title", "year", "genre", "country", "director", "writer", "actors", "rating", "vote_count"]
    with MOVIES_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for m in movies:
            writer.writerow({k: m.get(k, "") for k in headers})

def main():
    movies = read_movies()
    print(f"当前 movies.csv 有 {len(movies)} 部电影")
    
    # 显示当前数据
    if movies:
        print("\n当前数据前10部:")
        for i, m in enumerate(movies[:10], 1):
            print(f"  {i}. {m['title']} ({m['year']}) - {m['rating']}")

if __name__ == "__main__":
    main()
