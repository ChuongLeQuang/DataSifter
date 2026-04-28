import sys
import os
import json
import hashlib
import pandas as pd
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QListWidget, QLabel, QFileDialog, QMessageBox,
                             QGroupBox, QComboBox, QInputDialog,
                             QSplitter, QAbstractItemView, QProgressBar, QStatusBar, QLineEdit)
from PyQt6.QtCore import QThread, pyqtSignal, Qt

from modules.data_profiler import DataProfiler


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


class ProfilerWorker(QThread):
    progress_val_signal = pyqtSignal(int)
    progress_str_signal = pyqtSignal(str)
    # Khai báo không type hint để loci bỏ Canh báo sai của PyCharm
    finished_signal = pyqtSignal(object)

    def __init__(self, file_list, unit_config, output_dir="output"):
        super().__init__()
        self.file_list = file_list
        self.unit_config = unit_config
        self.output_dir = output_dir
        self.is_master_report = False
        self.db = {}

    def run(self):
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
        
        cache_dir = os.path.join(self.output_dir, ".cache")
        if not os.path.exists(cache_dir):
            os.makedirs(cache_dir)

        if getattr(self, "is_master_report", False):
            self.run_master_report(cache_dir)
        else:
            self.run_single_unit(cache_dir) #type: ignore

    def process_unit(self, unit_name, files, config):
        overview_results, detailed_results = [], []
        target_cols = config.get('target_sum_cols', [])
        cat_col = config.get('category_col', '')
        val_col = config.get('value_col', '')

        profiler = DataProfiler(target_sum_cols=target_cols, category_col=cat_col, value_col=val_col)
        total_files = len(files)

        for index, file_path in enumerate(files, start=1):
            if not self.is_master_report:
                self.progress_val_signal.emit(int((index / total_files) * 100))
                self.progress_str_signal.emit(f"Processing ({index}/{total_files}): {os.path.basename(file_path)}")
            
            try:
                res = profiler.analyze_file(file_path)
                if res['Total Rows'] > 0:
                    # Chuyển đổi Total Rows Thanh int churn để có thể serialize sang JSON
                    row = {'File Name': res['File Name'], 'Encoding': res['Encoding'], 'Total Rows': int(res['Total Rows'])}
                    
                    # Chuyển đổi các giá trị sum Thanh float churn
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
                    unit_analysis = [{'File Name': r['File Name'], 'Category': r['Category Name'], 'Total Value': r['Category Value']} for r in detailed_results if r['Category Name'] != 'Default (Indirect)']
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
        self.setMinimumSize(1100, 750)

        self.unit_combo = None
        self.file_list = None
        self.search_box = None
        self.list_src = None
        self.all_columns = []
        self.z_sum = None
        self.z_cat = None
        self.z_val = None
        self.btn_run = None
        self.btn_master = None
        self.pbar = None
        self.status_bar = None
        self.splitter = None
        self.worker = None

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

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Unit Project:</b>"))
        self.unit_combo = QComboBox()
        self.unit_combo.setMinimumWidth(250)
        self.unit_combo.currentTextChanged.connect(self.on_unit_changed)
        top.addWidget(self.unit_combo)

        btn_new = QPushButton("+ New")
        btn_new.clicked.connect(self.ui_new_unit)
        top.addWidget(btn_new)

        btn_del = QPushButton("Delete")
        btn_del.clicked.connect(self.ui_del_unit)
        top.addWidget(btn_del)
        top.addStretch()
        layout.addLayout(top)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        left_box = QGroupBox("1. Unit Files")
        left_l = QVBoxLayout(left_box)
        self.file_list = QListWidget()
        left_l.addWidget(self.file_list)
        btn_add = QPushButton("Add Files")
        btn_add.clicked.connect(self.ui_add_files)
        left_l.addWidget(btn_add)

        right_box = QGroupBox("2. Rules (Drag to Add | Double-Click to Remove)")
        right_l = QVBoxLayout(right_box)
        dnd_l = QHBoxLayout()

        v_src = QVBoxLayout()
        v_src.addWidget(QLabel("Available Columns:"))
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search columns...")
        self.search_box.textChanged.connect(self.filter_columns)
        v_src.addWidget(self.search_box)
        self.list_src = QListWidget()
        self.list_src.setDragEnabled(True)
        self.list_src.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        v_src.addWidget(self.list_src)
        dnd_l.addLayout(v_src)

        v_zones = QVBoxLayout()
        v_zones.addWidget(QLabel("<b>Sum Targets (Multi):</b>"))
        self.z_sum = self.create_z(True)
        v_zones.addWidget(self.z_sum)

        h_gz = QHBoxLayout()
        v_c = QVBoxLayout()
        v_c.addWidget(QLabel("Category (Single):"))
        self.z_cat = self.create_z(False)
        v_c.addWidget(self.z_cat)
        h_gz.addLayout(v_c)

        v_v = QVBoxLayout()
        v_v.addWidget(QLabel("Value (Single):"))
        self.z_val = self.create_z(False)
        v_v.addWidget(self.z_val)
        h_gz.addLayout(v_v)

        v_zones.addLayout(h_gz)
        btn_clear = QPushButton("Clear All Rules")
        btn_clear.clicked.connect(self.ui_clear_all)
        v_zones.addWidget(btn_clear)

        right_l.addLayout(dnd_l)
        right_l.addLayout(v_zones)
        self.splitter.addWidget(left_box)
        self.splitter.addWidget(right_box)
        self.splitter.setStretchFactor(1, 2)
        layout.addWidget(self.splitter)

        action_layout = QHBoxLayout()
        self.btn_run = QPushButton("EXECUTE SINGLE UNIT")
        self.btn_run.setFixedHeight(50)
        action_layout.addWidget(self.btn_run)

        self.btn_master = QPushButton("GENERATE MASTER REPORT")
        self.btn_master.setFixedHeight(50)
        f = self.btn_master.font()
        f.setBold(True)
        self.btn_master.setFont(f)
        action_layout.addWidget(self.btn_master)
        
        self.btn_run.clicked.connect(self.ui_run_single)
        self.btn_master.clicked.connect(self.ui_run_master)
        layout.addLayout(action_layout)

        self.pbar = QProgressBar()
        self.pbar.setFixedHeight(12)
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
        z.setFixedHeight(150 if m else 45)
        # Bỏ qua Canh báo type hint của IDE cho việc truy cập thuộc tính model
        model = z.model()
        if hasattr(model, 'rowsInserted'):
            # noinspection PyUnresolvedReferences
            model.rowsInserted.connect(self.auto_save)
        if hasattr(model, 'rowsRemoved'):
            # noinspection PyUnresolvedReferences
            model.rowsRemoved.connect(self.auto_save)
        
        z.itemDoubleClicked.connect(lambda item: z.takeItem(z.row(item)))
        if not m and hasattr(model, 'rowsInserted'):
            # noinspection PyUnresolvedReferences
            model.rowsInserted.connect(lambda: self.limit_z(z))
        return z

    @staticmethod
    def limit_z(z):
        if z.count() > 1:
            z.takeItem(0)

    def refresh_units(self):
        self.unit_combo.blockSignals(True)
        self.unit_combo.clear()
        self.unit_combo.addItems(["-- Select Unit --"] + sorted(list(self.db.keys())))
        self.unit_combo.blockSignals(False)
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

    def on_unit_changed(self, u):
        is_unit_selected = (u != "-- Select Unit --")
        self.btn_run.setEnabled(is_unit_selected)
        
        self.z_sum.blockSignals(True)
        self.z_cat.blockSignals(True)
        self.z_val.blockSignals(True)

        self.file_list.clear()
        self.list_src.clear()
        self.search_box.clear()
        self.all_columns = []
        self.z_sum.clear()
        self.z_cat.clear()
        self.z_val.clear()

        if not is_unit_selected:
            self.z_sum.blockSignals(False)
            self.z_cat.blockSignals(False)
            self.z_val.blockSignals(False)
            return

        d = self.db.get(u, {})
        self.file_list.addItems(d.get("files", []))
        if d.get("files"):
            try:
                f = d["files"][0]
                
                # Sử dụng pd.read_csv / pd.read_excel một cache string minh không có filepath_or_buffer/io keyword args
                if f.lower().endswith('.csv'):
                    # noinspection PyArgumentList
                    df = pd.read_csv(f, nrows=0, engine='python')
                else:
                    # noinspection PyArgumentList
                    df = pd.read_excel(f, nrows=0)
                
                # Tránh lỗi type hint của IDE cho thuộc tính columns
                if hasattr(df, 'columns'):
                    cols = df.columns.tolist()
                    self.all_columns = cols
                    self.list_src.addItems(self.all_columns)
                
                c = d.get("config", {})
                self.z_sum.addItems(c.get("target_sum_cols", []))
                if c.get("category_col"): self.z_cat.addItem(c["category_col"])
                if c.get("value_col"): self.z_val.addItem(c["value_col"])
            except (IOError, pd.errors.ParserError, ValueError):
                self.status_bar.showMessage("Error: Cannot read file structure.", 3000)

        self.z_sum.blockSignals(False)
        self.z_cat.blockSignals(False)
        self.z_val.blockSignals(False)

    def ui_add_files(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --": return
        fs, _ = QFileDialog.getOpenFileNames(self, "Files", "", "Data (*.csv *.xlsx)")
        if fs:
            self.db[u]["files"] = sorted(list(set(self.db[u].get("files", []) + fs)))
            self.save_db()
            self.on_unit_changed(u)

    def ui_clear_all(self):
        self.z_sum.clear()
        self.z_cat.clear()
        self.z_val.clear()
        self.auto_save()

    def auto_save(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --": return
        self.db[u]["config"] = {
            "target_sum_cols": [self.z_sum.item(i).text() for i in range(self.z_sum.count())],
            "category_col": self.z_cat.item(0).text() if self.z_cat.count() > 0 else "",
            "value_col": self.z_val.item(0).text() if self.z_val.count() > 0 else ""
        }
        self.save_db()
        self.status_bar.showMessage("Configuration Saved", 1500)

    def set_ui_running(self, is_running):
        self.btn_run.setEnabled(not is_running)
        self.btn_master.setEnabled(not is_running)
        self.unit_combo.setEnabled(not is_running)
        self.pbar.setVisible(is_running)
        if not is_running:
            self.pbar.setValue(0)
            self.status_bar.showMessage("Ready")

    def ui_run_single(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --" or not self.db[u].get("files"):
            return

        self.set_ui_running(True)
        unit_config = self.db[u]["config"]
        unit_config['unit_name'] = u
        self.worker = ProfilerWorker(self.db[u]["files"], unit_config)
        self.worker.progress_val_signal.connect(self.pbar.setValue)
        self.worker.progress_str_signal.connect(self.status_bar.showMessage)
        self.worker.finished_signal.connect(self.on_done)
        self.worker.start()

    def ui_run_master(self):
        self.set_ui_running(True)
        self.worker = ProfilerWorker([], {})
        self.worker.is_master_report = True
        self.worker.db = self.db
        self.worker.progress_val_signal.connect(self.pbar.setValue)
        self.worker.progress_str_signal.connect(self.status_bar.showMessage)
        self.worker.finished_signal.connect(self.on_done)
        self.worker.start()

    def on_done(self, m):
        self.set_ui_running(False)
        QMessageBox.information(self, "Done", str(m))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())