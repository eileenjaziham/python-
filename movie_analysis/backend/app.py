"""Flask API for the Movie Data Analysis and Rating Prediction System."""
import json
import math
import re
import os
from pathlib import Path
from urllib.parse import quote

# Keep linear algebra libraries from over-allocating memory on small VMs.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import joblib
import pandas as pd
from flask import Flask, jsonify, request
from flask_cors import CORS

from db import execute_query, test_connection

try:
    from rag import MovieRAG
    rag_available = True
except ImportError:
    rag_available = False

try:
    from cloud_llm import CloudLLM, MovieChatbot
    llm_available = True
except ImportError:
    llm_available = False


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "movie_model.pkl"
CSV_PATH = BASE_DIR.parent / "data" / "movies.csv"
COMMENTS_CSV_PATH = BASE_DIR.parent / "data" / "comments.csv"
MOVIELENS_COMMENTS_CSV_PATH = BASE_DIR.parent / "data" / "movielens_comments.csv"
GENERATED_COMMENTS_CSV_PATH = BASE_DIR.parent / "data" / "generated_demo_comments.csv"
CHAT_HISTORY_PATH = BASE_DIR.parent / "data" / "jiangwen_chat_history.json"
DOUBAN_MOVIES_CSV_PATH = BASE_DIR.parent.parent / "douban_all_movies.csv"
DOUBAN_GENERATED_COMMENTS_CSV_PATH = BASE_DIR.parent.parent / "douban_all_movies_generated_comments.csv"

app = Flask(__name__)
CORS(app)

movie_model = None
rag_instance = None
chatbot = None
douban_link_index = None


def normalize_chat_history(raw_history, limit=100):
    """Keep only safe user/assistant chat messages."""
    if not isinstance(raw_history, list):
        return []

    normalized = []
    for item in raw_history:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role", "")).strip()
        content = str(item.get("content", "")).strip()
        if role not in {"user", "assistant"} or not content:
            continue
        normalized.append({"role": role, "content": content})

    return normalized[-limit:]


def read_chat_history():
    if not CHAT_HISTORY_PATH.exists():
        return []
    try:
        data = json.loads(CHAT_HISTORY_PATH.read_text(encoding="utf-8"))
        return normalize_chat_history(data.get("messages", []))
    except Exception as exc:
        print("聊天记录读取失败：", exc)
        return []


def write_chat_history(messages):
    try:
        CHAT_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = {"messages": normalize_chat_history(messages)}
        CHAT_HISTORY_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:
        print("聊天记录保存失败：", exc)

PRESET_GENRES = [
    "剧情",
    "喜剧",
    "动作",
    "爱情",
    "科幻",
    "动画",
    "悬疑",
    "犯罪",
    "恐怖",
    "惊悚",
    "冒险",
    "战争",
    "历史",
    "音乐",
    "运动",
    "传记",
]
PRESET_COUNTRIES = [
    "中国",
    "中国香港",
    "中国台湾",
    "美国",
    "日本",
    "韩国",
    "法国",
    "英国",
    "印度",
    "意大利",
    "德国",
    "西班牙",
    "加拿大",
    "澳大利亚",
    "黎巴嫩",
]


def load_movies_from_csv():
    """Load sample movie data when MySQL is not ready during local demos."""
    if not CSV_PATH.exists():
        return None

    try:
        df = pd.read_csv(CSV_PATH)
        df.insert(0, "id", range(1, len(df) + 1))
        return df.to_dict("records")
    except Exception as exc:
        print("CSV 数据读取失败：", exc)
        return None


def sanitize_records(rows):
    """Ensure no NaN/None values leak into JSON output."""
    if not rows:
        return rows
    cleaned = []
    for row in rows:
        clean_row = {}
        for key, value in row.items():
            if value is None:
                clean_row[key] = ""
            elif isinstance(value, float) and (value != value or str(value).lower() in ("nan", "inf", "-inf")):
                clean_row[key] = ""
            else:
                clean_row[key] = value
        cleaned.append(clean_row)
    return cleaned


def normalize_title_for_link(title):
    text = str(title or "").strip().lower()
    text = re.sub(r"[\s:：·・,，。!！?？\-—_（）()【】\[\]《》<>]+", "", text)
    return text


def get_douban_link_index():
    global douban_link_index
    if douban_link_index is not None:
        return douban_link_index

    douban_link_index = {}
    if not DOUBAN_MOVIES_CSV_PATH.exists():
        return douban_link_index

    try:
        df = pd.read_csv(DOUBAN_MOVIES_CSV_PATH, keep_default_na=False)
        for _, row in df.iterrows():
            title = normalize_title_for_link(row.get("title", ""))
            link = str(row.get("link", "")).strip()
            if title and link:
                douban_link_index.setdefault(title, link)
    except Exception as exc:
        print("豆瓣电影链接索引读取失败：", exc)

    return douban_link_index


def add_douban_links(rows):
    """Attach a Douban search link for each movie."""
    link_index = get_douban_link_index()
    for row in rows:
        title = str(row.get("title", ""))
        row["douban_url"] = link_index.get(
            normalize_title_for_link(title),
            f"https://www.douban.com/search?q={quote(title)}",
        )
    return rows


def load_comments_from_csv(movie_title=None):
    """Load comment samples from CSV when MySQL comments are unavailable."""
    if not COMMENTS_CSV_PATH.exists():
        return []

    try:
        df = pd.read_csv(COMMENTS_CSV_PATH, keep_default_na=False, na_values=[""])
        df = df.where(pd.notnull(df), "")
        for col in df.columns:
            df[col] = df[col].astype(str).replace({"nan": "", "None": "", "NaN": ""})
        if movie_title:
            df = df[df["movie_title"].astype(str) == movie_title]
        records = df.to_dict("records")
        return records
    except Exception as exc:
        print("评论 CSV 读取失败：", exc)
        return []


def load_movielens_comments_from_csv(movie_title=None):
    """Load MovieLens tag-based comment rows generated from ml-10M100K."""
    if not MOVIELENS_COMMENTS_CSV_PATH.exists():
        return []

    try:
        df = pd.read_csv(MOVIELENS_COMMENTS_CSV_PATH, keep_default_na=False, na_values=[""])
        df = df.where(pd.notnull(df), "")
        for col in df.columns:
            df[col] = df[col].astype(str).replace({"nan": "", "None": "", "NaN": ""})
        if movie_title:
            df = df[df["movie_title"].astype(str) == movie_title]
        return df.to_dict("records")
    except Exception as exc:
        print("MovieLens 评论 CSV 读取失败：", exc)
        return []


def load_generated_comments_from_csv(movie_title=None):
    """Load clearly labeled demo comments generated for movies without comments."""
    if not GENERATED_COMMENTS_CSV_PATH.exists():
        return []

    try:
        df = pd.read_csv(GENERATED_COMMENTS_CSV_PATH, keep_default_na=False, na_values=[""])
        df = df.where(pd.notnull(df), "")
        for col in df.columns:
            df[col] = df[col].astype(str).replace({"nan": "", "None": "", "NaN": ""})
        if movie_title:
            df = df[df["movie_title"].astype(str) == movie_title]
        return df.to_dict("records")
    except Exception as exc:
        print("生成评论 CSV 读取失败：", exc)
        return []


