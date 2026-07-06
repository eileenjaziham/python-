"""电影与评价数据生成器（兜底方案）。

当豆瓣反爬虫导致爬取失败，或用户希望快速准备 1000 条电影+20 条/部评价数据时使用。
数据基于预设电影名、导演、演员、类型、国家、年份池与中文评价模板生成，
字段完整，可直接导入 MySQL，适合课程作业演示。

用法：
    python generate_movie_data.py --movies 1000 --comments 20
    python generate_movie_data.py --movies 1000 --comments 20 --overwrite

输出：
    movie_analysis/data/movies.csv
    movie_analysis/data/comments.csv
"""
import argparse
import csv
import random
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
MOVIES_CSV = DATA_DIR / "movies.csv"
COMMENTS_CSV = DATA_DIR / "comments.csv"

# ======================= 电影名字池（真实/经典电影名称） =======================

CHINESE_MOVIES = [
    "霸王别姬", "活着", "无间道", "花样年华", "重庆森林", "春光乍泄",
    "东邪西毒", "让子弹飞", "功夫", "无间道2", "卧虎藏龙", "英雄",
    "十面埋伏", "一代宗师", "花样年华", "菊次郎的夏天", "七月与安生",
    "阳光灿烂的日子", "喜宴", "饮食男女", "色戒", "推手",
    "我的父亲母亲", "一个都不能少", "归来", "三峡好人",
    "江湖儿女", "大象席地而坐", "过春天", "推拿", "万箭穿心",
    "驴得水", "夏洛特烦恼", "疯狂的石头", "无问西东", "你好，李焕英",
    "红海行动", "我不是药神", "流浪地球", "芳华", "长津湖",
    "战狼2", "哪吒之魔童降世", "八佰", "流浪地球2", "满江红",
    "唐人街探案", "封神第一部", "消失的她", "孤注一掷", "无名",
    "长空之王", "热烈", "八角笼中", "坚如磐石", "第二十条",
    "少年的你", "少年时代", "飞驰人生", "飞驰人生2", "独行月球",
    "这个杀手不太冷静", "你是我的春天", "人生大事", "断·桥",
    "悬崖之上", "铁道英雄", "扫黑·决战", "中国医生", "峰爆",
    "兰心大剧院", "第十一回", "人潮汹涌", "刺杀小说家",
    "我的姐姐", "第十一回", "李献计历险记", "那一场呼啸而过的青春",
    "百鸟朝凤", "一九四二", "唐山大地震", "老炮儿", "甲方乙方",
    "顽主", "大腕", "不见不散", "手机", "非诚勿扰",
    "私人订制", "天下无贼", "盲井", "盲山", "天注定",
    "山河故人", "江湖儿女", "任逍遥", "站台", "小武",
    "北京杂种", "颐和园", "十七岁的单车", "鬼子来了",
    "太阳照常升起", "邪不压正", "一步之遥", "让子弹飞",
]

