"""
数据导入脚本 - 将爬取的JSON数据导入MySQL
"""
import json
from models import db, Movie


def init_database(app):
    """初始化数据库"""
    with app.app_context():
        db.create_all()
        print('数据库表已创建')


def import_movies_from_json(app, json_file='movies.json'):
    """从JSON文件导入电影数据"""
    with app.app_context():
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                movies_data = json.load(f)

            count = 0
            for item in movies_data:
                # 检查是否已存在
                existing = Movie.query.filter_by(movie_id=item.get('movie_id', '')).first()
                if existing:
                    continue

                movie = Movie(
                    movie_id=item.get('movie_id', ''),
                    title=item.get('title', ''),
                    director=item.get('director', ''),
                    actor=item.get('actor', ''),
                    genre=item.get('genre', ''),
                    duration=item.get('duration', 0) or 0,
                    release_date=item.get('release_date', ''),
                    score=item.get('score', 0) or 0,
                    box_office=item.get('box_office', 0) or 0,
                    region=item.get('region', ''),
                    synopsis=item.get('synopsis', '')
                )
                db.session.add(movie)
                count += 1

            db.session.commit()
            print(f'成功导入 {count} 部电影')
            return count

        except FileNotFoundError:
            print(f'文件 {json_file} 不存在，请先运行爬虫')
            return 0
        except Exception as e:
            db.session.rollback()
            print(f'导入失败: {e}')
            return 0


