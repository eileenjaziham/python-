"""调试 KB 结构和 slice 错误"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rag import MovieRAG, as_list, as_text, take

kb_path = Path(r"d:\虚拟机\movie_analysis\movie_master_agent_kb\data\processed\movies_for_agent.jsonl")

# 先手动分析几条记录
with open(kb_path, "r", encoding="utf-8") as f:
    records = []
    for i, line in enumerate(f):
        if i >= 10:
            break
        records.append(json.loads(line))

print("=== 手动分析 KB 记录结构 ===")
for i, rec in enumerate(records):
    print(f"\n--- 记录 {i}: {rec.get('title')} ---")
    for key in ["facts", "tags", "comment_keywords", "analysis_points", "summary"]:
        val = rec.get(key)
        print(f"  {key}: type={type(val).__name__}")
        if isinstance(val, dict):
            print(f"    dict keys: {list(val.keys())[:10]}")
            # 尝试直接切片 —— 这是关键
            try:
                val[:5]
            except Exception as e:
                print(f"    DICT SLICE ERROR: {type(e).__name__}: {e}")
        elif isinstance(val, list):
            # 看看 list 里元素类型
            if val:
                first = val[0]
                print(f"    list len={len(val)}, first item type={type(first).__name__}")
                # list 里有 dict？
                if isinstance(first, dict):
                    print(f"    first item keys: {list(first.keys())[:5]}")
        elif isinstance(val, str):
            print(f"    str len={len(val)}")

# 现在模拟 RAG search 的每一步，看看在哪里出错
print("\n\n=== 模拟 RAG search 每一步 ===")
rag = MovieRAG(top_k=3)

# 搜索 "你好" 来触发中文 tokenizer
test_queries = ["你好", "推荐几部高分科幻电影", "阿甘正传", "hello"]

for q in test_queries:
    print(f"\n--- 查询: {q} ---")
    try:
        results = rag.search(q, top_k=3)
        print(f"  search OK, {len(results)} results")
        if results:
            # 测试 summarize_context
            try:
                ctx = rag.summarize_context(results)
                print(f"  summarize_context OK, {len(ctx)} chars")
            except Exception as e:
                print(f"  summarize_context ERROR: {type(e).__name__}: {e}")
                import traceback
                traceback.print_exc()
    except Exception as e:
        print(f"  search ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

# 检查有没有记录的 facts 不是 dict
print("\n\n=== 检查 facts 字段类型统计 ===")
type_counts = {}
with open(kb_path, "r", encoding="utf-8") as f:
    for line in f:
        rec = json.loads(line)
        facts = rec.get("facts")
        tname = type(facts).__name__
        type_counts[tname] = type_counts.get(tname, 0) + 1
print(f"  facts 类型统计: {type_counts}")

# 检查 tags 字段类型
print("\n=== 检查 tags 字段类型 ===")
tags_type_counts = {}
with open(kb_path, "r", encoding="utf-8") as f:
    for line in f:
        rec = json.loads(line)
        tags = rec.get("tags")
        tname = type(tags).__name__
        tags_type_counts[tname] = tags_type_counts.get(tname, 0) + 1
        # 检查 list 里元素是否包含 dict
        if isinstance(tags, list) and tags:
            first_elem_type = type(tags[0]).__name__
            if first_elem_type == "dict":
                tags_type_counts[f"list[dict]"] = tags_type_counts.get(f"list[dict]", 0) + 1
print(f"  tags 类型统计: {tags_type_counts}")

# 检查 summary 字段类型
print("\n=== 检查 summary 字段类型 ===")
summary_type_counts = {}
with open(kb_path, "r", encoding="utf-8") as f:
    for line in f:
        rec = json.loads(line)
        summary = rec.get("summary")
        tname = type(summary).__name__
        summary_type_counts[tname] = summary_type_counts.get(tname, 0) + 1
print(f"  summary 类型统计: {summary_type_counts}")
