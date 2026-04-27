import sys
import os
import json
import pandas as pd
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QListWidget, QLabel, QFileDialog, QMessageBox,
                             QGroupBox, QComboBox, QInputDialog,
                             QSplitter, QAbstractItemView, QProgressBar, QStatusBar)
from PyQt6.QtCore import QThread, pyqtSignal, Qt

# Đảm bảo modules/data_profiler.py tồn tại trong project
from modules.data_profiler import DataProfiler


class ProfilerWorker(QThread):
    progress_val_signal = pyqtSignal(int)
    progress_str_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)

    def __init__(self, file_list, unit_config, output_dir="output"):
        super().__init__()
        self.file_list = file_list
        self.unit_config = unit_config
        self.output_dir = output_dir

    def run(self):
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

        overview_results, detailed_results = [], []
        total_files = len(self.file_list)

        target_cols = self.unit_config.get('target_sum_cols', [])
        cat_col = self.unit_config.get('category_col', '')
        val_col = self.unit_config.get('value_col', '')

        for index, file_path in enumerate(self.file_list, start=1):
            self.progress_val_signal.emit(int((index / total_files) * 100))
            self.progress_str_signal.emit(f"Processing ({index}/{total_files}): {os.path.basename(file_path)}")

            profiler = DataProfiler(target_sum_cols=target_cols, category_col=cat_col, value_col=val_col)
            try:
                res = profiler.analyze_file(file_path)
                if res['Total Rows'] > 0:
                    row = {'File Name': res['File Name'], 'Encoding': res['Encoding'], 'Total Rows': res['Total Rows']}
                    row.update(res['Col Sums'])
                    overview_results.append(row)
                    for cat, val in res['Category Summary'].items():
                        detailed_results.append({'File Name': res['File Name'], 'Category': cat, 'Total Value': val})
            except (FileNotFoundError, PermissionError, ValueError) as e:
                # Thay vì Exception chung, ta bắt các lỗi file/dữ liệu cụ thể
                print(f"File error at {file_path}: {e}")
                continue
            except Exception as e:
                # Chỉ dùng Exception ở đây để tránh crash app hoàn toàn, nhưng in ra để debug
                print(f"Unexpected error: {e}")
                continue

        unit_name = self.unit_config.get('unit_name', 'Report')
        date_str = datetime.now().strftime("%Y%m%d")
        file_name = f"{unit_name}_{date_str}.xlsx"
        output_path = os.path.join(self.output_dir, file_name)

        try:
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                pd.DataFrame(overview_results).to_excel(writer, sheet_name='Summary', index=False)
                if detailed_results:
                    pd.DataFrame(detailed_results).to_excel(writer, sheet_name='Analysis', index=False)
            self.finished_signal.emit(f"Done! Report saved as: {file_name}")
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

        # KHAI BÁO BIẾN UI
        self.unit_combo = None
        self.file_list = None
        self.list_src = None
        self.z_sum = None
        self.z_cat = None
        self.z_val = None
        self.btn_run = None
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
                    # Bắt chính xác lỗi JSON hỏng
                    return {}
        return {}

    def save_db(self):
        with open(self.MASTER_DB, 'w', encoding='utf-8') as f:
            json.dump(self.db, f, ensure_ascii=False, indent=4)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # 1. TOP BAR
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

        # 2. BODY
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

        # 3. ACTION
        self.btn_run = QPushButton("EXECUTE PROCESS")
        self.btn_run.setFixedHeight(50)
        f = self.btn_run.font()
        f.setBold(True)
        self.btn_run.setFont(f)
        self.btn_run.clicked.connect(self.ui_run)
        layout.addWidget(self.btn_run)

        self.pbar = QProgressBar()
        self.pbar.setFixedHeight(12)
        self.pbar.setTextVisible(False)
        self.pbar.setVisible(False)
        layout.addWidget(self.pbar)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

    def create_z(self, m):
        z = QListWidget()
        z.setAcceptDrops(True)
        z.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        z.setFixedHeight(150 if m else 45)
        # noinspection PyUnresolvedReferences
        z.model().rowsInserted.connect(self.auto_save)
        # noinspection PyUnresolvedReferences
        z.model().rowsRemoved.connect(self.auto_save)
        z.itemDoubleClicked.connect(lambda item: z.takeItem(z.row(item)))
        if not m:
            # noinspection PyUnresolvedReferences
            z.model().rowsInserted.connect(lambda: self.limit_z(z))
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
        self.z_sum.blockSignals(True)
        self.z_cat.blockSignals(True)
        self.z_val.blockSignals(True)

        self.file_list.clear()
        self.list_src.clear()
        self.z_sum.clear()
        self.z_cat.clear()
        self.z_val.clear()

        if u == "-- Select Unit --":
            self.z_sum.blockSignals(False)
            self.z_cat.blockSignals(False)
            self.z_val.blockSignals(False)
            return

        d = self.db.get(u, {})
        self.file_list.addItems(d.get("files", []))
        if d.get("files"):
            try:
                f = d["files"][0]
                if f.lower().endswith('.csv'):
                    # noinspection PyArgumentList
                    df = pd.read_csv(filepath_or_buffer=f, nrows=0, engine='python')
                else:
                    # noinspection PyArgumentList
                    df = pd.read_excel(io=f, nrows=0)
                # noinspection PyUnresolvedReferences
                cols = df.columns.tolist()
                self.list_src.addItems(cols)
                c = d.get("config", {})
                self.z_sum.addItems(c.get("target_sum_cols", []))
                if c.get("category_col"):
                    self.z_cat.addItem(c["category_col"])
                if c.get("value_col"):
                    self.z_val.addItem(c["value_col"])
            except (IOError, pd.errors.ParserError):
                # Thay vì Exception, bắt lỗi đọc file cụ thể
                self.status_bar.showMessage("Error: Không thể đọc cấu trúc file.", 3000)

        self.z_sum.blockSignals(False)
        self.z_cat.blockSignals(False)
        self.z_val.blockSignals(False)

    def ui_add_files(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --":
            return
        fs, _ = QFileDialog.getOpenFileNames(self, "Files", "", "Data (*.csv *.xlsx)")
        if fs:
            self.db[u]["files"] = list(dict.fromkeys(self.db[u]["files"] + fs))
            self.save_db()
            self.on_unit_changed(u)

    def ui_clear_all(self):
        self.z_sum.clear()
        self.z_cat.clear()
        self.z_val.clear()
        self.auto_save()

    def auto_save(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --":
            return
        self.db[u]["config"] = {
            "target_sum_cols": [self.z_sum.item(i).text() for i in range(self.z_sum.count())],
            "category_col": self.z_cat.item(0).text() if self.z_cat.count() > 0 else "",
            "value_col": self.z_val.item(0).text() if self.z_val.count() > 0 else ""
        }
        self.save_db()
        self.status_bar.showMessage("Configuration Saved", 1500)

    def ui_run(self):
        u = self.unit_combo.currentText()
        if u == "-- Select Unit --" or not self.db[u].get("files"):
            return

        self.btn_run.setEnabled(False)
        self.pbar.setValue(0)
        self.pbar.setVisible(True)

        unit_config = self.db[u]["config"]
        unit_config['unit_name'] = u

        self.worker = ProfilerWorker(self.db[u]["files"], unit_config)
        self.worker.progress_val_signal.connect(self.pbar.setValue)
        self.worker.progress_str_signal.connect(self.status_bar.showMessage)
        self.worker.finished_signal.connect(self.on_done)
        self.worker.start()

    def on_done(self, m):
        self.btn_run.setEnabled(True)
        self.pbar.setVisible(False)
        QMessageBox.information(self, "Done", m)
        self.status_bar.showMessage("Ready")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())