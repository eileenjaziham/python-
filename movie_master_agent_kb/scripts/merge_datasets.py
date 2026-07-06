"""Merge ml-10M100K data with existing course project data."""
import json
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
ML10M_INPUT = ROOT_DIR / "data" / "raw" / "movies_ml10m.jsonl"
COURSE_INPUT = ROOT_DIR / "data" / "raw" / "movies.jsonl"
MERGED_OUTPUT = ROOT_DIR / "data" / "raw" / "movies_merged.jsonl"


def read_jsonl(path):
    """Read JSONL records."""
    if not path.exists():
        return []
    records = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    return records


def main():
    """Merge datasets and create unified knowledge base."""
    print("正在合并数据集...")
    
    # Read source data
    ml10m_records = read_jsonl(ML10M_INPUT)
    course_records = read_jsonl(COURSE_INPUT)
    
    print(f"ml-10M100K 数据：{len(ml10m_records)} 部电影")
    print(f"课程项目数据：{len(course_records)} 部电影")
    
    # Build title index for course records
    course_by_title = {record["title"]: record for record in course_records}
    
    # Merge records
    merged = []
    added_from_course = 0
    added_from_ml10m = 0
    
    for ml10m_record in ml10m_records:
        title = ml10m_record["title"]
        
        # If course data has this movie, use course data as primary
        if title in course_by_title:
            course_record = course_by_title[title]
            merged_record = {**ml10m_record, **course_record}
            added_from_course += 1
        else:
            merged_record = ml10m_record
            added_from_ml10m += 1
        
        merged.append(merged_record)
    
    # Write output
    with MERGED_OUTPUT.open("w", encoding="utf-8") as f:
        for record in merged:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    
    print(f"\n合并完成！")
    print(f"输出文件：{MERGED_OUTPUT}")
    print(f"总电影数：{len(merged)}")
    print(f"来自课程项目（有详细信息）：{added_from_course}")
    print(f"来自 ml-10M100K（补充数据）：{added_from_ml10m}")


if __name__ == "__main__":
    main()