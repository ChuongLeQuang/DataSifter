"""
Comprehensive Test Suite for DataSifter Services
Tests all major features without GUI
"""

import os
import sys
import json
import tempfile
import shutil
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from services import UnitManager, RuleManager, CategoryService
from app import AppController


class TestRunner:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_config.json")
    
    def cleanup(self):
        """Clean up temporary files"""
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test(self, name: str, func):
        """Run a single test"""
        try:
            func()
            self.passed += 1
            print(f"✅ {name}")
        except AssertionError as e:
            self.failed += 1
            print(f"❌ {name}: {e}")
        except Exception as e:
            self.failed += 1
            print(f"⚠️  {name}: {type(e).__name__}: {e}")
    
    def print_summary(self):
        """Print test summary"""
        total = self.passed + self.failed
        print(f"\n{'='*50}")
        print(f"Tests: {total} | ✅ Passed: {self.passed} | ❌ Failed: {self.failed}")
        print(f"{'='*50}\n")
        return self.failed == 0


# ==================== UNIT MANAGER TESTS ====================

def test_unit_manager():
    """Test UnitManager"""
    runner = TestRunner()
    
    def test_create_unit():
        mgr = UnitManager(runner.db_path)
        assert mgr.create_unit("TestUnit1"), "Failed to create unit"
        assert "TestUnit1" in mgr.db, "Unit not in db"
    
    def test_get_all_units():
        # Use fresh db path for this test
        db_path = os.path.join(runner.temp_dir, "test_units.json")
        mgr = UnitManager(db_path)
        mgr.create_unit("Unit1")
        mgr.create_unit("Unit2")
        units = mgr.get_all_units()
        assert len(units) == 2, f"Expected 2 units, got {len(units)}"
        assert "Unit1" in units and "Unit2" in units, "Units not found"
    
    def test_delete_unit():
        # Use fresh db path
        db_path = os.path.join(runner.temp_dir, "test_delete.json")
        mgr = UnitManager(db_path)
        mgr.create_unit("ToDelete")
        assert mgr.delete_unit("ToDelete"), "Failed to delete unit"
        assert "ToDelete" not in mgr.db, "Unit still in db"
    
    def test_add_files():
        db_path = os.path.join(runner.temp_dir, "test_files.json")
        mgr = UnitManager(db_path)
        mgr.create_unit("FileTest")
        
        # Create temp test files
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f1:
            f1.write("col1,col2\n1,2\n")
            file1 = f1.name
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f2:
            f2.write("col1,col2\n3,4\n")
            file2 = f2.name
        
        try:
            success, msg = mgr.add_files_to_unit("FileTest", [file1, file2])
            assert success, f"Failed to add files: {msg}"
            
            unit = mgr.get_unit("FileTest")
            assert len(unit["files"]) == 2, f"Expected 2 files, got {len(unit['files'])}"
        finally:
            os.unlink(file1)
            os.unlink(file2)
    
    def test_check_missing_files():
        db_path = os.path.join(runner.temp_dir, "test_missing.json")
        mgr = UnitManager(db_path)
        mgr.create_unit("MissingTest")
        mgr.db["MissingTest"]["files"] = ["/nonexistent/file1.csv", "/nonexistent/file2.csv"]
        
        missing = mgr.check_missing_files("MissingTest")
        assert len(missing) == 2, f"Expected 2 missing files, got {len(missing)}"
    
    def test_lock_unlock():
        db_path = os.path.join(runner.temp_dir, "test_lock.json")
        mgr = UnitManager(db_path)
        mgr.create_unit("LockTest")
        
        mgr.update_unit_lock_status("LockTest", True)
        assert mgr.db["LockTest"]["is_keys_locked"] == True, "Lock failed"
        
        mgr.update_unit_lock_status("LockTest", False)
        assert mgr.db["LockTest"]["is_keys_locked"] == False, "Unlock failed"
    
    runner.test("Create unit", test_create_unit)
    runner.test("Get all units", test_get_all_units)
    runner.test("Delete unit", test_delete_unit)
    runner.test("Add files", test_add_files)
    runner.test("Check missing files", test_check_missing_files)
    runner.test("Lock/Unlock keys", test_lock_unlock)
    
    runner.cleanup()
    return runner.print_summary()


