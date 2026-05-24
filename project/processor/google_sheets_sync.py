from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict

import gspread
import pandas as pd

from config import GoogleSheetConfig


@dataclass
class GoogleSheetSyncResult:
    updated_tabs: Dict[str, str]


class GoogleSheetSyncService:
    def __init__(self, config: GoogleSheetConfig, logger):
        self.config = config
        self.logger = logger

    def run(self, dataframes: Dict[str, pd.DataFrame]) -> GoogleSheetSyncResult:
        if not self.config.enabled:
            self.logger.info("Google Sheet sync disabled. Skipping.")
            return GoogleSheetSyncResult(updated_tabs={})

        spreadsheet_id = self.config.resolved_spreadsheet_id()
        if not spreadsheet_id:
            raise RuntimeError("Google Sheet spreadsheet id is missing. Set GSHEET_SPREADSHEET_URL or GSHEET_SPREADSHEET_ID.")

        cred_path = self._resolve_credentials_path()
        self.logger.info("Using Google credentials file: %s", cred_path)
        client = gspread.service_account(filename=cred_path)
        spreadsheet = client.open_by_key(spreadsheet_id)
        updated: Dict[str, str] = {}

        for dataset, tab_name in self.config.tab_mapping.items():
            df = dataframes.get(dataset)
            if df is None:
                self.logger.warning("Dataset '%s' not found for Google Sheet sync.", dataset)
                continue
            self._write_tab(spreadsheet, tab_name, df)
            updated[dataset] = tab_name
            self.logger.info("Google Sheet updated: %s -> %s (%s rows)", dataset, tab_name, len(df))

        return GoogleSheetSyncResult(updated_tabs=updated)

    def _write_tab(self, spreadsheet, tab_name: str, df: pd.DataFrame) -> None:
        worksheet = spreadsheet.worksheet(tab_name)
        safe_df = df.copy()
        safe_df = safe_df.replace([float("inf"), float("-inf")], pd.NA)
        safe_df = safe_df.where(pd.notna(safe_df), "")
        payload = [safe_df.columns.astype(str).tolist()] + safe_df.values.tolist()
        payload = [[self._sanitize_cell(v) for v in row] for row in payload]

        if self.config.overwrite:
            frozen_rows = int(getattr(worksheet, "frozen_row_count", 0) or 0)
            frozen_cols = int(getattr(worksheet, "frozen_col_count", 0) or 0)
            row_count = max(len(payload), frozen_rows + 1, 1)
            col_count = max(len(payload[0]) if payload else 1, frozen_cols + 1, 1)
            worksheet.resize(rows=row_count, cols=col_count)
            worksheet.clear()
            worksheet.update(range_name="A1", values=payload)
            return

        # append mode (not used for current requirement, but available)
        if len(payload) <= 1:
            return
        worksheet.append_rows(payload[1:], value_input_option="USER_ENTERED")

    @staticmethod
    def _sanitize_cell(value):
        if value is None:
            return ""
        if isinstance(value, float):
            if not math.isfinite(value):
                return ""
            return value
        if pd.isna(value):
            return ""
        return str(value)

    def _resolve_credentials_path(self) -> str:
        configured = self.config.credentials_file
        from pathlib import Path

        candidate = Path(configured)
        if candidate.exists():
            return str(candidate)

        # Fallback to repo root path used by your old scripts.
        project_dir = Path(__file__).resolve().parents[1]
        legacy = project_dir.parent / "credentials.json"
        if legacy.exists():
            return str(legacy)

        raise FileNotFoundError(
            f"Google credentials file not found. Checked: {candidate} and {legacy}. "
            "Set GSHEET_CREDENTIALS_FILE in .env."
        )

