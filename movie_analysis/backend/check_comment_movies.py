"""查看movie_comment表中的电影列表"""
import pymysql

conn = pymysql.connect(
    host="localhost",
    user="root",
    password="hfj51632",
    database="movie_analysis",
    charset="utf8mb4"
)

cursor = conn.cursor()

# 获取所有有评论的电影
cursor.execute("""
    SELECT movie_title, COUNT(*) as cnt
    FROM movie_comment
    GROUP BY movie_title
    ORDER BY cnt DESC
""")
movies = cursor.fetchall()

print(f"有评论的电影数量: {len(movies)}")
print()
print("所有有评论的电影:")
for title, cnt in movies:
    print(f"  {title}: {cnt}条")

conn.close()
