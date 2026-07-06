"""Generate clearly labeled demo short comments for movies without comments."""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "movie_analysis" / "data"
MOVIES_CSV = DATA_DIR / "movies.csv"
COMMENTS_CSV = DATA_DIR / "comments.csv"
OUT_CSV = DATA_DIR / "generated_demo_comments.csv"

FIELDNAMES = [
    "movie_title",
    "username",
    "star",
    "content",
    "source",
    "comment_url",
    "created_at",
    "useful_count",
    "useless_count",
    "reply_count",
]

USERNAMES = [
    "一张电影票",
    "坐在第七排",
    "周末看片员",
    "银幕散步者",
    "不剧透同学",
    "夜场观众",
    "胶片收藏家",
    "爆米花研究员",
    "慢半拍影迷",
    "片尾字幕党",
    "光影记录册",
    "电影备忘录",
]

GENRE_KEYWORDS = {
    "恐怖": ("氛围", "惊吓点", "压迫感", "音效"),
    "悬疑": ("谜题", "反转", "线索", "节奏"),
    "动作": ("动作场面", "追逐戏", "打斗", "剪辑"),
    "喜剧": ("笑点", "节奏", "包袱", "人物反应"),
    "爱情": ("情感线", "化学反应", "告白戏", "遗憾感"),
    "科幻": ("世界观", "设定", "视觉", "想象力"),
    "动画": ("画风", "角色", "分镜", "配音"),
    "剧情": ("人物", "情绪", "表演", "冲突"),
    "犯罪": ("冲突", "悬念", "人物动机", "黑色气质"),
    "战争": ("群像", "牺牲感", "场面调度", "历史感"),
    "冒险": ("旅程感", "奇观", "节奏", "伙伴关系"),
}

POSITIVE_TEMPLATES = [
    "{title}比预想中扎实，{kw1}和{kw2}都处理得挺顺，看到后半段会慢慢被带进去。",
    "完成度不错，{kw1}没有乱堆，{kw2}也有记忆点。不是神作，但看完挺满足。",
    "喜欢这种不急着解释一切的处理，{kw1}留得住，{kw2}也撑住了情绪。",
    "演员状态和整体节奏都在线，{kw1}特别加分，几个细节能看出主创有想法。",
    "本来没抱太高期待，结果观感比想象中好。{kw1}稳，{kw2}也不出戏。",
    "很适合在周末看的一部，故事推进清楚，{kw1}有亮点，收尾也算干净。",
]

MIXED_TEMPLATES = [
    "{title}优点和问题都明显，{kw1}是亮点，但{kw2}有几处还是偏套路。",
    "前半段进入得很快，后面稍微松了一点。{kw1}不错，整体差一口气。",
    "能看出主创想做出层次，{kw1}有效，但部分桥段衔接得有些急。",
    "观感不差，只是没有完全展开。{kw1}有意思，{kw2}再多打磨会更好。",
    "属于看完能聊两句的片子，{kw1}有抓人的地方，也有几处明显短板。",
    "整体还行，{kw1}比故事本身更出彩。期待值放平会比较容易接受。",
]

NEGATIVE_TEMPLATES = [
    "{title}的想法是有的，但剧本支撑不够，{kw1}没完全做起来，后面有点散。",
    "比较可惜，{kw1}本来能更好看，结果很多地方点到即止，情绪没顶上去。",
    "看得出在努力营造{kw1}，但{kw2}处理得太直，少了点真正的惊喜。",
    "表演比故事稳，{kw1}偶尔有亮点，可整体节奏还是拖了后腿。",
    "不是不能看，但记忆点有限。{kw1}和{kw2}都差一点火候。",
    "后半段有些失控，{kw1}没有兑现前面的铺垫，看完有点遗憾。",
]

