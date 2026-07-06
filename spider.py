"""
猫眼电影爬虫
"""
import requests
from bs4 import BeautifulSoup
import json
import time
import random


class MaoyanSpider:
    """猫眼电影爬虫"""

    def __init__(self):
        self.base_url = 'https://maoyan.com'
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Cookie': 'uuid=1A6E888B4A4B9B856C0FAC2F3C1A3E3D; __mta=218678995.1699000000000.1699000000000.1699000000000; ci=30%2C%E6%B7%B1%E5%9C%B3; RNBCACHE_VERSION=1.1.7.3; Hm_lvt_703e94591e87be68cc8da0da7bfe8e71=1699000000; Hm_lpvt_703e94591e87be68cc8da0da7bfe8e71=1699000000'
        }

    def get_movies_by_page(self, offset=0):
        """获取单页电影数据"""
        url = f'{self.base_url}/films?offset={offset}'
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code == 200:
                return response.text
            else:
                print(f'请求失败，状态码: {response.status_code}')
                return None
        except Exception as e:
            print(f'请求异常: {e}')
            return None

    def parse_movie_list(self, html):
        """解析电影列表页"""
        movies = []
        soup = BeautifulSoup(html, 'html.parser')

        # 电影列表在 dd 标签中
        movie_list = soup.select('dl dd')
        for item in movie_list:
            try:
                movie = {}

                # 获取电影链接和ID
                link = item.select_one('a')
                if link:
                    href = link.get('href', '')
                    movie['movie_id'] = href.split('/')[-1] if href else ''

                # 电影名称
                title = item.select_one('.name')
                movie['title'] = title.text.strip() if title else ''

                # 电影类型
                genre = item.select_one('.genre')
                movie['genre'] = genre.text.strip() if genre else ''

                # 上映日期
                release = item.select_one('.releasetime')
                movie['release_date'] = release.text.strip() if release else ''

                # 评分
                score = item.select_one('.score .integer')
                score_fraction = item.select_one('.score .fraction')
                if score and score_fraction:
                    movie['score'] = float(f"{score.text}{score_fraction.text}")
                else:
                    movie['score'] = 0

                movies.append(movie)
            except Exception as e:
                print(f'解析电影信息异常: {e}')
                continue

        return movies

    def get_movie_detail(self, movie_id):
        """获取电影详情"""
        url = f'{self.base_url}/films/{movie_id}'
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code == 200:
                return response.text
            return None
        except Exception as e:
            print(f'获取详情异常: {e}')
            return None

    def parse_movie_detail(self, html, movie_id):
        """解析电影详情页"""
        soup = BeautifulSoup(html, 'html.parser')

        detail = {
            'movie_id': movie_id,
            'title': '',
            'director': '',
            'actor': '',
            'genre': '',
            'duration': 0,
            'release_date': '',
            'box_office': 0,
            'region': '',
            'synopsis': ''
        }

        try:
            # 电影名称
            title = soup.select_one('.movie-title')
            if title:
                detail['title'] = title.text.strip()

            # 基本信息
            infos = soup.select('.basic-info .dta')
            for info in infos:
                label = info.select_one('span.label')
                value = info.select_one('span.value')
                if label and value:
                    label_text = label.text.strip()
                    value_text = value.text.strip()

                    if '导演' in label_text:
                        detail['director'] = value_text
                    elif '主演' in label_text:
                        detail['actor'] = value_text
                    elif '类型' in label_text:
                        detail['genre'] = value_text
                    elif '时长' in label_text:
                        try:
                            detail['duration'] = int(value_text.replace('分钟', ''))
                        except:
                            pass
                    elif '地区' in label_text:
                        detail['region'] = value_text

            # 上映日期
            release = soup.select_one('.release-date')
            if release:
                date_text = release.select_one('.date')
                if date_text:
                    detail['release_date'] = date_text.text.strip()

            # 票房
            box_office = soup.select_one('.box-desc')
            if box_office:
                box_text = box_office.text.strip()
                # 提取数字（亿、万）
                if '亿' in box_text:
                    try:
                        num = float(box_text.replace('亿', '').replace('万', ''))
                        detail['box_office'] = num * 10000 if '万' not in box_text else num
                    except:
                        pass
                elif '万' in box_text:
                    try:
                        detail['box_office'] = float(box_text.replace('万', ''))
                    except:
                        pass

            # 简介
            synopsis = soup.select_one('.movie-slogan')
            if synopsis:
                detail['synopsis'] = synopsis.text.strip()

        except Exception as e:
            print(f'解析详情异常: {e}')

        return detail

    def crawl_top_movies(self, num_pages=5):
        """爬取热门电影"""
        all_movies = []

        for page in range(num_pages):
            offset = page * 30
            print(f'正在爬取第 {page + 1} 页...')

            html = self.get_movies_by_page(offset)
            if html:
                movies = self.parse_movie_list(html)
                all_movies.extend(movies)
                print(f'获取到 {len(movies)} 部电影')

            # 随机延时，避免被封
            time.sleep(random.uniform(1, 3))

        return all_movies

    def crawl_with_details(self, num_pages=3):
        """爬取电影及详情"""
        all_details = []

        for page in range(num_pages):
            offset = page * 30
            print(f'\n=== 正在爬取第 {page + 1} 页 ===')

            html = self.get_movies_by_page(offset)
            if not html:
                continue

            movies = self.parse_movie_list(html)

            for movie in movies[:5]:  # 每页取前5部测试
                print(f"正在爬取: {movie['title']}")
                detail_html = self.get_movie_detail(movie['movie_id'])

                if detail_html:
                    detail = self.parse_movie_detail(detail_html, movie['movie_id'])
                    # 合并列表页和详情页数据
                    detail['score'] = movie.get('score', detail.get('score', 0))
                    detail['release_date'] = movie.get('release_date', detail.get('release_date', ''))
                    all_details.append(detail)

                time.sleep(random.uniform(1, 2))

        return all_details


def save_to_json(data, filename='movies.json'):
    """保存到JSON文件"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f'已保存到 {filename}')


if __name__ == '__main__':
    spider = MaoyanSpider()
    movies = spider.crawl_with_details(num_pages=2)
    save_to_json(movies)
    print(f'\n共爬取 {len(movies)} 部电影')
