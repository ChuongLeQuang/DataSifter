#!/usr/bin/env python3
"""
Test script để kiểm tra logic check_missing_files()
"""
import os
import json
import sys

# Thêm module vào path
sys.path.insert(0, os.path.dirname(__file__))

def check_missing_files(files):
    """Kiểm tra file nào bị mất."""
    missing = []
    for file_path in files:
        if not os.path.exists(file_path):
            missing.append(file_path)
    return missing

def test_missing_files():
    """Test hàm check_missing_files()"""
    print("=" * 60)
    print("TEST: Kiểm tra logic phát hiện files mất")
    print("=" * 60)
    
    # Load config
    config_file = "master_configs.json"
    if not os.path.exists(config_file):
        print(f"❌ Config file '{config_file}' không tìm thấy")
        return False
    
    with open(config_file, 'r', encoding='utf-8') as f:
        db = json.load(f)
    
    print(f"\n✅ Loaded config: {len(db)} units")
    
    # Kiểm tra mỗi unit
    total_files = 0
    total_missing = 0
    
    for unit_name, unit_data in db.items():
        files = unit_data.get("files", [])
        print(f"\n📦 Unit: {unit_name}")
        print(f"   Files: {len(files)}")
        
        for file_path in files[:3]:  # Show first 3
            exists = os.path.exists(file_path)
            status = "✅" if exists else "❌"
            print(f"   {status} {os.path.basename(file_path)}")
        
        if len(files) > 3:
            print(f"   ... and {len(files) - 3} more files")
        
        # Kiểm tra missing
        missing = check_missing_files(files)
        total_files += len(files)
        total_missing += len(missing)
        
        if missing:
            print(f"\n⚠️  {len(missing)} FILES MISSING:")
            for m in missing[:5]:
                print(f"    • {os.path.basename(m)}")
            if len(missing) > 5:
                print(f"    ... and {len(missing) - 5} more")
    
    print("\n" + "=" * 60)
    print(f"📊 SUMMARY:")
    print(f"   Total files: {total_files}")
    print(f"   Missing files: {total_missing}")
    print(f"   OK files: {total_files - total_missing}")
    print("=" * 60)
    
    return total_missing == 0

if __name__ == "__main__":
    result = test_missing_files()
    sys.exit(0 if result else 1)