def load_douban_generated_comments_from_csv(movie_title=None):
    """Load the root douban_all_movies_generated_comments.csv file."""
    if not DOUBAN_GENERATED_COMMENTS_CSV_PATH.exists():
        return []

    try:
        df = pd.read_csv(DOUBAN_GENERATED_COMMENTS_CSV_PATH, keep_default_na=False, na_values=[""])
        df = df.where(pd.notnull(df), "")
        for col in df.columns:
            df[col] = df[col].astype(str).replace({"nan": "", "None": "", "NaN": ""})

        if movie_title:
            target = normalize_movie_title(movie_title)
            df = df[df["title"].astype(str).map(normalize_movie_title) == target]

        records = []
        for _, row in df.iterrows():
            records.append(
                {
                    "movie_id": row.get("movie_id", ""),
                    "movie_title": row.get("title", ""),
                    "username": row.get("username", ""),
                    "star": row.get("generated_star", ""),
                    "comment_rating": row.get("generated_star", ""),
                    "content": row.get("comment_text", ""),
                    "comment_text": row.get("comment_text", ""),
                    "source": "douban-generated-csv",
                    "source_note": row.get("source_note", ""),
                    "comment_tone": row.get("comment_tone", ""),
                    "created_at": "",
                    "comment_time": "",
                    "useful_count": 0,
                    "useless_count": 0,
                    "reply_count": 0,
                }
            )
        return records
    except Exception as exc:
        print("新豆瓣评论 CSV 读取失败：", exc)
        return []


def build_wordcloud(comments):
    """Build simple Chinese keyword frequencies from comment text."""
    text = " ".join(str(item.get("content", "")) for item in comments)
    keywords = [
        "自由",
        "希望",
        "亲情",
        "时间",
        "科幻",
        "配乐",
        "影像",
        "情感",
        "成长",
        "命运",
        "表演",
        "经典",
        "悲剧",
        "叙事",
        "节奏",
        "剪辑",
        "悬念",
        "现实",
        "讽刺",
        "身份",
        "时代",
        "历史",
        "爱情",
        "灾难",
        "想象力",
        "完成度",
        "冲击力",
        "压迫感",
        "世界观",
        "工业化",
        "调度",
        "隐喻",
        "张力",
    ]
    counts = {}
    for word in keywords:
        count = text.count(word)
        if count:
            counts[word] = count

    english_words = re.findall(r"[A-Za-z]{2,}", text)
    for word in english_words:
        counts[word] = counts.get(word, 0) + 1

    return [
        {"name": word, "value": count}
        for word, count in sorted(counts.items(), key=lambda item: item[1], reverse=True)[:40]
    ]


def get_all_movies():
    rows = execute_query(
        """
        SELECT id, title, year, genre, country, director, writer, actors, rating, vote_count
        FROM movie
        """
    )
    if rows is None:
        rows = load_movies_from_csv() or []
    return sanitize_records(rows)


def movies_dataframe():
    df = pd.DataFrame(get_all_movies())
    if df.empty:
        return df
    for column in ["rating", "vote_count", "year"]:
        if column in df:
            df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0)
    return df


def split_multi_values(value):
    parts = re.split(r"[/,，、|;；]+", str(value or ""))
    return [part.strip() for part in parts if part and part.strip() and part.strip().lower() != "nan"]


def count_split_column(df, column, topn=10):
    counts = {}
    if df.empty or column not in df:
        return []
    for value in df[column].fillna(""):
        for item in split_multi_values(value):
            counts[item] = counts.get(item, 0) + 1
    return [
        {"name": name, column: name, "count": count}
        for name, count in sorted(counts.items(), key=lambda item: item[1], reverse=True)[:topn]
    ]


def genre_avg_rating(df, topn=10):
    buckets = {}
    if df.empty:
        return []
    for _, row in df.iterrows():
        for genre in split_multi_values(row.get("genre", "")):
            buckets.setdefault(genre, []).append(float(row.get("rating", 0) or 0))
    rows = [
        {"genre": genre, "avg_rating": round(sum(values) / len(values), 2), "movie_count": len(values)}
        for genre, values in buckets.items()
        if values
    ]
    return sorted(rows, key=lambda item: (item["avg_rating"], item["movie_count"]), reverse=True)[:topn]


def rating_distribution(df):
    bins = [
        ("0-5", 0, 5),
        ("5-6", 5, 6),
        ("6-7", 6, 7),
        ("7-8", 7, 8),
        ("8-9", 8, 9),
        ("9-10", 9, 10.1),
    ]
    result = []
    if df.empty:
        return [{"range": label, "count": 0} for label, _start, _end in bins]
    for label, start, end in bins:
        result.append({"range": label, "count": int(((df["rating"] >= start) & (df["rating"] < end)).sum())})
    return result


def top_movie_records(df, sort_columns, ascending, topn=10):
    if df.empty:
        return []
    columns = ["id", "title", "year", "genre", "country", "director", "actors", "rating", "vote_count"]
    available = [column for column in columns if column in df.columns]
    return df.sort_values(sort_columns, ascending=ascending).head(topn)[available].to_dict("records")


def dashboard_payload(df=None):
    df = movies_dataframe() if df is None else df
    if df.empty:
        return {
            "total_movies": 0,
            "avg_rating": 0,
            "top_rating_movie": None,
            "top_movie": None,
            "total_vote_count": 0,
            "total_votes": 0,
            "total_comments": 0,
            "comment_count": 0,
            "genre_count": 0,
        }
    top_row = df.sort_values(["rating", "vote_count"], ascending=[False, False]).iloc[0]
    total_comments = int(
        len(load_comments_from_csv())
        + len(load_douban_generated_comments_from_csv())
        + len(load_generated_comments_from_csv())
        + len(load_movielens_comments_from_csv())
    )
    genres = {genre for value in df.get("genre", []) for genre in split_multi_values(value)}
    top_movie = {"title": top_row["title"], "rating": float(top_row["rating"])}
    total_votes = int(df["vote_count"].fillna(0).sum()) if "vote_count" in df else 0
    return {
        "total_movies": int(len(df)),
        "avg_rating": round(float(df["rating"].mean()), 2),
        "top_rating_movie": top_movie,
        "top_movie": top_movie,
        "total_vote_count": total_votes,
        "total_votes": total_votes,
        "total_comments": total_comments,
        "comment_count": total_comments,
        "genre_count": len(genres),
    }


def base_stats_payload(df=None):
    df = movies_dataframe() if df is None else df
    if df.empty:
        return {
            **dashboard_payload(df),
            "rating_distribution": [],
            "year_trend": [],
            "genre_avg_rating": [],
            "country_count": [],
            "top_hot_movies": [],
            "top_rating_movies": [],
            "genre_stats": [],
            "country_stats": [],
            "year_stats": [],
            "top10_movies": [],
        }
    year_trend = (
        df[df["year"] > 0]
        .groupby("year")
        .size()
        .reset_index(name="count")
        .sort_values("year")
        .to_dict("records")
    )
    country_count = count_split_column(df, "country", 10)
    genre_stats = count_split_column(df, "genre", 10)
    top_rating_movies = top_movie_records(df, ["rating", "vote_count"], [False, False], 10)
    return {
        **dashboard_payload(df),
        "rating_distribution": rating_distribution(df),
        "year_trend": year_trend,
        "genre_avg_rating": genre_avg_rating(df, 10),
        "country_count": country_count,
        "top_hot_movies": top_movie_records(df, ["vote_count", "rating"], [False, False], 10),
        "top_rating_movies": top_rating_movies,
        "genre_stats": [{"genre": item["name"], "count": item["count"]} for item in genre_stats],
        "country_stats": [{"country": item["name"], "count": item["count"]} for item in country_count],
        "year_stats": year_trend,
        "top10_movies": top_rating_movies,
    }


