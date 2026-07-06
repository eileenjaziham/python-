import json
import os

# 检查结构化知识库
with open('data/processed/movies_for_agent.jsonl', 'r', encoding='utf-8') as f:
    records = [json.loads(line) for line in f if line.strip()]
print(f'结构化知识库记录数：{len(records)}')

# 显示前5条记录的标题
print()
print('前5条记录：')
for i, record in enumerate(records[:5]):
    print(f'{i+1}. {record["title"]} - 评分: {record["facts"].get("rating", 0)} - 评价人数: {record["facts"].get("vote_count", 0)}')

# 检查Markdown文档数量
md_files = [f for f in os.listdir('data/knowledge_docs') if f.endswith('.md')]
print()
print(f'Markdown文档数量：{len(md_files)}')

# 检查第一个Markdown文档内容
if md_files:
    print()
    print('第一个Markdown文档内容预览：')
    with open(f'data/knowledge_docs/{md_files[0]}', 'r', encoding='utf-8') as f:
        content = f.read()
        lines = content.split('\n')[:15]
        print('\n'.join(lines))