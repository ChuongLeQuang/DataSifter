"""Consolidator Worker - Filter and consolidate data in background thread"""

from typing import List, Dict
from .base_worker import BaseWorker


class ConsolidatorWorker(BaseWorker):
    """Lọc & gom dữ liệu (consolidate) trong background"""
    
    def __init__(
        self,
        unit_name: str,
        files: List[str],
        config: Dict,
        categories_to_keep: List[str],
        output_dir: str = "output"
    ):
        super().__init__()
        self.unit_name = unit_name
        self.files = files
        self.config = config
        self.categories_to_keep = categories_to_keep
        self.output_dir = output_dir
    
    def run(self):
        """Background thread để chạy consolidator"""
        try:
            from modules.data_consolidator import DataConsolidator
            
            consolidator = DataConsolidator(
                unit_name=self.unit_name,
                files=self.files,
                config=self.config,
                categories_to_keep=self.categories_to_keep,
                output_dir=self.output_dir
            )
            
            def progress_callback(val: int, text: str):
                self.emit_progress(val, text)
            
            out_dir = consolidator.process_all_files(
                progress_callback=progress_callback
            )
            
            self.emit_success(out_dir)
        
        except Exception as e:
            self.emit_error(str(e))
