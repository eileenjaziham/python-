"""检查评论匹配情况"""
import pymysql

conn = pymysql.connect(
    host="localhost",
    user="root",
    password="hfj51632",
    database="movie_analysis",
    charset="utf8mb4"
)

cursor = conn.cursor()

# 检查电影表中的电影名
cursor.execute("SELECT title FROM movie WHERE title LIKE '%疯狂动物城%' LIMIT 3")
movies = cursor.fetchall()
print("movie表中的电影名:")
for m in movies:
    print(f"  [{m[0]}]")

# 检查评论表中的电影名
cursor.execute("SELECT DISTINCT movie_title FROM movie_comment WHERE movie_title LIKE '%疯狂动物城%' LIMIT 3")
comments = cursor.fetchall()
print()
print("movie_comment表中的电影名:")
for c in comments:
    print(f"  [{c[0]}]")

# 检查评论数量
cursor.execute("SELECT COUNT(DISTINCT movie_title) FROM movie_comment")
print()
print("评论表中独立电影数:", cursor.fetchone()[0])

cursor.execute("SELECT COUNT(*) FROM movie_comment")
print("评论总条数:", cursor.fetchone()[0])

# 测试直接查询一部电影
cursor.execute("SELECT * FROM movie_comment WHERE movie_title = '我不是药神' LIMIT 3")
test = cursor.fetchall()
print()
print("测试查询 '我不是药神' 的评论:", len(test), "条")

conn.close()
