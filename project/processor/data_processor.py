from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import pandas as pd

from config import ProcessConfig


@dataclass
class ProcessResult:
    cleaned_files: Dict[str, Path]
    dataframes: Dict[str, pd.DataFrame]
    metrics: Dict[str, float]


class DataProcessor:
    def __init__(self, config: ProcessConfig, output_dir: Path, logger):
        self.config = config
        self.output_dir = output_dir
        self.logger = logger

    def run(self, raw_files: Dict[str, Path]) -> ProcessResult:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        cleaned_files: Dict[str, Path] = {}
        dataframes: Dict[str, pd.DataFrame] = {}

        for dataset, csv_path in raw_files.items():
            df = pd.read_csv(csv_path)
            df = self._clean_base(df, dataset)
            clean_path = self.output_dir / f"CLEAN_{dataset.title()}.csv"
            df.to_csv(clean_path, index=False, encoding="utf-8-sig")
            cleaned_files[dataset] = clean_path
            dataframes[dataset] = df
            self.logger.info("Processed %s: %s rows", dataset, len(df))

        metrics = self._calculate_metrics(dataframes)
        self.logger.info("Key metrics computed: %s", metrics)
        return ProcessResult(cleaned_files=cleaned_files, dataframes=dataframes, metrics=metrics)

    def _clean_base(self, df: pd.DataFrame, dataset: str) -> pd.DataFrame:
        if df.empty:
            return df
        df.columns = [str(c).strip() for c in df.columns]
        df = df.dropna(how="all")
        df = df.replace({"": pd.NA, "NA": pd.NA, "N/A": pd.NA})

        date_candidates = self.config.date_column_candidates.get(dataset, [])
        for col in date_candidates:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")
                break

        if "Client Name" in df.columns:
            df = df[df["Client Name"].notna()]

        if dataset == "leads":
            df["is_converted"] = self._binary_flag(df, ["Status", "Lead Status"], {"converted", "won", "deal done"})
        if dataset == "deals":
            df["is_successful_deal"] = self._binary_flag(df, ["Status", "Deal Status"], {"booked", "won", "closed"})
        if dataset == "inventory":
            if "Available" in df.columns:
                df["is_available"] = self._binary_flag(df, ["Available"], {"yes", "y", "1", "true"})

        return df.fillna("")

    @staticmethod
    def _binary_flag(df: pd.DataFrame, columns: list[str], positive_terms: set[str]) -> pd.Series:
        for col in columns:
            if col in df.columns:
                return df[col].astype(str).str.lower().str.strip().isin(positive_terms).astype(int)
        return pd.Series([0] * len(df), index=df.index)

    def _calculate_metrics(self, dfs: Dict[str, pd.DataFrame]) -> Dict[str, float]:
        leads_df = dfs.get("leads", pd.DataFrame())
        deals_df = dfs.get("deals", pd.DataFrame())
        inventory_df = dfs.get("inventory", pd.DataFrame())

        leads_total = float(len(leads_df))
        deals_total = float(len(deals_df))
        inventory_total = float(len(inventory_df))

        converted = float(leads_df.get("is_converted", pd.Series(dtype=float)).sum())
        successful_deals = float(deals_df.get("is_successful_deal", pd.Series(dtype=float)).sum())
        rv = max(successful_deals, 0.0)
        ut = max(converted - rv, 0.0)

        conversion_rate = round((converted / leads_total) * 100, 2) if leads_total else 0.0
        deal_to_lead_rate = round((deals_total / leads_total) * 100, 2) if leads_total else 0.0

        return {
            "leads_total": leads_total,
            "deals_total": deals_total,
            "inventory_total": inventory_total,
            "converted_leads": converted,
            "successful_deals": successful_deals,
            "ut_count": ut,
            "rv_count": rv,
            "conversion_rate_pct": conversion_rate,
            "deal_to_lead_rate_pct": deal_to_lead_rate,
        }

