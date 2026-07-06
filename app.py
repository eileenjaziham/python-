"""
Flask主应用 - 电影数据分析和预测系统
"""
from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS
from functools import wraps
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # 非交互式后端
import io
import base64

from config import Config
from models import db, User, Movie
from ml_model import MoviePredictor, get_available_genres, get_available_regions

app = Flask(__name__)
app.config.from_object(Config)
CORS(app, supports_credentials=True)
db.init_app(app)

# 全局预测器
predictor = MoviePredictor()


def login_required(f):
    """登录验证装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'code': 401, 'message': '请先登录'}), 401
        return f(*args, **kwargs)
    return decorated_function


@app.route('/')
def index():
    """首页"""
    return render_template('index.html')


@app.route('/login')
def login_page():
    """登录页"""
    return render_template('login.html')


@app.route('/predict')
def predict_page():
    """预测页"""
    return render_template('predict.html')


# ============ 认证接口 ============

@app.route('/api/register', methods=['POST'])
def register():
    """用户注册"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'code': 400, 'message': '用户名和密码不能为空'})

    if len(password) < 6:
        return jsonify({'code': 400, 'message': '密码至少6位'})

    # 检查用户是否存在
    existing = User.query.filter_by(username=username).first()
    if existing:
        return jsonify({'code': 400, 'message': '用户名已存在'})

    # 创建用户
    user = User(username=username)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return jsonify({'code': 200, 'message': '注册成功'})


