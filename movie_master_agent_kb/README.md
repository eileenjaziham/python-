# 电影大师 Agent 知识库

这个目录用于构建“电影大师 agent”的本地知识库。它和课程作业项目分离，目标是把电影基础资料、评论、标签、推荐理由整理成适合 agent 检索和回答的 Markdown/JSONL 文档。

## 目录结构

```text
movie_master_agent_kb/
├── data/
│   ├── raw/              # 原始采集数据
│   ├── processed/        # 清洗后的结构化数据
│   └── knowledge_docs/   # 每部电影一份 Markdown 知识文档
├── scripts/
│   ├── seed_from_course_project.py
│   ├── crawl_douban_search.py
│   ├── crawl_douban_hot_movies.py
│   ├── build_knowledge_base.py
│   └── search_kb.py
├── config/
│   └── sources.json
└── requirements.txt
```

## 推荐流程

先从当前课程项目已有数据生成知识库：

```bat
cd movie_master_agent_kb
..\.venv\Scripts\python.exe scripts\seed_from_course_project.py
..\.venv\Scripts\python.exe scripts\build_knowledge_base.py
..\.venv\Scripts\python.exe scripts\search_kb.py "科幻 亲情 诺兰"
```

如果你的虚拟环境在项目根目录 `.venv`，PowerShell 推荐写法：

```powershell
cd movie_master_agent_kb
..\.venv\Scripts\python.exe scripts\seed_from_course_project.py
```

也可以直接使用系统 Python：

```bat
python scripts\seed_from_course_project.py
python scripts\build_knowledge_base.py
python scripts\search_kb.py "霸王别姬 时代 命运"
```

## 知识库内容

每部电影文档包含：

- 基础信息：片名、年份、类型、地区、导演、编剧、主演、评分、评价人数
- 电影标签：类型、地区、年代、高分/普通、热度等级
- Agent 摘要：适合给问答 agent 使用的概括
- 推荐场景：按题材、地区、评分、评论关键词组织
- 优质评论：带星级的评论摘录
- 专业影评与解析：来源、作者、标题、链接、观点摘要、解析维度、可引用短句
- 可引用依据：把事实数据和影评观点整理成 agent 可引用的 evidence notes
- 反幻觉规则：标注哪些内容可以回答，哪些内容未收录时必须说明未知
- 检索关键词：片名、导演、演员、地区、类型、评论关键词

## 专业影评/解析补充方式

把人工整理或合法采集到的影评摘要填入：

```text
data/raw/professional_reviews.csv
```

字段说明：

- `movie_title`：电影名，必须和电影基础数据中的片名一致
- `source_name`：来源名称，例如“豆瓣影评”“电影手册”“人工整理”
- `source_type`：内容类型，例如“主题解析”“视听分析”“叙事分析”“表演分析”
- `author`：作者，没有可填“未知”或“课程项目”
- `title`：影评或解析标题
- `url`：来源链接
- `publish_date`：发布日期或整理日期
- `viewpoint_summary`：用自己的话总结观点，避免复制长篇原文
- `analysis_points`：解析维度，用 `/` 分隔，例如 `空间调度/阶层隐喻/类型转折`
- `usable_quote`：可引用短句，建议不超过一句
- `confidence`：可信度，建议填 `high`、`medium`、`low`

补充后重新生成：

```bat
python scripts\seed_from_course_project.py
python scripts\build_knowledge_base.py
```

## 反幻觉原则

- 知识库只保存事实、摘要、短句和来源链接，不保存大段受版权保护的影评正文。
- Agent 回答时应优先使用 `可引用依据` 和 `专业影评与解析`。
- 知识库没有收录的奖项、票房、幕后信息，不应猜测，应明确说明“当前知识库未收录”。
- 对主观评价要标注来源类型，例如“根据人工整理的主题解析”。

## 关于爬取

`scripts/crawl_douban_search.py` 提供一个保守的豆瓣搜索页采集样例，只保存公开搜索结果链接，不绕过登录、不高频请求。豆瓣页面结构和访问策略可能变化，正式使用时建议优先手工整理、开放数据集或你已有的课程数据。

## 按热度采集电影数据

采集豆瓣热门电影并输出到知识库原始目录。脚本会优先采集 `热门`，如果单一标签不足 1000 条，会继续从 `豆瓣高分`、`经典`、`华语`、`欧美`、类型标签中去重补齐。

```bat
cd movie_master_agent_kb
..\.venv\Scripts\python.exe scripts\crawl_douban_hot_movies.py --limit 1000 --output data\raw\movies.csv
```

如果只想先快速测试 20 条，不进入详情页：

```bat
..\.venv\Scripts\python.exe scripts\crawl_douban_hot_movies.py --limit 20 --no-detail
```

快速采 1000 条列表页数据：

```bat
..\.venv\Scripts\python.exe scripts\crawl_douban_hot_movies.py --limit 1000 --no-detail --output data\raw\movies.csv
```

如果你确认要覆盖课程项目的数据文件，可以显式指定：

```bat
..\.venv\Scripts\python.exe scripts\crawl_douban_hot_movies.py --limit 1000 --output ..\movie_analysis\data\movies.csv
```

注意：该脚本只请求公开页面和公开接口，不绕过登录、验证码或反爬限制。如果目标站点限制访问，脚本会保存已采集到的数据或提示失败。
