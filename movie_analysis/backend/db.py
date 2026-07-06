"""MySQL database helpers for the movie analysis system."""
import os

import pymysql
from pymysql.cursors import DictCursor


# Centralized database configuration. Environment variables make it easier to
# run on different Windows machines without editing source code.
DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", "hfj51632"),
    "database": os.getenv("MYSQL_DATABASE", "movie_analysis"),
    "charset": "utf8mb4",
    "cursorclass": DictCursor,
}


def get_connection():
    """Create and return a MySQL connection, or return None with a clear hint."""
    try:
        return pymysql.connect(**DB_CONFIG)
    except pymysql.err.OperationalError as exc:
        print("数据库连接失败：", exc)
        print("请检查：MySQL 服务是否启动、账号密码是否正确、movie_analysis 数据库是否已创建。")
        print("可通过环境变量 MYSQL_HOST、MYSQL_PORT、MYSQL_USER、MYSQL_PASSWORD 修改连接参数。")
        return None
    except Exception as exc:
        print("数据库连接出现未知错误：", exc)
        return None


def execute_query(sql, params=None, fetch_one=False):
    """Execute a SELECT statement and return dict rows."""
    conn = get_connection()
    if conn is None:
        return None

    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone() if fetch_one else cursor.fetchall()
    except Exception as exc:
        print("SQL 查询执行失败：", exc)
        return None
    finally:
        conn.close()


def execute_update(sql, params=None, many=False):
    """Execute INSERT/UPDATE/DELETE SQL and return affected row count."""
    conn = get_connection()
    if conn is None:
        return -1

    try:
        with conn.cursor() as cursor:
            if many:
                result = cursor.executemany(sql, params)
            else:
                result = cursor.execute(sql, params)
            conn.commit()
            return result
    except Exception as exc:
        conn.rollback()
        print("SQL 更新执行失败：", exc)
        return -1
    finally:
        conn.close()


def test_connection():
    """Return True when MySQL can be reached."""
    conn = get_connection()
    if conn is None:
        return False
    conn.close()
    return True


if __name__ == "__main__":
    print("数据库连接成功。" if test_connection() else "数据库连接失败，请检查配置。")