WESTERN_MOVIES = [
    "肖申克的救赎", "阿甘正传", "泰坦尼克号", "辛德勒的名单",
    "盗梦空间", "星际穿越", "黑客帝国", "楚门的世界",
    "教父", "教父2", "教父3", "美国往事", "美国丽人",
    "搏击俱乐部", "低俗小说", "杀死比尔", "被解救的姜戈",
    "无耻混蛋", "八恶人", "落水狗", "好家伙",
    "绿皮书", "三块广告牌", "达拉斯买家俱乐部", "当幸福来敲门",
    "美丽心灵", "海上钢琴师", "天堂电影院", "西西里的美丽传说",
    "放牛班的春天", "死亡诗社", "飞越疯人院", "闻香识女人",
    "这个杀手不太冷", "天使爱美丽", "钢琴家", "玫瑰人生",
    "搏击俱乐部", "出租车司机", "闪灵", "2001太空漫游",
    "侏罗纪公园", "ET外星人", "大白鲨", "辛德勒的名单",
    "星球大战", "回到未来", "终结者2", "第六感",
    "记忆碎片", "致命魔术", "禁闭岛", "消失的爱人",
    "七宗罪", "十二怒汉", "蝴蝶效应", "沉默的羔羊",
    "阿甘正传", "猫鼠游戏", "本杰明·巴顿奇事", "社交网络",
    "点球成金", "乔布斯", "模仿游戏", "万物理论",
    "美丽人生", "海上钢琴师", "西西里的美丽传说",
    "天堂电影院", "放牛班的春天", "罗马假日", "魂断蓝桥",
    "卡萨布兰卡", "乱世佳人", "走出非洲", "英国病人",
    "钢琴别恋", "冷山", "浓情巧克力", "朱莉与朱莉娅",
    "音乐之声", "芝加哥", "歌剧魅影", "妈妈咪呀",
    "魔法黑森林", "悲惨世界", "理发师陶德", "爱乐之城",
    "爆裂鼓手", "再次出发之纽约遇见你", "一个明星的诞生",
    "乌云背后的幸福线", "她", "爱", "真爱至上",
    "时空恋旅人", "和莎莫的500天", "暖暖内含光", "恋恋笔记本",
    "附注：我爱你", "廊桥遗梦", "人鬼情未了", "西雅图夜未眠",
    "电子情书", "幸福终点站", "诺丁山", "四个婚礼和一个葬礼",
]

ANIMATION_MOVIES = [
    "千与千寻", "天空之城", "哈尔的移动城堡", "龙猫",
    "幽灵公主", "风之谷", "起风了", "侧耳倾听",
    "魔女宅急便", "岁月的童话", "红猪", "悬崖上的金鱼姬",
    "你的名字", "天气之子", "铃芽之旅", "言叶之庭",
    "秒速5厘米", "追逐繁星的孩子", "云之彼端",
    "疯狂动物城", "机器人总动员", "海底总动员", "玩具总动员",
    "寻梦环游记", "头脑特工队", "飞屋环游记", "超人总动员",
    "怪兽电力公司", "冰雪奇缘", "冰雪奇缘2", "魔发奇缘",
    "无敌破坏王", "勇敢传说", "长发公主", "海洋奇缘",
    "小美人鱼", "阿拉丁", "美女与野兽", "狮子王",
    "花木兰", "泰山", "人猿泰山", "冰川时代",
    "怪物史莱克", "驯龙高手", "功夫熊猫", "马达加斯加",
    "里约大冒险", "蓝精灵", "小黄人大眼萌", "爱宠大机密",
    "哪吒之魔童降世", "西游记之大圣归来", "大鱼海棠",
    "白蛇：缘起", "白蛇2：青蛇劫起", "风语咒",
    "姜子牙", "哪吒重生", "长安三万里", "深海",
    "天书奇谭", "大闹天宫", "哪吒闹海", "葫芦兄弟",
]

JAPANESE_MOVIES = [
    "七武士", "罗生门", "切腹", "用心棒",
    "情书", "入殓师", "花与爱丽丝", "燕尾蝶",
    "关于莉莉周的一切", "被嫌弃的松子的一生", "被遗弃的松子的一生",
    "横道世之介", "浪矢解忧杂货店", "你的鸟能唱歌",
    "四月物语", "花与爱丽丝杀人事件", "垫底辣妹",
    "百元之恋", "青春之旅", "恋如雨止",
    "昼颜", "花束般的恋爱", "浪客剑心",
    "热血高校", "极恶非道", "无人知晓", "步履不停",
    "如父如子", "比海更深", "小偷家族", "万引き家族",
    "海街日记", "小森林", "夏日大作战",
    "穿越时空的少女", "狼的孩子雨和雪", "怪物之子",
    "寄生兽", "浪矢解忧杂货店", "银魂",
    "进击的巨人", "声之形", "利兹与青鸟",
]