@app.route('/api/login', methods=['POST'])
def login():
    """用户登录"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return jsonify({'code': 401, 'message': '用户名或密码错误'})

    session['user_id'] = user.id
    session['username'] = user.username

    return jsonify({
        'code': 200,
        'message': '登录成功',
        'data': {'username': user.username, 'id': user.id}
    })


@app.route('/api/logout', methods=['POST'])
def logout():
    """用户登出"""
    session.clear()
    return jsonify({'code': 200, 'message': '已退出登录'})


@app.route('/api/check_login', methods=['GET'])
def check_login():
    """检查登录状态"""
    if 'user_id' in session:
        return jsonify({
            'code': 200,
            'logged_in': True,
            'username': session.get('username')
        })
    return jsonify({'code': 200, 'logged_in': False})


# ============ 电影数据接口 ============

@app.route('/api/movies', methods=['GET'])
@login_required
def get_movies():
    """获取电影列表"""
    page = request.args.get('page', 1, type=int)
    page_size = request.args.get('page_size', 20, type=int)
    search = request.args.get('search', '')

    query = Movie.query
    if search:
        query = query.filter(Movie.title.like(f'%{search}%'))

    pagination = query.order_by(Movie.box_office.desc()).paginate(
        page=page, per_page=page_size, error_out=False
    )

    movies = [m.to_dict() for m in pagination.items]

    return jsonify({
        'code': 200,
        'data': {
            'movies': movies,
            'total': pagination.total,
            'pages': pagination.pages,
            'current_page': page
        }
    })


@app.route('/api/movies/<int:movie_id>', methods=['GET'])
@login_required
def get_movie(movie_id):
    """获取单个电影"""
    movie = Movie.query.get_or_404(movie_id)
    return jsonify({'code': 200, 'data': movie.to_dict()})


@app.route('/api/statistics', methods=['GET'])
@login_required
def get_statistics():
    """获取统计数据"""
    movies = Movie.query.all()
    df = pd.DataFrame([m.to_dict() for m in movies])

    if df.empty:
        return jsonify({'code': 200, 'data': {}})

    stats = {
        'total_movies': len(df),
        'avg_score': round(df['score'].mean(), 2) if 'score' in df else 0,
        'total_box_office': int(df['box_office'].sum()),
        'avg_box_office': int(df['box_office'].mean()),
    }

    # 类型分布
    if 'genre' in df:
        genre_counts = {}
        for g in df['genre'].dropna():
            main_genre = g.split(',')[0]
            genre_counts[main_genre] = genre_counts.get(main_genre, 0) + 1
        stats['genre_distribution'] = genre_counts

    # 地区分布
    if 'region' in df:
        region_counts = df['region'].value_counts().to_dict()
        stats['region_distribution'] = region_counts

    # 月度票房趋势
    if 'release_date' in df:
        df['month'] = pd.to_datetime(df['release_date'], errors='coerce').dt.month
        monthly = df.groupby('month')['box_office'].sum().to_dict()
        stats['monthly_box_office'] = monthly

    return jsonify({'code': 200, 'data': stats})


@app.route('/api/chart/<chart_type>', methods=['GET'])
@login_required
def get_chart(chart_type):
    """生成图表"""
    movies = Movie.query.all()
    df = pd.DataFrame([m.to_dict() for m in movies])

    if df.empty:
        return jsonify({'code': 400, 'message': '没有数据'})

    plt.figure(figsize=(10, 6))

    if chart_type == 'box_office_top10':
        # 票房TOP10
        top10 = df.nlargest(10, 'box_office')
        plt.barh(range(len(top10)), top10['box_office'].values)
        plt.yticks(range(len(top10)), top10['title'].values)
        plt.xlabel('票房(万元)')
        plt.title('票房TOP10')

    elif chart_type == 'score_distribution':
        # 评分分布
        df['score'].hist(bins=10, edgecolor='black')
        plt.xlabel('评分')
        plt.ylabel('电影数量')
        plt.title('评分分布')

    elif chart_type == 'genre_box_office':
        # 各类型总票房
        df['main_genre'] = df['genre'].apply(lambda x: x.split(',')[0] if pd.notna(x) else '其他')
        genre_box = df.groupby('main_genre')['box_office'].sum().sort_values(ascending=True)
        genre_box.plot(kind='barh')
        plt.xlabel('总票房(万元)')
        plt.title('各类型总票房')

    elif chart_type == 'region_distribution':
        # 地区分布饼图
        region_counts = df['region'].value_counts()
        plt.pie(region_counts.values, labels=region_counts.index, autopct='%1.1f%%')
        plt.title('电影地区分布')

    elif chart_type == 'score_box_office_scatter':
        # 评分与票房关系
        plt.scatter(df['score'], df['box_office'], alpha=0.6)
        plt.xlabel('评分')
        plt.ylabel('票房(万元)')
        plt.title('评分与票房关系')

    plt.tight_layout()

    # 转换为base64
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=100)
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode('utf-8')
    plt.close()

    return jsonify({
        'code': 200,
        'data': {'image': f'data:image/png;base64,{img_base64}'}
    })


# ============ 预测接口 ============

@app.route('/api/predict/init', methods=['GET'])
@login_required
def predict_init():
    """初始化预测器"""
    global predictor

    movies = Movie.query.all()
    df = pd.DataFrame([m.to_dict() for m in movies])

    if len(df) >= 5:
        predictor.train_all(df)
        predictor.save_models()
    else:
        # 尝试加载已训练的模型
        predictor.load_models()

    return jsonify({
        'code': 200,
        'data': {
            'genres': get_available_genres(predictor),
            'regions': get_available_regions(predictor),
            'is_trained': predictor.is_trained
        }
    })


@app.route('/api/predict/score', methods=['POST'])
@login_required
def predict_score():
    """预测评分"""
    data = request.get_json()
    genre = data.get('genre', '')
    region = data.get('region', '')
    duration = data.get('duration', 90)

    if not genre or not region:
        return jsonify({'code': 400, 'message': '请提供完整的参数'})

    try:
        duration = int(duration)
    except:
        duration = 90

    score = predictor.predict_score(genre, region, duration)

    if score is None:
        return jsonify({'code': 500, 'message': '模型未训练或预测失败'})

    return jsonify({
        'code': 200,
        'data': {
            'predicted_score': score,
            'genre': genre,
            'region': region,
            'duration': duration
        }
    })


@app.route('/api/predict/box_office', methods=['POST'])
@login_required
def predict_box_office():
    """预测票房"""
    data = request.get_json()
    genre = data.get('genre', '')
    region = data.get('region', '')
    duration = data.get('duration', 90)
    score = data.get('score', 7.0)

    if not genre or not region:
        return jsonify({'code': 400, 'message': '请提供完整的参数'})

    try:
        duration = int(duration)
        score = float(score)
    except:
        return jsonify({'code': 400, 'message': '参数格式错误'})

    box_office = predictor.predict_box_office(genre, region, duration, score)

    if box_office is None:
        return jsonify({'code': 500, 'message': '模型未训练或预测失败'})

    return jsonify({
        'code': 200,
        'data': {
            'predicted_box_office': round(box_office, 2),
            'genre': genre,
            'region': region,
            'duration': duration,
            'score': score
        }
    })


def create_app():
    """创建应用"""
    with app.app_context():
        db.create_all()

        # 创建测试用户
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin')
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print('已创建测试用户: admin / admin123')

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)
