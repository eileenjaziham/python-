"""
配置文件
"""
import os

class Config:
    # MySQL数据库配置
    MYSQL_HOST = 'localhost'
    MYSQL_PORT = 3306
    MYSQL_USER = 'root'
    MYSQL_PASSWORD = 'your_password'  # 修改为你的MySQL密码
    MYSQL_DATABASE = 'movie_db'

    SQLALCHEMY_DATABASE_URI = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Flask密钥
    SECRET_KEY = 'your-secret-key-change-in-production'

    # 分页
    PAGE_SIZE = 20
