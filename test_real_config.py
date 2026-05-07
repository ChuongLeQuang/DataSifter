"""
Real-world Use Case Tests
Tests with actual existing config from master_configs.json
"""

import os
import sys
import json
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(__file__))

from app import AppController


def test_real_config():
    """Test with actual master_configs.json"""
    print("\n" + "="*60)
    print("🧪 Real-World Use Case Tests")
    print("="*60 + "\n")
    
    ctrl = AppController()
    
    # Test 1: Load existing units
    print("Test 1: Load existing units from master_configs.json")
    units = ctrl.get_all_units()
    print(f"  ✅ Found {len(units)} units: {units}")
    assert len(units) > 0, "No units found"
    
    # Test 2: Get unit details
    print("\nTest 2: Get unit details")
    if units:
        unit_name = units[0]
        unit = ctrl.get_unit(unit_name)
        print(f"  Unit: {unit_name}")
        print(f"    Files: {len(unit.get('files', []))} files")
        print(f"    Rules: {len(unit.get('config', {})) > 0}")
        print(f"    Locked: {unit.get('is_keys_locked', False)}")
        print(f"  ✅ Unit details loaded")
    
    # Test 3: Get rules
    print("\nTest 3: Get rules from unit")
    if units:
        rules = ctrl.get_rules(units[0])
        if rules:
            print(f"  Sum columns: {rules.get('target_sum_cols', [])}")
            print(f"  Category: {rules.get('category_col', 'N/A')}")
            print(f"  Value: {rules.get('value_col', 'N/A')}")
            print(f"  Traceability keys: {rules.get('traceability_keys', [])}")
            print(f"  ✅ Rules loaded")
    
    # Test 4: Modify and save
    print("\nTest 4: Modify and save rules")
    temp_config = os.path.join(tempfile.gettempdir(), "test_config_real.json")
    
    # Create controller with temp config
    test_ctrl = AppController.__new__(AppController)
    test_ctrl.unit_mgr = __import__('services').UnitManager(temp_config)
    test_ctrl.rule_mgr = __import__('services').RuleManager(test_ctrl.unit_mgr)
    test_ctrl.cat_svc = __import__('services').CategoryService(test_ctrl.unit_mgr)
    
    # Create test unit
    assert test_ctrl.create_unit("ModifyTest"), "Failed to create test unit"
    
    # Save new rules
    new_rules = {
        "target_sum_cols": ["Amount", "Quantity"],
        "category_col": "Region",
        "value_col": "Amount",
        "traceability_keys": ["ID", "Date"]
    }
    assert test_ctrl.save_rules("ModifyTest", new_rules), "Failed to save rules"
    
    # Verify saved rules
    retrieved = test_ctrl.get_rules("ModifyTest")
    assert retrieved["category_col"] == "Region", "Category not saved"
    print(f"  ✅ Rules modified and saved successfully")
    
    # Test 5: Categories workflow
    print("\nTest 5: Categories workflow")
    categories = ["Domestic", "International", "Other"]
    assert test_ctrl.save_all_categories("ModifyTest", categories), "Failed to save categories"
    assert test_ctrl.save_categories_to_keep("ModifyTest", ["Domestic", "International"]), "Failed to keep categories"
    print(f"  ✅ Categories saved and filtered")
    
    # Test 6: Lock/Unlock
    print("\nTest 6: Lock/Unlock workflow")
    test_ctrl.lock_keys("ModifyTest")
    assert test_ctrl.is_keys_locked("ModifyTest"), "Failed to lock"
    print(f"  ✅ Keys locked")
    
    test_ctrl.unlock_keys("ModifyTest")
    assert not test_ctrl.is_keys_locked("ModifyTest"), "Failed to unlock"
    print(f"  ✅ Keys unlocked")
    
    # Test 7: Multiple units
    print("\nTest 7: Multiple units management")
    test_ctrl.create_unit("Unit1")
    test_ctrl.create_unit("Unit2")
    test_ctrl.create_unit("Unit3")
    
    all_units = test_ctrl.get_all_units()
    print(f"  ✅ Created 3 additional units (total: {len(all_units)})")
    
    # Test 8: Clean up
    print("\nTest 8: Clean up")
    test_ctrl.delete_unit("Unit1")
    test_ctrl.delete_unit("Unit2")
    test_ctrl.delete_unit("Unit3")
    test_ctrl.delete_unit("ModifyTest")
    final_units = test_ctrl.get_all_units()
    print(f"  ✅ Cleaned up test units (remaining: {len(final_units)})")
    
    # Clean temp file
    if os.path.exists(temp_config):
        os.unlink(temp_config)
    
    print("\n" + "="*60)
    print("✅ ALL REAL-WORLD USE CASES PASSED!")
    print("="*60 + "\n")


if __name__ == '__main__':
    try:
        test_real_config()
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
