-- ============================================================
-- 电影数据分析与评分预测系统 - 数据库初始化脚本
-- ============================================================

-- 创建数据库
CREATE DATABASE IF NOT EXISTS movie_analysis
    DEFAULT CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE movie_analysis;

-- ============================================================
-- 用户表
-- ============================================================
DROP TABLE IF EXISTS `user`;
CREATE TABLE `user` (
    id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(50) NOT NULL UNIQUE,
    password VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- 电影表
-- ============================================================
DROP TABLE IF EXISTS `movie`;
CREATE TABLE `movie` (
    id INT PRIMARY KEY AUTO_INCREMENT,
    title VARCHAR(200) NOT NULL COMMENT '电影名称',
    year INT COMMENT '上映年份',
    genre VARCHAR(100) COMMENT '电影类型',
    country VARCHAR(100) COMMENT '国家/地区',
    director VARCHAR(200) COMMENT '导演',
    writer VARCHAR(255) COMMENT '编剧',
    actors VARCHAR(500) COMMENT '主演（多个演员用 / 分隔）',
    rating FLOAT COMMENT '评分',
    vote_count INT COMMENT '评价人数',
    INDEX idx_title (title),
    INDEX idx_rating (rating),
    INDEX idx_genre (genre),
    INDEX idx_country (country)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='电影表';

-- ============================================================
-- 电影评价表（含有用数、没用数、回应数，便于前端分析）
-- ============================================================
DROP TABLE IF EXISTS `movie_comment`;
CREATE TABLE `movie_comment` (
    id INT PRIMARY KEY AUTO_INCREMENT,
    movie_title VARCHAR(200) NOT NULL COMMENT '电影名称',
    username VARCHAR(100) COMMENT '评论者',
    star INT COMMENT '星级 1-5',
    content TEXT COMMENT '评论内容',
    source VARCHAR(50) DEFAULT 'douban' COMMENT '来源',
    comment_url VARCHAR(500) COMMENT '评论URL',
    created_at VARCHAR(50) COMMENT '评论时间',
    useful_count INT DEFAULT 0 COMMENT '有用数',
    useless_count INT DEFAULT 0 COMMENT '没用数',
    reply_count INT DEFAULT 0 COMMENT '回应数',
    INDEX idx_movie_title (movie_title),
    INDEX idx_star (star)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='电影评价表';

-- ============================================================
-- 插入默认登录账号
-- ============================================================
INSERT INTO `user` (username, password) VALUES ('admin', '123456');

SELECT '数据库初始化完成！' AS status;
