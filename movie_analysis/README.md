# 电影数据分析与评分预测系统 - 完整运行指南

本项目使用 **Python + Flask + MySQL + scikit-learn** 构建，
提供电影数据管理、可视化分析与评分预测功能。

---

## 目录结构

```
movie_analysis/
├── backend/
│   ├── app.py                   # Flask 后端（API）
│   ├── db.py                    # MySQL 连接模块（修改数据库密码在这里）
│   ├── import_data.py           # CSV -> MySQL 导入工具
│   ├── train_model.py           # 训练评分预测模型（scikit-learn）
│   ├── douban_crawler.py        # 豆瓣电影与评价爬虫（可选，有反爬时易失败）
│   ├── generate_movie_data.py   # 数据生成器（兜底方案，推荐课程作业使用）
│   └── requirements.txt         # 依赖列表
├── frontend/
│   ├── login.html               # 登录页
│   ├── index.html               # 首页（统计卡片 + 功能导航）
│   ├── movies.html              # 电影数据列表
│   ├── charts.html              # 数据可视化（类型/国家/年份/Top10）
│   ├── predict.html             # 评分预测页
│   ├── css/style.css
│   └── js/*.js
├── data/
│   ├── movies.csv               # 电影数据（将自动生成）
│   └── comments.csv             # 评价数据（将自动生成）
├── sql/
│   └── init.sql                 # 数据库建表脚本
└── README.md                    # 本文件
```

---

## 运行步骤（Windows）

### 1. 安装依赖

打开命令行（PowerShell 或 CMD），进入项目目录：

```cmd
cd D:\虚拟机\movie_analysis\movie_analysis\backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 配置 MySQL 连接

用文本编辑器打开 `backend/db.py`，修改下列参数：

```python
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "你的MySQL密码",   # ← 在这里改
    "database": "movie_analysis",
    ...
}
```

### 3. 创建数据库与表

在 MySQL 命令行（或 MySQL Workbench / Navicat）执行：

```sql
source D:\虚拟机\movie_analysis\movie_analysis\sql\init.sql
```

或在 Windows CMD 中运行：

```cmd
mysql -u root -p < D:\虚拟机\movie_analysis\movie_analysis\sql\init.sql
```

### 4. 生成电影和评价数据（推荐方案）

推荐使用课程作业友好的数据生成器，保证 **1000 条电影 + 20 条/部评价**：

```cmd
cd D:\虚拟机\movie_analysis\movie_analysis\backend
.venv\Scripts\activate
python generate_movie_data.py --movies 1000 --comments 20
```

输出结果：
```
生成 1000 条电影数据...
已写出电影 CSV：data\movies.csv（1000 行）
为每部电影生成 20 条评价...
  已处理 100/1000 部电影...
  ...
已写出评价 CSV：data\comments.csv（20000 行）
============================================================
生成完成：1000 部电影，20000 条评价。
下一步：cd backend
       python import_data.py   （CSV -> MySQL）
       python train_model.py   （训练评分预测模型）
       python app.py           （启动Flask后端）
       浏览器打开 frontend/login.html
