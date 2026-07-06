"""
机器学习模型 - 电影评分和票房预测
"""
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
import joblib
import os


class MoviePredictor:
    """电影预测模型"""

    def __init__(self):
        self.score_model = None
        self.box_office_model = None
        self.genre_encoder = LabelEncoder()
        self.region_encoder = LabelEncoder()
        self.scaler = StandardScaler()
        self.feature_columns = ['genre_encoded', 'region_encoded', 'duration']
        self.is_trained = False

    def prepare_features(self, df):
        """准备特征"""
        df = df.copy()

        # 处理类型（取第一个类型）
        df['main_genre'] = df['genre'].apply(lambda x: x.split(',')[0] if pd.notna(x) and x else '其他')
        df['main_genre'] = df['main_genre'].fillna('其他')

        # 处理地区
        df['region'] = df['region'].fillna('未知')

        # 编码
        df['genre_encoded'] = self.genre_encoder.fit_transform(df['main_genre'])
        df['region_encoded'] = self.region_encoder.fit_transform(df['region'])

        # 填充缺失值
        df['duration'] = df['duration'].fillna(df['duration'].median() if df['duration'].notna().any() else 90)

        return df

    def train_score_model(self, df):
        """训练评分预测模型"""
        df = self.prepare_features(df)

        X = df[self.feature_columns].values
        y = df['score'].values

        # 过滤无效数据
        valid_mask = y > 0
        X = X[valid_mask]
        y = y[valid_mask]

        if len(X) < 5:
            print('数据不足，无法训练评分模型')
            return False

        # 划分数据集
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        # 训练模型
        self.score_model = GradientBoostingRegressor(
            n_estimators=100,
            max_depth=5,
            learning_rate=0.1,
            random_state=42
        )
        self.score_model.fit(X_train, y_train)

        # 评估
        y_pred = self.score_model.predict(X_test)
        mse = mean_squared_error(y_test, y_pred)
        rmse = np.sqrt(mse)
        mae = mean_absolute_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)

        print(f'评分模型 - RMSE: {rmse:.3f}, MAE: {mae:.3f}, R2: {r2:.3f}')
        return True

    def train_box_office_model(self, df):
        """训练票房预测模型"""
        df = self.prepare_features(df)

        # 添加评分作为特征（实际应用中评分是预测后的，这里用于演示）
        df['score_filled'] = df['score'].fillna(df['score'].median() if df['score'].notna().any() else 7.0)

        features = self.feature_columns + ['score_filled']
        X = df[features].values
        y = df['box_office'].values

        # 过滤无效数据
        valid_mask = y > 0
        X = X[valid_mask]
        y = y[valid_mask]

        if len(X) < 5:
            print('数据不足，无法训练票房模型')
            return False

        # 划分数据集
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        # 训练模型
        self.box_office_model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            random_state=42
        )
        self.box_office_model.fit(X_train, y_train)

        # 评估
        y_pred = self.box_office_model.predict(X_test)
        mse = mean_squared_error(y_test, y_pred)
        rmse = np.sqrt(mse)
        mae = mean_absolute_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)

        print(f'票房模型 - RMSE: {rmse:.2f}, MAE: {mae:.2f}, R2: {r2:.3f}')
        return True

    def train_all(self, df):
        """训练所有模型"""
        print('开始训练模型...')
        score_ok = self.train_score_model(df)
        box_ok = self.train_box_office_model(df)

        if score_ok and box_ok:
            self.is_trained = True
            print('所有模型训练完成')
        else:
            print('部分模型训练失败')

        return self.is_trained

    def predict_score(self, genre, region, duration):
        """预测评分"""
        if not self.is_trained or self.score_model is None:
            return None

        try:
            genre_enc = self.genre_encoder.transform([genre])[0] if genre in self.genre_encoder.classes_ else 0
            region_enc = self.region_encoder.transform([region])[0] if region in self.region_encoder.classes_ else 0
        except:
            genre_enc = 0
            region_enc = 0

        features = np.array([[genre_enc, region_enc, duration]])
        return round(self.score_model.predict(features)[0], 2)

    def predict_box_office(self, genre, region, duration, score):
        """预测票房"""
        if not self.is_trained or self.box_office_model is None:
            return None

        try:
            genre_enc = self.genre_encoder.transform([genre])[0] if genre in self.genre_encoder.classes_ else 0
            region_enc = self.region_encoder.transform([region])[0] if region in self.region_encoder.classes_ else 0
        except:
            genre_enc = 0
            region_enc = 0

        features = np.array([[genre_enc, region_enc, duration, score]])
        return round(self.box_office_model.predict(features)[0], 2)

    def save_models(self, path='models'):
        """保存模型"""
        if not os.path.exists(path):
            os.makedirs(path)

        if self.score_model:
            joblib.dump(self.score_model, f'{path}/score_model.pkl')
        if self.box_office_model:
            joblib.dump(self.box_office_model, f'{path}/box_office_model.pkl')

        joblib.dump(self.genre_encoder, f'{path}/genre_encoder.pkl')
        joblib.dump(self.region_encoder, f'{path}/region_encoder.pkl')
        joblib.dump(self.is_trained, f'{path}/trained_flag.pkl')

        print(f'模型已保存到 {path}')

    def load_models(self, path='models'):
        """加载模型"""
        try:
            self.score_model = joblib.load(f'{path}/score_model.pkl')
            self.box_office_model = joblib.load(f'{path}/box_office_model.pkl')
            self.genre_encoder = joblib.load(f'{path}/genre_encoder.pkl')
            self.region_encoder = joblib.load(f'{path}/region_encoder.pkl')
            self.is_trained = joblib.load(f'{path}/trained_flag.pkl')
            print('模型加载成功')
            return True
        except Exception as e:
            print(f'模型加载失败: {e}')
            return False


def get_available_genres(predictor):
    """获取可用的电影类型"""
    try:
        return list(predictor.genre_encoder.classes_)
    except:
        return ['喜剧', '动作', '科幻', '动画', '剧情', '悬疑', '恐怖', '其他']


def get_available_regions(predictor):
    """获取可用的地区"""
    try:
        return list(predictor.region_encoder.classes_)
    except:
        return ['中国', '美国', '日本', '韩国', '其他']


if __name__ == '__main__':
    from app import create_app
    from models import Movie

    app = create_app()
    predictor = MoviePredictor()

    with app.app_context():
        # 获取数据
        movies = Movie.query.all()
        df = pd.DataFrame([m.to_dict() for m in movies])

        if len(df) > 0:
            predictor.train_all(df)
            predictor.save_models()
        else:
            print('没有电影数据可训练')
