"""Base Worker - Base class for all worker threads"""

from PyQt6.QtCore import QThread, pyqtSignal


class BaseWorker(QThread):
    """Base class cho tất cả workers - Provides common signals"""
    
    progress_val_signal = pyqtSignal(int)      # 0-100
    progress_str_signal = pyqtSignal(str)      # Status text
    finished_signal = pyqtSignal(object)       # Result (SUCCESS|data hoặc ERROR|msg)
    
    def run(self):
        """Override ở subclass"""
        raise NotImplementedError("Subclass must implement run()")
    
    def emit_progress(self, value: int, text: str):
        """Emit progress signals"""
        self.progress_val_signal.emit(value)
        self.progress_str_signal.emit(text)
    
    def emit_success(self, data: str):
        """Emit success result"""
        self.finished_signal.emit(f"SUCCESS|{data}")
    
    def emit_error(self, error_msg: str):
        """Emit error result"""
        self.finished_signal.emit(f"ERROR|{error_msg}")