# ==================== RULE MANAGER TESTS ====================

def test_rule_manager():
    """Test RuleManager"""
    runner = TestRunner()
    
    def test_save_rules():
        db_path = os.path.join(runner.temp_dir, "test_rules.json")
        mgr = UnitManager(db_path)
        rule_mgr = RuleManager(mgr)
        
        mgr.create_unit("RuleTest")
        
        rules = {
            "target_sum_cols": ["col1", "col2"],
            "category_col": "category",
            "value_col": "value",
            "traceability_keys": ["key1", "key2"]
        }
        
        assert rule_mgr.save_rules("RuleTest", rules), "Failed to save rules"
        
        saved = rule_mgr.get_rules("RuleTest")
        assert saved["target_sum_cols"] == ["col1", "col2"], "Sum cols not saved"
        assert saved["category_col"] == "category", "Category col not saved"
    
    def test_clean_empty_values():
        db_path = os.path.join(runner.temp_dir, "test_clean.json")
        mgr = UnitManager(db_path)
        rule_mgr = RuleManager(mgr)
        
        mgr.create_unit("CleanTest")
        
        rules = {
            "target_sum_cols": ["col1", "", "col2", "  "],  # Has empty strings
            "category_col": "category",
            "value_col": "value",
            "traceability_keys": ["key1", "", "key2"]
        }
        
        rule_mgr.save_rules("CleanTest", rules)
        saved = rule_mgr.get_rules("CleanTest")
        
        # Should be cleaned
        assert "" not in saved["target_sum_cols"], "Empty strings not cleaned"
        assert "  " not in saved["target_sum_cols"], "Whitespace not cleaned"
        assert len(saved["target_sum_cols"]) == 2, "Wrong number of sum cols"
    
    def test_save_categories():
        db_path = os.path.join(runner.temp_dir, "test_cats.json")
        mgr = UnitManager(db_path)
        rule_mgr = RuleManager(mgr)
        
        mgr.create_unit("CatTest")
        
        categories = ["Cat1", "Cat2", "Cat3"]
        assert rule_mgr.save_all_categories("CatTest", categories), "Failed to save categories"
        
        saved = rule_mgr.get_rules("CatTest")
        assert saved["all_extracted_categories"] == categories, "Categories not saved"
    
    def test_save_categories_to_keep():
        db_path = os.path.join(runner.temp_dir, "test_keep.json")
        mgr = UnitManager(db_path)
        rule_mgr = RuleManager(mgr)
        
        mgr.create_unit("KeepTest")
        
        to_keep = ["Cat1", "Cat3"]
        assert rule_mgr.save_categories_to_keep("KeepTest", to_keep), "Failed to save to_keep"
        
        saved = rule_mgr.get_rules("KeepTest")
        assert saved["categories_to_keep"] == to_keep, "Categories to keep not saved"
    
    runner.test("Save rules", test_save_rules)
    runner.test("Clean empty values", test_clean_empty_values)
    runner.test("Save all categories", test_save_categories)
    runner.test("Save categories to keep", test_save_categories_to_keep)
    
    runner.cleanup()
    return runner.print_summary()


# ==================== APP CONTROLLER TESTS ====================

