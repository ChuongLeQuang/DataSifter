#!/usr/bin/env python3
"""
Test script để kiểm tra logic khi có files mất
"""
import os
import json
import sys
import tempfile
import shutil

# Thêm module vào path
sys.path.insert(0, os.path.dirname(__file__))

def check_missing_files(files):
    """Kiểm tra file nào bị mất."""
    missing = []
    for file_path in files:
        if not os.path.exists(file_path):
            missing.append(file_path)
    return missing

def test_with_missing():
    """Test với file mất"""
    print("=" * 60)
    print("TEST: Xử lý files mất")
    print("=" * 60)
    
    # Load config gốc
    config_file = "master_configs.json"
    with open(config_file, 'r', encoding='utf-8') as f:
        original_db = json.load(f)
    
    # Tạo config test với file mất
    test_db = {}
    for unit_name, unit_data in original_db.items():
        test_db[unit_name] = {
            "files": unit_data.get("files", [])[:1] + ["G:/non_existent_file_12345.xlsx"],
            "config": unit_data.get("config", {})
        }
    
    print("\n📋 Test config:")
    for unit_name, unit_data in test_db.items():
        files = unit_data.get("files", [])
        print(f"\n  Unit: {unit_name}")
        for f in files:
            exists = os.path.exists(f)
            status = "✅" if exists else "❌"
            print(f"    {status} {os.path.basename(f)}")
    
    # Kiểm tra missing files
    print("\n" + "=" * 60)
    print("🔍 Kiểm tra missing files:")
    print("=" * 60)
    
    total_missing = 0
    for unit_name, unit_data in test_db.items():
        files = unit_data.get("files", [])
        missing = check_missing_files(files)
        
        if missing:
            print(f"\n⚠️  Unit '{unit_name}' có {len(missing)} file mất:")
            for m in missing:
                print(f"   ❌ {os.path.basename(m)}")
            total_missing += len(missing)
        else:
            print(f"\n✅ Unit '{unit_name}' - Tất cả files OK")
    
    print("\n" + "=" * 60)
    if total_missing > 0:
        print(f"✅ TEST PASSED: Phát hiện được {total_missing} files mất")
        print("=" * 60)
        return True
    else:
        print("❌ TEST FAILED: Không phát hiện được files mất")
        print("=" * 60)
        return False

if __name__ == "__main__":
    result = test_with_missing()
    sys.exit(0 if result else 1)