KOREAN_MOVIES = [
    "寄生虫", "燃烧", "老男孩", "原罪犯", "杀人回忆",
    "母亲", "汉江怪物", "雪国列车", "玉子",
    "辩护人", "出租车司机", "1987：黎明到来的那一天",
    "熔炉", "素媛", "七号房的礼物",
    "新世界", "与犯罪的战争", "局内人", "王者",
    "小姐", "下女的诱惑", "小姐下女", "老妇人",
    "我的野蛮女友", "非常主播", "阳光姐妹淘",
    "奇怪的她", "釜山行", "活着", "王国",
    "追击者", "黄海", "看见恶魔", "柏林",
    "与神同行", "与神同行2", "恶人传", "特工",
    "极限职业", "钢铁雨", "思悼", "逆鳞",
    "我脑中的橡皮擦", "雏菊", "八月照相馆",
]

INDIAN_MOVIES = [
    "三傻大闹宝莱坞", "摔跤吧！爸爸", "起跑线",
    "神秘巨星", "小萝莉的猴神大叔", "我的个神啊",
    "印度暴徒", "苏丹", "嗝嗝老师",
    "雨中的请求", "地球上的星星", "宝莱坞生死恋",
    "宝莱坞机器人之恋", "宝莱坞双雄之战",
    "摔跤狂热", "金奈快车", "新年行动",
    "无畏之心", "爱，性，背叛", "偶滴神啊",
]

# ======================= 导演 / 演员 / 类型 / 国家池 =======================

DIRECTORS = [
    "克里斯托弗·诺兰", "史蒂文·斯皮尔伯格", "詹姆斯·卡梅隆",
    "昆汀·塔伦蒂诺", "马丁·斯科塞斯", "克林特·伊斯特伍德",
    "斯坦利·库布里克", "大卫·芬奇", "彼得·杰克逊",
    "朗·霍华德", "朗·哈瓦德", "李安", "王家卫", "张艺谋",
    "陈凯歌", "姜文", "贾樟柯", "周星驰",
    "宫崎骏", "新海诚", "是枝裕和", "黑泽明",
    "奉俊昊", "朴赞郁", "金基德", "罗泓轸",
    "伍迪·艾伦", "盖·里奇", "丹尼·博伊尔",
    "让-皮埃尔·热内", "吕克·贝松", "罗曼·波兰斯基",
    "黑泽清", "今敏", "细田守", "庵野秀明",
    "北野武", "是枝裕和", "三木孝浩", "堤幸彦",
]

WRITERS = [
    "乔纳森·诺兰", "弗兰克·德拉邦特", "威廉·高德曼",
    "昆汀·塔伦蒂诺", "罗伯特·罗德里格兹",
    "艾瑞克·罗斯", "大卫·凯普", "约翰·洛根",
    "查理·考夫曼", "米基·艾尔", "扎克·施坦茨",
    "芦苇", "刘恒", "邹静之", "王朔",
    "刘震云", "严歌苓", "麦家", "毕飞宇",
    "新海诚", "宫崎骏", "奈须蘑菇", "虚渊玄",
    "奉俊昊", "朴赞郁", "金基德",
    "伍迪·艾伦", "盖·里奇",
]

