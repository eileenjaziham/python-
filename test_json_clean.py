"""Test the JSON output for NaN issues."""
import pandas as pd
import json
import math


def sanitize_records(rows):
    """Ensure no NaN/None values leak into JSON output."""
    if not rows:
        return rows
    cleaned = []
    for row in rows:
        clean_row = {}
        for key, value in row.items():
            if value is None:
                clean_row[key] = ""
            elif isinstance(value, float) and (value != value or str(value).lower() in ("nan", "inf", "-inf")):
                clean_row[key] = ""
            else:
                clean_row[key] = value
        cleaned.append(clean_row)
    return cleaned


# Test: Load CSV (replicates the bug)
print("=== 测试: 原始 CSV 读取 ===")
df = pd.read_csv('movie_analysis/data/comments.csv')
rows = df.head(5).to_dict("records")
for row in rows:
    print(f"comment_url: {repr(row['comment_url'])} (type: {type(row['comment_url'])})")

# Test JSON serialization (the bug: NaN in JSON)
print("\n=== 测试: 原始 JSON 序列化（会有问题）===")
try:
    json_str = json.dumps(rows[:2], ensure_ascii=False)
    print(json_str)
except Exception as e:
    print(f"json.dumps 错误: {e}")

# Flask jsonify uses the same approach - it CAN serialize NaN!
# But JSON.parse in browser cannot parse "NaN" literal
print("\n=== 测试: sanitize_records 修复 ===")
cleaned = sanitize_records(rows)
for row in cleaned:
    print(f"comment_url: {repr(row['comment_url'])} (type: {type(row['comment_url'])})")

json_str = json.dumps(cleaned[:2], ensure_ascii=False)
print(f"\nJSON 输出:\n{json_str}")

# Verify it's valid JSON that can be parsed
parsed = json.loads(json_str)
print(f"\nJSON 解析成功: {len(parsed)} 条记录")
print("SUCCESS - No NaN values!")