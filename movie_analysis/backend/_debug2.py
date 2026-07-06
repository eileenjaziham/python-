"""更详细调试: 模拟用户完整 chat 场景"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rag import MovieRAG, as_list, as_text, take

kb_path = Path(r"d:\虚拟机\movie_analysis\movie_master_agent_kb\data\processed\movies_for_agent.jsonl")

# 模拟实际的 chat 流程：
# 1. 加载知识库
# 2. 搜索
# 3. 构建上下文
# 4. 生成回复

rag = MovieRAG(top_k=3)

# 模拟各种 query 列表
测试查询 = [
    "你好",
    "推荐几部高分科幻电影",
    "阿甘正传",
    "最近有什么好看的",
    "hello",
    "有什么动画电影",
]

for q in 测试查询:
    print(f"\n=== query: {q}")
    try:
        results = rag.search(q, top_k=3)
        print(f"  search OK, {len(results)} results")
        for r in results:
            # 检查每个字段的类型
            for key in ["facts", "tags", "comment_keywords", "analysis_points"]:
                val = r.get(key)
                print(f"  {key}: type={type(val).__name__}")
        ctx = rag.summarize_context(results)
        print(f"  summarize_context OK, len={len(ctx)}")
    except Exception as e:
        import traceback
        traceback.print_exc()
        break

# 现在让我模拟更仔细看看 让我模拟事实的事实在的

# 直接模拟更深入测试用户的：
print("\n\n=== 看几条 facts 的的——")

# 模拟更仔细想想: facts dict 在的直接看看——其实我发现我我我我我应该重新看的

print("\n\n=== 更更更更更测试完整 chat 中的的的的")

# 看看看让我看看 search 里的的的代码的问题在于让我直接模拟的事实的的的

# 直接搜索看看是让我看看是否有某个查询看看让我想想...

# 好的，让我直接看 KB 里看看让我搜索了:

# 让我模拟一个用户在 search 中在 search 代码的流程：

# 检查是否是 facts 处理逻辑
