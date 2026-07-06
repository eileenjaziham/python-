import csv

with open('movie_analysis/data/comments.csv', 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    print("列名:", reader.fieldnames)
    print()
    for i, row in enumerate(reader):
        if i < 5:
            print(f"第{i+1}行:")
            for k, v in row.items():
                print(f"  {k}: {str(v)[:80] if v else ''}")
            print()