def movie_comments_by_title(title, limit=None):
    rows = load_douban_generated_comments_from_csv(title)
    if rows:
        rows = sanitize_records(rows)
        return rows[:limit] if limit else rows

    rows = []
    db_rows = execute_query(
        """
        SELECT id, movie_title, username, star, content, source, comment_url, created_at, useful_count, useless_count, reply_count
        FROM movie_comment
        WHERE movie_title=%s
        ORDER BY useful_count DESC, id ASC
        """,
        (title,),
    )
    if db_rows:
        rows.extend(db_rows)
    if not rows:
        rows.extend(load_comments_from_csv(title))
    if not rows:
        rows.extend(load_douban_generated_comments_from_csv(title))
    if not rows:
        rows.extend(load_generated_comments_from_csv(title))
    rows.extend(load_movielens_comments_from_csv(title))
    rows = sanitize_records(rows)
    rows.sort(key=lambda item: int(float(item.get("useful_count") or 0)), reverse=True)
    return rows[:limit] if limit else rows


def sentiment_rows(comments):
    positive_words = "好看 经典 喜欢 感动 优秀 震撼 推荐 精彩 神作 伟大 浪漫 细腻 扎实 满足 亮点 克制 在线".split()
    negative_words = "难看 无聊 失望 水尬 烂 拖沓 看不懂 一般 糟糕 讨厌 混乱 可惜 短板 遗憾 失控".split()
    counts = {"正面": 0, "中性": 0, "负面": 0}
    try:
        from snownlp import SnowNLP  # type: ignore
    except Exception:
        SnowNLP = None
    for item in comments:
        text = str(item.get("content", ""))
        if not text:
            continue
        if SnowNLP:
            score = SnowNLP(text).sentiments
            label = "正面" if score > 0.6 else "负面" if score < 0.4 else "中性"
        else:
            pos = sum(1 for word in positive_words if word in text)
            neg = sum(1 for word in negative_words if word in text)
            label = "正面" if pos > neg else "负面" if neg > pos else "中性"
        counts[label] += 1
    return [{"name": name, "value": value} for name, value in counts.items()]


@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    return jsonify({"success": True, "data": dashboard_payload()})


def load_model():
    """Load the trained pipeline when backend/movie_model.pkl exists."""
    global movie_model, rag_instance, chatbot
    if not MODEL_PATH.exists():
        print("提示：模型文件 movie_model.pkl 不存在，请先运行 python train_model.py。")
        movie_model = None
    else:
        try:
            movie_model = joblib.load(MODEL_PATH)
            print("模型加载成功。")
        except Exception as exc:
            print("模型加载失败：", exc)
            movie_model = None

    if rag_available:
        try:
            rag_instance = MovieRAG(top_k=3)
            print("RAG 知识库加载成功。")
        except Exception as exc:
            print("RAG 加载失败：", exc)
            rag_instance = None
    else:
        print("RAG 模块不可用。")

    if llm_available:
        provider = os.environ.get("LLM_PROVIDER", "deepseek")
        llm = CloudLLM(provider=provider)
        chatbot = MovieChatbot(llm, rag_instance)
        print(f"姜文聊天机器人初始化完成，使用 {provider} 服务。")
    else:
        print("云 LLM 模块不可用。")


@app.route("/")
def home():
    """Small API landing response."""
    return jsonify(
        {
            "success": True,
            "message": "电影数据分析与评分预测系统 API",
            "endpoints": ["/api/login", "/api/movies", "/api/stats", "/api/predict"],
        }
    )


@app.route("/api/login", methods=["POST"])
def login():
    """Validate username and password against the user table."""
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", "")).strip()

    if not username or not password:
        return jsonify({"success": False, "message": "用户名和密码不能为空"}), 400

    sql = "SELECT id, username FROM user WHERE username=%s AND password=%s LIMIT 1"
    user = execute_query(sql, (username, password), fetch_one=True)
    if user:
        return jsonify({"success": True, "message": "登录成功", "username": user["username"]})
    if user is None and username == "admin" and password == "123456":
        return jsonify(
            {
                "success": True,
                "message": "数据库暂不可用，已使用演示账号登录",
                "username": username,
            }
        )
    return jsonify({"success": False, "message": "用户名或密码错误"}), 401


@app.route("/api/movies", methods=["GET"])
def get_movies():
    """Return movie rows, optionally filtered by keyword, genre, country, year, rating."""
    keyword = request.args.get("q", "").strip()
    genres = request.args.get("genres", "").strip()  # 逗号分隔的多个类型
    countries = request.args.get("countries", "").strip()  # 逗号分隔的多个地区
    year_start = request.args.get("year_start", "").strip()
    year_end = request.args.get("year_end", "").strip()
    min_rating = request.args.get("min_rating", "").strip()
    max_rating = request.args.get("max_rating", "").strip()
    page = int(request.args.get("page", "1"))
    page_size = int(request.args.get("page_size", "20"))
    
    sql = """
        SELECT id, title, year, genre, country, director, writer, actors, rating, vote_count
        FROM movie
    """
    conditions = []
    params = []
    
    if keyword:
        conditions.append(
            """
            (title LIKE %s OR genre LIKE %s OR country LIKE %s
                OR director LIKE %s OR actors LIKE %s OR writer LIKE %s)
            """
        )
        like_keyword = f"%{keyword}%"
        params.extend([like_keyword, like_keyword, like_keyword, like_keyword, like_keyword, like_keyword])
    
    if genres:
        genre_list = [g.strip() for g in genres.split(",") if g.strip()]
        if genre_list:
            genre_conditions = " OR ".join(["genre LIKE %s" for _ in genre_list])
            conditions.append(f"({genre_conditions})")
            params.extend([f"%{g}%" for g in genre_list])
    
    if countries:
        country_list = [c.strip() for c in countries.split(",") if c.strip()]
        if country_list:
            country_conditions = " OR ".join(["country LIKE %s" for _ in country_list])
            conditions.append(f"({country_conditions})")
            params.extend([f"%{c}%" for c in country_list])
    
    if year_start:
        conditions.append("year >= %s")
        params.append(int(year_start))
    if year_end:
        conditions.append("year <= %s")
        params.append(int(year_end))
    if min_rating:
        conditions.append("rating >= %s")
        params.append(float(min_rating))
    if max_rating:
        conditions.append("rating <= %s")
        params.append(float(max_rating))
    
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    
    sql += " ORDER BY rating DESC, vote_count DESC"
    
    total_sql = sql.replace("SELECT id, title, year, genre, country, director, writer, actors, rating, vote_count", "SELECT COUNT(*) as count")
    total = execute_query(total_sql, tuple(params) if params else None, fetch_one=True)
    total = total["count"] if total else 0
    
    offset = (page - 1) * page_size
    sql += f" LIMIT {offset}, {page_size}"
    
    rows = execute_query(sql, tuple(params) if params else None)
    
    if rows is None:
        rows = load_movies_from_csv()
        if rows is None:
            return jsonify({"success": False, "message": "电影数据查询失败，请检查数据库连接"}), 500
        rows = filter_movie_rows(rows, keyword, genres, countries, year_start, year_end, min_rating, max_rating)
        total = len(rows)
        rows = rows[offset:offset + page_size]
        rows = sorted(rows, key=lambda item: (item["rating"], item["vote_count"]), reverse=True)

    return jsonify({
        "success": True, 
        "data": sanitize_records(add_douban_links(rows)),
        "total": total,
        "page": page,
        "page_size": page_size
    })


