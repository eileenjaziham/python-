import json
import os

# 检查知识库文件
kb_dir = "d:/虚拟机/movie_analysis/movie_master_agent_kb/data"

print("=== 知识库文件检查 ===")

# 1. 结构化JSONL
jsonl_path = f"{kb_dir}/processed/movies_for_agent.jsonl"
if os.path.exists(jsonl_path):
    with open(jsonl_path, 'r', encoding='utf-8') as f:
        records = [json.loads(line) for line in f if line.strip()]
    print(f"\n结构化知识库 (movies_for_agent.jsonl):")
    print(f"  记录数: {len(records)}")
    if records:
        print(f"  示例字段: {list(records[0].keys())}")
        print(f"  第一条标题: {records[0].get('title', 'N/A')}")

# 2. Markdown文档
md_dir = f"{kb_dir}/knowledge_docs"
if os.path.exists(md_dir):
    md_files = [f for f in os.listdir(md_dir) if f.endswith('.md')]
    print(f"\nMarkdown知识文档:")
    print(f"  文件数: {len(md_files)}")
    if md_files:
        print(f"  示例: {md_files[:3]}")

# 3. 原始数据
raw_dir = f"{kb_dir}/raw"
print(f"\n原始数据目录:")
for f in os.listdir(raw_dir):
    fpath = f"{raw_dir}/{f}"
    size = os.path.getsize(fpath)
    print(f"  {f}: {size/1024:.1f} KB")

print("\n=== 推荐方案 ===")
print("轻量级大模型选择:")
print("1. Ollama + Qwen2.5-7B (推荐 - 中文好，本地运行)")
print("2. Ollama + Llama3.2-3B (更轻量)")
print("3. 硅基流动 API (无需本地部署)")