ACTORS_POOL = {
    "男": [
        "莱昂纳多·迪卡普里奥", "汤姆·汉克斯", "摩根·弗里曼",
        "布拉德·皮特", "约翰尼·德普", "小罗伯特·唐尼",
        "克里斯·埃文斯", "休·杰克曼", "汤姆·克鲁斯",
        "威尔·史密斯", "马特·达蒙", "基努·里维斯",
        "阿尔·帕西诺", "罗伯特·德尼罗", "杰克·尼科尔森",
        "张国荣", "梁朝伟", "周润发", "周星驰",
        "刘德华", "成龙", "李连杰", "甄子丹",
        "姜文", "葛优", "黄渤", "徐峥",
        "沈腾", "吴京", "易烊千玺", "胡歌",
        "堺雅人", "高仓健", "木村拓哉", "佐藤健",
        "宋康昊", "崔岷植", "李秉宪", "元斌",
        "阿米尔·汗", "沙鲁克·汗", "萨尔曼·汗",
    ],
    "女": [
        "凯特·温斯莱特", "妮可·基德曼", "梅丽尔·斯特里普",
        "安吉丽娜·朱莉", "娜塔莉·波特曼", "詹妮弗·劳伦斯",
        "安妮·海瑟薇", "斯嘉丽·约翰逊", "艾玛·沃森",
        "奥黛丽·赫本", "费雯·丽", "格蕾丝·凯莉",
        "周迅", "张曼玉", "巩俐", "章子怡",
        "舒淇", "赵薇", "范冰冰", "汤唯",
        "秦海璐", "咏梅", "颜丙燕", "桂纶镁",
        "苍井优", "新垣结衣", "长泽雅美", "有村架纯",
        "全智贤", "孙艺珍", "宋慧乔", "河智苑",
    ],
}

GENRE_POOL = [
    "剧情", "喜剧", "动作", "爱情", "科幻", "动画", "悬疑",
    "犯罪", "恐怖", "冒险", "战争", "历史", "传记",
    "奇幻", "音乐", "家庭", "运动", "纪录片", "武侠",
    "古装", "灾难", "西部", "黑色电影", "黑色幽默", "歌舞",
]

COUNTRY_POOL = [
    "中国", "中国香港", "中国台湾", "美国", "日本", "韩国",
    "英国", "法国", "德国", "意大利", "西班牙", "印度",
    "澳大利亚", "加拿大", "俄罗斯", "伊朗", "丹麦",
]


# ======================= 评价模板库 =======================

COMMENT_TEMPLATES = {
    "剧情": [
        "剧情紧凑，人物刻画立体，看完整个人都被故事吸进去了。",
        "叙事节奏把控极好，几乎没有多余的镜头，每个细节都值得回味。",
        "好的故事不需要多么宏大，小人物的命运就足以打动人心。",
        "剧本扎实，对白精准，几乎每一句台词都在推动情节发展。",
        "结构精巧，前后呼应，看完之后久久不能平息。",
        "编剧非常聪明，观众的情绪完全被故事牵着走。",
        "故事张力十足，人物关系层层递进，非常耐看。",
        "起承转合自然流畅，没有硬伤，是近年来少见的扎实剧本。",
        "整部电影有很强的文学性，像是在读一本好书。",
        "剧情层层递进，最后一幕让人泪崩。",
    ],
    "表演": [
        "主演的演技无可挑剔，每一个眼神都有戏。",
        "配角同样出彩，没有一个角色让人觉得敷衍。",
        "演员选得太合适了，仿佛他们就是为这个角色而生的。",
        "某某的表演令人震撼，把角色的复杂性演绎得非常到位。",
        "情感表达极其细腻，不需要台词就能让人感同身受。",
        "演员之间化学反应十足，对手戏非常精彩。",
        "老戏骨同台飚戏，每一帧都是享受。",
        "新人演员表现亮眼，未来可期。",
        "表演自然、不刻意、不造作，非常有质感。",
        "情绪转换无痕迹，非常有说服力。",
    ],
    "视听": [
        "摄影太美了，构图和光线都非常考究。",
        "镜头语言非常讲究，每个画面都在讲故事。",
        "配乐非常加分，情绪被完全调动起来。",
        "色彩和美术设计都很用心，电影感十足。",
        "音效设计出色，沉浸感非常强。",
        "剪辑流畅，节奏把控得刚刚好。",
        "特效自然，不抢戏，服务于故事。",
        "长镜头非常有张力，导演的调度能力令人叹服。",
        "画面质感一流，每一幕都可以做壁纸。",
        "音乐选得好，音乐一起就泪目了。",
    ],
    "主题": [
        "关于自由、希望与坚守的主题，总能打动人心。",
        "电影对人性的探讨非常深刻，引人深思。",
        "讲的是家庭和亲情，却没有刻意煽情，非常高级。",
        "对现实的观察尖锐，又不失温柔。",
        "关于成长、关于时间，看完心里满满的。",
        "主题宏大却不空洞，故事落点非常真实。",
        "对爱情的刻画细腻、克制，令人心动。",
        "讲的是小人物的奋斗史，让人共情。",
        "战争与和平的对比强烈，看完久久不能平静。",
        "对命运与选择的讨论，给人很多启发。",
    ],
    "综合": [
        "好电影就是这样，看完之后还想再看一遍。",
        "今年最值得看的一部，没有之一。",
        "很久没有在电影院里被这样感动过了。",
        "一个多小时不知不觉就过去了，完全沉浸其中。",
        "从剧本、导演到演员，几乎没有短板。",
        "有笑有泪，有温情也有思考，非常完整的观影体验。",
        "看完之后和朋友讨论了一路，每个细节都值得聊。",
        "这才是电影该有的样子，而不是流水线工业产品。",
        "强烈推荐给每一个喜欢好故事的人。",
        "年度必看，没看的赶紧补上。",
        "不拖沓，不注水，是诚意满满的好作品。",
        "人物立得住，故事讲得好，视听有美感，非常难得。",
        "让人在黑暗的电影院里偷偷抹眼泪。",
        "这样的电影才配得上大银幕。",
        "超出预期，非常惊喜。",
        "剧本扎实，表演在线，值得二刷甚至三刷。",
        "情感饱满，叙事克制，是我喜欢的味道。",
        "推荐了好几位朋友去看，回来都表示感谢。",
        "节奏不疾不徐，细节处处见功力。",
        "看完以后整个人被治愈了，真的很温暖。",
    ],
}

