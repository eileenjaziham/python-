"""详细调试：模拟用户 chat 的完整流程"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rag import MovieRAG, as_list, as_text, take

kb_path = Path(r"d:\虚拟机\movie_analysis\movie_master_agent_kb\data\processed\movies_for_agent.jsonl")

# 模拟让我看看 search 方法的内部处理逻辑
rag = MovieRAG(top_k=3)

print("\n=== 手动模拟 search 的处理逻辑 ===\n")

# 让我模拟记录从 records 里取一条，然后手动做 search 里在做的事
test_rec = rag.records[0]  # 第一条
print("title:", test_rec.get("title"))
facts = test_rec.get("facts", [])
print("facts type:", type(facts).__name__)
print("facts[:5] test:")
try:
    # as_list 应该会处理
    lst = as_list(facts)
    print("  as_list(facts) OK, len=", len(lst))
    print("  as_list(facts)[:5] =", lst[:5])
except Exception as e:
    print("  ERROR:", repr(e))

# 现在让我看看 search 中对 record 的字段处理有没有直接切片
print("\n=== search 方法中各字段处理 ===")
for field in ["facts", "tags", "comment_keywords", "analysis_points", "summary"]:
    val = test_rec.get(field)
    print(f"  {field}: type={type(val).__name__}")
    if isinstance(val, dict):
        # 在原始 dict 上做切片会失败
        try:
            val[:5]
            print(f"    直接切片 OK")
        except Exception as e:
            print(f"    直接切片失败: {type(e).__name__}: {e}")

# 但关键问题：search 中应该都是先 as_list 再切片的？
# 让我看看是不是某些记录的字段结构不一样
print("\n=== 检查全部 records 中各字段类型的多样性 ===")

fact_types = {}
tags_types = {}
comment_kw_types = {}
analysis_types = {}
summary_types = {}

for rec in rag.records:
    for key, counter in [
        ("facts", fact_types),
        ("tags", tags_types),
        ("comment_keywords", comment_kw_types),
        ("analysis_points", analysis_types),
        ("summary", summary_types),
    ]:
        val = rec.get(key)
        type_name = type(val).__name__
        # 如果是 list，也看看元素类型
        if isinstance(val, list):
            if val:
                elem_type = type(val[0]).__name__
                type_name = f"list[{elem_type}]"
        counter[type_name] = counter.get(type_name, 0) + 1

print("facts 类型统计:", fact_types)
print("tags 类型统计:", tags_types)
print("comment_keywords 类型统计:", comment_kw_types)
print("analysis_points 类型统计:", analysis_types)
print("summary 类型统计:", summary_types)

# 让我测试 as_list 对不同类型的处理
print("\n=== as_list 对各种类型的处理 ===")
test_vals = [
    "一个字符串",
    ["列表项1", "列表项2", "列表项3"],
    {"key1": "val1", "key2": "val2"},
    None,
    "",
    [],
    {},
]
for v in test_vals:
    try:
        result = as_list(v)
        print(f"  type={type(v).__name__} -> as_list -> type={type(result).__name__}, len={len(result)}")
        print(f"    result[:5] = {result[:5]}")
    except Exception as e:
        print(f"  type={type(v).__name__} -> ERROR: {repr(e)}")

# 让我测试 take 对各种类型的处理
print("\n=== take 对各种类型的处理 ===")
for v in test_vals:
    try:
        result = take(v, 5)
        print(f"  type={type(v).__name__} -> take(v,5) -> type={type(result).__name__}, len={len(result)}")
    except Exception as e:
        print(f"  type={type(v).__name__} -> ERROR: {repr(e)}")

# 让我更仔细看看，有没有那种：facts 是 dict，但里面嵌入了 list？
# 我之前在调试里看到了：facts dict 里面有 'tags': [...]
print("\n=== 检查 facts dict 的键（看看是否有嵌套数据结构）===")
for i in range(min(3, len(rag.records))):
    rec = rag.records[i]
    facts = rec.get("facts")
    if isinstance(facts, dict):
        print(f"  rec{i} facts.keys = {list(facts.keys())}")

# 让我测试最关键的：对每条记录执行一次 search 流程中的字段提取
print("\n=== 对全部 records 执行 search 字段处理，捕获异常 ===")
error_count = 0
error_types = {}
for idx, rec in enumerate(rag.records):
    try:
        title = rec.get("title", "Unknown")
        summary = as_text(rec.get("summary", ""))
        facts_safe = as_list(rec.get("facts", []))
        tags_safe = as_list(rec.get("tags", []))
        comment_kw_safe = as_list(rec.get("comment_keywords", []))
        analysis_safe = as_list(rec.get("analysis_points", []))

        # 模拟在 search 中做的事：切片
        summary[:500] if summary else ""
        facts_safe[:5]
        tags_safe[:8]
        comment_kw_safe[:10]
        analysis_safe[:5]
    except Exception as e:
        error_count += 1
        etype = type(e).__name__
        error_types[etype] = error_types.get(etype, 0) + 1
        if error_count <= 3:
            print(f"  rec{idx} ({rec.get('title')}) ERROR: {etype}: {e}")
            import traceback
            traceback.print_exc()

print(f"\n  总错误数: {error_count}/{len(rag.records)}")
print(f"  错误类型统计: {error_types}")

print("\n=== 检查 facts dict 里有没有特殊的值类型（非字符串的） ===")
# 检查 facts dict 中的值是否有不是字符串的
for i in range(min(5, len(rag.records))):
    rec = rag.records[i]
    facts = rec.get("facts")
    if isinstance(facts, dict):
        for key, val in facts.items():
            if not isinstance(val, (str, int, float, bool)):
                print(f"  rec{i} facts['{key}']: type={type(val).__name__}, val={repr(val)[:100]}")
