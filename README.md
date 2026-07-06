# Grand Movie Hotel

电影数据分析与评分预测系统已统一升级为 “Grand Movie Hotel：布达佩斯大饭店风格的电影数据分析平台”。

## UI 主题

- 主题风格：布达佩斯大饭店主题 + 毛玻璃电影数据驾驶舱
- 视觉关键词：粉色酒店外墙、酒红色地毯、奶油白边框、金色点缀、对称构图、复古电影感
- 前端目录：`movie_analysis/frontend`
- 主样式文件：`movie_analysis/frontend/css/style.css`

## 背景图片

请将背景图放在：

```text
movie_analysis/frontend/assets/bg-grand-budapest.jpg
```

CSS 会优先使用这张本地图片作为全站背景。如果图片不存在或加载失败，页面仍会显示粉色、玫瑰色、酒红色渐变背景，不依赖任何在线图片链接。

可选预留资源路径：

```text
movie_analysis/frontend/assets/logo-hotel.svg
movie_analysis/frontend/assets/pattern-gold.png
```

## 新增数据接口

- `GET /api/dashboard`：首页统计概览
- `GET /api/stats`：评分分布、年份趋势、类型均分、地区数量、热门/高分电影排行
- `GET /api/insights/scatter`：评分与热度象限散点数据
- `GET /api/insights/hidden-gems`：冷门高分佳片
- `GET /api/insights/controversial`：高热争议影片
- `GET /api/insights/directors`：导演影响力
- `GET /api/insights/network`：导演与演员合作网络
- `GET /api/movie/<id>`：电影详情
- `GET /api/movie/<id>/comments`：电影评论
- `GET /api/movie/<id>/wordcloud`：电影评论词云
- `GET /api/movie/<id>/sentiment`：评论情绪分析

## 运行

启动后端：

```powershell
python start_server.py
```

打开前端入口：

```text
movie_analysis/frontend/login.html
```

如果浏览器仍显示旧样式，请使用 `Ctrl+F5` 强制刷新。
