"""
数据库模型
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model):
    """用户表"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Movie(db.Model):
    """电影表"""
    __tablename__ = 'movies'

    id = db.Column(db.Integer, primary_key=True)
    movie_id = db.Column(db.String(50), unique=True, nullable=False)  # 猫眼电影ID
    title = db.Column(db.String(200), nullable=False)  # 电影名称
    director = db.Column(db.String(200))  # 导演
    actor = db.Column(db.String(500))  # 主演
    genre = db.Column(db.String(100))  # 类型
    duration = db.Column(db.Integer)  # 时长(分钟)
    release_date = db.Column(db.String(50))  # 上映日期
    score = db.Column(db.Float)  # 评分
    box_office = db.Column(db.Float)  # 票房(万元)
    region = db.Column(db.String(50))  # 地区
    synopsis = db.Column(db.Text)  # 简介
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'movie_id': self.movie_id,
            'title': self.title,
            'director': self.director,
            'actor': self.actor,
            'genre': self.genre,
            'duration': self.duration,
            'release_date': self.release_date,
            'score': self.score,
            'box_office': self.box_office,
            'region': self.region,
            'synopsis': self.synopsis
        }
