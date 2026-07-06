"""直接模拟异常场景并复现"""
import json
import sys
from pathlib import Path

kb_path = Path(r"d:\虚拟机\movie_analysis\movie_master_agent_kb\data\processed\movies_for_agent.jsonl")

# 看看 facts dict 的完整结构
with open(kb_path, "r", encoding="utf-8") as f:
    rec = json.loads(f.readline())

facts = rec["facts"]
print("=== facts dict 的完整结构 ===")
for k, v in facts.items():
    print(f"  {k}: type={type(v).__name__}, val={repr(v)[:80]}")

# 看看 tags 的结构
tags = rec.get("tags")
print(f"\ntags: type={type(tags).__name__}, val={tags[:5] if hasattr(tags, '__getitem__') else tags}")

# 关键问题：会不会 facts dict 里的 tags 值（它是 list）
# 在某些情况下被直接切片？？

# 让我检查：在旧版代码里，facts 可能没有经过 as_list 处理
# 如果 search 中直接 facts = record.get("facts", [])
# 那么 facts 是 dict
# 然后 take(facts, 5) 调用 as_list(facts)[:5]
# 实际上 let me 再想想...

# 等等！让我换个思路——
# 如果用户的 Flask 服务器在跑旧版本代码（没有我的修复）
# 那么可能 facts 是 dict，然后被直接传给 take
# take 调用 as_list(facts)[:5] - as_list 没问题，但如果事实不是 facts 而是其他字段？

# 让我看看用户可能遇到的真实情况：
# 直接用旧逻辑处理，看看在哪一步会得到 slice(None, 5, None) 的异常字符串

print("\n=== 模拟各种切片场景 ===")
# 测试：对 dict 直接切片
d = {"a": 1, "b": 2}
try:
    result = d[:5]
except Exception as e:
    print(f"dict[:5] -> {type(e).__name__}: {e}")
    print(f"  str(exc) = {str(e)!r}")
    print(f"  repr(exc) = {repr(e)}")

# 测试：对 int 切片
try:
    result = 123[:5]
except Exception as e:
    print(f"123[:5] -> {type(e).__name__}: {e}")

# 测试：对 float 切片
try:
    result = 3.14[:5]
except Exception as e:
    print(f"3.14[:5] -> {type(e).__name__}: {e}")

# 测试：对 bool 切片  
try:
    result = True[:5]
except Exception as e:
    print(f"True[:5] -> {type(e).__name__}: {e}")

# 测试：对一个作为值的 list 处理
try:
    # 假设 facts 是 dict，tags 是 list
    # 但 tags 作为 list[str] 应该没问题
    tags_list = ["Pixar", "animation"]
    result = tags_list[:5]
    print(f"list[str][:5] -> OK: {result}")
except Exception as e:
    print(f"list[str][:5] -> ERROR: {e}")

# 测试：看看 facts dict 里的值是否会被当作 list 处理
print("\n=== 关键测试：facts dict 的值被切片 ===")
for key in ["tags", "comments", "professional_reviews"]:
    val = facts.get(key)
    print(f"  facts['{key}']: type={type(val).__name__}, len={len(val) if hasattr(val, '__len__') else 'N/A'}")

# 等等！让我想想...
# 会不会在 facts dict 中有 rating 是 float？
# 例如 facts['rating'] = 3.9
# 如果某些代码在处理 facts 值时，误以为是 list 然后切片？

# 让我检查：rating_level 和 heat_level 来自 record 而不是 facts
rating_level = rec.get("rating_level", "")
heat_level = rec.get("heat_level", "")
print(f"\nrating_level = {rating_level!r}, type={type(rating_level).__name__}")
print(f"heat_level = {heat_level!r}, type={type(heat_level).__name__}")

# 让我看看 facts 里这两个字段有没有不同的值
print("\n=== 检查 facts 里的 rating_level / heat_level ===")
if "rating_level" in facts:
    print(f"  facts['rating_level']: {facts['rating_level']!r}, type={type(facts['rating_level']).__name__}")
if "heat_level" in facts:
    print(f"  facts['heat_level']: {facts['heat_level']!r}, type={type(facts['heat_level']).__name__}")

