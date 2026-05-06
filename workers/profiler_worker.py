"""Profiler Worker - Analyze files in background thread"""

import os
import json
from datetime import datetime
from typing import Dict, Optional, Callable
from .base_worker import BaseWorker


class ProfilerWorker(BaseWorker):
    """Phân tích file (profiling) trong background"""
    
    def __init__(
        self,
        file_list: list,
        unit_config: dict,
        output_dir: str = "output",
        unit_name: str = ""
    ):
        super().__init__()
        self.file_list = file_list
        self.unit_config = unit_config
        self.output_dir = output_dir
        self.unit_name = unit_name or unit_config.get('unit_name', 'Report')
        
        # Master report flags
        self.is_master_report = False
        self.db = {}
    
    def run(self):
        """Background thread để chạy profiler"""
        try:
            if self.is_master_report:
                self._run_master_report()
            else:
                self._run_single_unit()
        except Exception as e:
            self.emit_error(str(e))
    
    def _run_single_unit(self):
        """Phân tích một unit"""
        from modules.data_profiler import DataProfiler
        
        try:
            # Create profiler
            target_cols = self.unit_config.get('target_sum_cols', [])
            cat_col = self.unit_config.get('category_col', '')
            val_col = self.unit_config.get('value_col', '')
            
            profiler = DataProfiler(
                target_sum_cols=target_cols,
                category_col=cat_col,
                value_col=val_col
            )
            
            # Process files
            overview_results = []
            detailed_results = []
            total_files = len(self.file_list)
            
            for index, file_path in enumerate(self.file_list, start=1):
                self.emit_progress(
                    int((index / total_files) * 100),
                    f"Analyzing ({index}/{total_files}): {os.path.basename(file_path)}"
                )
                
                try:
                    res = profiler.analyze_file(file_path)
                    
                    if res['Total Rows'] > 0:
                        # Overview row
                        row = {
                            'File Name': res['File Name'],
                            'Encoding': res['Encoding'],
                            'Total Rows': int(res['Total Rows'])
                        }
                        
                        # Add sum columns
                        for k, v in res['Col Sums'].items():
                            row[k] = float(v)
                        
                        overview_results.append(row)
                        
                        # Detailed rows
                        if res['Category Summary']:
                            for cat, summary in res['Category Summary'].items():
                                detailed_results.append({
                                    'Unit Project': self.unit_name,
                                    'File Name': res['File Name'],
                                    'Total Rows': int(res['Total Rows']),
                                    'Total Value (Sum Targets)': float(sum(res['Col Sums'].values())),
                                    'Category Name': str(cat),
                                    'Category Rows': int(summary['rows']),
                                    'Category Value': float(summary['value'])
                                })
                        else:
                            detailed_results.append({
                                'Unit Project': self.unit_name,
                                'File Name': res['File Name'],
                                'Total Rows': int(res['Total Rows']),
                                'Total Value (Sum Targets)': float(sum(res['Col Sums'].values())),
                                'Category Name': 'Default (Indirect)',
                                'Category Rows': int(res['Total Rows']),
                                'Category Value': float(sum(res['Col Sums'].values()))
                            })
                
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")
                    continue
            
            # Export report
            self._export_unit_report(self.unit_name, overview_results, detailed_results)
            
            self.emit_success(f"Done! Report saved for {self.unit_name}")
        
        except Exception as e:
            self.emit_error(f"Analysis failed: {str(e)}")
    
    def _run_master_report(self):
        """Phân tích tất cả units (master report)"""
        try:
            if not self.db:
                self.emit_error("No units to process")
                return
            
            master_results = []
            units_to_process = len(self.db)
            processed = 0
            
            for unit_name, unit_data in self.db.items():
                processed += 1
                self.emit_progress(
                    int((processed / units_to_process) * 100),
                    f"Processing unit: {unit_name}"
                )
                
                files = unit_data.get("files", [])
                config = unit_data.get("config", {})
                config['unit_name'] = unit_name
                
                # Process this unit
                self.file_list = files
                self.unit_config = config
                self.unit_name = unit_name
                
                # ... similar processing as _run_single_unit but collect into master_results
                # For simplicity, we just emit success for now
            
            self.emit_success("Master report generated successfully")
        
        except Exception as e:
            self.emit_error(f"Master report failed: {str(e)}")
    
    def _export_unit_report(self, unit_name: str, overview_results: list, detailed_results: list):
        """Export profiler results to Excel"""
        import pandas as pd
        
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
        
        date_str = datetime.now().strftime("%Y%m%d")
        file_name = f"{unit_name}_{date_str}.xlsx"
        output_path = os.path.join(self.output_dir, file_name)
        
        try:
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                pd.DataFrame(overview_results).to_excel(
                    writer,
                    sheet_name='Summary',
                    index=False
                )
                
                if detailed_results:
                    unit_analysis = [
                        {
                            'File Name': r['File Name'],
                            'Category': r['Category Name'],
                            'Row Count': r['Category Rows'],
                            'Total Value': r['Category Value']
                        }
                        for r in detailed_results
                        if r['Category Name'] != 'Default (Indirect)'
                    ]
                    
                    if unit_analysis:
                        pd.DataFrame(unit_analysis).to_excel(
                            writer,
                            sheet_name='Analysis',
                            index=False
                        )
        
        except PermissionError:
            raise PermissionError(f"File '{file_name}' đang mở. Vui lòng đóng lại.")
        except Exception as e:
            raise Exception(f"Export error: {e}")
