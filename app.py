"""App Controller - Orchestrator connecting GUI with Services and Workers"""

from typing import Tuple, List
from services import UnitManager, RuleManager, CategoryService
from workers import ProfilerWorker, ConsolidatorWorker, CategoryLoaderWorker


class AppController:
    """
    Orchestrator - Central controller coordinating:
    - Services (business logic)
    - Workers (threading)
    - GUI layer (main.py)
    """
    
    def __init__(self):
        self.unit_mgr = UnitManager()
        self.rule_mgr = RuleManager(self.unit_mgr)
        self.cat_svc = CategoryService(self.unit_mgr)
    
    # ============ UNIT OPERATIONS ============
    def create_unit(self, name: str) -> bool:
        """Tạo unit mới"""
        return self.unit_mgr.create_unit(name)
    
    def delete_unit(self, name: str) -> bool:
        """Xóa unit"""
        return self.unit_mgr.delete_unit(name)
    
    def get_unit(self, name: str):
        """Lấy thông tin unit"""
        return self.unit_mgr.get_unit(name)
    
    def get_all_units(self) -> List[str]:
        """Lấy list tất cả unit names"""
        return self.unit_mgr.get_all_units()
    
    # ============ FILE OPERATIONS ============
    def add_files(self, unit_name: str, files: List[str]) -> Tuple[bool, str]:
        """Thêm files vào unit"""
        return self.unit_mgr.add_files_to_unit(unit_name, files)
    
    def check_missing_files(self, unit_name: str) -> List[str]:
        """Kiểm tra files bị mất"""
        return self.unit_mgr.check_missing_files(unit_name)
    
    def replace_missing_files(self, unit_name: str, mapping: dict) -> bool:
        """Thay thế missing files"""
        return self.unit_mgr.replace_missing_files(unit_name, mapping)
    
    # ============ RULES OPERATIONS ============
    def save_rules(self, unit_name: str, rules: dict) -> bool:
        """Lưu rules"""
        return self.rule_mgr.save_rules(unit_name, rules)
    
    def get_rules(self, unit_name: str) -> dict:
        """Lấy rules"""
        return self.rule_mgr.get_rules(unit_name)
    
    def clear_rules(self, unit_name: str, skip_keys: bool = True) -> bool:
        """Xóa rules"""
        return self.rule_mgr.clear_rules(unit_name, skip_keys)
    
    def save_categories_to_keep(self, unit_name: str, categories: List[str]) -> bool:
        """Lưu categories cần giữ"""
        return self.rule_mgr.save_categories_to_keep(unit_name, categories)
    
    def save_all_categories(self, unit_name: str, categories: List[str]) -> bool:
        """Lưu tất cả categories (extracted)"""
        return self.rule_mgr.save_all_categories(unit_name, categories)
    
    def lock_keys(self, unit_name: str) -> bool:
        """Lock traceability keys"""
        return self.unit_mgr.update_unit_lock_status(unit_name, True)
    
    def unlock_keys(self, unit_name: str) -> bool:
        """Unlock traceability keys"""
        return self.unit_mgr.update_unit_lock_status(unit_name, False)
    
    def is_keys_locked(self, unit_name: str) -> bool:
        """Kiểm tra keys có bị lock không"""
        unit = self.unit_mgr.get_unit(unit_name)
        return unit.get("is_keys_locked", False) if unit else False
    
    # ============ CATEGORIES OPERATIONS ============
    def load_categories(
        self,
        unit_name: str,
        category_col: str
    ) -> CategoryLoaderWorker:
        """
        Load categories từ unit
        Return: Worker để GUI kết nối signals
        """
        unit = self.unit_mgr.get_unit(unit_name)
        if not unit:
            raise ValueError(f"Unit {unit_name} not found")
        
        files = unit.get("files", [])
        if not files:
            raise ValueError(f"Unit {unit_name} has no files")
        
        worker = CategoryLoaderWorker(files, category_col)
        return worker
    
    # ============ ANALYSIS OPERATIONS ============
    def run_profiler(self, unit_name: str) -> ProfilerWorker:
        """
        Chạy profiler cho 1 unit
        Return: Worker để GUI kết nối signals
        """
        unit = self.unit_mgr.get_unit(unit_name)
        if not unit:
            raise ValueError(f"Unit {unit_name} not found")
        
        config = self.rule_mgr.get_rules(unit_name)
        config['unit_name'] = unit_name
        
        worker = ProfilerWorker(
            file_list=unit.get("files", []),
            unit_config=config,
            unit_name=unit_name
        )
        return worker
    
    def run_master_report(self, db: dict) -> ProfilerWorker:
        """
        Chạy master report cho tất cả units
        Return: Worker để GUI kết nối signals
        """
        worker = ProfilerWorker([], {})
        worker.is_master_report = True
        worker.db = db
        return worker
    
    def run_consolidator(
        self,
        unit_name: str,
        categories_to_keep: List[str]
    ) -> ConsolidatorWorker:
        """
        Chạy consolidator (filter & gom dữ liệu)
        Return: Worker để GUI kết nối signals
        """
        unit = self.unit_mgr.get_unit(unit_name)
        if not unit:
            raise ValueError(f"Unit {unit_name} not found")
        
        config = self.rule_mgr.get_rules(unit_name)
        
        worker = ConsolidatorWorker(
            unit_name=unit_name,
            files=unit.get("files", []),
            config=config,
            categories_to_keep=categories_to_keep
        )
        return worker