# 会不会是事实字段里有 rating 是 float，被当字符串切片了？
print("\n=== 检查 facts 中的数值字段 ===")
for key in ["rating", "vote_count", "year"]:
    if key in facts:
        val = facts[key]
        print(f"  facts['{key}']: {val!r}, type={type(val).__name__}")
        # 如果代码尝试对 float 做切片：
        try:
            val[:500]
        except Exception as e:
            print(f"    -> {val!r}[:500] ERROR: {type(e).__name__}: {e}")

# 让我换个角度：会不会是 tag 字段里的某个字符串元素被错误处理？
# 等等，让我检查更根本的问题——
# 如果我在 Flask 环境里，用 /api/chat 接口调用 chatbot.chat()
# 看看有没有什么不同...

# 让我直接看：会不会在 facts dict 里有一个字段是 slice？？
print("\n=== 检查 facts 所有值的类型 ===")
for k, v in facts.items():
    print(f"  {k}: {type(v).__name__} = {repr(v)[:50]}")

# 让我检查 record 的其他字段
print("\n=== 检查 record 中除 facts 外的字段 ===")
for k, v in rec.items():
    if k == "facts":
        continue
    print(f"  {k}: type={type(v).__name__}, val={repr(v)[:80]}")

# 现在让我尝试在 search 过程中手动复现
# 让我看看会不会是 tags 在 search 过程中的处理有问题
print("\n=== 模拟 search 中 tags 的处理 ===")
tags_raw = rec.get("tags", [])
print(f"tags_raw = {tags_raw[:5] if isinstance(tags_raw, list) else tags_raw}")
print(f"tags_raw type = {type(tags_raw).__name__}")

# search 中:
if isinstance(tags_raw, list):
    tag_set = {str(t).lower() for t in tags_raw}
    print(f"tag_set 构建 OK，大小={len(tag_set)}")
else:
    print(f"tags_raw 不是 list！是 {type(tags_raw).__name__}")

# 让我看看会不会有些记录的 tags 不是 list？
print("\n=== 检查 tags 类型（100 条记录抽样）===")
with open(kb_path, "r", encoding="utf-8") as f:
    tags_not_list = []
    for i, line in enumerate(f):
        if i >= 100:
            break
        r = json.loads(line)
        t = r.get("tags")
        if not isinstance(t, list):
            tags_not_list.append((i, r.get("title"), type(t).__name__))
    print(f"  100 条中 tags 非 list 的有: {tags_not_list}")

# 同样检查其他字段
print("\n=== 检查 facts 的类型 ===")
with open(kb_path, "r", encoding="utf-8") as f:
    facts_not_dict = []
    for i, line in enumerate(f):
        if i >= 100:
            break
        r = json.loads(line)
        f = r.get("facts")
        if not isinstance(f, dict):
            facts_not_dict.append((i, r.get("title"), type(f).__name__))
    print(f"  100 条中 facts 非 dict 的有: {facts_not_dict}")

# 检查 summary 字段
print("\n=== 检查 summary 类型 ===")
with open(kb_path, "r", encoding="utf-8") as f:
    summary_not_str = []
    for i, line in enumerate(f):
        if i >= 100:
            break
        r = json.loads(line)
        s = r.get("summary")
        if not isinstance(s, str):
            summary_not_str.append((i, r.get("title"), type(s).__name__, repr(s)[:100]))
    print(f"  100 条中 summary 非 str 的有: {summary_not_str}")

# 检查 rating_level 和 heat_level
print("\n=== 检查 rating_level 和 heat_level 类型 ===")
with open(kb_path, "r", encoding="utf-8") as f:
    rl_not_str = []
    hl_not_str = []
    for i, line in enumerate(f):
        if i >= 100:
            break
        r = json.loads(line)
        rl = r.get("rating_level")
        hl = r.get("heat_level")
        if not isinstance(rl, str) and rl is not None:
            rl_not_str.append((i, r.get("title"), type(rl).__name__, repr(rl)[:100]))
        if not isinstance(hl, str) and hl is not None:
            hl_not_str.append((i, r.get("title"), type(hl).__name__, repr(hl)[:100]))
    print(f"  100 条中 rating_level 非 str 的有: {rl_not_str}")
    print(f"  100 条中 heat_level 非 str 的有: {hl_not_str}")

