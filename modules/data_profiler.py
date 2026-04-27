import pandas as pd
import os
import time
from .smart_reader import SmartFileReader


class DataProfiler:
    def __init__(self, target_sum_cols, category_col, value_col):
        self.reader = SmartFileReader()
        self.target_sum_cols = target_sum_cols
        self.category_col = category_col
        self.value_col = value_col

    def analyze_file(self, file_path):
        total_rows = 0
        col_sums = {col: 0.0 for col in self.target_sum_cols}
        category_summary = {}
        used_encoding = 'Unknown'

        chunk_count = 0
        ext = os.path.splitext(file_path)[1].lower()

        # Terminal Log chính
        print(f"\n[*] Processing: {os.path.basename(file_path)}")

        for chunk_df, enc in self.reader.read_data(file_path):
            chunk_count += 1
            used_encoding = enc
            total_rows += len(chunk_df)

            start_time = time.perf_counter()

            # Logic tính toán (giữ nguyên)
            for col in self.target_sum_cols:
                if col in chunk_df.columns:
                    col_sums[col] += pd.to_numeric(chunk_df[col], errors='coerce').sum()

            if self.category_col in chunk_df.columns and self.value_col in chunk_df.columns:
                temp_sum = chunk_df.groupby(self.category_col)[self.value_col].apply(
                    lambda x: pd.to_numeric(x, errors='coerce').sum()
                )
                for cat, val in temp_sum.items():
                    category_summary[cat] = category_summary.get(cat, 0.0) + val

            end_time = time.perf_counter()
            elapsed_ms = (end_time - start_time) * 1000

            # Log Terminal thông minh dựa trên định dạng file
            if ext in ['.xlsx', '.xls']:
                print(f"    -> Full Excel Load | {len(chunk_df):,} rows | {elapsed_ms:.2f} ms")
            else:
                print(f"    -> [Chunk {chunk_count}] {len(chunk_df):,} rows | {elapsed_ms:.2f} ms")

        return {
            'File Name': os.path.basename(file_path),
            'Encoding': used_encoding,
            'Total Rows': total_rows,
            'Col Sums': col_sums,
            'Category Summary': category_summary
        }