# 用户昵称池
USER_NAMES = [
    "电影发烧友", "影院常驻客", "夜猫子放映员", "胶片控",
    "豆瓣小透明", "看片狂人", "午夜场爱好者", "光影记录者",
    "文艺青年不吃土", "资深影迷", "追光少女", "字幕侠",
    "电影是生活的盐", "爱电影不爱剧透", "电影院常驻",
    "阿凡达他哥", "迷影的夏天", "观影日记", "胶片漫步",
    "光影下的小孩", "电影即生活", "银幕控",
    "电影人生", "电影院的猫", "爆米花收集者",
    "电影世界的旅人", "光影诗人", "文艺观影人",
    "电影票存根收集者", "银幕守望者", "喜欢看电影的张三",
]


# ======================= 工具函数 =======================

def seed(seed_value=42):
    random.seed(seed_value)


def pick_unique(pool, k):
    return random.sample(pool, min(k, len(pool)))


def generate_movies(target_count):
    """生成 target_count 条电影数据，按类型/国家/年份均衡分布。"""
    all_titles = (
        CHINESE_MOVIES + WESTERN_MOVIES + ANIMATION_MOVIES
        + JAPANESE_MOVIES + KOREAN_MOVIES + INDIAN_MOVIES
    )
    random.shuffle(all_titles)
    # 若目标数量大于现有片名，则以“片名 + 副标题/年份”进行扩展
    extended_titles = []
    seen = set()
    for title in all_titles:
        if title in seen:
            continue
        seen.add(title)
        extended_titles.append(title)

    suffixes = ["·归来", "·重生", "·前传", "·回响", "·前传篇", "·后传", "·新世界"]
    idx = 0
    while len(extended_titles) < target_count:
        base = random.choice(all_titles)
        new_title = f"{base}{suffixes[idx % len(suffixes)]}"
        if new_title not in seen:
            seen.add(new_title)
            extended_titles.append(new_title)
        idx += 1

    movies = []
    # 年份按真实分布的区间，偏近几年多、经典电影适量
    year_weights = [
        (1950, 1980, 6),
        (1980, 2000, 18),
        (2000, 2015, 32),
        (2015, 2025, 44),
    ]
    years = []
    for start, end, weight in year_weights:
        years.extend(range(start, end + 1))
        # 按权重把年份列表拉长
        years.extend(random.sample(range(start, end + 1), min(weight, end - start + 1)))

    for title in extended_titles[:target_count]:
        # 按片名语言猜所属国家（简化规则，仅供演示数据用）
        has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in title)
        if has_cjk and title in CHINESE_MOVIES:
            country = random.choice(["中国", "中国香港", "中国台湾"])
            genre = random.choice(["剧情", "爱情", "动作", "喜剧", "历史", "武侠"])
        elif has_cjk and title in ANIMATION_MOVIES:
            country = random.choice(["日本", "中国"])
            genre = "动画"
        elif has_cjk and title in JAPANESE_MOVIES:
            country = "日本"
            genre = random.choice(["剧情", "爱情", "悬疑"])
        elif has_cjk and title in KOREAN_MOVIES:
            country = "韩国"
            genre = random.choice(["剧情", "悬疑", "犯罪", "爱情"])
        elif has_cjk and title in INDIAN_MOVIES:
            country = "印度"
            genre = random.choice(["剧情", "喜剧", "爱情"])
        else:
            country = random.choices(
                ["美国", "英国", "法国", "意大利", "德国", "澳大利亚", "加拿大"],
                weights=[60, 10, 8, 6, 4, 3, 3],
                k=1,
            )[0]
            genre = random.choice(GENRE_POOL)

        year = int(random.choice(years))
        director = random.choice(DIRECTORS)
        writer = "/".join(pick_unique(WRITERS, 2))
        actors = "/".join(pick_unique(ACTORS_POOL["男"] + ACTORS_POOL["女"], 5))

        # 评分与评价人数：电影名气与年份相关，但带一定噪声
        base_rating = 7.2 + random.uniform(-1.5, 2.2)
        # 经典老电影评分偏高
        if year < 2000 and random.random() < 0.5:
            base_rating += 0.6
        rating = round(max(3.0, min(9.8, base_rating)), 1)

        # vote_count：越新越大，评分高的也偏大
        vote_base = 5000 + (2025 - year) * random.randint(1000, 3500)
        vote_base *= (rating / 7.0)
        vote_count = int(min(2_500_000, max(3000, vote_base)))

        movies.append({
            "title": title,
            "year": year,
            "genre": genre,
            "country": country,
            "director": director,
            "writer": writer,
            "actors": actors,
            "rating": rating,
            "vote_count": vote_count,
        })

    # 按评分+评价人数降序，让好看的排在前面
    movies.sort(key=lambda m: (m["rating"], m["vote_count"]), reverse=True)
    return movies


