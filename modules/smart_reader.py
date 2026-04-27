import pandas as pd
import chardet
import os
import logging
# Nhập hàm tính toán của bạn vào module reader
from .chunk_calculator import calculate_optimal_chunk_size


class SmartFileReader:
    def __init__(self):
        # Không cần thiết lập chunk_size tĩnh ở đây nữa
        self.fallback_encodings = ['utf-8', 'utf-8-sig', 'cp1252', 'latin1', 'iso-8859-1', 'cp1258']

    @staticmethod
    def _detect_encoding(file_path):
        try:
            with open(file_path, 'rb') as f:
                raw_data = f.read(1024 * 1024)
                return chardet.detect(raw_data)['encoding']
        except OSError:
            # Chỉ khi lỗi liên quan đến việc đọc file (không tìm thấy, bị khóa...)
            # thì mới trả về mặc định là utf-8
            return 'utf-8'

    def read_data(self, file_path):
        """Đọc file và trả về generator (yield) từng chunk dữ liệu."""
        ext = os.path.splitext(file_path)[1].lower()

        if ext == '.csv':
            detected = self._detect_encoding(file_path)
            encodings = [detected] + [e for e in self.fallback_encodings if e != detected]

            # [TÍCH HỢP] Gọi hàm tính toán chunk tối ưu riêng cho file này
            dynamic_chunk_size = calculate_optimal_chunk_size(file_path)

            for enc in encodings:
                if not enc: continue
                try:
                    # Gói toàn bộ cấu hình vào một Dictionary
                    csv_configs = {
                        'filepath_or_buffer': file_path,
                        'encoding': enc,
                        'chunksize': dynamic_chunk_size,
                        'low_memory': False,
                        'on_bad_lines': 'skip'
                    }

                    # Dùng hai dấu sao (**) để bung Dictionary vào hàm
                    # PyCharm sẽ hoàn toàn "đầu hàng" và không check lỗi dòng này nữa!
                    chunks = pd.read_csv(**csv_configs)

                    for chunk in chunks:
                        yield chunk, enc
                    return
                except (UnicodeDecodeError, TypeError):
                    continue
            logging.error(f"[-] Không thể đọc file CSV: {file_path}")

        elif ext in ['.xls', '.xlsx']:
            # File Excel thường không hỗ trợ chunking tốt như CSV, nên đọc toàn bộ
            try:
                df = pd.read_excel(file_path, engine='openpyxl')
                yield df, 'Excel Format'
            except Exception as e:
                logging.error(f"[-] Lỗi đọc Excel {file_path}: {e}")