# 我突然想到——会不会是 record 本身的某些值（不是 facts 里的）
# 例如：rating_level 或 heat_level 是数值类型？
# search 里有：rating_level = str(record.get("rating_level", "")).lower()
# 如果 record.get("rating_level") 返回一个 int 或 float 呢？
# str(int).lower() 是 OK 的...

# 等等！让我重新看 search 中的一行关键代码：
# "facts": take(facts, 5),
# 如果 facts 是 dict，take(facts, 5) 调用 as_list(facts)[:5]
# as_list 对 dict 的处理是：
#   return [f"{key}: {as_text(val)}" for key, val in value.items() if as_text(val)]
# 这需要 as_text 处理 dict 值里的各种类型
# 让我看看 as_text 对数值类型的处理

print("\n=== 测试 as_text 对各种值的处理 ===")
test_values = [3.9, 12345, 1995, True, False, None, "正常字符串", ["列表项"], {"子": "字典"}]
for v in test_values:
    result = None
    try:
        result = "as_text"
        # 直接模拟 as_text
        if v is None:
            r = ""
        elif isinstance(v, dict):
            r = "; ".join(f"{k}: {val}" for k, val in v.items() if val not in (None, ""))
        elif isinstance(v, list):
            r = "; ".join(str(item) for item in v if item not in (None, ""))
        else:
            r = str(v)
        print(f"  {type(v).__name__} {v!r} -> {r!r}")
    except Exception as e:
        print(f"  {type(v).__name__} {v!r} -> ERROR: {e}")

# 现在让我更仔细想：到底哪里会抛出 "slice(None, 5, None)"？？
# 让我直接在 Python 里检查各种异常的字符串表示

print("\n=== 各种异常的字符串表示 ===")

# 检查：
s = slice(None, 5, None)
print(f"str(slice(None, 5, None)) = {str(s)!r}")
print(f"repr(slice(None, 5, None)) = {repr(s)}")

# 如果异常本身是用 slice 对象作为消息：
try:
    raise Exception(slice(None, 5, None))
except Exception as exc:
    print(f"Exception(slice(...)): str={str(exc)!r}")

# 让我想想... 会不会是 facts 里某个字段的值本身是 slice 对象？
# 检查一下 facts dict 中有没有 slice 对象
print("\n=== 检查 facts 中是否有 slice 对象 ===")
for k, v in facts.items():
    if isinstance(v, slice):
        print(f"  发现 slice！facts['{k}'] = {v}")
    # 也检查 list 中的元素
    if isinstance(v, list):
        for i, item in enumerate(v):
            if isinstance(item, slice):
                print(f"  发现 slice！facts['{k}'][{i}] = {item}")

# 让我检查 record 中有没有 slice 对象
print("\n=== 检查 record 中是否有 slice 对象 ===")
for k, v in rec.items():
    if isinstance(v, slice):
        print(f"  发现 slice！record['{k}'] = {v}")
    if isinstance(v, dict):
        for k2, v2 in v.items():
            if isinstance(v2, slice):
                print(f"  发现 slice！record['{k}']['{k2}'] = {v2}")

# Hmm... 让我换个思路
# 会不会是某些记录的 tags 里包含 slice 对象？
# 让我看看 tags 的前 5 个元素
print("\n=== 检查 tags list 的前 5 个元素类型 ===")
if isinstance(tags, list):
    for i, t in enumerate(tags[:5]):
        print(f"  tags[{i}] = {t!r}, type={type(t).__name__}")

# 等等——让我从另一个角度想：
# 错误消息是 "聊天失败：slice(None, 5, None)"
# 这意味着在 Flask 的 /api/chat 接口中，chatbot.chat() 抛出了异常
# 异常的 str() 结果是 "slice(None, 5, None)"
# 
# 但正常情况下，如果是 TypeError，str() 会是 "unhashable type: 'slice'"
# 
# 让我想：有没有可能异常是被 raise 的 slice 对象本身？
# 或者：有没有可能在某个地方，代码尝试去索引一个对象，得到的是 slice 对象？
# 
# 或者：会不会是 summary = as_text(record.get("summary", "")) 中的 summary 是 slice？
# 让我检查 KB 中的 summary 字段...

