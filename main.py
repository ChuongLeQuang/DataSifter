"""
Main Window - DataSifter Pro GUI
Refactored to use AppController for business logic
"""

import sys
import os
import ast
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QListWidget, QLabel, QFileDialog, QMessageBox,
    QGroupBox, QComboBox, QInputDialog, QListWidgetItem,
    QSplitter, QAbstractItemView, QProgressBar, QStatusBar, QLineEdit
)
from PyQt6.QtCore import Qt, QTimer

from app import AppController


class MainWindow(QMainWindow):
    """Main application window"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DATA SIFTER PRO")
        self.setMinimumSize(1300, 750)
        
        # Initialize controller
        self.app_ctrl = AppController()
        
        # UI Variables
        self.unit_combo = None
        self.file_list = None
        self.search_box = None
        self.list_src = None
        self.all_columns = []
        
        # Rules UI
        self.z_sum = None
        self.z_cat = None
        self.z_val = None
        self.z_keys = None
        self.btn_lock_keys = None
        self.btn_save_rules = None
        
        # Filter UI
        self.list_categories = None
        self.btn_filter = None
        
        # Action UI
        self.btn_run = None
        self.btn_master = None
        self.pbar = None
        self.status_bar = None
        self.splitter = None
        
        # Workers
        self.worker = None
        self.consolidator_worker = None
        self.category_loader_worker = None
        
        # Initialize UI
        self.init_ui()
        self.refresh_units()
    
    def init_ui(self):
        """Setup UI components"""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)
        
        # 1. TOP BAR - Unit selector
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Unit Project:</b>"))
        
        self.unit_combo = QComboBox()
        self.unit_combo.setMinimumWidth(300)
        self.unit_combo.currentTextChanged.connect(self.on_unit_changed)
        top.addWidget(self.unit_combo)
        
        btn_new = QPushButton("+ New Unit")
        btn_new.setFixedWidth(100)
        btn_new.clicked.connect(self.on_new_unit)
        top.addWidget(btn_new)
        
        btn_del = QPushButton("Delete")
        btn_del.setFixedWidth(80)
        btn_del.clicked.connect(self.on_delete_unit)
        top.addWidget(btn_del)
        
        top.addStretch()
        layout.addLayout(top)
        
        # 2. BODY - 3 column splitter
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Column 1: Unit Files
        left_box = QGroupBox("1. Unit Files")
        left_l = QVBoxLayout(left_box)
        self.file_list = QListWidget()
        left_l.addWidget(self.file_list)
        
        btn_add = QPushButton("Add Data Files")
        btn_add.clicked.connect(self.on_add_files)
        left_l.addWidget(btn_add)
        
        # Column 2: Rules Configuration
        mid_box = QGroupBox("2. Rules Configuration")
        mid_l = QVBoxLayout(mid_box)
        
        dnd_main_layout = QHBoxLayout()
        dnd_main_layout.setSpacing(25)
        
        # Source columns
        v_src = QVBoxLayout()
        v_src.addWidget(QLabel("Available Columns:"))
        
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("🔍 Search columns...")
        self.search_box.textChanged.connect(self.filter_columns)
        v_src.addWidget(self.search_box)
        
        self.list_src = QListWidget()
        self.list_src.setDragEnabled(True)
        self.list_src.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        v_src.addWidget(self.list_src)
        
        # Target zones (drag/drop areas)
        from PyQt6.QtWidgets import QGridLayout
        v_zones_container = QVBoxLayout()
        grid_zones = QGridLayout()
        grid_zones.setSpacing(10)
        grid_zones.setContentsMargins(0, 0, 0, 0)
        
        # Sum Targets
        grid_zones.addWidget(QLabel("<b>Sum Targets (Multi):</b>"), 0, 0, 1, 2)
        self.z_sum = self._create_z(True)
        grid_zones.addWidget(self.z_sum, 1, 0, 1, 2)
        
        # Category & Value
        grid_zones.addWidget(QLabel("<b>Category (Single):</b>"), 2, 0)
        grid_zones.addWidget(QLabel("<b>Value (Single):</b>"), 2, 1)
        self.z_cat = self._create_z(False)
        self.z_val = self._create_z(False)
        grid_zones.addWidget(self.z_cat, 3, 0)
        grid_zones.addWidget(self.z_val, 3, 1)
        
        # Traceability Keys
        key_header = QHBoxLayout()
        key_header.addWidget(QLabel("<b>ID Key Columns (Traceability):</b>"))
        self.btn_lock_keys = QPushButton("🔓 Unlock")
        self.btn_lock_keys.setFixedWidth(75)
        self.btn_lock_keys.clicked.connect(self.toggle_lock_keys)
        key_header.addWidget(self.btn_lock_keys)
        grid_zones.addLayout(key_header, 4, 0, 1, 2)
        
        self.z_keys = self._create_z(True)
        grid_zones.addWidget(self.z_keys, 5, 0, 1, 2)
        
        v_zones_container.addLayout(grid_zones)
        
        # Save/Clear buttons
        actions_rules_layout = QHBoxLayout()
        
        btn_clear = QPushButton("Clear All Rules")
        btn_clear.setFixedHeight(30)
        btn_clear.clicked.connect(self.on_clear_all)
        actions_rules_layout.addWidget(btn_clear)
        
        self.btn_save_rules = QPushButton("Save Rules")
        self.btn_save_rules.setFixedHeight(30)
        self.btn_save_rules.clicked.connect(self.on_manual_save)
        actions_rules_layout.addWidget(self.btn_save_rules)
        
        v_zones_container.addLayout(actions_rules_layout)
        v_zones_container.addStretch(1)
        
        # Add source and zones to main layout
        dnd_main_layout.addLayout(v_src, 2)
        dnd_main_layout.addLayout(v_zones_container, 3)
        mid_l.addLayout(dnd_main_layout)
        
        # Column 3: Filter and Consolidate
        right_box = QGroupBox("3. Filter and Consolidate")
        right_l = QVBoxLayout(right_box)
        
        btn_load_cat = QPushButton("Load Categories")
        btn_load_cat.clicked.connect(self.on_load_categories)
        right_l.addWidget(btn_load_cat)
        
        right_l.addWidget(QLabel("Select Categories to KEEP:"))
        self.list_categories = QListWidget()
        self.list_categories.itemChanged.connect(self.on_category_item_changed)
        right_l.addWidget(self.list_categories)
        
        self.btn_filter = QPushButton("RUN CONSOLIDATE")
        self.btn_filter.setFixedHeight(50)
        f_btn = self.btn_filter.font()
        f_btn.setBold(True)
        self.btn_filter.setFont(f_btn)
        self.btn_filter.setStyleSheet("background-color: #2E7D32; color: white; border-radius: 5px;")
        self.btn_filter.clicked.connect(self.on_run_consolidator)
        right_l.addWidget(self.btn_filter)
        
        # Setup splitter
        self.splitter.addWidget(left_box)
        self.splitter.addWidget(mid_box)
        self.splitter.addWidget(right_box)
        self.splitter.setStretchFactor(0, 7)
        self.splitter.setStretchFactor(1, 3)
        self.splitter.setStretchFactor(2, 2)
        layout.addWidget(self.splitter)
        
        # 3. BOTTOM ACTIONS
        action_layout = QHBoxLayout()
        
        self.btn_run = QPushButton("ANALYSIS SINGLE UNIT")
        self.btn_run.setFixedHeight(45)
        self.btn_run.clicked.connect(self.on_run_profiler)
        action_layout.addWidget(self.btn_run)
        
        self.btn_master = QPushButton("GENERATE MASTER REPORT")
        self.btn_master.setFixedHeight(45)
        f_master = self.btn_master.font()
        f_master.setBold(True)
        self.btn_master.setFont(f_master)
        self.btn_master.setStyleSheet("background-color: #1565C0; color: white; border-radius: 5px;")
        self.btn_master.clicked.connect(self.on_run_master)
        action_layout.addWidget(self.btn_master)
        
        layout.addLayout(action_layout)
        
        # Progress bar & status
        self.pbar = QProgressBar()
        self.pbar.setFixedHeight(8)
        self.pbar.setTextVisible(False)
        self.pbar.setVisible(False)
        layout.addWidget(self.pbar)
        
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")
    
    def _create_z(self, multi: bool) -> QListWidget:
        """Create a drop zone list widget"""
        z = QListWidget()
        z.setAcceptDrops(True)
        z.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        z.setFixedHeight(100 if multi else 45)
        
        model = z.model()
        if hasattr(model, 'rowsInserted'):
            model.rowsInserted.connect(self.auto_save)
        if hasattr(model, 'rowsRemoved'):
            model.rowsRemoved.connect(self.auto_save)
        
        # Double-click to remove
        z.itemDoubleClicked.connect(lambda item: z.takeItem(z.row(item)) if z.isEnabled() else None)
        
        if not multi and hasattr(model, 'rowsInserted'):
            model.rowsInserted.connect(lambda: self.limit_z(z))
            if z == self.z_cat:
                model.rowsInserted.connect(self.on_category_changed)
        
        return z
    
    @staticmethod
    def limit_z(z: QListWidget):
        """Limit single-select zone to 1 item"""
        if z.count() > 1:
            z.takeItem(0)
    
    def filter_columns(self, text: str):
        """Filter available columns by search text"""
        self.list_src.clear()
        if not text:
            self.list_src.addItems(self.all_columns)
        else:
            filtered = [col for col in self.all_columns if text.lower() in col.lower()]
            self.list_src.addItems(filtered)
    
    def refresh_units(self):
        """Refresh unit list"""
        units = self.app_ctrl.get_all_units()
        self.unit_combo.blockSignals(True)
        self.unit_combo.setUpdatesEnabled(False)
        if self.unit_combo.view().isVisible():
            self.unit_combo.hidePopup()
        self.unit_combo.clear()
        self.unit_combo.addItems(["-- Select Unit --"] + units)
        self.unit_combo.setUpdatesEnabled(True)
        self.unit_combo.blockSignals(False)
        self.unit_combo.updateGeometry()
        self.on_unit_changed(self.unit_combo.currentText())
    
    # ============ UNIT HANDLERS ============
    
    def on_new_unit(self):
        """Create new unit"""
        name, ok = QInputDialog.getText(self, "New Unit", "Unit Name:")
        if ok and name.strip():
            if self.app_ctrl.create_unit(name.strip()):
                self.refresh_units()
                self.unit_combo.setCurrentText(name.strip())
    
    def on_delete_unit(self):
        """Delete current unit"""
        u = self.unit_combo.currentText()
        if u != "-- Select Unit --":
            if QMessageBox.question(self, "Delete", f"Delete unit '{u}'?") == QMessageBox.StandardButton.Yes:
                if self.app_ctrl.delete_unit(u):
                    self.refresh_units()
    
    def on_unit_changed(self, u: str):
        """Handle unit selection change"""
        is_unit_selected = (u != "-- Select Unit --")
        
        # Enable/disable UI
        self.btn_run.setEnabled(is_unit_selected)
        self.btn_filter.setEnabled(is_unit_selected)
        self.btn_save_rules.setEnabled(is_unit_selected)
        self.splitter.widget(1).setEnabled(is_unit_selected)
        self.splitter.widget(2).setEnabled(is_unit_selected)
        
        # Block signals while updating
        self.z_sum.blockSignals(True)
        self.z_cat.blockSignals(True)
        self.z_val.blockSignals(True)
        self.z_keys.blockSignals(True)
        
        # Clear UI
        self.file_list.clear()
        self.list_src.clear()
        self.search_box.clear()
        self.list_categories.clear()
        self.all_columns = []
        self.z_sum.clear()
        self.z_cat.clear()
        self.z_val.clear()
        self.z_keys.clear()
        
        if not is_unit_selected:
            self.z_sum.blockSignals(False)
            self.z_cat.blockSignals(False)
            self.z_val.blockSignals(False)
            self.z_keys.blockSignals(False)
            return
        
        # Load unit data
        unit = self.app_ctrl.get_unit(u)
        if not unit:
            return
        
        # Populate files
        files = unit.get("files", [])
        self.file_list.addItems(files)
        
        # Extract columns from first file
        if files:
            try:
                import pandas as pd
                f = files[0]
                
                if f.lower().endswith('.csv'):
                    df = pd.read_csv(f, nrows=0, engine='python')
                else:
                    df = pd.read_excel(f, nrows=0)
                
                if hasattr(df, 'columns'):
                    cols = [c.strip() for c in df.columns.tolist() if str(c).strip() and not str(c).strip().startswith("Unnamed:")]
                    self.all_columns = cols
                    self.list_src.addItems(self.all_columns)
            
            except Exception as e:
                self.status_bar.showMessage(f"Error reading file: {str(e)}", 3000)
        
        # Load rules
        rules = self.app_ctrl.get_rules(u)
        sum_cols = [col for col in rules.get("target_sum_cols", []) if str(col).strip()]
        cat_col = str(rules.get("category_col", "")).strip()
        val_col = str(rules.get("value_col", "")).strip()
        trace_keys = [col for col in rules.get("traceability_keys", []) if str(col).strip()]
        
        self.z_sum.addItems(sum_cols)
        if cat_col:
            self.z_cat.addItem(cat_col)
        if val_col:
            self.z_val.addItem(val_col)
        self.z_keys.addItems(trace_keys)
        
        # Update lock UI
        is_locked = self.app_ctrl.is_keys_locked(u)
        self.update_lock_ui(is_locked)
        
        # Load categories
        all_extracted = rules.get("all_extracted_categories", [])
        kept = set(rules.get("categories_to_keep", []))
        
        if all_extracted:
            self.list_categories.blockSignals(True)
            for cat in all_extracted:
                item = QListWidgetItem(cat)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if cat in kept else Qt.CheckState.Unchecked)
                self.list_categories.addItem(item)
            self.list_categories.blockSignals(False)
        
        self.z_sum.blockSignals(False)
        self.z_cat.blockSignals(False)
        self.z_val.blockSignals(False)
        self.z_keys.blockSignals(False)
    
    # ============ FILE HANDLERS ============
    
    def on_add_files(self):
        """Add files to unit"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --":
            return
        
        files, _ = QFileDialog.getOpenFileNames(self, "Select Data Files", "", "Data (*.csv *.xlsx)")
        if files:
            success, msg = self.app_ctrl.add_files(u, files)
            if success:
                self.on_unit_changed(u)
                self.status_bar.showMessage(msg)
            else:
                QMessageBox.warning(self, "Error", msg)
    
    # ============ RULES HANDLERS ============
    
    def auto_save(self):
        """Auto-save rules when changed"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --":
            return
        
        # Get current rules to preserve all_extracted_categories
        current_rules = self.app_ctrl.get_rules(u)
        
        rules = {
            "target_sum_cols": self._get_z_items(self.z_sum),
            "category_col": self._get_z_item(self.z_cat),
            "value_col": self._get_z_item(self.z_val),
            "traceability_keys": self._get_z_items(self.z_keys),
            "categories_to_keep": current_rules.get("categories_to_keep", []),
            "all_extracted_categories": current_rules.get("all_extracted_categories", [])
        }
        
        self.app_ctrl.save_rules(u, rules)
        self.status_bar.showMessage("Auto-saved", 1000)
    
    def on_manual_save(self):
        """Manual save with visual feedback"""
        self.auto_save()
        
        original_style = self.btn_save_rules.styleSheet()
        self.btn_save_rules.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.btn_save_rules.setText("✅ Saved Successfully")
        
        QTimer.singleShot(1500, lambda: self._reset_save_button(original_style))
    
    def _reset_save_button(self, original_style: str):
        """Reset save button after feedback"""
        if self.btn_save_rules:
            self.btn_save_rules.setStyleSheet(original_style)
            self.btn_save_rules.setText("Save Rules")
    
    def on_clear_all(self):
        """Clear all rules"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --":
            return
        
        if self.app_ctrl.is_keys_locked(u):
            QMessageBox.warning(self, "Locked", "Please unlock Traceability Keys before clearing rules.")
            return
        
        self.z_sum.clear()
        self.z_cat.clear()
        self.z_val.clear()
        self.z_keys.clear()
        self.auto_save()
    
    def update_lock_ui(self, is_locked: bool):
        """Update lock button UI"""
        if is_locked:
            self.btn_lock_keys.setText("🔒 Locked")
            self.z_keys.setEnabled(False)
            self.z_keys.setStyleSheet("background-color: #f0f0f0; color: #888888;")
        else:
            self.btn_lock_keys.setText("🔓 Unlock")
            self.z_keys.setEnabled(True)
            self.z_keys.setStyleSheet("")
    
    def toggle_lock_keys(self):
        """Toggle traceability keys lock"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --":
            return
        
        is_locked = self.app_ctrl.is_keys_locked(u)
        
        if is_locked:
            # Unlocking - show warning
            reply = QMessageBox.warning(
                self,
                "Security Warning",
                "Warning: Changing Traceability Keys will change all data IDs in the next run.\n"
                "This may break links with previous exports.\n\n"
                "Are you sure?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self.app_ctrl.unlock_keys(u)
                self.update_lock_ui(False)
        else:
            # Locking
            self.app_ctrl.lock_keys(u)
            self.update_lock_ui(True)
    
    def on_category_changed(self):
        """Clear categories when category column changes"""
        u = self.unit_combo.currentText()
        if u != "-- Select Unit --":
            self.list_categories.clear()
            self.app_ctrl.save_categories_to_keep(u, [])
            self.app_ctrl.save_all_categories(u, [])
    
    # ============ CATEGORY HANDLERS ============
    
    def on_load_categories(self):
        """Load categories from files"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --":
            return
        
        cat_col = self._get_z_item(self.z_cat)
        if not cat_col:
            QMessageBox.warning(self, "Missing Data", "Please select a Category column first.")
            return
        
        self.set_ui_running(True)
        
        try:
            self.category_loader_worker = self.app_ctrl.load_categories(u, cat_col)
            self.category_loader_worker.progress_val_signal.connect(self.pbar.setValue)
            self.category_loader_worker.progress_str_signal.connect(self.status_bar.showMessage)
            self.category_loader_worker.finished_signal.connect(self.on_categories_loaded)
            self.category_loader_worker.start()
        except Exception as e:
            self.set_ui_running(False)
            QMessageBox.critical(self, "Error", str(e))
    
    def on_categories_loaded(self, result: str):
        """Handle categories loaded result"""
        self.set_ui_running(False)
        u = self.unit_combo.currentText()
        
        if str(result).startswith("SUCCESS|"):
            try:
                categories_str = str(result).split("|", 1)[1]
                categories = ast.literal_eval(categories_str)
                
                # Save all categories
                self.app_ctrl.save_all_categories(u, categories)
                
                # Get previously kept categories
                rules = self.app_ctrl.get_rules(u)
                previously_kept = set(rules.get("categories_to_keep", []))
                
                # Populate list
                self.list_categories.blockSignals(True)
                self.list_categories.clear()
                
                for cat in categories:
                    item = QListWidgetItem(cat)
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    
                    if not previously_kept or cat in previously_kept:
                        item.setCheckState(Qt.CheckState.Checked)
                    else:
                        item.setCheckState(Qt.CheckState.Unchecked)
                    
                    self.list_categories.addItem(item)
                
                self.list_categories.blockSignals(False)
                self.on_category_item_changed()
                
                self.status_bar.showMessage(f"Loaded {len(categories)} categories.", 3000)
            
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to parse categories: {e}")
        else:
            QMessageBox.critical(self, "Error", str(result))
    
    def on_category_item_changed(self):
        """Save categories_to_keep when selection changes"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --":
            return
        
        categories_to_keep = []
        for i in range(self.list_categories.count()):
            item = self.list_categories.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                categories_to_keep.append(item.text())
        
        self.app_ctrl.save_categories_to_keep(u, categories_to_keep)
    
    # ============ ACTION HANDLERS ============
    
    def set_ui_running(self, is_running: bool):
        """Enable/disable UI based on running state"""
        self.btn_run.setEnabled(not is_running)
        self.btn_master.setEnabled(not is_running)
        self.btn_filter.setEnabled(not is_running)
        self.unit_combo.setEnabled(not is_running)
        self.btn_save_rules.setEnabled(not is_running)
        
        if self.splitter.widget(0):
            self.splitter.widget(0).setEnabled(not is_running)
        if self.splitter.widget(1):
            self.splitter.widget(1).setEnabled(not is_running)
        if self.splitter.widget(2):
            self.splitter.widget(2).setEnabled(not is_running)
        
        self.pbar.setVisible(is_running)
        if not is_running:
            self.pbar.setValue(0)
            self.status_bar.showMessage("Ready")
    
    def on_run_profiler(self):
        """Run profiler for single unit"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --" or not self.app_ctrl.get_unit(u).get("files"):
            return
        
        self.set_ui_running(True)
        
        try:
            self.worker = self.app_ctrl.run_profiler(u)
            self.worker.progress_val_signal.connect(self.pbar.setValue)
            self.worker.progress_str_signal.connect(self.status_bar.showMessage)
            self.worker.finished_signal.connect(self.on_profiler_done)
            self.worker.start()
        except Exception as e:
            self.set_ui_running(False)
            QMessageBox.critical(self, "Error", str(e))
    
    def on_run_master(self):
        """Run master report"""
        self.set_ui_running(True)
        
        try:
            # Get all units from app controller
            all_units = self.app_ctrl.get_all_units()
            db = {}
            for unit_name in all_units:
                db[unit_name] = self.app_ctrl.get_unit(unit_name)
            
            self.worker = self.app_ctrl.run_master_report(db)
            self.worker.progress_val_signal.connect(self.pbar.setValue)
            self.worker.progress_str_signal.connect(self.status_bar.showMessage)
            self.worker.finished_signal.connect(self.on_profiler_done)
            self.worker.start()
        except Exception as e:
            self.set_ui_running(False)
            QMessageBox.critical(self, "Error", str(e))
    
    def on_profiler_done(self, result: str):
        """Handle profiler completion"""
        self.set_ui_running(False)
        QMessageBox.information(self, "Complete", str(result))
    
    def on_run_consolidator(self):
        """Run consolidator (filter & consolidate)"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --" or not self.app_ctrl.get_unit(u).get("files"):
            return
        
        if self.list_categories.count() == 0:
            QMessageBox.warning(self, "Missing Data", "Please click 'Load Categories' first.")
            return
        
        # Get checked categories
        categories_to_keep = []
        for i in range(self.list_categories.count()):
            item = self.list_categories.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                categories_to_keep.append(item.text())
        
        if not categories_to_keep:
            QMessageBox.warning(self, "Warning", "No categories selected. Output will be empty!")
            return
        
        self.set_ui_running(True)
        
        try:
            # Auto-lock keys
            self.app_ctrl.lock_keys(u)
            self.update_lock_ui(True)
            
            # Save categories before running
            self.app_ctrl.save_categories_to_keep(u, categories_to_keep)
            
            # Run consolidator
            self.consolidator_worker = self.app_ctrl.run_consolidator(u, categories_to_keep)
            self.consolidator_worker.progress_val_signal.connect(self.pbar.setValue)
            self.consolidator_worker.progress_str_signal.connect(self.status_bar.showMessage)
            self.consolidator_worker.finished_signal.connect(self.on_consolidator_done)
            self.consolidator_worker.start()
        
        except Exception as e:
            self.set_ui_running(False)
            QMessageBox.critical(self, "Error", str(e))
    
    def on_consolidator_done(self, result: str):
        """Handle consolidator completion"""
        self.set_ui_running(False)
        
        if str(result).startswith("SUCCESS|"):
            out_dir = str(result).split("|", 1)[1]
            msg = (
                f"Filter and consolidation complete!\n\n"
                f"Output saved to:\n{out_dir}\n\n"
                f"Generated files:\n"
                f"1. Comparison Report\n"
                f"2. File Mapping & Audit Log\n"
                f"3. Consolidated CSV (3_DataEngine)\n"
                f"4. Partitioned Excel (4_Excel_Exports)"
            )
            QMessageBox.information(self, "Success", msg)
        else:
            QMessageBox.critical(self, "Error", str(result))
    
    # ============ HELPER METHODS ============
    
    @staticmethod
    def _get_z_items(z: QListWidget) -> list:
        """Get all items from list widget"""
        return [z.item(i).text() for i in range(z.count())]
    
    @staticmethod
    def _get_z_item(z: QListWidget) -> str:
        """Get first item from list widget"""
        if z.count() > 0:
            return z.item(0).text()
        return ""


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
