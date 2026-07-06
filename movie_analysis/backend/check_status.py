import pymysql

conn = pymysql.connect(
    host='localhost',
    user='root',
    password='hfj51632',
    database='movie_analysis',
    charset='utf8mb4'
)
cur = conn.cursor()

cur.execute('SELECT COUNT(*) FROM movie_comment')
print('评论总数:', cur.fetchone()[0])

cur.execute('SELECT COUNT(DISTINCT movie_title) FROM movie_comment')
print('有评论的电影数:', cur.fetchone()[0])

cur.execute('SELECT movie_title, COUNT(*) as cnt FROM movie_comment GROUP BY movie_title ORDER BY cnt DESC LIMIT 5')
print('\nTop5评论最多的电影:')
for row in cur.fetchall():
    print(f'  {row[0]}: {row[1]}条')

conn.close()