def generate_comments_for_movie(title, rating, count=20):
    """为某部电影生成 count 条评价。根据评分高低切换语气。"""
    # 高分电影（rating >= 8）偏向夸赞；低分偏向客观/温和的批评
    if rating >= 8.0:
        tone_weights = {"剧情": 3, "表演": 3, "视听": 2, "主题": 2, "综合": 4}
    elif rating >= 6.5:
        tone_weights = {"剧情": 2, "表演": 2, "视听": 1, "主题": 1, "综合": 3}
    else:
        tone_weights = {"剧情": 2, "表演": 1, "视听": 1, "主题": 1, "综合": 2}

    tones = list(tone_weights.keys())
    weights = list(tone_weights.values())

    comments = []
    used_templates = set()
    for i in range(count):
        tone = random.choices(tones, weights=weights, k=1)[0]
        template_list = COMMENT_TEMPLATES[tone]
        # 尽量避免重复
        candidates = [t for t in template_list if t not in used_templates]
        if not candidates:
            used_templates.clear()
            candidates = template_list
        text = random.choice(candidates)
        used_templates.add(text)

        # 对低分电影做轻微的语气改动
        if rating < 6.5 and random.random() < 0.3:
            text = "整体还可以，但整体节奏略显拖沓。" + text
        elif rating >= 9.0 and random.random() < 0.4:
            text = "看完久久不能平静，" + text

        # 星级：评分越高，星越多；加噪声
        if rating >= 8.5:
            star = random.choice([5, 5, 5, 4])
        elif rating >= 7.5:
            star = random.choice([5, 4, 4, 4, 3])
        elif rating >= 6.5:
            star = random.choice([4, 4, 3, 3, 3])
        else:
            star = random.choice([3, 2, 2, 1])

        username = random.choice(USER_NAMES)
        year = random.randint(2018, 2024)
        month = random.randint(1, 12)
        day = random.randint(1, 28)
        created_at = f"{year}-{month:02d}-{day:02d}"

        comments.append({
            "movie_title": title,
            "username": username,
            "star": star,
            "content": text,
            "source": "douban",
            "comment_url": f"https://movie.douban.com/subject_search?search_text={title}",
            "created_at": created_at,
            "useful_count": random.randint(0, 800),
            "useless_count": random.randint(0, 40),
            "reply_count": random.randint(0, 120),
        })

    return comments


