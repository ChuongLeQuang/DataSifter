import sys
import os
import json
import hashlib
import pandas as pd
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QListWidget, QLabel, QFileDialog, QMessageBox,
                             QGroupBox, QComboBox, QInputDialog, QListWidgetItem,
                             QSplitter, QAbstractItemView, QProgressBar, QStatusBar, QLineEdit)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer

from modules.data_profiler import DataProfiler
from modules.data_consolidator import DataConsolidator
from modules.category_loader import CategoryLoaderWorker


def get_file_metadata(filepath):
    try:
        stat = os.stat(filepath)
        return {"mtime": stat.st_mtime, "size": stat.st_size}
    except OSError:
        return {"mtime": 0, "size": 0}


def create_unit_signature(files, config):
    meta = {f: get_file_metadata(f) for f in files}
    signature_string = json.dumps({"files": meta, "config": config}, sort_keys=True)
    return hashlib.md5(signature_string.encode('utf-8')).hexdigest()


class ConsolidatorWorker(QThread):
    progress_val_signal = pyqtSignal(int)
    progress_str_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(object)
    
    def __init__(self, unit_name, files, config, categories_to_keep, output_dir="output"):
        super().__init__()
        self.unit_name = unit_name
        self.files = files
        self.config = config
        self.categories_to_keep = categories_to_keep
        self.output_dir = output_dir

    def run(self):
        try:
            consolidator = DataConsolidator(
                unit_name=self.unit_name,
                files=self.files,
                config=self.config,
                categories_to_keep=self.categories_to_keep,
                output_dir=self.output_dir
            )
            
            def update_progress(val, text):
                self.progress_val_signal.emit(val)
                self.progress_str_signal.emit(text)
                
            out_dir = consolidator.process_all_files(progress_callback=update_progress)
            self.finished_signal.emit(f"SUCCESS|{out_dir}")
        except Exception as e:
            self.finished_signal.emit(f"ERROR|{str(e)}")


