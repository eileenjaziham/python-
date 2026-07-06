"""Generate word cloud from movie comments - simplified."""
import pymysql
import csv
import re
import jieba
from collections import Counter


def get_connection():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='hfj51632',
        database='movie_analysis',
        charset='utf8mb4'
    )


def main():
    print("正在获取评论...")
    comments = []

    # Get from database
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('SELECT content FROM movie_comment WHERE content IS NOT NULL AND content != ""')
    for row in cur.fetchall():
        if row[0]:
            comments.append(row[0])
    conn.close()
    print(f"数据库评论: {len(comments)} 条")

    # Get from CSV
    try:
        with open('movie_analysis/data/comments.csv', 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get('content'):
                    comments.append(row['content'])
    except FileNotFoundError:
        pass
    print(f"CSV评论: {len(comments)} 条")
    print(f"总计: {len(comments)} 条")

    print("\n正在分词...")
    words = []
    stopwords = {'的', '了', '是', '在', '我', '有', '和', '就', '不', '人', '都', '一', '上', '也',
                 '很', '到', '说', '要', '去', '你', '会', '着', '看', '好', '这', '个', '但', '被',
                 '让', '能', '对', '而', '与', '或', '以', '及', '为', '所', '从', '可以', '什么',
                 '怎么', '如何', '为什么', '吗', '呢', '吧', '啊', '哦', '已经', '就是', '不过', '只是',
                 '但是', '而且', '然后', '所以', '因为', '如果', '虽然', '那些', '这些', '那样', '这样',
                 '那么', '多少', '一下', '一点', '还有', '不是', '没有', '不会', '不要', '不能', '真是',
                 '觉得', '感觉', '确实', '相当', '完全', '真正', '简直', '本来', '原来', '如今', '当时',
                 '现在', '以后', '以前', '时候', '起来', '出来', '回来', '下来', '上去', '下去', '过来',
                 '过去', '进来', '出去', '继续', '开始', '结束', '完成', '通过', '经过', '根据', '按照',
                 '为了', '关于', '对于', '由于', '因此', '于是', '接着', '首先', '其次', '最后', '大家',
                 '别人', '自己', '本身', '自身', '个人', '他人', '谁', '哪儿', '哪里', '年', '月', '日'}

    for i, comment in enumerate(comments):
        # Extract Chinese characters
        chinese = re.findall(r'[\u4e00-\u9fff]+', str(comment))
        text = ' '.join(chinese)
        if text:
            segs = jieba.cut(text)
            for w in segs:
                if len(w) >= 2 and w not in stopwords:
                    words.append(w)
        if (i + 1) % 200000 == 0:
            print(f"  已处理 {i + 1} 条...")

    print(f"\n分词后词语数: {len(words)}")

    # Word frequency
    word_freq = Counter(words)
    top_words = word_freq.most_common(200)

    print("\n词频 Top 50:")
    for word, freq in top_words[:50]:
        print(f"  {word}: {freq}")

    # Save frequency
    with open('word_frequency_jieba.txt', 'w', encoding='utf-8') as f:
        for word, freq in top_words:
            f.write(f"{word}\t{freq}\n")
    print("\n词频已保存")

    # Generate word cloud
    if word_freq:
        try:
            from wordcloud import WordCloud
            import matplotlib.pyplot as plt

            font_path = 'C:/Windows/Fonts/simhei.ttf'
            wc = WordCloud(font_path=font_path, width=1920, height=1080,
                          background_color='white', max_words=200,
                          max_font_size=150, random_state=42, collocations=False)
            wc.generate_from_frequencies(word_freq)

            plt.figure(figsize=(16, 9))
            plt.imshow(wc, interpolation='bilinear')
            plt.axis('off')
            plt.savefig('movie_wordcloud.png', dpi=150, bbox_inches='tight')
            plt.close()
            print("词云已保存到: movie_wordcloud.png")
        except Exception as e:
            print(f"生成词云失败: {e}")

    print("\n完成!")


if __name__ == "__main__":
    main()