def test_app_controller():
    """Test AppController"""
    runner = TestRunner()
    
    def test_controller_initialization():
        ctrl = AppController()
        assert ctrl.unit_mgr is not None, "UnitManager not initialized"
        assert ctrl.rule_mgr is not None, "RuleManager not initialized"
        assert ctrl.cat_svc is not None, "CategoryService not initialized"
    
    def test_controller_create_delete():
        ctrl = AppController()
        
        # Create
        assert ctrl.create_unit("CtrlTest1"), "Failed to create via controller"
        units = ctrl.get_all_units()
        assert "CtrlTest1" in units, "Unit not found via controller"
        
        # Delete
        assert ctrl.delete_unit("CtrlTest1"), "Failed to delete via controller"
        units = ctrl.get_all_units()
        assert "CtrlTest1" not in units, "Unit still exists after delete"
    
    def test_controller_rules():
        ctrl = AppController()
        ctrl.create_unit("RuleCtrlTest")
        
        rules = {
            "target_sum_cols": ["sales"],
            "category_col": "region",
            "value_col": "amount",
            "traceability_keys": ["id"]
        }
        
        assert ctrl.save_rules("RuleCtrlTest", rules), "Failed to save rules via controller"
        retrieved = ctrl.get_rules("RuleCtrlTest")
        assert retrieved["category_col"] == "region", "Rules not retrieved correctly"
    
    def test_controller_lock():
        ctrl = AppController()
        ctrl.create_unit("LockCtrlTest")
        
        assert not ctrl.is_keys_locked("LockCtrlTest"), "Should not be locked initially"
        
        ctrl.lock_keys("LockCtrlTest")
        assert ctrl.is_keys_locked("LockCtrlTest"), "Failed to lock"
        
        ctrl.unlock_keys("LockCtrlTest")
        assert not ctrl.is_keys_locked("LockCtrlTest"), "Failed to unlock"
    
    runner.test("Controller initialization", test_controller_initialization)
    runner.test("Controller create/delete", test_controller_create_delete)
    runner.test("Controller rules operations", test_controller_rules)
    runner.test("Controller lock/unlock", test_controller_lock)
    
    runner.cleanup()
    return runner.print_summary()


# ==================== INTEGRATION TESTS ====================

def test_integration():
    """Integration tests - workflow simulation"""
    runner = TestRunner()
    
    def test_full_workflow():
        ctrl = AppController()
        
        # 1. Create unit
        assert ctrl.create_unit("IntegrationTest"), "Step 1: Create unit failed"
        
        # 2. Add files
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write("Category,Value,Sum1,Sum2\n")
            f.write("A,100,10,20\n")
            f.write("B,200,30,40\n")
            csv_file = f.name
        
        try:
            success, msg = ctrl.add_files("IntegrationTest", [csv_file])
            assert success, f"Step 2: Add files failed: {msg}"
            
            # 3. Save rules
            rules = {
                "target_sum_cols": ["Sum1", "Sum2"],
                "category_col": "Category",
                "value_col": "Value",
                "traceability_keys": ["Category"]
            }
            assert ctrl.save_rules("IntegrationTest", rules), "Step 3: Save rules failed"
            
            # 4. Verify rules
            retrieved = ctrl.get_rules("IntegrationTest")
            assert len(retrieved["target_sum_cols"]) == 2, "Step 4: Rules retrieval failed"
            
            # 5. Save categories
            categories = ["A", "B"]
            assert ctrl.save_all_categories("IntegrationTest", categories), "Step 5: Save categories failed"
            assert ctrl.save_categories_to_keep("IntegrationTest", ["A"]), "Step 5b: Save categories to keep failed"
            
            # 6. Verify lock functionality
            ctrl.lock_keys("IntegrationTest")
            assert ctrl.is_keys_locked("IntegrationTest"), "Step 6: Lock failed"
            
            # 7. Delete unit
            assert ctrl.delete_unit("IntegrationTest"), "Step 7: Delete failed"
        
        finally:
            os.unlink(csv_file)
    
    runner.test("Full workflow simulation", test_full_workflow)
    
    runner.cleanup()
    return runner.print_summary()


# ==================== MAIN ====================

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🧪 DataSifter Services Test Suite")
    print("="*50 + "\n")
    
    results = []
    
    print("📋 Testing UnitManager...")
    results.append(test_unit_manager())
    
    print("📋 Testing RuleManager...")
    results.append(test_rule_manager())
    
    print("📋 Testing AppController...")
    results.append(test_app_controller())
    
    print("📋 Testing Integration...")
    results.append(test_integration())
    
    # Summary
    print("\n" + "="*50)
    if all(results):
        print("✅ ALL TESTS PASSED!")
        sys.exit(0)
    else:
        print("❌ SOME TESTS FAILED")
        sys.exit(1)
