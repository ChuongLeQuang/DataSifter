"""Category Service - Extract and manage categories"""

from typing import List, Callable, Optional
from .unit_manager import UnitManager


class CategoryService:
    """Quản lý category extraction"""
    
    def __init__(self, unit_manager: UnitManager):
        self.unit_mgr = unit_manager
    
    def extract_categories_from_unit(
        self,
        unit_name: str,
        category_col: str,
        progress_callback: Optional[Callable] = None
    ) -> tuple:
        """
        Extract categories từ unit
        Return: (success: bool, categories: list | error_msg: str)
        """
        unit = self.unit_mgr.get_unit(unit_name)
        if not unit:
            return False, "Unit không tồn tại"
        
        files = unit.get("files", [])
        if not files:
            return False, "Unit không có files"
        
        if not category_col:
            return False, "Category column không được chỉ định"
        
        return self.extract_categories_from_files(files, category_col, progress_callback)
    
    @staticmethod
    def extract_categories_from_files(
        files: List[str],
        category_col: str,
        progress_callback: Optional[Callable] = None
    ) -> tuple:
        """
        Extract categories từ list files
        Return: (success: bool, categories: list | error_msg: str)
        """
        try:
            from modules.smart_reader import SmartFileReader
            
            reader = SmartFileReader()
            unique_categories = set()
            
            for i, file_path in enumerate(files):
                if progress_callback:
                    progress_callback(
                        int((i / len(files)) * 100),
                        f"Extracting... {file_path}"
                    )
                
                try:
                    for chunk_df, _ in reader.read_data(file_path):
                        chunk_df.columns = [c.strip() for c in chunk_df.columns]
                        
                        if category_col in chunk_df.columns:
                            # Xử lý NaN values
                            cats = chunk_df[category_col].fillna("[Trống / Blank]").astype(str).unique()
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
            
            return True, sorted_cats
        
        except Exception as e:
            return False, f"Error extracting categories: {str(e)}"
