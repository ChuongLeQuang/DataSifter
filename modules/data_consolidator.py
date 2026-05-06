import pandas as pd
import os
import hashlib
from datetime import datetime
import json
from .smart_reader import SmartFileReader

class DataConsolidator:
    """
    Chịu trách nhiệm cho việc lọc, gom và xuất dữ liệu của một Unit.
    """
    def __init__(self, unit_name, files, config, categories_to_keep, output_dir="output"):
        """
        Khởi tạo và thiết lập môi trường cho quá trình xử lý.
        """
        self.unit_name = unit_name
        self.files = files
        self.config = config
        self.categories_to_keep = categories_to_keep
        self.output_dir = output_dir
        self.reader = SmartFileReader()
        
        # Các biến cấu hình chi tiết
        self.target_sum_cols = [c.strip() for c in config.get('target_sum_cols', [])]
        self.category_col = config.get('category_col', '').strip()
        self.value_col = config.get('value_col', '').strip()
        self.traceability_keys = [c.strip() for c in config.get('traceability_keys', [])]
        
        # Các biến lưu trữ kết quả và metadata
        self.file_mapping = {}
        self.comparison_data = []
        self.actual_keys_used = []
        self.is_auto_fallback = False
        
        # Thiết lập cấu trúc thư mục đầu ra
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.base_out_dir = os.path.join(self.output_dir, f"Filtered_{self.unit_name}_{timestamp}")
        self.db_dir = os.path.join(self.base_out_dir, "3_DataEngine")
        self.excel_dir = os.path.join(self.base_out_dir, "4_Excel_Exports")
        
        for d in [self.base_out_dir, self.db_dir, self.excel_dir]:
            if not os.path.exists(d):
                os.makedirs(d)

    @staticmethod
    def _extract_meaningful_snippet(filename):
        """
        Trích xuất một cụm từ có ý nghĩa từ tên file.
        """
        name_no_ext = os.path.splitext(filename)[0]
        # Loại bỏ các prefix phổ biến (có thể mở rộng thêm)
        for prefix in ["BaoCao_", "Data_", "Report_", "Export_"]:
            if name_no_ext.startswith(prefix):
                name_no_ext = name_no_ext[len(prefix):]
        
        # Tách bằng _, -, hoặc khoảng trắng
        parts = name_no_ext.replace('-', '_').replace(' ', '_').split('_')
        
        # Tìm part đầu tiên có >= 3 ký tự
        for part in parts:
            if len(part) >= 3:
                return part[:8] # Giữ tối đa 8 ký tự
                
        return name_no_ext[:8] if name_no_ext else "FILE"

    def _generate_file_mapping(self):
        """
        Tạo và lưu từ điển ánh xạ ID file ngắn gọn, có ý nghĩa.
        """
        unit_prefix = self.unit_name[:4].upper()
        used_ids = set()
        
        for fpath in self.files:
            filename = os.path.basename(fpath)
            try:
                mtime = os.path.getmtime(fpath)
                date_str = datetime.fromtimestamp(mtime).strftime("%y%m%d")
            except OSError:
                date_str = "000000"
                
            snippet = self._extract_meaningful_snippet(filename)
            base_id = f"{unit_prefix}_{date_str}_{snippet}"
            
            final_id = base_id
            counter = 1
            while final_id in used_ids:
                final_id = f"{base_id}_{counter}"
                counter += 1
                
            used_ids.add(final_id)
            self.file_mapping[fpath] = final_id

    def _generate_smart_row_id(self, df_chunk, file_id):
        """
        Bơm cột __Row_ID__ (Smart ID) vào DataFrame chunk.
        """
        if not self.traceability_keys:
            # Fallback: Sampled Hashing (Lấy mẫu tối đa 5 cột đầu)
            self.is_auto_fallback = True
            cols_to_hash = list(df_chunk.columns[:5])
            self.actual_keys_used = cols_to_hash
        else:
            # Dùng các cột user đã chọn (nếu có tồn tại)
            self.is_auto_fallback = False
            cols_to_hash = [c for c in self.traceability_keys if c in df_chunk.columns]
            self.actual_keys_used = cols_to_hash
            
            # Nếu user cấu hình sai bét (không cột nào tồn tại), fallback về 5 cột đầu
            if not cols_to_hash:
                self.is_auto_fallback = True
                cols_to_hash = list(df_chunk.columns[:5])
                self.actual_keys_used = cols_to_hash

        # Ép kiểu an toàn sang chuỗi và nối lại
        hash_series = df_chunk[cols_to_hash].fillna("").astype(str).agg(''.join, axis=1)
        
        def create_hash(text):
            return hashlib.md5(text.encode('utf-8')).hexdigest()[:8]
            
        row_ids = file_id + "_" + hash_series.apply(create_hash)
        df_chunk.insert(0, '__Row_ID__', row_ids)
        return df_chunk

    def _normalize_dtypes(self, df_chunk):
        """
        Ép kiểu toàn bộ DataFrame về String, trừ cột Value, để đảm bảo an toàn khi nối.
        """
        cols_to_convert = [c for c in df_chunk.columns if c != self.value_col]
        
        df_chunk[cols_to_convert] = df_chunk[cols_to_convert].fillna("")
        df_chunk[cols_to_convert] = df_chunk[cols_to_convert].astype(str)
        
        if self.value_col in df_chunk.columns:
            df_chunk[self.value_col] = pd.to_numeric(df_chunk[self.value_col], errors='coerce').fillna(0.0)
            
        return df_chunk

    def _calculate_metrics(self, chunk_df, target_dict, metric_type):
        """
        Hàm dùng chung để đếm số dòng và tính tổng value theo Category.
        target_dict: dict truyền vào để lưu kết quả.
        metric_type: 'orig' hoặc 'filt' để gán tiền tố cho key kết quả.
        """
        if self.category_col in chunk_df.columns:
            temp_df = chunk_df.copy()
            if self.value_col in temp_df.columns:
                 temp_df[self.value_col] = pd.to_numeric(temp_df[self.value_col], errors='coerce')
            else:
                 temp_df[self.value_col] = 0.0

            # Bỏ qua các dòng NaN ở cột Category để đếm cho chuẩn
            temp_df = temp_df.dropna(subset=[self.category_col])
            grouped = temp_df.groupby(self.category_col)
            
            for cat_name, group_df in grouped:
                cat_str = str(cat_name)
                if cat_str not in target_dict:
                    target_dict[cat_str] = {'orig_rows': 0, 'orig_val': 0.0, 'filt_rows': 0, 'filt_val': 0.0}
                
                target_dict[cat_str][f'{metric_type}_rows'] += len(group_df)
                target_dict[cat_str][f'{metric_type}_val'] += float(group_df[self.value_col].sum())
                
        else:
             # Fallback nếu không có cột Category: gán hết vào "Default (Indirect)"
             cat_str = 'Default (Indirect)'
             if cat_str not in target_dict:
                    target_dict[cat_str] = {'orig_rows': 0, 'orig_val': 0.0, 'filt_rows': 0, 'filt_val': 0.0}
             
             target_dict[cat_str][f'{metric_type}_rows'] += len(chunk_df)
             if self.value_col in chunk_df.columns:
                 target_dict[cat_str][f'{metric_type}_val'] += float(pd.to_numeric(chunk_df[self.value_col], errors='coerce').sum())


    def process_all_files(self, progress_callback=None):
        """
        Nhạc trưởng điều khiển toàn bộ luồng xử lý: đọc, lọc, ghi đa định dạng.
        """
        self._generate_file_mapping()
        total_files = len(self.files)
        
        excel_rows_count = 0
        excel_part = 1
        current_excel_writer = None # type: pd.ExcelWriter | None
        current_excel_path = ""
        
        def open_new_excel():
            nonlocal excel_part, current_excel_writer, current_excel_path
            current_excel_path = os.path.join(self.excel_dir, f"{self.unit_name}_Filtered_Part_{excel_part}.xlsx")
            current_excel_writer = pd.ExcelWriter(current_excel_path, engine='openpyxl')
            
        open_new_excel()
        
        db_csv_path = os.path.join(self.db_dir, f"{self.unit_name}_Consolidated.csv")
        first_chunk_for_csv = True

        for index, file_path in enumerate(self.files, start=1):
            filename = os.path.basename(file_path)
            file_id = self.file_mapping[file_path]
            
            if progress_callback:
                progress_callback(int((index / total_files) * 100), f"Processing {filename}...")
                
            # Dictionary lưu trữ Original/Filtered data theo từng Category
            category_stats = {}
            
            for chunk_df, _ in self.reader.read_data(file_path):
                # 1. Làm sạch cột để dễ xử lý
                chunk_df.columns = [c.strip() for c in chunk_df.columns]
                
                # 2. Thu thập Original metrics
                self._calculate_metrics(chunk_df, category_stats, 'orig')
                
                # 3. Lọc Category
                if self.category_col in chunk_df.columns:
                    chunk_df = chunk_df[chunk_df[self.category_col].isin(self.categories_to_keep)]
                elif 'Default (Indirect)' not in self.categories_to_keep:
                    # File không có cột Category, mà user lại không chọn giữ Default
                    chunk_df = pd.DataFrame(columns=chunk_df.columns) # Trống
                    
                if chunk_df.empty:
                    continue

                # 4. Thu thập Filtered metrics
                self._calculate_metrics(chunk_df, category_stats, 'filt')

                # 5. Xử lý dữ liệu (Traceability & Normalization)
                chunk_df = self._generate_smart_row_id(chunk_df, file_id)
                chunk_df = self._normalize_dtypes(chunk_df)
                
                # 6. Lưu trữ CSV & Excel
                chunk_df.to_csv(db_csv_path, mode='a', index=False, header=first_chunk_for_csv, encoding='utf-8-sig')
                first_chunk_for_csv = False
                
                if excel_rows_count + len(chunk_df) > 900000:
                    if current_excel_writer is not None:
                        current_excel_writer.close()
                    excel_part += 1
                    excel_rows_count = 0
                    open_new_excel()
                    
                if current_excel_writer is not None:
                    chunk_df.to_excel(current_excel_writer, sheet_name='Data', index=False, header=(excel_rows_count==0), startrow=excel_rows_count)
                excel_rows_count += len(chunk_df)

            # Lưu comparison data MỞ RỘNG (từng Category) cho file này
            for cat_name, stats in category_stats.items():
                self.comparison_data.append({
                    'Unit Project': self.unit_name,
                    'File Name': filename,
                    'Category Name': cat_name,
                    'Original Rows': stats['orig_rows'],
                    'Filtered Rows': stats['filt_rows'],
                    'Original Value': stats['orig_val'],
                    'Filtered Value': stats['filt_val'],
                    'Variance': stats['filt_val'] - stats['orig_val']
                })

        if current_excel_writer is not None:
            current_excel_writer.close()
            if excel_rows_count == 0 and os.path.exists(current_excel_path):
                os.remove(current_excel_path)

        comp_report_path = os.path.join(self.base_out_dir, f"1_Comparison_Report_{self.unit_name}.xlsx")
        if self.comparison_data:
            # Sắp xếp lại file comparison theo file name và category name cho dễ nhìn
            comp_df = pd.DataFrame(self.comparison_data)
            comp_df = comp_df.sort_values(by=['File Name', 'Category Name'])
            comp_df.to_excel(comp_report_path, index=False)
            
        metadata_log = {
            "Execution_Metadata": {
                "Execution_Time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "Traceability_Keys_Configured_by_User": self.traceability_keys,
                "Traceability_Keys_Actually_Used": self.actual_keys_used,
                "Is_Auto_Fallback_Triggered": self.is_auto_fallback
            },
            "File_Mapping": {v: os.path.basename(k) for k, v in self.file_mapping.items()}
        }
        
        mapping_file = os.path.join(self.base_out_dir, f"2_File_Mapping_and_AuditLog_{self.unit_name}.json")
        with open(mapping_file, 'w', encoding='utf-8') as f:
            json.dump(metadata_log, f, ensure_ascii=False, indent=4)
        
        if progress_callback:
            progress_callback(100, f"Hoàn tất lọc Unit {self.unit_name}!")
            
        return self.base_out_dir