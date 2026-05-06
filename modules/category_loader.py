import os
from PyQt6.QtCore import QThread, pyqtSignal
from .smart_reader import SmartFileReader

class CategoryLoaderWorker(QThread):
    progress_val_signal = pyqtSignal(int)
    progress_str_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(object)

    def __init__(self, unit_name, files, category_col):
        super().__init__()
        self.unit_name = unit_name
        self.files = files
        self.category_col = category_col
        self.reader = SmartFileReader()

    def run(self):
        try:
            unique_categories = set()
            total_files = len(self.files)

            for index, file_path in enumerate(self.files, start=1):
                self.progress_val_signal.emit(int((index / total_files) * 100))
                self.progress_str_signal.emit(f"Đang trích xuất Categories ({index}/{total_files}): {os.path.basename(file_path)}")

                try:
                    # Trích xuất category từ file
                    for chunk_df, _ in self.reader.read_data(file_path):
                        chunk_df.columns = [c.strip() for c in chunk_df.columns]
                        
                        if self.category_col in chunk_df.columns:
                            # Lấy các giá trị unique và chuyển sang string
                            # Xử lý các giá trị trống bằng cách fillna("[Trống / Blank]")
                            cats = chunk_df[self.category_col].fillna("[Trống / Blank]").astype(str).unique()
                            unique_categories.update(cats)
                except Exception as e:
                    print(f"Lỗi khi đọc file {file_path}: {e}")
                    continue

            # Sắp xếp danh sách category
            sorted_cats = sorted(list(unique_categories))
            
            # Đảm bảo "[Trống / Blank]" luôn nằm cuối nếu có
            if "[Trống / Blank]" in sorted_cats:
                sorted_cats.remove("[Trống / Blank]")
                sorted_cats.append("[Trống / Blank]")

            self.finished_signal.emit(f"SUCCESS|{sorted_cats}")
        except Exception as e:
            self.finished_signal.emit(f"ERROR|{str(e)}")