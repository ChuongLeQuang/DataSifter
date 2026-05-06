"""Rule Manager - Manages Rules (Sum Cols, Category, Value, Keys, Categories to Keep)"""

from typing import Dict, List, Optional
from .unit_manager import UnitManager


class RuleManager:
    """Quản lý Rules configuration"""
    
    def __init__(self, unit_manager: UnitManager):
        self.unit_mgr = unit_manager
    
    @staticmethod
    def _clean_list(items: List[str]) -> List[str]:
        """Loại bỏ empty strings từ list"""
        return [str(item).strip() for item in items if str(item).strip()]
    
    def save_rules(self, unit_name: str, rules: Dict) -> bool:
        """
        Lưu rules cho unit
        rules: {
            'target_sum_cols': list,
            'category_col': str,
            'value_col': str,
            'traceability_keys': list,
            'categories_to_keep': list (optional),
            'all_extracted_categories': list (optional)
        }
        """
        if unit_name not in self.unit_mgr.db:
            return False
        
        # Validate & clean data
        cleaned_rules = {
            "target_sum_cols": self._clean_list(rules.get("target_sum_cols", [])),
            "category_col": str(rules.get("category_col", "")).strip(),
            "value_col": str(rules.get("value_col", "")).strip(),
            "traceability_keys": self._clean_list(rules.get("traceability_keys", [])),
            "categories_to_keep": rules.get("categories_to_keep", []),
            "all_extracted_categories": rules.get("all_extracted_categories", [])
        }
        
        self.unit_mgr.db[unit_name]["config"] = cleaned_rules
        return self.unit_mgr._save_db()
    
    def get_rules(self, unit_name: str) -> Dict:
        """Lấy rules của unit"""
        if unit_name not in self.unit_mgr.db:
            return {}
        
        return self.unit_mgr.db[unit_name].get("config", {})
    
    def clear_rules(self, unit_name: str, skip_keys: bool = True) -> bool:
        """
        Xóa tất cả rules
        skip_keys: nếu True, giữ lại keys nếu đang lock
        """
        if unit_name not in self.unit_mgr.db:
            return False
        
        is_locked = self.unit_mgr.db[unit_name].get("is_keys_locked", False)
        
        if skip_keys and is_locked:
            # Giữ lại traceability_keys
            old_keys = self.unit_mgr.db[unit_name].get("config", {}).get("traceability_keys", [])
            self.unit_mgr.db[unit_name]["config"] = {
                "target_sum_cols": [],
                "category_col": "",
                "value_col": "",
                "traceability_keys": old_keys,
                "categories_to_keep": [],
                "all_extracted_categories": []
            }
        else:
            self.unit_mgr.db[unit_name]["config"] = {}
        
        return self.unit_mgr._save_db()
    
    def save_categories_to_keep(self, unit_name: str, categories: List[str]) -> bool:
        """Lưu danh sách categories cần giữ lại"""
        if unit_name not in self.unit_mgr.db:
            return False
        
        if "config" not in self.unit_mgr.db[unit_name]:
            self.unit_mgr.db[unit_name]["config"] = {}
        
        self.unit_mgr.db[unit_name]["config"]["categories_to_keep"] = categories
        return self.unit_mgr._save_db()
    
    def save_all_categories(self, unit_name: str, categories: List[str]) -> bool:
        """Lưu danh sách tất cả categories (extracted)"""
        if unit_name not in self.unit_mgr.db:
            return False
        
        if "config" not in self.unit_mgr.db[unit_name]:
            self.unit_mgr.db[unit_name]["config"] = {}
        
        self.unit_mgr.db[unit_name]["config"]["all_extracted_categories"] = categories
        return self.unit_mgr._save_db()
