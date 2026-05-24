from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import requests

from config import (
    AppConfig,
    DASHBOARD_DIR,
    LOG_DIR,
    OUTPUT_DIR,
    PROCESSED_DIR,
    RAW_DIR,
    SCRAPE_DATASETS,
    STATE_DIR,
)
from dashboard.dashboard_builder import DashboardBuilder
from dashboard.screenshot import DashboardScreenshotService
from excel.mis_updater import MISExcelUpdater
from processor.data_processor import DataProcessor
from processor.google_sheets_sync import GoogleSheetSyncService
from scraper.crm_scraper import CRMScraper
from utils.io import ensure_dirs
from utils.logger import setup_logger
from whatsapp.sender import WhatsAppSender


@dataclass
class PipelineArtifacts:
    excel_file: Optional[Path]
    cleaned_csvs: Dict[str, Path]
    dashboard_html: Path
    dashboard_png: Path
    metrics_json: Path


class MISPipeline:
    def __init__(self, config: AppConfig):
        self.config = config
        self.run_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{config.run_tag}"
        ensure_dirs([RAW_DIR, PROCESSED_DIR, OUTPUT_DIR, DASHBOARD_DIR, STATE_DIR, LOG_DIR])
        self.logger = setup_logger(LOG_DIR, self.run_name)

    async def run(self) -> PipelineArtifacts:
        self.logger.info("MIS Pipeline started [%s]", self.config.run_tag)

        scrape = await CRMScraper(self.config.crm, SCRAPE_DATASETS, RAW_DIR, self.logger).run()
        process = DataProcessor(self.config.process, PROCESSED_DIR, self.logger).run(scrape.datasets)
        GoogleSheetSyncService(self.config.gsheet, self.logger).run(process.dataframes)
        excel_file: Optional[Path] = None
        if self.config.excel.enabled:
            try:
                excel = MISExcelUpdater(self.config.excel, OUTPUT_DIR, self.logger).run(process.cleaned_files, process.metrics)
                excel_file = excel.output_file
            except FileNotFoundError as exc:
                self.logger.warning("Excel generation skipped: %s", exc)
        else:
            self.logger.info("Excel generation disabled (MIS_EXCEL_ENABLED=false).")
        dashboard = DashboardBuilder(DASHBOARD_DIR, self.logger).run(process.dataframes, process.metrics)
        screenshot = await DashboardScreenshotService(self.logger).run(dashboard.html_file, OUTPUT_DIR)

        metrics_json = OUTPUT_DIR / "metrics_latest.json"
        metrics_json.write_text(json.dumps(process.metrics, indent=2), encoding="utf-8")

        whatsapp_message = self._build_whatsapp_message(process.metrics)
        if self.config.gemini.enabled:
            gemini_text = self._gemini_summary(process.metrics)
            if gemini_text:
                whatsapp_message = f"{whatsapp_message}\n\nAI Summary:\n{gemini_text}"

        attachments = [*process.cleaned_files.values(), screenshot.image_path]
        if excel_file is not None:
            attachments.insert(0, excel_file)
        await WhatsAppSender(self.config.whatsapp, self.logger).send(whatsapp_message, attachments)

        self.logger.info("MIS Pipeline completed successfully.")
        return PipelineArtifacts(
            excel_file=excel_file,
            cleaned_csvs=process.cleaned_files,
            dashboard_html=dashboard.html_file,
            dashboard_png=screenshot.image_path,
            metrics_json=metrics_json,
        )

    def _build_whatsapp_message(self, metrics: Dict[str, float]) -> str:
        return (
            f"Run Tag: {self.config.run_tag}\n"
            f"Leads: {int(metrics.get('leads_total', 0))}\n"
            f"Deals: {int(metrics.get('deals_total', 0))}\n"
            f"UT: {int(metrics.get('ut_count', 0))}\n"
            f"RV: {int(metrics.get('rv_count', 0))}\n"
            f"Conversion: {metrics.get('conversion_rate_pct', 0):.2f}%"
        )

    def _gemini_summary(self, metrics: Dict[str, float]) -> str:
        if not self.config.gemini.api_key:
            self.logger.warning("Gemini enabled but API key missing.")
            return ""

        prompt = (
            "You are an MIS analyst. Write a concise WhatsApp-ready summary in max 6 bullet points "
            f"using this KPI JSON: {json.dumps(metrics)}"
        )
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.config.gemini.model}:generateContent?key={self.config.gemini.api_key}"
        )
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        try:
            response = requests.post(url, json=payload, timeout=20)
            response.raise_for_status()
            data = response.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as exc:  # noqa: BLE001
            self.logger.warning("Gemini summary failed: %s", exc)
            return ""