============================================================
```

### 5. 导入 MySQL

```cmd
python import_data.py
```

输出：
```
============================================================
开始导入电影数据...
成功导入 1000 条电影数据（movies.csv）。
============================================================
开始导入评价数据...
成功导入 20000 条评价数据（comments.csv）。
============================================================
导入完成。可运行 python train_model.py 开始训练评分预测模型。
```

### 6. 训练评分预测模型

```cmd
python train_model.py
```

运行后会在 `backend/` 下生成 `movie_model.pkl`，后端启动时会自动加载。

### 7. 启动后端

```cmd
python app.py
```

看到以下信息即表示启动成功：

```
模型加载成功。
============================================================
电影数据分析与评分预测系统后端
接口地址：http://localhost:5000
前端入口：../frontend/login.html
默认账号：admin / 123456
============================================================
```

### 8. 打开前端

直接双击 `frontend/login.html`，在浏览器中打开即可。

默认登录账号：

```
用户名：admin
密码：123456
```

---

## 可选方案：从豆瓣爬取（有反爬风险）

```cmd
cd backend
.venv\Scripts\activate
python douban_crawler.py --mode both --count 1000 --comment_count 20
```

如果豆瓣页面返回 403 / 418 或长时间无响应，则改用方案 A（generate_movie_data.py）。

**断点续爬**：脚本会记录已处理电影的 checkpoint，中断后再次运行会自动跳过已处理项。

---

## API 接口一览

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/login` | 用户登录（JSON 参数：username, password） |
| GET  | `/api/movies` | 获取全部电影列表（支持搜索、类型、国家、年份、评分过滤） |
| GET  | `/api/stats`  | 获取统计数据（总数、平均分、类型/国家/年份分布、Top10） |
| GET  | `/api/comments?title=霸王别姬` | 获取某部电影的评价（含有用数、没用数、回应数） |
| GET  | `/api/wordcloud` | 获取词云高频词数据 |
| POST | `/api/predict` | 评分预测（JSON 参数：year, genre, country, vote_count） |
| GET  | `/api/health` | 检查数据库与模型状态 |

示例：

```json
POST http://localhost:5000/api/predict
{
  "year": 2020,
  "genre": "剧情",
  "country": "中国",
  "vote_count": 500000
}

响应：
{
  "success": true,
  "result": "高分电影",
  "probability": 0.85,
  "high_probability": 0.85
}
```

---

## 前端页面功能

| 页面 | 说明 |
|------|------|
| login.html | 登录 |
| index.html | 统计卡片（电影总数、平均评分、最高评分电影）+ 功能导航 |
| movies.html | 电影数据表格，支持关键字/类型/国家/年份/评分过滤 |
| charts.html | 4 种 ECharts 图表（类型柱状图、国家饼图、年份折线、Top10） |
| predict.html | 评分预测表单，显示高分/普通判定与概率 |

---

## 常见问题

### Q1. MySQL 连接失败

1. 确认 MySQL 服务已启动（`services.msc` → 找到 MySQL 服务）。
2. 确认 `db.py` 中 `user` 与 `password` 正确。
3. 确认已执行 `sql/init.sql` 创建 `movie_analysis` 数据库。

### Q2. 模型未加载

请先运行：

```cmd
python train_model.py
```

会生成 `backend/movie_model.pkl`，然后重新启动 `python app.py`。

### Q3. 豆瓣爬虫失败

豆瓣对未登录请求会触发反爬，请改用 `generate_movie_data.py`：

```cmd
python generate_movie_data.py --movies 1000 --comments 20
```

### Q4. 前端打开后无数据

1. 确认后端在 `http://localhost:5000/` 运行。
2. 打开浏览器开发者工具，查看 Console 是否有跨域错误。
3. 若直接双击 HTML 无法请求接口，请改用 VS Code 的 Live Server 或：

```cmd
cd frontend
python -m http.server 8080
```

然后浏览器访问 `http://localhost:8080/login.html`。

### Q5. CSV 数据为空

请先运行数据生成器：

```cmd
cd backend
python generate_movie_data.py --movies 1000 --comments 20
```

---

## 课程作业建议的展示流程

1. 先展示项目目录结构与技术栈。
2. 启动 `app.py`，在浏览器演示登录页面。
3. 展示首页（index.html）的统计卡片。
4. 切换到电影数据页（movies.html），展示 1000 条电影，搜索、筛选演示。
5. 切换到可视化页（charts.html），讲解 4 张图表的数据含义。
6. 演示评分预测（predict.html），修改输入并查看预测结果与概率。
7. 展示 `sql/init.sql`、`train_model.py` 核心代码。

---

## 技术栈总结

- **后端**：Python 3.10+、Flask、Flask-CORS、PyMySQL
- **数据处理**：pandas、scikit-learn、joblib
- **数据库**：MySQL 5.7+ / 8.0+
- **前端**：HTML5、CSS3、JavaScript、ECharts 5
- **机器学习**：RandomForest / GradientBoosting 分类器 + OneHotEncoder

---

祝作业顺利！🎬
