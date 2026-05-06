"""Unit Manager - Manages Unit CRUD operations and file handling"""

import os
import json
from typing import List, Dict, Tuple, Optional


class UnitManager:
    """Quản lý Unit CRUD (Create, Read, Update, Delete) và file operations"""
    
    def __init__(self, db_path: str = "master_configs.json"):
        self.db_path = db_path
        self.db = self._load_db()
    
    def _load_db(self) -> Dict:
        """Load database từ JSON file"""
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}
    
    def _save_db(self) -> bool:
        """Save database vào JSON file"""
        try:
            with open(self.db_path, 'w', encoding='utf-8') as f:
                json.dump(self.db, f, ensure_ascii=False, indent=4)
            return True
        except IOError as e:
            print(f"Error saving DB: {e}")
            return False
    
    def create_unit(self, name: str) -> bool:
        """Tạo unit mới"""
        name = name.strip()
        if not name or name in self.db:
            return False
        
        self.db[name] = {
            "files": [],
            "config": {},
            "is_keys_locked": False
        }
        return self._save_db()
    
    def delete_unit(self, name: str) -> bool:
        """Xóa unit"""
        if name not in self.db:
            return False
        
        del self.db[name]
        return self._save_db()
    
    def get_unit(self, name: str) -> Optional[Dict]:
        """Lấy thông tin unit"""
        return self.db.get(name)
    
    def get_all_units(self) -> List[str]:
        """Lấy list tất cả unit names (sorted)"""
        return sorted(list(self.db.keys()))
    
    def add_files_to_unit(self, unit_name: str, files: List[str]) -> Tuple[bool, str]:
        """
        Thêm files vào unit
        Return: (success, message)
        """
        if unit_name not in self.db:
            return False, "Unit không tồn tại"
        
        if not files:
            return False, "Không có file nào được chọn"
        
        # Kiểm tra files từ cùng folder
        folders = set(os.path.dirname(f) for f in files)
        if len(folders) > 1:
            return False, "Files phải từ cùng 1 folder"
        
        # Kiểm tra conflict với files cũ
        existing_files = self.db[unit_name].get("files", [])
        existing_folders = set(os.path.dirname(f) for f in existing_files if f)
        new_folder = folders.pop() if folders else ""
        
        if existing_folders and existing_folders != {new_folder}:
            # Nếu folder khác, xóa files cũ
            # (Người dùng sẽ được hỏi qua GUI)
            pass
        
        # Cập nhật files (remove duplicates, sort)
        self.db[unit_name]["files"] = sorted(list(set(files)))
        return self._save_db(), f"✅ {len(self.db[unit_name]['files'])} files added"
    
    def check_missing_files(self, unit_name: str) -> List[str]:
        """
        Kiểm tra file nào trong unit bị mất
        Return: list files bị mất
        """
        if unit_name not in self.db:
            return []
        
        files = self.db[unit_name].get("files", [])
        missing = [f for f in files if not os.path.exists(f)]
        return missing
    
    def replace_missing_files(self, unit_name: str, mapping: Dict[str, str]) -> bool:
        """
        Thay thế missing files
        mapping: {old_path: new_path}
        """
        if unit_name not in self.db:
            return False
        
        files = self.db[unit_name].get("files", [])
        new_files = []
        
        for f in files:
            if f in mapping:
                new_files.append(mapping[f])
            else:
                new_files.append(f)
        
        # Loại bỏ các file không tồn tại
        new_files = [f for f in new_files if os.path.exists(f)]
        self.db[unit_name]["files"] = sorted(list(set(new_files)))
        return self._save_db()
    
    def update_unit_lock_status(self, unit_name: str, is_locked: bool) -> bool:
        """Update trạng thái lock của traceability keys"""
        if unit_name not in self.db:
            return False
        
        self.db[unit_name]["is_keys_locked"] = is_locked
        return self._save_db()
