import csv

with open('movie_analysis/data/comments.csv', 'r', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    print("列名:", reader.fieldnames)
    print()
    for i, row in enumerate(reader):
        if i < 3:
            print(f"第 {i+1} 行:")
            for k, v in row.items():
                print(f"  {k}: {repr(v)}")
            print()

# Test with pandas
import pandas as pd
df = pd.read_csv('movie_analysis/data/comments.csv')
print("Pandas dtypes:")
print(df.dtypes)
print()
print("前5行 comment_url:")
for i, url in enumerate(df['comment_url'].head(5)):
    print(f"  {i}: {repr(url)} (type: {type(url)})")