def create_sample_data(app):
    """创建示例数据（当没有爬虫数据时）"""
    with app.app_context():
        # 检查是否已有数据
        if Movie.query.first():
            print('数据库已有数据')
            return

        sample_movies = [
            {'movie_id': '1', 'title': '流浪地球', 'director': '郭帆', 'actor': '吴京,屈楚萧',
             'genre': '科幻,冒险', 'duration': 125, 'release_date': '2019-02-05',
             'score': 8.4, 'box_office': 468700, 'region': '中国', 'synopsis': '太阳即将毁灭，人类在地球表面建造推进器'},

            {'movie_id': '2', 'title': '满江红', 'director': '张艺谋', 'actor': '沈腾,易烊千玺',
             'genre': '喜剧,悬疑', 'duration': 159, 'release_date': '2023-01-22',
             'score': 7.2, 'box_office': 405000, 'region': '中国', 'synopsis': '南宋绍兴年间，秦桧率兵与金国会谈'},

            {'movie_id': '3', 'title': '流浪地球2', 'director': '郭帆', 'actor': '吴京,刘德华',
             'genre': '科幻,冒险', 'duration': 173, 'release_date': '2023-01-22',
             'score': 8.3, 'box_office': 402100, 'region': '中国', 'synopsis': '太阳危机即将来袭，人类在地球建造万座行星发动机'},

            {'movie_id': '4', 'title': '消失的她', 'director': '崔睿,刘翔', 'actor': '朱一龙,倪妮',
             'genre': '悬疑,犯罪', 'duration': 122, 'release_date': '2023-06-22',
             'score': 7.1, 'box_office': 352300, 'region': '中国', 'synopsis': '东南亚某国，一男子离奇失踪'},

            {'movie_id': '5', 'title': '孤注一掷', 'director': '申奥', 'actor': '张艺兴,金晨',
             'genre': '犯罪,剧情', 'duration': 118, 'release_date': '2023-08-08',
             'score': 7.0, 'box_office': 382600, 'region': '中国', 'synopsis': '程序员潘生被诱骗到境外诈骗工厂'},

            {'movie_id': '6', 'title': '长津湖', 'director': '陈凯歌,徐克', 'actor': '吴京,易烊千玺',
             'genre': '战争,历史', 'duration': 176, 'release_date': '2021-09-30',
             'score': 7.4, 'box_office': 576400, 'region': '中国', 'synopsis': '抗美援朝战争第二次战役中，中国人民志愿军第九兵团'},

            {'movie_id': '7', 'title': '你好，李焕英', 'director': '贾玲', 'actor': '贾玲,张小斐',
             'genre': '喜剧,奇幻', 'duration': 122, 'release_date': '2021-02-12',
             'score': 8.3, 'box_office': 544100, 'region': '中国', 'synopsis': '女儿贾晓玲意外穿越回1981年，与年轻时的母亲相遇'},

            {'movie_id': '8', 'title': '哪吒之魔童降世', 'director': '饺子', 'actor': '吕艳婷,囧森瑟夫',
             'genre': '动画,奇幻', 'duration': 110, 'release_date': '2019-07-26',
             'score': 8.5, 'box_office': 507100, 'region': '中国', 'synopsis': '哪吒逆天改命，与命运抗争'},

            {'movie_id': '9', 'title': '战狼2', 'director': '吴京', 'actor': '吴京,弗兰克·格里罗',
             'genre': '动作,战争', 'duration': 123, 'release_date': '2017-07-27',
             'score': 7.1, 'box_office': 568800, 'region': '中国', 'synopsis': '脱下军装的冷锋被卷入一场非洲国家叛乱'},

            {'movie_id': '10', 'title': '我不是药神', 'director': '文牧野', 'actor': '徐峥,王传君',
             'genre': '剧情,喜剧', 'duration': 117, 'release_date': '2018-07-05',
             'score': 9.0, 'box_office': 309700, 'region': '中国', 'synopsis': '神油店老板程勇从一个保健品商贩成为仿制药代购'},

            {'movie_id': '11', 'title': '红海行动', 'director': '林超贤', 'actor': '张译,杜江',
             'genre': '动作,战争', 'duration': 138, 'release_date': '2018-02-16',
             'score': 8.2, 'box_office': 364700, 'region': '中国', 'synopsis': '中国海军"临沂号"奉命执行撤侨任务'},

            {'movie_id': '12', 'title': '八角笼中', 'director': '王宝强', 'actor': '王宝强,陈永胜',
             'genre': '剧情,动作', 'duration': 134, 'release_date': '2023-07-06',
             'score': 7.5, 'box_office': 220300, 'region': '中国', 'synopsis': '向腾辉倾注心血帮助无人照料的孩子'},

            {'movie_id': '13', 'title': '熊出没·伴我熊芯', 'director': '林汇达', 'actor': '张伟,张秉君',
             'genre': '动画,喜剧', 'duration': 96, 'release_date': '2023-01-22',
             'score': 7.0, 'box_office': 145800, 'region': '中国', 'synopsis': '熊大熊二回到伤心往事，开始寻找妈妈的故事'},

            {'movie_id': '14', 'title': '人生路不熟', 'director': '易小星', 'actor': '乔杉,范丞丞',
             'genre': '喜剧,剧情', 'duration': 100, 'release_date': '2023-04-28',
             'score': 6.5, 'box_office': 112800, 'region': '中国', 'synopsis': '一家四口意外开启卡车之旅'},

            {'movie_id': '15', 'title': '保你平安', 'director': '大鹏', 'actor': '大鹏,李雪琴',
             'genre': '喜剧,剧情', 'duration': 112, 'release_date': '2023-03-10',
             'score': 7.7, 'box_office': 72000, 'region': '中国', 'synopsis': '墓地销售魏平安为客户韩露洗清网络谣言'},

            {'movie_id': '16', 'title': '速度与激情10', 'director': '路易斯·莱特里尔', 'actor': '范·迪塞尔,米歇尔·罗德里格兹',
             'genre': '动作,犯罪', 'duration': 140, 'release_date': '2023-05-17',
             'score': 7.0, 'box_office': 98200, 'region': '美国', 'synopsis': '唐老大和他的伙伴们面临史上最致命对手但丁'},

            {'movie_id': '17', 'title': '奥本海默', 'director': '克里斯托弗·诺兰', 'actor': '基里安·墨菲,艾米莉·布朗特',
             'genre': '剧情,传记', 'duration': 180, 'release_date': '2023-08-30',
             'score': 8.8, 'box_office': 45200, 'region': '美国', 'synopsis': '原子弹之父奥本海默的传奇故事'},

            {'movie_id': '18', 'title': '银河护卫队3', 'director': '詹姆斯·古恩', 'actor': '克里斯·帕拉特,佐伊·索尔达娜',
             'genre': '科幻,动作', 'duration': 150, 'release_date': '2023-05-05',
             'score': 8.2, 'box_office': 56200, 'region': '美国', 'synopsis': '浣熊火箭迎来重大挑战，护卫队踏上救火箭之旅'},

            {'movie_id': '19', 'title': '变形金刚：超能勇士崛起', 'director': '小斯蒂芬·卡普尔', 'actor': '安东尼·拉莫斯,多米尼克·菲什巴克',
             'genre': '科幻,动作', 'duration': 127, 'release_date': '2023-06-09',
             'score': 6.3, 'box_office': 68200, 'region': '美国', 'synopsis': '超能勇士和巨无霸全面登场'},

            {'movie_id': '20', 'title': '芭比', 'director': '格蕾塔·葛韦格', 'actor': '玛格特·罗比,瑞恩·高斯林',
             'genre': '喜剧,奇幻', 'duration': 114, 'release_date': '2023-07-21',
             'score': 7.9, 'box_office': 236000, 'region': '美国', 'synopsis': '芭比和肯尼在真实世界展开冒险'},
        ]

        for item in sample_movies:
            movie = Movie(**item)
            db.session.add(movie)

        db.session.commit()
        print(f'成功创建 {len(sample_movies)} 部示例电影')


if __name__ == '__main__':
    from app import create_app
    app = create_app()

    init_database(app)
    create_sample_data(app)
