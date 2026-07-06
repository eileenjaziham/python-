import json

# 查看ml-10M100K的电影名称
with open('data/raw/movies_ml10m.jsonl', 'r', encoding='utf-8') as f:
    for i, line in enumerate(f):
        if i < 10:
            record = json.loads(line)
            print(f'ml10m: {record["title"]}')

print()

# 查看课程项目的电影名称
with open('data/raw/movies.jsonl', 'r', encoding='utf-8') as f:
    for i, line in enumerate(f):
        if i < 10:
            record = json.loads(line)
            print(f'course: {record["title"]}')