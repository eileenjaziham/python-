"""将DMSC.csv真实豆瓣评论导入数据库。

DMSC.csv包含200万+条豆瓣电影评论，与movie_analysis数据库中的电影匹配后导入。
"""
import csv
import time
from pathlib import Path

import pymysql

DMSC_CSV = Path(r"D:\虚拟机\student-rating-master\DMSC.csv")
BASE_DIR = Path(__file__).resolve().parent.parent
COMMENTS_CSV = BASE_DIR / "data" / "comments.csv"

BATCH_SIZE = 1000

def main():
    print("=" * 60)
    print("导入DMSC真实豆瓣评论")
    print("=" * 60)
    
    # 连接数据库
    conn = pymysql.connect(
        host="localhost",
        user="root",
        password="hfj51632",
        database="movie_analysis",
        charset="utf8mb4"
    )
    
    try:
        with conn.cursor() as cursor:
            # 清空现有评论
            cursor.execute("DELETE FROM movie_comment")
            print("已清空现有评论")
            
            # 获取所有电影名称（用于匹配）
            cursor.execute("SELECT title FROM movie")
            movie_titles = set(row[0] for row in cursor.fetchall())
            print(f"数据库中有 {len(movie_titles)} 部电影")
            
            # 读取DMSC CSV
            print(f"读取 {DMSC_CSV} ...")
            
            imported = 0
            skipped = 0
            batch = []
            
            for idx, row in enumerate(csv.DictReader(DMSC_CSV.open("r", encoding="utf-8-sig"))):
                if idx > 0 and idx % 100000 == 0:
                    print(f"已处理 {idx} 条DMSC数据...")
                
                movie_name = row.get("Movie_Name_CN", "").strip()
                
                # 只导入匹配的评论
                if movie_name not in movie_titles:
                    skipped += 1
                    continue
                
                # 转换星级
                star_str = row.get("Star", "0").strip()
                try:
                    star = int(float(star_str)) if star_str else 0
                except:
                    star = 0
                
                # 转换点赞数
                like_str = row.get("Like", "0").strip()
                try:
                    like = int(float(like_str)) if like_str else 0
                except:
                    like = 0
                
                batch.append((
                    movie_name,
                    row.get("Username", "").strip() or "豆瓣用户",
                    star,
                    row.get("Comment", "").strip(),
                    "douban",
                    "",
                    row.get("Date", "").strip(),
                    like,
                    0,
                    0,
                ))
                
                # 批量插入
                if len(batch) >= BATCH_SIZE:
                    sql = """
                    INSERT INTO movie_comment 
                    (movie_title, username, star, content, source, comment_url, created_at, useful_count, useless_count, reply_count)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    cursor.executemany(sql, batch)
                    imported += len(batch)
                    batch = []
                    
                    if imported % 10000 == 0:
                        conn.commit()
                        print(f"已导入 {imported} 条评论 (跳过 {skipped} 条)")
            
            # 插入剩余数据
            if batch:
                sql = """
                INSERT INTO movie_comment 
                (movie_title, username, star, content, source, comment_url, created_at, useful_count, useless_count, reply_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                cursor.executemany(sql, batch)
                imported += len(batch)
            
            conn.commit()
            
            print(f"\n导入完成！")
            print(f"成功导入: {imported} 条评论")
            print(f"跳过（电影不匹配）: {skipped} 条")
            
            # 验证
            cursor.execute("SELECT COUNT(*) FROM movie_comment")
            count = cursor.fetchone()[0]
            print(f"数据库中评论总数: {count}")
            
            # 显示每部电影的评论数
            cursor.execute("""
                SELECT movie_title, COUNT(*) as cnt 
                FROM movie_comment 
                GROUP BY movie_title 
                ORDER BY cnt DESC 
                LIMIT 10
            """)
            top_movies = cursor.fetchall()
            print(f"\n评论最多的10部电影:")
            for title, cnt in top_movies:
                print(f"  {title}: {cnt} 条")
            
    finally:
        conn.close()
    
    print("\n完成！")

if __name__ == "__main__":
    main()
