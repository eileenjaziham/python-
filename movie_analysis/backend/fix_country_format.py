"""统一电影数据格式：将地区字段中的 / 替换为逗号"""
import pymysql

conn = pymysql.connect(
    host='localhost',
    user='root',
    password='hfj51632',
    database='movie_analysis',
    charset='utf8mb4'
)

try:
    with conn.cursor() as cursor:
        # 将地区字段中的 / 替换为 ,
        cursor.execute("UPDATE movie SET country = REPLACE(country, ' / ', ', ')")
        conn.commit()
        print(f"更新了 {cursor.rowcount} 条记录的地区字段")
        
        # 验证
        cursor.execute("SELECT title, country FROM movie WHERE country LIKE '%%/%' LIMIT 3")
        rows = cursor.fetchall()
        if rows:
            print("仍有 / 的记录:", rows)
        else:
            print("所有地区已统一为逗号分隔")
finally:
    conn.close()
