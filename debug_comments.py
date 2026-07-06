"""Debug comment content."""
import pymysql


def get_connection():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='hfj51632',
        database='movie_analysis',
        charset='utf8mb4'
    )


conn = get_connection()
cur = conn.cursor()

# Get sample comments
cur.execute('SELECT content FROM movie_comment LIMIT 10')
rows = cur.fetchall()

print("数据库评论样本:")
for i, row in enumerate(rows):
    content = row[0]
    print(f"\n--- 评论 {i+1} ---")
    print(f"类型: {type(content)}")
    print(f"内容: {repr(content[:200]) if content else None}")
    print(f"解码尝试: ", end="")
    try:
        print(content[:100])
    except:
        print("解码失败")

conn.close()

# Also check CSV
import csv
print("\n\nCSV评论样本:")
try:
    with open('movie_analysis/data/comments.csv', 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if i >= 3:
                break
            print(f"\n--- CSV评论 {i+1} ---")
            print(f"内容: {row.get('content', '')[:200]}")
except Exception as e:
    print(f"读取CSV失败: {e}")