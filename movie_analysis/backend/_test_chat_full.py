"""完整端到端测试：模拟 Flask chat 流程"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import MovieRAG
from cloud_llm import CloudLLM, MovieChatbot

print("=" * 60)
print("完整端到端 chat 测试")
print("=" * 60)

# 1. 初始化 RAG
print("\n[1] 初始化 RAG...")
rag = MovieRAG(top_k=3)
print(f"   已加载 {len(rag.records)} 条记录")

# 2. 初始化 Chatbot
print("\n[2] 初始化 Chatbot...")
llm = CloudLLM(provider="deepseek")
chatbot = MovieChatbot(llm, rag)
print("   OK")

# 3. 测试各种查询
test_queries = [
    "你好",
    "推荐几部高分科幻电影",
    "阿甘正传",
    "最近有什么好看的电影",
    "hello",
    "动画电影推荐",
    "有什么评分高的电影",
    "Toy Story",
    "",
]

for q in test_queries:
    print(f"\n--- 查询: '{q}' ---")
    try:
        # 模拟 chat 完整流程
        reply = chatbot.chat(q, [])
        print(f"  [OK] reply: {reply[:100]}...")
    except Exception as e:
        print(f"  [ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        break

# 4. 模拟 Flask 中的 chat 调用
print("\n\n[4] 模拟 Flask chat 接口...")
import os

# 检查 chatbot 是否能正确处理各种边界情况
test_cases = [
    {"message": "你好", "history": []},
    {"message": "推荐电影", "history": [{"role": "user", "content": "你好"}, {"role": "assistant", "content": "你好呀"}]},
    {"message": "", "history": []},
]

for tc in test_cases:
    message = tc["message"]
    history = tc["history"]
    print(f'\n  message="{message}", history={len(history)}条')
    try:
        if not message:
            print("    [跳过空消息]")
            continue
        response = chatbot.chat(message, history)
        print(f"    [OK] reply len={len(response)}")
    except Exception as e:
        print(f"    [ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

print("\n\n=== 测试完成 ===")