class ProfilerWorker(QThread):
    progress_val_signal = pyqtSignal(int)
    progress_str_signal = pyqtSignal(str)
    # Khai báo không type hint để tránh lỗi sai của PyCharm
    finished_signal = pyqtSignal(object)

    def __init__(self, file_list, unit_config, output_dir="output"):
        super().__init__()
        self.file_list = file_list
        self.unit_config = unit_config
        self.output_dir = output_dir
        self.is_master_report = False
        self.db = {}

    def run(self):
        if getattr(self, "is_master_report", False):
            if not os.path.exists(self.output_dir):
                os.makedirs(self.output_dir)
            cache_dir = os.path.join(self.output_dir, ".cache")
            if not os.path.exists(cache_dir):
                os.makedirs(cache_dir)
            self.run_master_report(cache_dir)
        else:
            if not os.path.exists(self.output_dir):
                os.makedirs(self.output_dir)
            cache_dir = os.path.join(self.output_dir, ".cache")
            if not os.path.exists(cache_dir):
                os.makedirs(cache_dir)
            self.run_single_unit(cache_dir) #type: ignore

    def process_unit(self, unit_name, files, config):
        overview_results, detailed_results = [], []
        target_cols = config.get('target_sum_cols', [])
        cat_col = config.get('category_col', '')
        val_col = config.get('value_col', '')

        profiler = DataProfiler(target_sum_cols=target_cols, category_col=cat_col, value_col=val_col)
        total_files = len(files)

        for index, file_path in enumerate(files, start=1):
            if not getattr(self, "is_master_report", False):
                self.progress_val_signal.emit(int((index / total_files) * 100))
                self.progress_str_signal.emit(f"Processing ({index}/{total_files}): {os.path.basename(file_path)}")
            
            try:
                res = profiler.analyze_file(file_path)
                if res['Total Rows'] > 0:
                    # Chuyển đổi Total Rows thành int chuẩn để có thể serialize sang JSON
                    row = {'File Name': res['File Name'], 'Encoding': res['Encoding'], 'Total Rows': int(res['Total Rows'])}
                    
                    # Chuyển đổi các giá trị sum thành float chuẩn
                    standard_sums = {k: float(v) for k, v in res['Col Sums'].items()}
                    row.update(standard_sums)
                    overview_results.append(row)

                    if res['Category Summary']:
                        for cat, summary in res['Category Summary'].items():
                            detailed_results.append({
                                'Unit Project': unit_name,
                                'File Name': res['File Name'],
                                'Total Rows': int(res['Total Rows']),
                                'Total Value (Sum Targets)': float(sum(res['Col Sums'].values())),
                                'Category Name': str(cat),
                                'Category Rows': int(summary['rows']),
                                'Category Value': float(summary['value'])
                            })
                    else:
                         detailed_results.append({
                                'Unit Project': unit_name,
                                'File Name': res['File Name'],
                                'Total Rows': int(res['Total Rows']),
                                'Total Value (Sum Targets)': float(sum(res['Col Sums'].values())),
                                'Category Name': 'Default (Indirect)',
                                'Category Rows': int(res['Total Rows']),
                                'Category Value': float(sum(res['Col Sums'].values()))
                            })
            except (FileNotFoundError, PermissionError, ValueError) as e:
                print(f"Error processing {file_path}: {e}")
                continue
            except pd.errors.ParserError as e:
                print(f"Pandas parse error {file_path}: {e}")
                continue
                
        return overview_results, detailed_results

    def export_unit_report(self, unit_name, overview_results, detailed_results):
        date_str = datetime.now().strftime("%Y%m%d")
        file_name = f"{unit_name}_{date_str}.xlsx"
        output_path = os.path.join(self.output_dir, file_name)

        try:
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                pd.DataFrame(overview_results).to_excel(writer, sheet_name='Summary', index=False)
                if detailed_results:
                    unit_analysis = [{
                        'File Name': r['File Name'], 
                        'Category': r['Category Name'], 
                        'Row Count': r['Category Rows'], 
                        'Total Value': r['Category Value']
                    } for r in detailed_results if r['Category Name'] != 'Default (Indirect)']
                    if unit_analysis:
                        pd.DataFrame(unit_analysis).to_excel(writer, sheet_name='Analysis', index=False)
            return file_name
        except PermissionError:
            raise PermissionError(f"File '{file_name}' đang mở. Vui lòng đóng lại.")
        except OSError as e:
            raise Exception(f"Lỗi xuất file {file_name}: {e}")

    def run_single_unit(self, cache_dir):
        unit_name = self.unit_config.get('unit_name', 'Report')
        overview_results, detailed_results = self.process_unit(unit_name, self.file_list, self.unit_config)

        try:
            file_name = self.export_unit_report(unit_name, overview_results, detailed_results)
            
            signature = create_unit_signature(self.file_list, self.unit_config)
            cache_data = {
                "signature": signature,
                "detailed_results": detailed_results
            }
            cache_file = os.path.join(cache_dir, f"{unit_name}_cache.json")
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)

            self.finished_signal.emit(f"Done! Report saved as: {file_name}")
        except Exception as e:
            self.finished_signal.emit(f"Export Error: {str(e)}")

    def run_master_report(self, cache_dir):
        master_results = []
        units_to_process = len(self.db)
        processed = 0

        for unit_name, unit_data in self.db.items():
            processed += 1
            self.progress_val_signal.emit(int((processed / units_to_process) * 100))
            self.progress_str_signal.emit(f"Validating {unit_name}...")

            files = unit_data.get("files", [])
            if not files:
                continue

            config = unit_data.get("config", {})
            current_signature = create_unit_signature(files, config)
            
            cache_file = os.path.join(cache_dir, f"{unit_name}_cache.json")
            cache_valid = False

            if os.path.exists(cache_file):
                try:
                    with open(cache_file, 'r', encoding='utf-8') as f:
                        cache_data = json.load(f)
                        if cache_data.get("signature") == current_signature:
                            master_results.extend(cache_data.get("detailed_results", []))
                            cache_valid = True
                except (json.JSONDecodeError, OSError):
                    pass
            
            if not cache_valid:
                self.progress_str_signal.emit(f"Re-analyzing {unit_name} (Changes detected)...")
                overview_results, detailed_results = self.process_unit(unit_name, files, config)
                master_results.extend(detailed_results)
                
                try:
                    with open(cache_file, 'w', encoding='utf-8') as f:
                        json.dump({"signature": current_signature, "detailed_results": detailed_results}, f, ensure_ascii=False, indent=2)
                except OSError:
                    pass
                
                try:
                    self.export_unit_report(unit_name, overview_results, detailed_results)
                except Exception as e:
                    print(f"Không thể cập nhật báo cáo riêng cho {unit_name}: {e}")

        if not master_results:
            self.finished_signal.emit("Master Report: No data to process.")
            return

        date_str = datetime.now().strftime("%Y%m%d")
        file_name = f"Master_Report_{date_str}.xlsx"
        output_path = os.path.join(self.output_dir, file_name)

        try:
            pd.DataFrame(master_results).to_excel(output_path, sheet_name='Master Report', index=False)
            self.finished_signal.emit(f"Done! Master Report saved as: {file_name}")
        except PermissionError:
            self.finished_signal.emit(f"Export Error: File '{file_name}' đang mở. Vui lòng đóng lại.")
        except Exception as e:
            self.finished_signal.emit(f"Export Error: {e}")


