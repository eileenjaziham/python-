"""将douban_all_movies.csv数据导入MySQL数据库。"""
import csv
import sys
from pathlib import Path

import pymysql

# 数据库配置
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "hfj51632",  # 豆瓣数据密码
    "charset": "utf8mb4",
}

BASE_DIR = Path(__file__).resolve().parent.parent
DOUBAN_CSV = Path("D:/虚拟机/movie_analysis/douban_all_movies.csv")


def get_connection():
    """连接数据库"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        return conn
    except pymysql.Error as e:
        print(f"数据库连接失败: {e}")
        print("请检查 config.py 中的密码配置")
        return None


def truncate_and_import():
    """清空并导入豆瓣数据"""
    conn = get_connection()
    if not conn:
        return

    try:
        with conn.cursor() as cursor:
            # 使用数据库
            cursor.execute("USE movie_analysis")

            # 清空现有数据
            print("清空现有 movie 数据...")
            cursor.execute("DELETE FROM movie")

            # 读取CSV
            print(f"读取 {DOUBAN_CSV} ...")
            movies = []
            with DOUBAN_CSV.open("r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    movies.append(row)

            print(f"共 {len(movies)} 条电影数据")

            # 插入数据
            print("开始导入数据库...")
            inserted = 0
            for m in movies:
                try:
                    # 提取年份
                    release_date = m.get("release_date", "") or ""
                    year = None
                    if release_date:
                        year_str = release_date.split("-")[0]
                        if year_str.isdigit():
                            year = int(year_str)

                    # 提取评价人数
                    vote_count = m.get("total_ratings", "0") or "0"
                    vote_count = int(vote_count) if vote_count.isdigit() else 0

                    # 评分
                    rating = float(m.get("rating") or 0)

                    sql = """
                    INSERT INTO movie (title, year, genre, country, director, writer, actors, rating, vote_count)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    cursor.execute(sql, (
                        m.get("title", ""),
                        year,
                        m.get("genres", ""),
                        m.get("countries", ""),
                        m.get("directors", ""),
                        m.get("screenwriters", ""),
                        m.get("actors", ""),
                        rating,
                        vote_count,
                    ))
                    inserted += 1
                except Exception as e:
                    print(f"  插入失败 {m.get('title')}: {e}")

            conn.commit()
            print(f"\n成功导入 {inserted} 条电影数据！")

            # 验证
            cursor.execute("SELECT COUNT(*) FROM movie")
            count = cursor.fetchone()[0]
            print(f"数据库 movie 表共 {count} 条记录")

    finally:
        conn.close()


if __name__ == "__main__":
    truncate_and_import()