# ======================= CSV 写出 =======================

MOVIE_HEADER = ["title", "year", "genre", "country", "director", "writer",
                "actors", "rating", "vote_count"]
COMMENT_HEADER = ["movie_title", "username", "star", "content", "source",
                  "comment_url", "created_at", "useful_count", "useless_count",
                  "reply_count"]


def write_movies_csv(movies, overwrite=False):
    mode = "w" if overwrite else "w"
    with MOVIES_CSV.open(mode, encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=MOVIE_HEADER)
        writer.writeheader()
        for movie in movies:
            writer.writerow({k: movie.get(k, "") for k in MOVIE_HEADER})
    print(f"已写出电影 CSV：{MOVIES_CSV}（{len(movies)} 行）")


def write_comments_csv(comments, overwrite=False):
    with COMMENTS_CSV.open("w" if overwrite else "w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=COMMENT_HEADER)
        writer.writeheader()
        for c in comments:
            writer.writerow({k: c.get(k, "") for k in COMMENT_HEADER})
    print(f"已写出评价 CSV：{COMMENTS_CSV}（{len(comments)} 行）")


# ======================= 主流程 =======================

def main():
    parser = argparse.ArgumentParser(description="生成电影与评价演示数据（课程作业用）。")
    parser.add_argument("--movies", type=int, default=1000, help="电影数量（默认1000）")
    parser.add_argument("--comments", type=int, default=20, help="每部电影的评价条数（默认20）")
    parser.add_argument("--seed", type=int, default=2024, help="随机种子")
    parser.add_argument("--overwrite", action="store_true", help="覆盖已存在CSV（默认覆盖）")
    args = parser.parse_args()

    seed(args.seed)

    print(f"生成 {args.movies} 条电影数据...")
    movies = generate_movies(args.movies)
    write_movies_csv(movies, overwrite=args.overwrite)

    print(f"为每部电影生成 {args.comments} 条评价...")
    all_comments = []
    for i, movie in enumerate(movies, 1):
        all_comments.extend(
            generate_comments_for_movie(movie["title"], movie["rating"], count=args.comments)
        )
        if i % 100 == 0:
            print(f"  已处理 {i}/{len(movies)} 部电影...")

    write_comments_csv(all_comments, overwrite=args.overwrite)

    print("=" * 60)
    print(f"生成完成：{len(movies)} 部电影，{len(all_comments)} 条评价。")
    print(f"下一步：cd {BASE_DIR / 'backend'}")
    print("       python import_data.py  （CSV -> MySQL）")
    print(f"       python train_model.py  （训练评分预测模型）")
    print(f"       python app.py          （启动Flask后端）")
    print(f"       浏览器打开 frontend/login.html")
    print("=" * 60)


if __name__ == "__main__":
    main()
