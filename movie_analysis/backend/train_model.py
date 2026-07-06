"""Train a RandomForest model to predict whether a movie is high-rated."""
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from db import execute_query, test_connection


BASE_DIR = Path(__file__).resolve().parent
CSV_PATH = BASE_DIR.parent / "data" / "movies.csv"
MODEL_PATH = BASE_DIR / "movie_model.pkl"
FEATURE_COLUMNS = ["year", "genre", "country", "vote_count"]


def load_data_from_mysql():
    """Load movie rows from MySQL when the database is available."""
    if not test_connection():
        return None

    sql = """
        SELECT title, year, genre, country, director, writer, actors, rating, vote_count
        FROM movie
        WHERE rating IS NOT NULL
    """
    rows = execute_query(sql)
    if not rows:
        return None
    print(f"从 MySQL 读取 {len(rows)} 条电影数据。")
    return pd.DataFrame(rows)


def load_data_from_csv():
    """Load movie rows from data/movies.csv as a fallback."""
    if not CSV_PATH.exists():
        print(f"CSV 文件不存在：{CSV_PATH}")
        return None
    df = pd.read_csv(CSV_PATH)
    print(f"从 CSV 读取 {len(df)} 条电影数据。")
    return df


def prepare_dataset(df):
    """Build training features and labels from raw movie data."""
    data = df.copy()
    data = data.dropna(subset=["rating"])
    data["rating"] = pd.to_numeric(data["rating"], errors="coerce")
    data = data.dropna(subset=["rating"])

    data["year"] = pd.to_numeric(data["year"], errors="coerce")
    year_fill = int(data["year"].dropna().median()) if not data["year"].dropna().empty else 2000
    data["year"] = data["year"].fillna(year_fill).astype(int)

    data["vote_count"] = pd.to_numeric(data["vote_count"], errors="coerce").fillna(0).astype(int)
    data["genre"] = data["genre"].fillna("未知").replace("", "未知").astype(str)
    data["country"] = data["country"].fillna("未知").replace("", "未知").astype(str)
    data["high_rating"] = (data["rating"].astype(float) >= 8.0).astype(int)

    filled_year = int(df["year"].isna().sum()) if "year" in df else 0
    filled_genre = int(df["genre"].isna().sum()) if "genre" in df else 0
    filled_country = int(df["country"].isna().sum()) if "country" in df else 0
    print(f"可训练数据：{len(data)} 条。缺失年份填充：{filled_year} 条，缺失类型：{filled_genre} 条，缺失地区：{filled_country} 条。")
    if filled_year or filled_genre or filled_country:
        print("提示：缺失字段较多会降低模型效果；如需更准预测，请采集详情页补全年份、类型、地区和评价人数。")

    high_count = int(data["high_rating"].sum())
    normal_count = int(len(data) - high_count)
    print(f"高分电影：{high_count} 部，普通电影：{normal_count} 部。")

    return data[FEATURE_COLUMNS], data["high_rating"]


def build_pipeline():
    """Create preprocessing and classifier pipeline.

    Director, writer and actors are kept for display and analysis now. They can
    later be expanded into text features if the course project needs it.
    """
    preprocessor = ColumnTransformer(
        transformers=[
            ("number", "passthrough", ["year", "vote_count"]),
            ("category", OneHotEncoder(handle_unknown="ignore"), ["genre", "country"]),
        ]
    )

    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=160,
                    max_depth=10,
                    random_state=42,
                    class_weight="balanced",
                ),
            ),
        ]
    )


def train_and_save_model():
    """Train the model and save the full pipeline to backend/movie_model.pkl."""
    df = load_data_from_mysql()
    if df is None:
        print("MySQL 暂无可用数据，改用 CSV 训练。")
        df = load_data_from_csv()

    if df is None or len(df) < 10:
        print("训练数据不足，请先导入至少 10 条电影数据。")
        return False

    x, y = prepare_dataset(df)
    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y if y.nunique() > 1 else None,
    )

    model = build_pipeline()
    model.fit(x_train, y_train)

    y_pred = model.predict(x_test)
    print(f"测试集准确率：{accuracy_score(y_test, y_pred):.4f}")
    print(classification_report(y_test, y_pred, target_names=["普通电影", "高分电影"], zero_division=0))

    try:
        joblib.dump(model, MODEL_PATH)
    except PermissionError:
        print(f"模型保存失败：{MODEL_PATH} 正在被占用。请先关闭正在运行的 python app.py 后重试。")
        return False

    print(f"模型已保存：{MODEL_PATH}")
    return True


if __name__ == "__main__":
    if train_and_save_model():
        print("训练完成，可以启动后端：python app.py")
    else:
        print("训练失败，请检查数据文件或数据库连接。")
