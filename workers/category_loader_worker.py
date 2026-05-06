"""Category Loader Worker - Extract categories from files in background thread"""

import os
from typing import List
from .base_worker import BaseWorker


class CategoryLoaderWorker(BaseWorker):
    """Extract categories từ files trong background"""
    
    def __init__(self, files: List[str], category_col: str):
        super().__init__()
        self.files = files
        self.category_col = category_col
    
    def run(self):
        """Background thread để extract categories"""
        try:
            from modules.smart_reader import SmartFileReader
            
            reader = SmartFileReader()
            unique_categories = set()
            total_files = len(self.files)
            
            for index, file_path in enumerate(self.files, start=1):
                self.emit_progress(
                    int((index / total_files) * 100),
                    f"Extracting... ({index}/{total_files}): {os.path.basename(file_path)}"
                )
                
                try:
                    for chunk_df, _ in reader.read_data(file_path):
                        chunk_df.columns = [c.strip() for c in chunk_df.columns]
                        
                        if self.category_col in chunk_df.columns:
                            # Xử lý NaN values
                            cats = chunk_df[self.category_col].fillna("[Trống / Blank]").astype(str).unique()
                            unique_categories.update(cats)
                
                except Exception as e:
                    print(f"Error reading {file_path}: {e}")
                    continue
            
            # Sort categories
            sorted_cats = sorted(list(unique_categories))
            
            # "[Trống / Blank]" luôn cuối
            if "[Trống / Blank]" in sorted_cats:
                sorted_cats.remove("[Trống / Blank]")
                sorted_cats.append("[Trống / Blank]")
            
            self.emit_success(str(sorted_cats))
        
        except Exception as e:
            self.emit_error(str(e))