def filter_movie_rows(rows, keyword="", genres="", countries="", year_start="", year_end="", min_rating="", max_rating=""):
    """Apply frontend filters to CSV fallback rows."""
    filtered = rows
    
    if keyword:
        keyword_lower = keyword.lower()
        filtered = [
            row
            for row in filtered
            if keyword_lower
            in " ".join(
                [
                    str(row.get("title", "")),
                    str(row.get("genre", "")),
                    str(row.get("country", "")),
                    str(row.get("director", "")),
                    str(row.get("actors", "")),
                    str(row.get("writer", "")),
                ]
            ).lower()
        ]
    
    if genres:
        genre_list = [g.strip() for g in genres.split(",") if g.strip()]
        filtered = [
            row for row in filtered 
            if any(g in str(row.get("genre", "")) for g in genre_list)
        ]
    
    if countries:
        country_list = [c.strip() for c in countries.split(",") if c.strip()]
        filtered = [
            row for row in filtered 
            if any(c in str(row.get("country", "")) for c in country_list)
        ]
    
    if year_start:
        filtered = [row for row in filtered if int(row.get("year", 0)) >= int(year_start)]
    if year_end:
        filtered = [row for row in filtered if int(row.get("year", 0)) <= int(year_end)]
    if min_rating:
        filtered = [row for row in filtered if float(row.get("rating", 0)) >= float(min_rating)]
    if max_rating:
        filtered = [row for row in filtered if float(row.get("rating", 0)) <= float(max_rating)]
    
    return filtered


@app.route("/api/movie_filters", methods=["GET"])
def get_movie_filters():
    """Return selectable filter values for the movie search page."""
    rows = execute_query("SELECT DISTINCT genre, country, year FROM movie")
    if rows is None:
        rows = load_movies_from_csv() or []

    df = pd.DataFrame(rows)
    if df.empty:
        return jsonify({"success": True, "data": {"genres": [], "countries": [], "years": []}})

    data = {
        "genres": sorted(set(PRESET_GENRES) | set(df["genre"].dropna().astype(str).unique().tolist())),
        "countries": sorted(
            set(PRESET_COUNTRIES) | set(df["country"].dropna().astype(str).unique().tolist())
        ),
        "years": sorted(df["year"].dropna().astype(int).unique().tolist(), reverse=True),
    }
    return jsonify({"success": True, "data": data})


@app.route("/api/comments", methods=["GET"])
def get_comments():
    """Return high-quality comments with star ratings for a movie."""
    title = request.args.get("title", "").strip()
    if not title:
        return jsonify({"success": False, "message": "缺少电影名 title 参数"}), 400

    csv_rows = load_douban_generated_comments_from_csv(title)
    if csv_rows:
        return jsonify({"success": True, "data": sanitize_records(csv_rows)})

    # 先尝试精确匹配
    sql = """
        SELECT id, movie_title, username, star, content, source, comment_url, created_at
        FROM movie_comment
        WHERE movie_title=%s
        ORDER BY star DESC, id ASC
    """
    rows = execute_query(sql, (title,))
    
    # 如果精确匹配没有结果，尝试模糊匹配
    if not rows:
        sql_like = """
            SELECT id, movie_title, username, star, content, source, comment_url, created_at
            FROM movie_comment
            WHERE movie_title LIKE %s
            ORDER BY star DESC, id ASC
            LIMIT 20
        """
        rows = execute_query(sql_like, (f"%{title}%",))
    
    if not rows:
        rows = load_comments_from_csv(title)

    if not rows:
        rows = load_douban_generated_comments_from_csv(title)

    if not rows:
        rows = load_generated_comments_from_csv(title)

    movielens_rows = load_movielens_comments_from_csv(title)
    if movielens_rows:
        rows = (rows or []) + movielens_rows

    if not rows:
        rows = [
            {
                "movie_title": title,
                "username": "系统示例",
                "star": 4,
                "content": "暂无本片爬取评论，可运行评论爬虫或补充 comments.csv 后重新导入。",
                "source": "local",
                "comment_url": f"https://www.douban.com/search?q={quote(title)}",
                "created_at": "",
            }
        ]

    return jsonify({"success": True, "data": sanitize_records(rows)})


@app.route("/api/wordcloud", methods=["GET"])
def get_wordcloud():
    """Return word frequency data generated from movie comments."""
    title = request.args.get("title", "").strip()
    comments = []
    if title:
        rows = execute_query("SELECT content FROM movie_comment WHERE movie_title=%s", (title,))
        comments = rows if rows is not None else load_comments_from_csv(title)
        if not comments:
            comments = load_douban_generated_comments_from_csv(title)
        if not comments:
            comments = load_generated_comments_from_csv(title)
        comments = (comments or []) + load_movielens_comments_from_csv(title)
    else:
        rows = execute_query("SELECT content FROM movie_comment")
        comments = rows if rows is not None else load_comments_from_csv()
        comments = (comments or []) + load_douban_generated_comments_from_csv()
        comments = (comments or []) + load_generated_comments_from_csv()
        comments = (comments or []) + load_movielens_comments_from_csv()

    return jsonify({"success": True, "data": build_wordcloud(comments)})


def build_wordcloud(comments):
    """Build weighted word frequencies from comment text."""
    text = " ".join(str(item.get("content", "")) for item in comments)
    stopwords = {
        "电影", "影片", "这个", "一个", "一些", "有点", "没有", "不是", "但是", "如果",
        "整体", "比较", "还是", "看完", "地方", "感觉", "真的", "觉得", "可以", "出来",
        "the", "and", "with", "movie", "film", "this", "that", "from", "user",
        "movielens", "generated", "demo", "genre", "title", "source",
    }
    counts = {}

    known_terms = [
        "节奏", "表演", "剧情", "人物", "情绪", "氛围", "配乐", "摄影", "画面", "反转",
        "悬念", "设定", "世界观", "动作场面", "追逐戏", "打斗", "笑点", "情感线", "视觉",
        "想象力", "完成度", "压迫感", "惊吓点", "人物动机", "记忆点", "故事", "演员",
        "台词", "结尾", "中段", "类型", "细节", "冲突", "剪辑", "分镜", "配音",
    ]
    for term in known_terms:
        count = text.count(term)
        if count:
            counts[term] = counts.get(term, 0) + count * (2 if len(term) >= 3 else 1)

    for word in re.findall(r"[A-Za-z][A-Za-z0-9+-]{2,}", text.lower()):
        if word not in stopwords:
            counts[word] = counts.get(word, 0) + 1

    for word in re.findall(r"[\u4e00-\u9fff]{2,4}", text):
        if word in stopwords:
            continue
        if any(stop in word for stop in ("电影", "这个", "不是", "但是", "如果")):
            continue
        counts[word] = counts.get(word, 0) + 1

    return [
        {"name": word, "value": count}
        for word, count in sorted(counts.items(), key=lambda item: item[1], reverse=True)[:40]
    ]


