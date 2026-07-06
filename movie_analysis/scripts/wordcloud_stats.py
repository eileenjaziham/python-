"""Generate word cloud from movie comments in database."""
import pymysql
from collections import Counter
import re


def get_connection():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='hfj51632',
        database='movie_analysis',
        charset='utf8mb4'
    )


def extract_chinese_text(text):
    """Extract Chinese characters from text."""
    if not text:
        return ""
    # Extract Chinese characters
    chinese_chars = re.findall(r'[\u4e00-\u9fff]+', str(text))
    return ' '.join(chinese_chars)


def generate_wordcloud_from_db():
    """Generate word frequency from database comments."""
    conn = get_connection()
    cur = conn.cursor()

    # Get all comments content
    cur.execute('SELECT content FROM movie_comment WHERE content IS NOT NULL AND content != ""')
    comments = [row[0] for row in cur.fetchall()]

    # Also get comments from CSV file
    import csv
    csv_comments = []
    try:
        with open('movie_analysis/data/comments.csv', 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get('content'):
                    csv_comments.append(row['content'])
    except FileNotFoundError:
        pass

    all_comments = comments + csv_comments
    print(f"评论总数: {len(all_comments)}")

    # Extract Chinese text
    all_text = []
    for comment in all_comments:
        text = extract_chinese_text(comment)
        if text:
            all_text.append(text)

    full_text = ' '.join(all_text)
    print(f"提取的中文文本长度: {len(full_text)} 字符")

    # Count word frequencies (by character n-grams for Chinese)
    # For Chinese word cloud, we typically use jieba for word segmentation
    try:
        import jieba
        words = []
        for text in all_text:
            words.extend(jieba.cut(text))

        # Filter stopwords and single characters
        stopwords = {'的', '了', '是', '在', '我', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好', '自己', '这'}
        words = [w for w in words if len(w) >= 2 and w not in stopwords]

        word_freq = Counter(words)
        top_words = word_freq.most_common(100)

        print("\n词频统计 Top 30:")
        for word, freq in top_words[:30]:
            print(f"  {word}: {freq}")

        return word_freq

    except ImportError:
        print("jieba 未安装，使用字符频率统计...")
        # Fallback: character frequency
        char_freq = Counter(full_text)
        top_chars = char_freq.most_common(100)
        print("\n字符频率 Top 30:")
        for char, freq in top_chars[:30]:
            print(f"  {char}: {freq}")
        return char_freq


def save_word_frequency(word_freq, output_file='word_frequency.txt'):
    """Save word frequency to file."""
    with open(output_file, 'w', encoding='utf-8') as f:
        for word, freq in word_freq.most_common(200):
            f.write(f"{word}\t{freq}\n")
    print(f"\n词频已保存到: {output_file}")


if __name__ == "__main__":
    word_freq = generate_wordcloud_from_db()
    save_word_frequency(word_freq)