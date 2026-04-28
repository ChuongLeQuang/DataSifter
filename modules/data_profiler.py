import pandas as pd
import os
import time
from .smart_reader import SmartFileReader


class DataProfiler:
    def __init__(self, target_sum_cols, category_col, value_col):
        self.reader = SmartFileReader()
        self.target_sum_cols = [c.strip() for c in target_sum_cols]
        self.category_col = category_col.strip()
        self.value_col = value_col.strip()

    def analyze_file(self, file_path):
        col_sums = {col: 0.0 for col in self.target_sum_cols}
        category_summary = {}
        used_encoding = 'Unknown'
        total_rows = 0
        chunk_count = 0
        ext = os.path.splitext(file_path)[1].lower()

        print(f"\n[*] Processing: {os.path.basename(file_path)}")
        print(f"    - Config | Sums: {self.target_sum_cols}")
        print(f"    - Config | Cat : '{self.category_col}'")
        print(f"    - Config | Val : '{self.value_col}'")

        first_chunk = True
        for chunk_df, enc in self.reader.read_data(file_path):
            chunk_count += 1
            used_encoding = enc
            total_rows += len(chunk_df)

            original_cols = list(chunk_df.columns)
            chunk_df.columns = [c.strip() for c in original_cols]
            cleaned_cols = list(chunk_df.columns)

            start_time = time.perf_counter()

            if first_chunk:
                print(f"    - Info   | Found columns (cleaned): {cleaned_cols}")

                for col in self.target_sum_cols:
                    if col not in cleaned_cols:
                        print(f"    - WARN   | Target Sum column '{col}' not found in the file.")

                if self.category_col and self.category_col not in cleaned_cols:
                    print(f"    - WARN   | Category column '{self.category_col}' not found. Category analysis will be skipped.")
                if self.value_col and self.value_col not in cleaned_cols:
                    print(f"    - WARN   | Value column '{self.value_col}' not found. Category analysis will be skipped.")
                
                first_chunk = False

            for col in self.target_sum_cols:
                if col in chunk_df.columns:
                    numeric_series = pd.to_numeric(chunk_df[col], errors='coerce')
                    col_sums[col] += numeric_series.sum()

            if self.category_col in chunk_df.columns and self.value_col in chunk_df.columns:
                chunk_df[self.value_col] = pd.to_numeric(chunk_df[self.value_col], errors='coerce')
                
                temp_df = chunk_df.dropna(subset=[self.category_col, self.value_col])

                # Tính cả sum và count
                grouped = temp_df.groupby(self.category_col)[self.value_col]
                temp_sum = grouped.sum()
                temp_count = grouped.count()
                
                for cat in temp_sum.index:
                    cat_key = str(cat) # Convert to standard string
                    if cat_key not in category_summary:
                        category_summary[cat_key] = {'value': 0.0, 'rows': 0}
                    category_summary[cat_key]['value'] += float(temp_sum[cat]) # Convert to standard float
                    category_summary[cat_key]['rows'] += int(temp_count[cat]) # Convert to standard int

            end_time = time.perf_counter()
            elapsed_ms = (end_time - start_time) * 1000

            if ext in ['.xlsx', '.xls']:
                print(f"    -> Analysis | {len(chunk_df):,} rows processed in {elapsed_ms:.2f} ms")
            else:
                print(f"    -> [Chunk {chunk_count}] {len(chunk_df):,} rows processed in {elapsed_ms:.2f} ms")

        # Đảm bảo col_sums chứa standard float
        col_sums = {k: float(v) for k, v in col_sums.items()}

        return {
            'File Name': os.path.basename(file_path),
            'Encoding': used_encoding,
            'Total Rows': total_rows,
            'Col Sums': col_sums,
            'Category Summary': category_summary
        }