print("\n=== 深度检查 summary 字段（抽样 20 条）===")
with open(kb_path, "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i >= 20:
            break
        r = json.loads(line)
        s = r.get("summary")
        if not isinstance(s, str):
            print(f"  {r.get('title')}: summary type={type(s).__name__}, val={repr(s)[:100]}")
        else:
            # 检查字符串切片
            try:
                s[:500]
            except Exception as e:
                print(f"  {r.get('title')}: summary[:500] ERROR: {e}")

print("\n=== 检查 retrieval_text 是否有问题 ===")
with open(kb_path, "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i >= 5:
            break
        r = json.loads(line)
        f2 = r.get("facts", {})
        if isinstance(f2, dict) and "retrieval_text" in f2:
            rt = f2["retrieval_text"]
            print(f"  {r.get('title')}: retrieval_text type={type(rt).__name__}, len={len(rt) if hasattr(rt, '__len__') else 'N/A'}")

# 让我换一种方式——会不会是 facts 里有 tags，然后 tags 中的某个元素不是字符串？
print("\n=== 检查 tags list 中的元素类型（抽样 5 条）===")
with open(kb_path, "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i >= 5:
            break
        r = json.loads(line)
        tags = r.get("tags", [])
        if isinstance(tags, list):
            for j, t in enumerate(tags):
                if not isinstance(t, str):
                    print(f"  {r.get('title')}: tags[{j}] = {t!r}, type={type(t).__name__}")

# 关键测试：让我看一下 comments 和 professional_reviews 中有没有特殊类型
print("\n=== 检查 facts['comments'] 和 facts['professional_reviews'] ===")
with open(kb_path, "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i >= 5:
            break
        r = json.loads(line)
        facts = r.get("facts", {})
        if isinstance(facts, dict):
            for field in ["comments", "professional_reviews"]:
                c = facts.get(field)
                if isinstance(c, list) and c:
                    # 有数据
                    print(f"  {r.get('title')}: facts['{field}'] has {len(c)} items")
                    for j, item in enumerate(c[:2]):
                        print(f"    [{j}] type={type(item).__name__}, val={repr(item)[:100]}")

# 最后让我直接测试：如果我直接对 facts dict 做切片，捕获的异常消息是什么
print("\n=== 最终验证：直接对 facts dict 切片的异常消息 ===")
try:
    facts[:5]
except Exception as e:
    print(f"  facts[:5] -> {type(e).__name__}: {e}")
    print(f"  str(exc) = {str(e)!r}")
    print(f"  完整格式 -> f'聊天失败：{str(e)}' = {'聊天失败：' + str(e)!r}")

# 好的，现在让我想想——用户说消息是 "聊天失败：slice(None, 5, None)"
# 而我测试 dict[:5] 得到的是 "聊天失败：unhashable type: 'slice'"
# 这不一样...
# 
# 让我想想什么异常的 str() 会是 "slice(None, 5, None)"
# 
# 可能：
# 1. exc 本身的 str() 就是 slice 的表示
# 2. 某个异常的 args 里包含 slice 对象
# 
# 让我测试：
print("\n=== 测试各种异常场景的消息 ===")

# 场景：对 list 的索引是 slice，但 list 的元素处理异常？
# 不对...

# 场景：异常是 IndexError？
try:
    [1, 2, 3][10]
except Exception as e:
    print(f"list index out of range: {type(e).__name__}: {e}")

# 场景：某个对象 __getitem__ 返回的是 slice？
# 让我模拟：

class WeirdObject:
    def __getitem__(self, item):
        return item  # 返回 slice 对象本身

try:
    weird = WeirdObject()
    result = weird[:5]
    print(f"WeirdObject[:5] 返回 {result!r}, str={str(result)!r}")
    # 然后如果代码尝试把这个结果当字符串用，可能不报错
    # 但如果后面被抛异常...
except Exception as e:
    print(f"WeirdObject[:5] -> {type(e).__name__}: {e}")

# 场景：raise 一个 slice 对象？
try:
    # 不能直接 raise slice，它不是 BaseException 子类
    raise ValueError(slice(None, 5, None))
except Exception as e:
    print(f"ValueError(slice(...)): str={str(e)!r}")

# 场景：直接 raise 一个字符串形式的错误
try:
    raise TypeError(slice(None, 5, None))
except Exception as e:
    print(f"TypeError(slice(...)): str={str(e)!r}")

# 场景：json 解析出的字段中有特殊类型？
# 让我检查 JSON 中是否可能有非标准类型

# 让我尝试不同的切片错误场景
print("\n=== 更多切片错误场景 ===")

# int 切片
try:
    5[:5]
except Exception as e:
    print(f"int[:5]: {type(e).__name__}: {e}, str={str(e)!r}")

# float 切片
try:
    3.14[:5]
except Exception as e:
    print(f"float[:5]: {type(e).__name__}: {e}, str={str(e)!r}")

# bool 切片
try:
    True[:5]
except Exception as e:
    print(f"bool[:5]: {type(e).__name__}: {e}, str={str(e)!r}")

# None 切片
try:
    None[:5]
except Exception as e:
    print(f"None[:5]: {type(e).__name__}: {e}, str={str(e)!r}")

# set 切片
try:
    {1, 2, 3}[:5]
except Exception as e:
    print(f"set[:5]: {type(e).__name__}: {e}, str={str(e)!r}")

# tuple 切片是 OK 的
try:
    result = (1, 2, 3)[:5]
    print(f"tuple[:5]: OK -> {result}")
except Exception as e:
    print(f"tuple[:5]: {type(e).__name__}: {e}")

# 让我想想... as_text 对 dict 的处理：
# return "; ".join(f"{k}: {v}" for k, v in value.items() if v not in (None, ""))
# 但如果 dict 里的 value 是 slice 对象，f"{k}: {v}" 会产生 "key: slice(None, 5, None)"
# 这不会导致异常...

# 等等！让我重新读一下 search 方法代码，特别看 tags 处理：
# if isinstance(tags_raw, list):
#     tag_set = {str(t).lower() for t in tags_raw}
#     for qt in query_tokens_set:
#         if qt in tag_set:
#             score += 5.0
# 
# 这个应该 OK...

# 让我检查 summarize_context：
# for i, r in enumerate(records, 1):
#     ...
#     if r["tags"]:
#         parts.append(f"    标签: {', '.join(str(t) for t in r['tags'])}")
#     ...
#     if r.get("analysis_points"):
#         parts.append("    分析要点:")
#         for point in r["analysis_points"]:
#             parts.append(f"      - {point}")
#
# 如果 r["tags"] 不是 list 但是 dict 呢？join 对 dict 会遍历 keys...
# 不会抛出异常...

# 让我最后做一个大测试：对所有 10681 条记录执行 search 的完整流程
# 看看会不会触发异常
print("\n=== 对全部记录执行完整 search 字段处理 ===")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag import as_text, as_list, take

error_count = 0
first_errors = []
with open(kb_path, "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        try:
            r = json.loads(line)
            title = r.get("title", "Unknown")
            summary = as_text(r.get("summary", ""))
            facts = as_list(r.get("facts", []))
            tags = as_list(r.get("tags", []))
            comment_kw = as_list(r.get("comment_keywords", []))
            analysis_points = as_list(r.get("analysis_points", []))
            
            # 模拟 search 中的切片操作
            s = summary[:500] if summary else ""
            f5 = take(facts, 5)
            t8 = take(tags, 8)
            ck10 = take(comment_kw, 10)
            ap5 = take(analysis_points, 5)
            
            # 模拟 summarize_context
            rl = r.get("rating_level", "")
            hl = r.get("heat_level", "")
            
            # 检查各种拼接
            parts = []
            parts.append(f"    评分等级: {rl}")
            parts.append(f"    热度等级: {hl}")
            parts.append(f"    标签: {', '.join(str(t) for t in tags)}")
            parts.append(f"    简介: {summary[:500]}")
            if facts:
                parts.append("    关键信息:")
                for fact in facts:
                    parts.append(f"      - {fact}")
            
        except Exception as e:
            error_count += 1
            if len(first_errors) < 5:
                first_errors.append((i, r.get("title"), type(e).__name__, str(e)))

print(f"  处理异常数: {error_count}/10681")
for i, title, etype, emsg in first_errors:
    print(f"  [{i}] {title}: {etype}: {emsg}")

print("\n=== 调试脚本结束 ===")
