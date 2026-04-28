import psutil


def calculate_optimal_chunk_size(file_path: str = None, estimated_row_size_bytes: int = 1024, target_memory_usage_mb: int = 100) -> int:
    """
    Calculates an optimal chunk size based on available RAM and estimated row size.
    """
    try:
        available_memory = psutil.virtual_memory().available
        target_memory_usage_bytes = target_memory_usage_mb * 1024 * 1024

        # Tăng hệ số an toàn lên 0.75 (75%) như đã Thao luận
        safe_memory_limit = available_memory * 0.75

        # Ngân such bộ nhớ cho chunk này
        memory_budget = min(target_memory_usage_bytes, safe_memory_limit)

        # Tính toán số dòng dựa trên kích thước ước Tinh
        # Nếu có file_path, thử ước tính kích thước dòng thực tế
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    # Đọc dòng đầu tiên (bỏ qua header nếu cần, nhưng ở đây lấy truing bench)
                    line = f.readline()
                    if len(line) > 0:
                        estimated_row_size_bytes = len(line.encode('utf-8'))
                        # Đọc thêm vài dòng để Chinh xác hơn
                        for _ in range(5):
                            l = f.readline()
                            if l: estimated_row_size_bytes = (estimated_row_size_bytes + len(l.encode('utf-8'))) // 2
            except (IOError, OSError, UnicodeDecodeError):
                pass  # Giữ Nguyen estimated_row_size_bytes mặc định nếu không đọc được file

        # Đảm bảo mẫu số không bằng 0
        if estimated_row_size_bytes <= 0: estimated_row_size_bytes = 100

        chunk_size = int(memory_budget / estimated_row_size_bytes)

        # Giới hạn hợp lý
        chunk_size = max(5000, chunk_size)  # Tối Thieu 5000
        chunk_size = min(500000, chunk_size)  # Tối đa 500,000 để tránh timeout DB

        print(
            f"    [ChunkCalculator] RAM Available: {available_memory / 1024 / 1024:.0f}MB. Est Row Size: {estimated_row_size_bytes:.0f}B. Calculated Chunk: {chunk_size}")
        return chunk_size

    except Exception as e:
        print(f"    [ChunkCalculator] Error in RAM calculation: {e}")
        return 10000  # Fallback an toàn
