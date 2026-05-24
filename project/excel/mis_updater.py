from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict

from openpyxl import load_workbook

from config import ExcelConfig


@dataclass
class ExcelResult:
    output_file: Path


class MISExcelUpdater:
    def __init__(self, config: ExcelConfig, output_dir: Path, logger):
        self.config = config
        self.output_dir = output_dir
        self.logger = logger

    def run(self, cleaned_files: Dict[str, Path], metrics: Dict[str, float]) -> ExcelResult:
        template_path = Path(self.config.template_path)
        if not template_path.exists():
            raise FileNotFoundError(f"MIS template not found: {template_path}")

        self.output_dir.mkdir(parents=True, exist_ok=True)
        wb = load_workbook(template_path)
        self._write_dataset_sheets(wb, cleaned_files)
        self._write_summary_metrics(wb, metrics)

        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        out_file = self.output_dir / f"{self.config.output_name_prefix}_{stamp}.xlsx"
        wb.save(out_file)
        self.logger.info("MIS workbook written: %s", out_file)
        return ExcelResult(output_file=out_file)

    def _write_dataset_sheets(self, workbook, cleaned_files: Dict[str, Path]) -> None:
        for dataset, path in cleaned_files.items():
            sheet_name = self.config.sheet_mapping.get(dataset)
            if not sheet_name or sheet_name not in workbook.sheetnames:
                self.logger.warning("Sheet mapping missing for dataset '%s'.", dataset)
                continue

            ws = workbook[sheet_name]
            self.logger.info("Updating sheet %s from %s", sheet_name, path)

            import pandas as pd

            df = pd.read_csv(path)
            header_row = self.config.start_row - 1

            # Keep styles/formulas outside target data region, rewrite only values.
            for col_idx, column_name in enumerate(df.columns, start=1):
                ws.cell(row=header_row, column=col_idx, value=column_name)

            # Clear old values while preserving formatting/formulas in untouched columns.
            max_clear_row = max(ws.max_row, self.config.start_row + len(df) + 100)
            for r in range(self.config.start_row, max_clear_row + 1):
                for c in range(1, len(df.columns) + 1):
                    ws.cell(row=r, column=c, value=None)

            for row_index, row_values in enumerate(df.itertuples(index=False), start=self.config.start_row):
                for col_index, value in enumerate(row_values, start=1):
                    ws.cell(row=row_index, column=col_index, value=value)

    def _write_summary_metrics(self, workbook, metrics: Dict[str, float]) -> None:
        summary_sheet = self.config.sheet_mapping.get("summary")
        if not summary_sheet or summary_sheet not in workbook.sheetnames:
            self.logger.warning("Summary sheet not found. Skipping summary metric update.")
            return
        ws = workbook[summary_sheet]

        key_cell_mapping = {
            "B2": "leads_total",
            "B3": "deals_total",
            "B4": "inventory_total",
            "B5": "converted_leads",
            "B6": "successful_deals",
            "B7": "ut_count",
            "B8": "rv_count",
            "B9": "conversion_rate_pct",
            "B10": "deal_to_lead_rate_pct",
        }
        for cell, key in key_cell_mapping.items():
            ws[cell] = metrics.get(key, 0)