@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Return dashboard and chart statistics."""
    movies = execute_query(
        """
        SELECT id, title, year, genre, country, director, writer, actors, rating, vote_count
        FROM movie
        """
    )
    if movies is None:
        movies = load_movies_from_csv()
        if movies is None:
            return jsonify({"success": False, "message": "统计数据查询失败，请检查数据库连接"}), 500

    df = pd.DataFrame(movies)
    if df.empty:
        return jsonify(
            {
                "success": True,
                "data": {
                    "total_movies": 0,
                    "avg_rating": 0,
                    "top_movie": None,
                    "genre_stats": [],
                    "country_stats": [],
                    "year_stats": [],
                    "top10_movies": [],
                },
            }
        )

    top_row = df.sort_values(["rating", "vote_count"], ascending=False).iloc[0]
    top10 = df.sort_values(["rating", "vote_count"], ascending=False).head(10)

    def value_counts(column, sort_index=False):
        counts = df[column].value_counts().reset_index()
        counts.columns = [column, "count"]
        if sort_index:
            counts = counts.sort_values(column)
        return counts.to_dict("records")

    data = {
        "total_movies": int(len(df)),
        "avg_rating": round(float(df["rating"].mean()), 2),
        "top_movie": {"title": top_row["title"], "rating": float(top_row["rating"])},
        "total_votes": int(df["vote_count"].fillna(0).sum()) if "vote_count" in df else 0,
        "comment_count": int(
            len(load_comments_from_csv())
            + len(load_douban_generated_comments_from_csv())
            + len(load_generated_comments_from_csv())
            + len(load_movielens_comments_from_csv())
        ),
        "genre_count": int(len(value_counts("genre"))),
        "genre_stats": value_counts("genre"),
        "country_stats": value_counts("country"),
        "year_stats": value_counts("year", sort_index=True),
        "top10_movies": top10[
            ["title", "year", "genre", "country", "rating", "vote_count"]
        ].to_dict("records"),
    }
    return jsonify({"success": True, "data": data})


@app.route("/api/predict", methods=["POST"])
def predict():
    """Predict whether a movie is high-rated with year, genre, country and votes."""
    if movie_model is None:
        return (
            jsonify(
                {
                    "success": False,
                    "message": "模型未加载，请先在 backend 目录运行 python train_model.py",
                }
            ),
            500,
        )

    data = request.get_json(silent=True) or {}
    try:
        sample = pd.DataFrame(
            [
                {
                    "year": int(data.get("year")),
                    "genre": str(data.get("genre", "")).strip(),
                    "country": str(data.get("country", "")).strip(),
                    "vote_count": int(data.get("vote_count")),
                }
            ]
        )
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "年份和评价人数必须是数字"}), 400

    if not sample.loc[0, "genre"] or not sample.loc[0, "country"]:
        return jsonify({"success": False, "message": "类型和国家不能为空"}), 400

    try:
        prediction = int(movie_model.predict(sample)[0])
        probability_list = movie_model.predict_proba(sample)[0]
        high_probability = float(probability_list[1]) if len(probability_list) > 1 else 0.0
        result = "高分电影" if prediction == 1 else "普通电影"
        probability = high_probability if prediction == 1 else 1 - high_probability
        return jsonify(
            {
                "success": True,
                "result": result,
                "probability": round(probability, 4),
                "high_probability": round(high_probability, 4),
            }
        )
    except Exception as exc:
        return jsonify({"success": False, "message": f"预测失败：{exc}"}), 500


@app.route("/api/health", methods=["GET"])
def health():
    """Report database and model status."""
    db_ok = test_connection()
    return jsonify(
        {
            "success": True,
            "database": "connected" if db_ok else "disconnected",
            "model": "loaded" if movie_model is not None else "not_loaded",
            "rag": "loaded" if rag_instance is not None else "not_loaded",
            "chatbot": "ready" if chatbot is not None else "not_ready",
        }
    )


@app.route("/api/chat", methods=["POST"])
def chat():
    """Chat with 姜文 - the movie AI assistant."""
    if chatbot is None:
        return jsonify({"success": False, "message": "姜文聊天机器人未初始化"}), 500

    data = request.get_json(silent=True) or {}
    message = data.get("message", "").strip()
    history = data.get("history", [])

    if not message:
        return jsonify({"success": False, "message": "请输入消息"}), 400

    try:
        response = chatbot.chat(message, history)
        saved_history = normalize_chat_history(history)
        current_user_message = {"role": "user", "content": message}
        if not saved_history or saved_history[-1] != current_user_message:
            saved_history.append(current_user_message)
        saved_history.append({"role": "assistant", "content": response})
        write_chat_history(saved_history)
        return jsonify({"success": True, "response": response, "name": "姜文"})
    except Exception as exc:
        return jsonify({"success": False, "message": f"聊天失败：{str(exc)}"}), 500


@app.route("/api/chat/history", methods=["GET", "POST", "DELETE"])
def chat_history():
    """Persist a single local chat history for the demo app."""
    if request.method == "GET":
        return jsonify({"success": True, "messages": read_chat_history()})

    if request.method == "DELETE":
        write_chat_history([])
        return jsonify({"success": True, "messages": []})

    data = request.get_json(silent=True) or {}
    messages = normalize_chat_history(data.get("messages", []))
    write_chat_history(messages)
    return jsonify({"success": True, "messages": messages})


def build_wordcloud(comments):
    """Build keyword frequencies with jieba when available."""
    text = " ".join(str(item.get("content", "")) for item in comments if item)
    if not text.strip():
        return []

    stopwords = {
        "电影", "影片", "这个", "一个", "一些", "没有", "不是", "但是", "如果", "因为", "所以",
        "还是", "感觉", "觉得", "可以", "真的", "比较", "整体", "看完", "出来", "地方", "故事",
        "the", "and", "with", "movie", "film", "this", "that", "from", "user", "demo",
    }
    words = []
    try:
        import jieba

        words = jieba.lcut(text)
    except Exception:
        words = re.findall(r"[\u4e00-\u9fff]{2,6}|[A-Za-z][A-Za-z0-9+-]{2,}", text)

    counts = {}
    for raw_word in words:
        word = str(raw_word).strip().lower()
        if len(word) < 2 or word in stopwords:
            continue
        if re.fullmatch(r"\d+", word):
            continue
        counts[word] = counts.get(word, 0) + 1

    return [
        {"name": word, "value": count}
        for word, count in sorted(counts.items(), key=lambda item: item[1], reverse=True)[:80]
    ]


def movie_by_id(movie_id):
    df = movies_dataframe()
    if df.empty or "id" not in df:
        return None
    matched = df[df["id"].astype(str) == str(movie_id)]
    if matched.empty:
        return None
    record = sanitize_records(matched.head(1).to_dict("records"))[0]
    return add_douban_links([record])[0]


def movie_comments_by_title(title):
    csv_comments = load_douban_generated_comments_from_csv(title)
    if csv_comments:
        return sanitize_records(csv_comments)

    rows = execute_query("SELECT * FROM movie_comment WHERE movie_title=%s", (title,))
    comments = rows if rows is not None else load_comments_from_csv(title)
    if not comments:
        comments = load_douban_generated_comments_from_csv(title)
    if not comments:
        comments = load_generated_comments_from_csv(title)
    comments = (comments or []) + load_movielens_comments_from_csv(title)
    return sanitize_records(comments)


def sentiment_rows(comments):
    positive_words = {"好看", "经典", "精彩", "喜欢", "优秀", "震撼", "细腻", "浪漫", "温暖", "高级", "动人"}
    negative_words = {"无聊", "失望", "拖沓", "尴尬", "混乱", "平庸", "难看", "生硬", "薄弱", "可惜"}
    rows = []
    buckets = {"positive": 0, "neutral": 0, "negative": 0}

    for item in comments:
        content = str(item.get("content", ""))
        score = 0.5
        try:
            from snownlp import SnowNLP

            score = float(SnowNLP(content).sentiments)
        except Exception:
            pos = sum(content.count(word) for word in positive_words)
            neg = sum(content.count(word) for word in negative_words)
            if pos or neg:
                score = max(0.05, min(0.95, 0.5 + (pos - neg) * 0.16))

        label = "positive" if score >= 0.62 else "negative" if score <= 0.38 else "neutral"
        buckets[label] += 1
        rows.append({**item, "sentiment_score": round(score, 3), "sentiment": label})

    return {"summary": buckets, "items": rows}


WORDCLOUD_STOPWORDS = {
    "的", "了", "是", "我", "你", "他", "她", "它", "我们", "他们", "一个", "没有", "就是", "这个", "那个",
    "真的", "觉得", "感觉", "还是", "可以", "因为", "所以", "如果", "但是", "非常", "比较", "有点",
    "电影", "影片", "片子", "一部", "作品", "故事", "剧情", "导演", "演员", "角色", "表演", "镜头",
    "豆瓣", "评分", "评论", "经典", "好看", "不好看", "喜欢", "不喜欢", "看过", "看到", "时候",
    "不是", "不能", "不会", "还有", "以及", "这种", "那种", "这么", "那么", "什么", "怎么",
    "整个", "最后", "前面", "后面", "里面", "出来", "其实", "可能", "应该", "虽然", "不过", "特别",
    "完全", "一般", "不错", "推荐", "个人", "很多", "一点", "一切", "一种", "时候", "部分", "东西",
    "一样", "惊喜", "感动", "震撼", "精彩", "优秀", "伟大", "无聊", "失望",
    "the", "and", "with", "movie", "film", "this", "that", "from", "user", "demo", "generated",
}

COMMENT_COLUMNS_CACHE = None
MOVIE_COLUMNS_CACHE = None
WORDCLOUD_DOCUMENT_CACHE = None


def normalize_movie_title(value):
    text = str(value or "").strip().lower()
    text = text.replace("《", "").replace("》", "")
    text = re.sub(r"[（(][^）)]*(?:\d{4}|版|版本|导演剪辑|加长|重映|修复|version|cut)[^）)]*[）)]", "", text)
    text = re.sub(r"\s+", "", text)
    return text


def get_table_columns(table_name, cache_name):
    global COMMENT_COLUMNS_CACHE, MOVIE_COLUMNS_CACHE
    if cache_name == "comment" and COMMENT_COLUMNS_CACHE is not None:
        return COMMENT_COLUMNS_CACHE
    if cache_name == "movie" and MOVIE_COLUMNS_CACHE is not None:
        return MOVIE_COLUMNS_CACHE

    rows = execute_query(f"SHOW COLUMNS FROM {table_name}")
    columns = {str(row.get("Field", "")) for row in rows or []}
    if cache_name == "comment":
        COMMENT_COLUMNS_CACHE = columns
    else:
        MOVIE_COLUMNS_CACHE = columns
    return columns


def get_movie_record_for_wordcloud(movie_id):
    columns = get_table_columns("movie", "movie")
    if columns:
        rows = execute_query("SELECT * FROM movie WHERE id=%s", (movie_id,), fetch_one=True)
        if rows:
            return add_douban_links([sanitize_records([rows])[0]])[0]
    return movie_by_id(movie_id)


def comment_text(row):
    return str(row.get("comment_text") or row.get("content") or row.get("text") or "").strip()


def comment_useful_count(row):
    try:
        return int(float(row.get("useful_count") or 0))
    except (TypeError, ValueError):
        return 0


def normalize_comment_row(row, movie=None):
    content = comment_text(row)
    return {
        **row,
        "content": content,
        "comment_text": content,
        "movie_title": row.get("movie_title") or (movie or {}).get("title", ""),
        "star": row.get("star") or row.get("comment_rating") or "",
        "created_at": row.get("created_at") or row.get("comment_time") or "",
        "source": row.get("source") or "local",
    }


def fetch_current_movie_comments(movie, limit=50):
    columns = get_table_columns("movie_comment", "comment")
    movie_id = movie.get("id")
    douban_id = movie.get("douban_id")
    title = str(movie.get("title", "")).strip()
    rows = load_douban_generated_comments_from_csv(title)

    if not rows and columns and "movie_id" in columns and movie_id not in (None, ""):
        rows = execute_query("SELECT * FROM movie_comment WHERE movie_id=%s ORDER BY useful_count DESC, id ASC LIMIT %s", (movie_id, limit)) or []

    if not rows and columns and "douban_id" in columns and douban_id not in (None, ""):
        rows = execute_query("SELECT * FROM movie_comment WHERE douban_id=%s ORDER BY useful_count DESC, id ASC LIMIT %s", (douban_id, limit)) or []

    if not rows:
        target = normalize_movie_title(movie.get("title", ""))
        title_rows = []
        if columns and "movie_title" in columns:
            title_rows = execute_query(
                "SELECT * FROM movie_comment WHERE movie_title=%s ORDER BY useful_count DESC, id ASC LIMIT %s",
                (title, limit),
            ) or []
            if not title_rows:
                title_values = execute_query("SELECT DISTINCT movie_title FROM movie_comment") or []
                matched_titles = [
                    row.get("movie_title") for row in title_values
                    if normalize_movie_title(row.get("movie_title", "")) == target
                ]
                if matched_titles:
                    placeholders = ", ".join(["%s"] * len(matched_titles))
                    title_rows = execute_query(
                        f"SELECT * FROM movie_comment WHERE movie_title IN ({placeholders}) ORDER BY useful_count DESC, id ASC LIMIT %s",
                        tuple(matched_titles) + (limit,),
                    ) or []
        else:
            title_rows.extend(load_comments_from_csv())
            title_rows.extend(load_movielens_comments_from_csv())
            title_rows.extend(load_generated_comments_from_csv())
        rows = [row for row in title_rows if normalize_movie_title(row.get("movie_title", "")) == target]

    if not rows:
        rows = load_douban_generated_comments_from_csv(movie.get("title", ""))

    normalized = [normalize_comment_row(row, movie) for row in rows if comment_text(row)]
    normalized.sort(key=comment_useful_count, reverse=True)
    matched_titles = sorted({str(row.get("movie_title", "")).strip() for row in normalized if row.get("movie_title")})
    return normalized[:limit], matched_titles


def fetch_all_comment_documents_for_tfidf(current_movie, current_comments):
    global WORDCLOUD_DOCUMENT_CACHE
    if WORDCLOUD_DOCUMENT_CACHE is not None:
        docs = {key: list(values) for key, values in WORDCLOUD_DOCUMENT_CACHE.items()}
        current_key = normalize_movie_title(current_movie.get("title", ""))
        if current_comments:
            docs[current_key] = [row["content"] for row in current_comments if row.get("content")]
        return docs

    columns = get_table_columns("movie_comment", "comment")
    rows = []
    if columns:
        text_column = "comment_text" if "comment_text" in columns else "content" if "content" in columns else "*"
        if text_column == "*":
            rows = execute_query("SELECT * FROM movie_comment ORDER BY useful_count DESC LIMIT 30000") or []
        else:
            rows = execute_query(
                f"SELECT movie_title, {text_column}, useful_count FROM movie_comment ORDER BY useful_count DESC LIMIT 30000"
            ) or []
        rows.extend(load_douban_generated_comments_from_csv())
    else:
        rows.extend(load_comments_from_csv())
        rows.extend(load_douban_generated_comments_from_csv())
        rows.extend(load_movielens_comments_from_csv())
        rows.extend(load_generated_comments_from_csv())

    docs = {}
    for row in rows:
        normalized_row = normalize_comment_row(row)
        title_key = normalize_movie_title(normalized_row.get("movie_title", ""))
        text = normalized_row.get("content", "")
        if not title_key or not text:
            continue
        docs.setdefault(title_key, []).append(text)

    WORDCLOUD_DOCUMENT_CACHE = {key: list(values) for key, values in docs.items()}
    current_key = normalize_movie_title(current_movie.get("title", ""))
    if current_comments:
        docs[current_key] = [row["content"] for row in current_comments if row.get("content")]
    return docs


def movie_entity_terms(movie):
    terms = []
    title = str(movie.get("title") or "").strip()
    if title:
        terms.append(title)
    for director in split_multi_values(movie.get("director", "")):
        terms.append(director)
    for actor in split_multi_values(movie.get("actors", ""))[:5]:
        terms.append(actor)
    return {term.strip() for term in terms if len(term.strip()) >= 2}


def tokenize_for_wordcloud(text, keep_terms):
    used_jieba = False
    try:
        import jieba
        for term in keep_terms:
            jieba.add_word(term, freq=200000)
        raw_words = jieba.lcut(text)
        used_jieba = True
    except Exception:
        raw_words = re.findall(r"[\u4e00-\u9fff]{2,4}|[A-Za-z][A-Za-z0-9+-]{1,}", text)
        for term in keep_terms:
            count = text.count(term)
            if count:
                raw_words.extend([term] * count)

    words = []
    bad_fragments = {
        "看过", "看到", "一部", "真的", "觉得", "感觉", "电影", "影片", "片子", "还是", "可以",
        "就是", "但是", "因为", "所以", "如果", "没有", "喜欢", "不好看", "好看", "时候",
        "这个", "那个", "这种", "那种", "我们", "他们", "导演", "演员", "角色", "表演",
        "剧情", "评分", "评论", "比较", "非常", "有点", "虽然", "只是", "已经", "真是",
    }
    bad_single_fragments = set("的了是我你他她它们这那很也都太就又还把被给在和与或而")
    for raw in raw_words:
        word = str(raw).strip()
        lower = word.lower()
        if word in keep_terms:
            words.append(word)
            continue
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9+-]*", word):
            continue
        if len(word) < 2:
            continue
        if re.search(r"[\u4e00-\u9fff]", word) and len(word) > 6:
            continue
        if lower in WORDCLOUD_STOPWORDS or word in WORDCLOUD_STOPWORDS:
            continue
        if any(fragment in word for fragment in bad_fragments):
            continue
        if re.search(r"[\u4e00-\u9fff]", word) and not used_jieba:
            if any(fragment in word for fragment in bad_single_fragments):
                continue
        if re.fullmatch(r"\d+", word):
            continue
        if re.fullmatch(r"[a-zA-Z]", word):
            continue
        if re.fullmatch(r"[\W_]+", word):
            continue
        words.append(word)
    return words


def build_movie_tfidf_wordcloud(movie, comments):
    if not comments:
        return []

    keep_terms = movie_entity_terms(movie)
    current_key = normalize_movie_title(movie.get("title", ""))
    try:
        title_set = {
            normalize_movie_title(title)
            for title in movies_dataframe().get("title", [])
            if normalize_movie_title(title)
        }
    except Exception:
        title_set = set()
    try:
        import jieba  # noqa: F401
        jieba_available = True
    except Exception:
        jieba_available = False
    docs = fetch_all_comment_documents_for_tfidf(movie, comments)
    current_text = " ".join(row.get("content", "") for row in comments)
    current_tokens = tokenize_for_wordcloud(current_text, keep_terms)
    if not current_tokens:
        return []

    tf = {}
    for word in current_tokens:
        tf[word] = tf.get(word, 0) + 1

    doc_tokens = {}
    for key, texts in docs.items():
        doc_tokens[key] = set(tokenize_for_wordcloud(" ".join(texts), keep_terms))
    if current_key not in doc_tokens:
        doc_tokens[current_key] = set(current_tokens)

    n_docs = max(len(doc_tokens), 1)
    df = {}
    for tokens in doc_tokens.values():
        for word in tokens:
            df[word] = df.get(word, 0) + 1

    scored = []
    for word, count in tf.items():
        normalized_word = normalize_movie_title(word)
        if normalized_word in title_set and normalized_word != current_key and word not in keep_terms:
            continue
        if not jieba_available and word not in keep_terms and count < 2:
            continue
        idf = math.log((n_docs + 1) / (df.get(word, 0) + 1))
        if n_docs <= 1 and idf <= 0:
            idf = 1.0
        score = count * idf
        if score <= 0 and word not in keep_terms:
            continue
        scored.append((word, score, count))

    scored.sort(key=lambda item: (item[1], item[2]), reverse=True)
    if not scored:
        scored = sorted(tf.items(), key=lambda item: item[1], reverse=True)
        return [{"name": word, "value": count} for word, count in scored[:100]]

    max_score = max(score for _word, score, _count in scored) or 1
    return [
        {"name": word, "value": max(1, int(round(score / max_score * 100)))}
        for word, score, _count in scored[:100]
    ]


def movie_wordcloud_payload(movie_id):
    movie = get_movie_record_for_wordcloud(movie_id)
    if not movie:
        return None, (jsonify({"success": False, "message": "Movie not found"}), 404)

    comments, matched_titles = fetch_current_movie_comments(movie, limit=50)
    if not comments:
        return {
            "success": True,
            "movie": {"id": movie.get("id"), "title": movie.get("title")},
            "comment_count": 0,
            "matched_comment_titles": [],
            "data": [],
            "message": "暂无该电影评论数据",
        }, None

    return {
        "success": True,
        "movie": {"id": movie.get("id"), "title": movie.get("title")},
        "comment_count": len(comments),
        "matched_comment_titles": matched_titles,
        "data": build_movie_tfidf_wordcloud(movie, comments),
    }, None


def scatter_payload(df=None):
    df = movies_dataframe() if df is None else df
    if df.empty:
        return {"avg_rating": 0, "avg_vote_count": 0, "points": []}
    avg_rating = float(df["rating"].mean())
    avg_votes = float(df["vote_count"].mean()) if "vote_count" in df else 0
    points = []
    for _, row in df.iterrows():
        rating = float(row.get("rating", 0) or 0)
        votes = int(row.get("vote_count", 0) or 0)
        if rating >= avg_rating and votes >= avg_votes:
            quadrant = "高分高热"
        elif rating >= avg_rating:
            quadrant = "冷门佳片"
        elif votes >= avg_votes:
            quadrant = "高热争议"
        else:
            quadrant = "低热普通"
        points.append(
            {
                "id": int(row.get("id", 0) or 0),
                "title": row.get("title", ""),
                "rating": rating,
                "vote_count": votes,
                "year": int(row.get("year", 0) or 0),
                "genre": row.get("genre", ""),
                "quadrant": quadrant,
            }
        )
    return {"avg_rating": round(avg_rating, 2), "avg_vote_count": round(avg_votes, 0), "points": points}


def hidden_gems_payload(df=None):
    df = movies_dataframe() if df is None else df
    if df.empty:
        return []
    vote_limit = float(df["vote_count"].quantile(0.5)) if "vote_count" in df else 0
    rows = df[(df["rating"] >= 8.2) & (df["vote_count"] <= vote_limit)]
    if rows.empty:
        rows = df.sort_values(["rating", "vote_count"], ascending=[False, True]).head(12)
    return sanitize_records(rows.sort_values(["rating", "vote_count"], ascending=[False, True]).head(12).to_dict("records"))


def controversial_payload(df=None):
    df = movies_dataframe() if df is None else df
    if df.empty:
        return []
    vote_limit = float(df["vote_count"].quantile(0.7)) if "vote_count" in df else 0
    avg_rating = float(df["rating"].mean())
    rows = df[(df["vote_count"] >= vote_limit) & (df["rating"] < avg_rating)]
    if rows.empty:
        rows = df.sort_values(["vote_count", "rating"], ascending=[False, True]).head(12)
    return sanitize_records(rows.sort_values(["vote_count", "rating"], ascending=[False, True]).head(12).to_dict("records"))


def director_influence_payload(df=None):
    df = movies_dataframe() if df is None else df
    if df.empty:
        return []
    buckets = {}
    for _, row in df.iterrows():
        for director in split_multi_values(row.get("director", "")):
            item = buckets.setdefault(director, {"director": director, "movie_count": 0, "rating_sum": 0.0, "vote_count": 0})
            item["movie_count"] += 1
            item["rating_sum"] += float(row.get("rating", 0) or 0)
            item["vote_count"] += int(row.get("vote_count", 0) or 0)
    rows = []
    for item in buckets.values():
        avg_rating = item["rating_sum"] / item["movie_count"]
        rows.append(
            {
                "director": item["director"],
                "movie_count": item["movie_count"],
                "avg_rating": round(avg_rating, 2),
                "vote_count": item["vote_count"],
                "influence_score": round(avg_rating * math.log10(item["vote_count"] + 10), 2),
            }
        )
    return sorted(rows, key=lambda item: item["influence_score"], reverse=True)[:15]


def network_payload(df=None):
    df = movies_dataframe() if df is None else df
    nodes = {}
    links = {}
    if df.empty:
        return {"nodes": [], "links": []}

    for _, row in df.head(220).iterrows():
        directors = split_multi_values(row.get("director", ""))[:2]
        actors = split_multi_values(row.get("actors", ""))[:5]
        title = str(row.get("title", ""))
        for name in directors:
            node = nodes.setdefault(name, {"name": name, "category": "director", "value": 0, "movies": []})
            node["value"] += 2
            node["movies"].append(title)
        for name in actors:
            node = nodes.setdefault(name, {"name": name, "category": "actor", "value": 0, "movies": []})
            node["value"] += 1
            node["movies"].append(title)
        for director in directors:
            for actor in actors:
                key = (director, actor)
                link = links.setdefault(key, {"source": director, "target": actor, "value": 0})
                link["value"] += 1

    top_nodes = sorted(nodes.values(), key=lambda item: item["value"], reverse=True)[:80]
    names = {item["name"] for item in top_nodes}
    top_links = [link for link in links.values() if link["source"] in names and link["target"] in names][:140]
    return {"nodes": top_nodes, "links": top_links}


def enhanced_stats_view():
    return jsonify({"success": True, "data": base_stats_payload()})


app.view_functions["get_stats"] = enhanced_stats_view


@app.route("/api/insights/scatter", methods=["GET"])
def insight_scatter():
    return jsonify({"success": True, "data": scatter_payload()})


@app.route("/api/insights/hidden-gems", methods=["GET"])
def insight_hidden_gems():
    return jsonify({"success": True, "data": hidden_gems_payload()})


@app.route("/api/insights/controversial", methods=["GET"])
def insight_controversial():
    return jsonify({"success": True, "data": controversial_payload()})


@app.route("/api/insights/directors", methods=["GET"])
def insight_directors():
    return jsonify({"success": True, "data": director_influence_payload()})


@app.route("/api/insights/network", methods=["GET"])
def insight_network():
    return jsonify({"success": True, "data": network_payload()})


@app.route("/api/movie/<int:movie_id>", methods=["GET"])
def movie_detail(movie_id):
    movie = movie_by_id(movie_id)
    if not movie:
        return jsonify({"success": False, "message": "Movie not found"}), 404
    return jsonify({"success": True, "data": movie})


@app.route("/api/movie/<int:movie_id>/comments", methods=["GET"])
def movie_detail_comments(movie_id):
    movie = movie_by_id(movie_id)
    if not movie:
        return jsonify({"success": False, "message": "Movie not found"}), 404
    comments = movie_comments_by_title(movie.get("title", ""))
    return jsonify({"success": True, "data": comments})


@app.route("/api/movie/<int:movie_id>/wordcloud", methods=["GET"])
def movie_detail_wordcloud(movie_id):
    payload, error = movie_wordcloud_payload(movie_id)
    if error:
        return error
    return jsonify(payload)


@app.route("/api/movie/<int:movie_id>/sentiment", methods=["GET"])
def movie_detail_sentiment(movie_id):
    movie = movie_by_id(movie_id)
    if not movie:
        return jsonify({"success": False, "message": "Movie not found"}), 404
    comments = movie_comments_by_title(movie.get("title", ""))
    return jsonify({"success": True, "data": sentiment_rows(comments)})


if __name__ == "__main__":
    load_model()
    print("=" * 60)
    print("电影数据分析与评分预测系统后端")
    print("接口地址：http://localhost:5000")
    print("前端入口：../frontend/login.html")
    print("默认账号：admin / 123456")
    print("=" * 60)
    debug = os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes", "on"}
    app.run(host="0.0.0.0", port=5000, debug=debug, use_reloader=False)