class MainWindow(QMainWindow):
    MASTER_DB = "master_configs.json"

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DATA SIFTER PRO")
        self.setMinimumSize(1300, 750) 

        # KHAI BÁO BIẾN UI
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
        self.btn_save_rules = None # Thêm biến cho nút Save
        
        # Filter UI
        self.list_categories = None
        self.btn_filter = None
        
        # Actions UI
        self.btn_run = None
        self.btn_master = None
        self.pbar = None
        self.status_bar = None
        self.splitter = None
        
        # Workers
        self.worker = None
        self.consolidator_worker = None
        self.category_loader_worker = None

        self.db = self.init_db()
        self.init_ui()
        self.refresh_units()

    def init_db(self):
        if os.path.exists(self.MASTER_DB):
            with open(self.MASTER_DB, 'r', encoding='utf-8') as f:
                try:
                    return json.load(f)
                except json.JSONDecodeError:
                    return {}
        return {}

    def save_db(self):
        with open(self.MASTER_DB, 'w', encoding='utf-8') as f:
            json.dump(self.db, f, ensure_ascii=False, indent=4)

    def check_missing_files(self, unit_name):
        """Kiểm tra file nào trong unit bị mất.
        Trả về list files mất, hoặc empty list nếu tất cả OK."""
        if unit_name not in self.db:
            return []
        
        files = self.db[unit_name].get("files", [])
        missing = []
        
        for file_path in files:
            if not os.path.exists(file_path):
                missing.append(file_path)
        
        return missing

    def handle_missing_files(self, unit_name):
        """Xử lý khi có files mất - hiển thị dialog cho người dùng."""
        missing = self.check_missing_files(unit_name)
        
        if not missing:
            return  # Không có file mất, bỏ qua
        
        # Tạo danh sách files mất để hiển thị
        missing_display = "\n".join([f"  • {os.path.basename(f)}" for f in missing])
        
        msg = (
            f"⚠️ Phát hiện {len(missing)} file bị mất:\n\n"
            f"{missing_display}\n\n"
            f"Bạn muốn thêm lại file không?"
        )
        
        reply = QMessageBox.question(
            self,
            "File Bị Mất",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            # Cho phép chọn file thay thế
            self.add_replacement_files(unit_name, missing)
        else:
            # Xóa files mất khỏi config
            self.db[unit_name]["files"] = [
                f for f in self.db[unit_name]["files"] if f not in missing
            ]
            self.save_db()
            self.status_bar.showMessage(f"{len(missing)} file đã được xóa khỏi config")

    def add_replacement_files(self, unit_name, missing_files):
        """Cho phép người dùng chọn file thay thế cho mỗi file bị mất."""
        current_files = self.db[unit_name].get("files", [])
        
        for missing_file in missing_files:
            file_name = os.path.basename(missing_file)
            
            # Mở dialog chọn file
            new_file, _ = QFileDialog.getOpenFileName(
                self,
                f"Chọn file thay thế cho: {file_name}",
                os.path.dirname(missing_file),
                "Data Files (*.csv *.xlsx)"
            )
            
            if new_file:
                # Thay thế file cũ bằng file mới
                if missing_file in current_files:
                    idx = current_files.index(missing_file)
                    current_files[idx] = new_file
            else:
                # Người dùng bỏ qua, xóa file mất này khỏi config
                if missing_file in current_files:
                    current_files.remove(missing_file)
        
        # Cập nhật config
        self.db[unit_name]["files"] = sorted(list(set(current_files)))
        self.save_db()
        self.status_bar.showMessage("Config đã cập nhật")

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # 1. TOP BAR
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Unit Project:</b>"))
        self.unit_combo = QComboBox()
        self.unit_combo.setMinimumWidth(300)
        self.unit_combo.currentTextChanged.connect(self.on_unit_changed)
        top.addWidget(self.unit_combo)

        btn_new = QPushButton("+ New Unit")
        btn_new.setFixedWidth(100)
        btn_new.clicked.connect(self.ui_new_unit)
        top.addWidget(btn_new)

        btn_del = QPushButton("Delete")
        btn_del.setFixedWidth(80)
        btn_del.clicked.connect(self.ui_del_unit)
        top.addWidget(btn_del)
        top.addStretch()
        layout.addLayout(top)

        # 2. BODY (3 Columns Splitter)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- CỘT 1: UNIT FILES ---
        left_box = QGroupBox("1. Unit Files")
        left_l = QVBoxLayout(left_box)
        self.file_list = QListWidget()
        left_l.addWidget(self.file_list)
        btn_add = QPushButton("Add Data Files")
        btn_add.clicked.connect(self.ui_add_files)
        left_l.addWidget(btn_add)

        # --- CỘT 2: RULES (Phần quan trọng nhất) ---
        mid_box = QGroupBox("2. Rules Configuration")
        mid_l = QVBoxLayout(mid_box)

        # Layout chính của Cột 2 chia làm 2 cụm: Trái (Source) - Phải (Zones)
        dnd_main_layout = QHBoxLayout()
        dnd_main_layout.setSpacing(25)  # Tạo khoảng cách an toàn giữa 2 cụm để không bị rời rạc

        # Cụm Trái: Available Columns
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

        # Cụm Phải: Cấu trúc lại bằng QGridLayout để thẳng hàng tuyệt đối
        from PyQt6.QtWidgets import QGridLayout  # Đảm bảo đã import
        v_zones_container = QVBoxLayout()
        grid_zones = QGridLayout()
        grid_zones.setSpacing(10)
        grid_zones.setContentsMargins(0, 0, 0, 0)

        # Hàng 0: Sum Targets
        grid_zones.addWidget(QLabel("<b>Sum Targets (Multi):</b>"), 0, 0, 1, 2)
        self.z_sum = self.create_z(True)
        grid_zones.addWidget(self.z_sum, 1, 0, 1, 2)

        # Hàng 2: Category & Value (Chia đôi chiều ngang cân xứng)
        grid_zones.addWidget(QLabel("<b>Category (Single):</b>"), 2, 0)
        grid_zones.addWidget(QLabel("<b>Value (Single):</b>"), 2, 1)
        self.z_cat = self.create_z(False)
        self.z_val = self.create_z(False)
        grid_zones.addWidget(self.z_cat, 3, 0)
        grid_zones.addWidget(self.z_val, 3, 1)

        # Hàng 4: Traceability Keys
        key_header = QHBoxLayout()
        key_header.addWidget(QLabel("<b>ID Key Columns (Traceability):</b>"))
        self.btn_lock_keys = QPushButton("🔓 Unlock")
        self.btn_lock_keys.setFixedWidth(75)
        self.btn_lock_keys.clicked.connect(self.toggle_lock_keys)
        key_header.addWidget(self.btn_lock_keys)
        grid_zones.addLayout(key_header, 4, 0, 1, 2)

        self.z_keys = self.create_z(True)
        grid_zones.addWidget(self.z_keys, 5, 0, 1, 2)

        v_zones_container.addLayout(grid_zones)

        # Layout cho nút Save và Clear
        actions_rules_layout = QHBoxLayout()
        
        btn_clear = QPushButton("Clear All Rules")
        btn_clear.setFixedHeight(30)
        btn_clear.clicked.connect(self.ui_clear_all)
        actions_rules_layout.addWidget(btn_clear)
        
        self.btn_save_rules = QPushButton("Save Rules")
        self.btn_save_rules.setFixedHeight(30)
        # self.btn_save_rules.setStyleSheet("background-color: #f0f0f0;")
        self.btn_save_rules.clicked.connect(self.ui_manual_save)
        actions_rules_layout.addWidget(self.btn_save_rules)
        
        v_zones_container.addLayout(actions_rules_layout)

        # Thêm một khoảng trống co giãn ở cuối để đẩy toàn bộ các ô lên trên
        v_zones_container.addStretch(1)

        # Ghép 2 cụm vào Layout chính của Cột 2
        dnd_main_layout.addLayout(v_src, 2)  # Tỉ lệ 2/5
        dnd_main_layout.addLayout(v_zones_container, 3)  # Tỉ lệ 3/5
        mid_l.addLayout(dnd_main_layout)

        # --- CỘT 3: FILTER & CONSOLIDATE ---
        right_box = QGroupBox("3. Filter and Consolidate")
        right_l = QVBoxLayout(right_box)

        btn_load_cat = QPushButton("Load Categories")
        btn_load_cat.clicked.connect(self.load_categories_realtime)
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
        self.btn_filter.clicked.connect(self.ui_run_filter)
        right_l.addWidget(self.btn_filter)

        # Cài đặt Splitter
        self.splitter.addWidget(left_box)
        self.splitter.addWidget(mid_box)
        self.splitter.addWidget(right_box)
        self.splitter.setStretchFactor(0, 7)  # Cột '1.Unit Files'
        self.splitter.setStretchFactor(1, 3)  # Cột '2.Rules Configuration'
        self.splitter.setStretchFactor(2, 2)  # Cột '3.Filter & Consolidate'
        layout.addWidget(self.splitter)

        # 3. BOTTOM ACTIONS
        action_layout = QHBoxLayout()
        self.btn_run = QPushButton("ANALYSIS SINGLE UNIT")
        self.btn_run.setFixedHeight(45)
        action_layout.addWidget(self.btn_run)

        self.btn_master = QPushButton("GENERATE MASTER REPORT")
        self.btn_master.setFixedHeight(45)
        f_master = self.btn_master.font()
        f_master.setBold(True)
        self.btn_master.setFont(f_master)
        self.btn_master.setStyleSheet("background-color: #1565C0; color: white; border-radius: 5px;")
        action_layout.addWidget(self.btn_master)

        self.btn_run.clicked.connect(self.ui_run_single)
        self.btn_master.clicked.connect(self.ui_run_master)
        layout.addLayout(action_layout)

        # Status & Progress
        self.pbar = QProgressBar()
        self.pbar.setFixedHeight(8)
        self.pbar.setTextVisible(False)
        self.pbar.setVisible(False)
        layout.addWidget(self.pbar)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

    def filter_columns(self, text):
        self.list_src.clear()
        if not text:
            self.list_src.addItems(self.all_columns)
        else:
            filtered = [col for col in self.all_columns if text.lower() in col.lower()]
            self.list_src.addItems(filtered)

    def create_z(self, m):
        z = QListWidget()
        z.setAcceptDrops(True)
        z.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        z.setFixedHeight(100 if m else 45) # Giảm height một chút để nhường chỗ
        model = z.model()
        if hasattr(model, 'rowsInserted'):
            # noinspection PyUnresolvedReferences
            model.rowsInserted.connect(self.auto_save)
        if hasattr(model, 'rowsRemoved'):
            # noinspection PyUnresolvedReferences
            model.rowsRemoved.connect(self.auto_save)
        
        z.itemDoubleClicked.connect(lambda item: z.takeItem(z.row(item)) if z.isEnabled() else None)
        if not m and hasattr(model, 'rowsInserted'):
            # noinspection PyUnresolvedReferences
            model.rowsInserted.connect(lambda: self.limit_z(z))
            
            # Nếu là z_cat, thêm xử lý clear list_categories khi đổi Category
            if z == self.z_cat:
                # noinspection PyUnresolvedReferences
                model.rowsInserted.connect(self.on_category_changed)
                
        return z

    @staticmethod
    def limit_z(z):
        if z.count() > 1:
            z.takeItem(0)

    def on_category_changed(self):
        """Được gọi khi cột Category bị thay đổi"""
        self.list_categories.clear()
        
        # Reset mảng categories_to_keep và all_extracted_categories trong db nếu cần thiết
        u = self.unit_combo.currentText()
        if u != "-- Select Unit --":
            if "config" in self.db[u]:
                self.db[u]["config"]["categories_to_keep"] = []
                self.db[u]["config"]["all_extracted_categories"] = []
                self.save_db()

    def refresh_units(self):
        self.unit_combo.blockSignals(True)
        self.unit_combo.clear()
        self.unit_combo.addItems(["-- Select Unit --"] + sorted(list(self.db.keys())))
        self.unit_combo.blockSignals(False)
        
        # Kiểm tra missing files cho tất cả units
        for unit_name in self.db.keys():
            self.handle_missing_files(unit_name)
        
        self.on_unit_changed(self.unit_combo.currentText())

    def ui_new_unit(self):
        name, ok = QInputDialog.getText(self, "New", "Unit Name:")
        if ok and name.strip() and name.strip() not in self.db:
            self.db[name.strip()] = {"files": [], "config": {}}
            self.save_db()
            self.refresh_units()
            self.unit_combo.setCurrentText(name.strip())

    def ui_del_unit(self):
        u = self.unit_combo.currentText()
        if u != "-- Select Unit --" and QMessageBox.question(self, "Del", f"Delete {u}?") == QMessageBox.StandardButton.Yes:
            del self.db[u]
            self.save_db()
            self.refresh_units()

    def update_lock_ui(self, is_locked):
        if is_locked:
            self.btn_lock_keys.setText("🔒 Locked")
            self.z_keys.setEnabled(False)
            self.z_keys.setStyleSheet("background-color: #f0f0f0; color: #888888;")
        else:
            self.btn_lock_keys.setText("🔓 Unlock")
            self.z_keys.setEnabled(True)
            self.z_keys.setStyleSheet("")

    def toggle_lock_keys(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --": return
        
        current_lock = self.db[u].get("is_keys_locked", False)
        
        if current_lock: # Đang lock, muốn unlock
            reply = QMessageBox.warning(self, 'Cảnh báo Bảo mật', 
                                        "Cảnh báo: Thay đổi các cột Traceability Keys sẽ làm thay đổi toàn bộ ID của dữ liệu đầu ra ở lần chạy tiếp theo. Điều này có thể phá vỡ tính liên kết với các bản xuất trước đây.\n\nBạn có chắc chắn muốn mở khóa?",
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.db[u]["is_keys_locked"] = False
                self.update_lock_ui(False)
                self.save_db()
        else: # Đang unlock, muốn lock
            self.db[u]["is_keys_locked"] = True
            self.update_lock_ui(True)
            self.save_db()

    def on_unit_changed(self, u):
        is_unit_selected = (u != "-- Select Unit --")
        self.btn_run.setEnabled(is_unit_selected)
        self.btn_filter.setEnabled(is_unit_selected)
        self.btn_save_rules.setEnabled(is_unit_selected)
        self.splitter.widget(1).setEnabled(is_unit_selected)
        self.splitter.widget(2).setEnabled(is_unit_selected)
        
        self.z_sum.blockSignals(True)
        self.z_cat.blockSignals(True)
        self.z_val.blockSignals(True)
        self.z_keys.blockSignals(True)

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

        d = self.db.get(u, {})
        self.file_list.addItems(d.get("files", []))
        if d.get("files"):
            try:
                f = d["files"][0]
                
                # Sử dụng pd.read_csv / pd.read_excel một cách tường minh không có filepath_or_buffer/io keyword args
                if f.lower().endswith('.csv'):
                    # noinspection PyArgumentList
                    df = pd.read_csv(f, nrows=0, engine='python')
                else:
                    # noinspection PyArgumentList
                    df = pd.read_excel(f, nrows=0)
                
                # Tránh lỗi type hint của IDE cho thuộc tính columns
                if hasattr(df, 'columns'):
                    # Chốt chặn 2: Lọc các cột rỗng hoặc "Unnamed: " ngay khi đọc vào Available Columns
                    cols = [c.strip() for c in df.columns.tolist() if str(c).strip() and not str(c).strip().startswith("Unnamed:")]
                    self.all_columns = cols
                    self.list_src.addItems(self.all_columns)
                
                c = d.get("config", {})
                
                # Nạp an toàn: Chỉ lấy các giá trị thực sự có dữ liệu
                sum_cols = [col for col in c.get("target_sum_cols", []) if str(col).strip()]
                cat_col = str(c.get("category_col", "")).strip()
                val_col = str(c.get("value_col", "")).strip()
                trace_keys = [col for col in c.get("traceability_keys", []) if str(col).strip()]
                
                self.z_sum.addItems(sum_cols)
                if cat_col: self.z_cat.addItem(cat_col)
                if val_col: self.z_val.addItem(val_col)
                self.z_keys.addItems(trace_keys)
                
                # Cập nhật UI Lock
                is_locked = d.get("is_keys_locked", False)
                self.update_lock_ui(is_locked)
                
                # CẬP NHẬT: Nạp danh sách categories từ all_extracted_categories
                all_extracted = c.get("all_extracted_categories", [])
                kept = set(c.get("categories_to_keep", []))
                
                if all_extracted:
                    self.list_categories.blockSignals(True)
                    for cat in all_extracted:
                        item = QListWidgetItem(cat)
                        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                        
                        if cat in kept:
                            item.setCheckState(Qt.CheckState.Checked)
                        else:
                            item.setCheckState(Qt.CheckState.Unchecked)
                            
                        self.list_categories.addItem(item)
                    self.list_categories.blockSignals(False)

            except Exception as e:
                self.status_bar.showMessage(f"Error reading file structure: {str(e)}", 3000)

        self.z_sum.blockSignals(False)
        self.z_cat.blockSignals(False)
        self.z_val.blockSignals(False)
        self.z_keys.blockSignals(False)

    def ui_add_files(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --": return
        fs, _ = QFileDialog.getOpenFileNames(self, "Files", "", "Data (*.csv *.xlsx)")
        if fs:
            # Kiểm tra folder - chỉ cho phép files từ 1 folder
            folders = set(os.path.dirname(f) for f in fs)
            
            if len(folders) > 1:
                QMessageBox.warning(
                    self,
                    "Cảnh báo",
                    "Bạn chọn files từ nhiều folder khác nhau.\n\n"
                    "Hệ thống chỉ hỗ trợ files từ 1 folder duy nhất.\n\n"
                    "Vui lòng chọn lại files từ cùng 1 folder."
                )
                return
            
            # Kiểm tra folder hiện tại vs folder mới
            existing_files = self.db[u].get("files", [])
            existing_folders = set(os.path.dirname(f) for f in existing_files if f)
            new_folder = folders.pop() if folders else ""
            
            if existing_folders and existing_folders != {new_folder}:
                reply = QMessageBox.question(
                    self,
                    "Thay đổi Folder",
                    f"Folder hiện tại: {list(existing_folders)[0]}\n\n"
                    f"Folder mới: {new_folder}\n\n"
                    "Việc thay đổi folder sẽ xóa danh sách files cũ.\n"
                    "Bạn muốn tiếp tục?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
                )
                
                if reply != QMessageBox.StandardButton.Yes:
                    return
            
            # Cập nhật files
            self.db[u]["files"] = sorted(list(set(fs)))
            self.save_db()
            self.on_unit_changed(u)
            self.status_bar.showMessage(f"✅ {len(self.db[u]['files'])} files added")

    def ui_clear_all(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --": return
        if self.db[u].get("is_keys_locked", False):
            QMessageBox.warning(self, "Locked", "Vui lòng mở khóa (Unlock) Traceability Keys trước khi clear rules.")
            return
            
        self.z_sum.clear()
        self.z_cat.clear()
        self.z_val.clear()
        self.z_keys.clear()
        self.auto_save()
        
    def ui_manual_save(self):
        """Được gọi khi bấm nút Save Rules"""
        # Gọi auto_save để ghi dữ liệu
        self.auto_save()
        
        # Hiển thị phản hồi thị giác: Chớp màu nút sang xanh lá
        original_style = self.btn_save_rules.styleSheet()
        self.btn_save_rules.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.btn_save_rules.setText("✅ Saved Successfully")
        
        # Đổi lại màu cũ sau 1.5 giây
        QTimer.singleShot(1500, lambda: self._reset_save_button(original_style))

    def _reset_save_button(self, original_style):
        if self.btn_save_rules:
            self.btn_save_rules.setStyleSheet(original_style)
            self.btn_save_rules.setText("Save Rules")

    def auto_save(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --": return
        
        # Giữ lại categories configuration nếu có
        old_categories = self.db[u].get("config", {}).get("categories_to_keep", [])
        all_extracted = self.db[u].get("config", {}).get("all_extracted_categories", [])
        
        # Hàm hỗ trợ làm sạch dữ liệu từ QListWidget (loại bỏ chuỗi rỗng)
        def clean_list(qlist):
            return [str(qlist.item(i).text()).strip() for i in range(qlist.count()) if str(qlist.item(i).text()).strip()]
        
        # Chốt chặn 1: Làm sạch dữ liệu trước khi lưu vào JSON
        target_sum_cols = clean_list(self.z_sum)
        traceability_keys = clean_list(self.z_keys)
        
        category_col = str(self.z_cat.item(0).text()).strip() if self.z_cat.count() > 0 else ""
        value_col = str(self.z_val.item(0).text()).strip() if self.z_val.count() > 0 else ""
        
        self.db[u]["config"] = {
            "target_sum_cols": target_sum_cols,
            "category_col": category_col,
            "value_col": value_col,
            "traceability_keys": traceability_keys,
            "categories_to_keep": old_categories,
            "all_extracted_categories": all_extracted
        }
        self.save_db()
        # Vẫn có thể giữ log nhẹ dưới status bar
        self.status_bar.showMessage("Auto-saved", 1000)

    def load_categories_realtime(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --": return
        
        category_col = self.z_cat.item(0).text() if self.z_cat.count() > 0 else ""
        if not category_col:
            QMessageBox.warning(self, "Cảnh báo", "Vui lòng kéo 1 cột vào ô 'Category (Single)' trước khi Load.")
            return
            
        files = self.db[u].get("files", [])
        if not files:
            return

        self.set_ui_running(True)
        self.category_loader_worker = CategoryLoaderWorker(
            unit_name=u,
            files=files,
            category_col=category_col
        )
        self.category_loader_worker.progress_val_signal.connect(self.pbar.setValue)
        self.category_loader_worker.progress_str_signal.connect(self.status_bar.showMessage)
        self.category_loader_worker.finished_signal.connect(self.on_category_load_done)
        self.category_loader_worker.start()

    def on_category_load_done(self, result_msg):
        self.set_ui_running(False)
        u = self.unit_combo.currentText()
        
        if str(result_msg).startswith("SUCCESS|"):
            # result_msg là chuỗi: "SUCCESS|['cat1', 'cat2', ...]"
            # Chúng ta sử dụng eval an toàn để parse list string này
            try:
                import ast
                categories_str = str(result_msg).split("|", 1)[1]
                categories = ast.literal_eval(categories_str)
                
                # CẬP NHẬT: Lưu mảng all_extracted_categories vào config
                if "config" not in self.db[u]:
                    self.db[u]["config"] = {}
                self.db[u]["config"]["all_extracted_categories"] = categories
                
                # Lấy danh sách đã tick từ trước (nếu có)
                previously_kept = self.db[u].get("config", {}).get("categories_to_keep", [])
                
                self.list_categories.blockSignals(True)
                self.list_categories.clear()
                
                for cat in categories:
                    item = QListWidgetItem(cat)
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    
                    # Nếu danh sách previously_kept rỗng (chưa từng chọn), mặc định tick hết
                    # Hoặc nếu category này có trong danh sách previously_kept
                    if not previously_kept or cat in previously_kept:
                        item.setCheckState(Qt.CheckState.Checked)
                    else:
                        item.setCheckState(Qt.CheckState.Unchecked)
                        
                    self.list_categories.addItem(item)
                    
                self.list_categories.blockSignals(False)
                
                # Lưu lại ngay trạng thái hiện tại (categories_to_keep)
                self.on_category_item_changed()
                self.status_bar.showMessage(f"Đã tải và lưu {len(categories)} categories.", 3000)
                
            except Exception as e:
                QMessageBox.critical(self, "Lỗi", f"Lỗi xử lý dữ liệu categories: {e}")
        else:
            QMessageBox.critical(self, "Lỗi", str(result_msg))

    def on_category_item_changed(self):
        """Được gọi khi người dùng tick/bỏ tick một category"""
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --": return
        
        categories_to_keep = []
        for i in range(self.list_categories.count()):
            item = self.list_categories.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                categories_to_keep.append(item.text())
                
        # Lưu vào config
        if "config" not in self.db[u]:
            self.db[u]["config"] = {}
            
        self.db[u]["config"]["categories_to_keep"] = categories_to_keep
        self.save_db()

    def set_ui_running(self, is_running):
        self.btn_run.setEnabled(not is_running)
        self.btn_master.setEnabled(not is_running)
        self.btn_filter.setEnabled(not is_running)
        self.unit_combo.setEnabled(not is_running)
        self.btn_save_rules.setEnabled(not is_running)
        self.splitter.widget(0).setEnabled(not is_running)
        self.splitter.widget(1).setEnabled(not is_running)
        self.splitter.widget(2).setEnabled(not is_running)
        self.pbar.setVisible(is_running)
        if not is_running:
            self.pbar.setValue(0)
            self.status_bar.showMessage("Ready")

    def ui_run_single(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --" or not self.db[u].get("files"): return

        self.set_ui_running(True)
        unit_config = self.db[u]["config"]
        unit_config['unit_name'] = u
        self.worker = ProfilerWorker(self.db[u]["files"], unit_config)
        self.worker.progress_val_signal.connect(self.pbar.setValue)
        self.worker.progress_str_signal.connect(self.status_bar.showMessage)
        self.worker.finished_signal.connect(self.on_profiler_done)
        self.worker.start()

    def ui_run_master(self):
        self.set_ui_running(True)
        self.worker = ProfilerWorker([], {})
        self.worker.is_master_report = True
        self.worker.db = self.db
        self.worker.progress_val_signal.connect(self.pbar.setValue)
        self.worker.progress_str_signal.connect(self.status_bar.showMessage)
        self.worker.finished_signal.connect(self.on_profiler_done)
        self.worker.start()

    def on_profiler_done(self, m):
        self.set_ui_running(False)
        QMessageBox.information(self, "Done", str(m))
        
    def ui_run_filter(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --" or not self.db[u].get("files"): return
        
        if self.list_categories.count() == 0:
            QMessageBox.warning(self, "Thiếu dữ liệu", "Vui lòng bấm 'Load Categories' trước khi chạy.")
            return
            
        # Lấy danh sách category mà user đã tick
        categories_to_keep = []
        for i in range(self.list_categories.count()):
            item = self.list_categories.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                categories_to_keep.append(item.text())
                
        if not categories_to_keep:
            QMessageBox.warning(self, "Cảnh báo", "Bạn chưa chọn Category nào để giữ lại. Output sẽ rỗng!")
            return

        self.set_ui_running(True)
        self.db[u]["is_keys_locked"] = True # Tự động lock keys khi chạy filter
        self.update_lock_ui(True)
        
        # Đảm bảo lưu categories_to_keep trước khi chạy
        self.db[u]["config"]["categories_to_keep"] = categories_to_keep
        self.save_db()

        self.consolidator_worker = ConsolidatorWorker(
            unit_name=u,
            files=self.db[u]["files"],
            config=self.db[u]["config"],
            categories_to_keep=categories_to_keep
        )
        self.consolidator_worker.progress_val_signal.connect(self.pbar.setValue)
        self.consolidator_worker.progress_str_signal.connect(self.status_bar.showMessage)
        self.consolidator_worker.finished_signal.connect(self.on_filter_done)
        self.consolidator_worker.start()

    def on_filter_done(self, result_msg):
        self.set_ui_running(False)
        if str(result_msg).startswith("SUCCESS|"):
            out_dir = str(result_msg).split("|")[1]
            
            # --- CẬP NHẬT THÔNG BÁO CHI TIẾT ---
            msg = (
                f"Lọc và Gom dữ liệu thành công!\n\n"
                f"Kết quả đã được lưu tại:\n{out_dir}\n\n"
                f"Các file đã tạo:\n"
                f"1. Báo cáo Đối chiếu (Comparison Report)\n"
                f"2. Bảng Ánh xạ & Kiểm toán (Mapping & Audit Log)\n"
                f"3. Cơ sở dữ liệu CSV tổng (3_DataEngine)\n"
                f"4. Các file Excel chia nhỏ (4_Excel_Exports)"
            )
            QMessageBox.information(self, "Hoàn tất", msg)
        else:
            QMessageBox.critical(self, "Lỗi", str(result_msg))

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())