SHORT_REACTIONS = [
    "有几句台词挺戳人。",
    "配乐一响，气氛就起来了。",
    "中段那场戏是全片最稳的地方。",
    "结尾处理得比我想象中克制。",
    "人物关系如果再多写一点会更好。",
    "适合对这个类型感兴趣的人看。",
    "节奏再紧一点就更舒服了。",
    "有些桥段熟悉，但不算难看。",
]


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def covered_titles() -> set[str]:
    return {
        str(row.get("movie_title", "")).strip()
        for row in read_csv(COMMENTS_CSV)
        if str(row.get("movie_title", "")).strip()
    }


def rating_value(movie: dict) -> float:
    try:
        return float(movie.get("rating", 0))
    except (TypeError, ValueError):
        return 0.0


def sentiment_plan(rating: float) -> list[str]:
    if rating >= 8.0:
        return ["positive"] * 7 + ["mixed"] * 2 + ["negative"]
    if rating >= 7.0:
        return ["positive"] * 5 + ["mixed"] * 3 + ["negative"] * 2
    if rating >= 6.0:
        return ["positive"] * 3 + ["mixed"] * 4 + ["negative"] * 3
    return ["positive"] * 2 + ["mixed"] * 3 + ["negative"] * 5


def star_for(sentiment: str, rating: float) -> int:
    if sentiment == "positive":
        return random.choice([4, 5, 5] if rating >= 8 else [4, 4, 5])
    if sentiment == "mixed":
        return random.choice([3, 3, 4])
    return random.choice([2, 2, 3] if rating >= 6 else [1, 2, 2, 3])


def keywords_for(genre: str) -> tuple[str, str]:
    words: list[str] = []
    for key, values in GENRE_KEYWORDS.items():
        if key in genre:
            words.extend(values)
    if not words:
        words = ["人物", "节奏", "情绪", "完成度"]
    if len(words) == 1:
        words.append("节奏")
    return tuple(random.sample(words, 2))


def template_for(sentiment: str) -> str:
    if sentiment == "positive":
        return random.choice(POSITIVE_TEMPLATES)
    if sentiment == "mixed":
        return random.choice(MIXED_TEMPLATES)
    return random.choice(NEGATIVE_TEMPLATES)


def build_content(movie: dict, sentiment: str, index: int) -> str:
    title = str(movie.get("title", "")).strip()
    genre = str(movie.get("genre", ""))
    kw1, kw2 = keywords_for(genre)
    base = template_for(sentiment).format(title=title, kw1=kw1, kw2=kw2)

    if index in {1, 6}:
        return random.choice(SHORT_REACTIONS)
    if index in {3, 8}:
        return f"{base} {random.choice(SHORT_REACTIONS)}"
    if index == 9:
        return f"{base} 但如果不是这个类型的受众，可能会觉得推进有点慢。"
    return base


def generate_for_movie(movie: dict, count: int = 10) -> list[dict]:
    title = str(movie.get("title", "")).strip()
    rating = rating_value(movie)
    sentiments = sentiment_plan(rating)
    random.shuffle(sentiments)
    today = date.today()
    rows = []

    for index, sentiment in enumerate(sentiments[:count]):
        star = star_for(sentiment, rating)
        rows.append(
            {
                "movie_title": title,
                "username": USERNAMES[index % len(USERNAMES)],
                "star": star,
                "content": build_content(movie, sentiment, index),
                "source": "generated-demo",
                "comment_url": "",
                "created_at": (today - timedelta(days=random.randint(5, 900))).isoformat(),
                "useful_count": random.randint(0, 260),
                "useless_count": random.randint(0, 45),
                "reply_count": random.randint(0, 18),
            }
        )
    return rows


def main() -> int:
    random.seed(20260611)
    movies = read_csv(MOVIES_CSV)
    covered = covered_titles()
    missing = [movie for movie in movies if str(movie.get("title", "")).strip() not in covered]
    rows = []
    for movie in missing:
        rows.extend(generate_for_movie(movie, 10))

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Movies without matched comments: {len(missing)}")
    print(f"Wrote demo comments: {len(rows)}")
    print(f"Output: {OUT_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
