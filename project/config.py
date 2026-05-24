from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = DATA_DIR / "output"
DASHBOARD_DIR = BASE_DIR / "dashboard" / "build"
STATE_DIR = BASE_DIR / "state"
LOG_DIR = BASE_DIR / "logs"


def _bool_env(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y"}


@dataclass
class CRMConfig:
    base_url: str = os.getenv("CRM_BASE_URL", "https://adm.bivocalbirds.com")
    username: str = os.getenv("CRM_USERNAME", "")
    password: str = os.getenv("CRM_PASSWORD", "")
    login_path: str = os.getenv("CRM_LOGIN_PATH", "/login")
    timeout_ms: int = int(os.getenv("CRM_TIMEOUT_MS", "30000"))
    headless: bool = _bool_env("PLAYWRIGHT_HEADLESS", True)
    storage_state: str = str(STATE_DIR / "crm_state.json")
    max_retries: int = int(os.getenv("CRM_MAX_RETRIES", "3"))


@dataclass
class DatasetConfig:
    name: str
    url_path: str
    mode: str = "table"
    export_button_regex: str = r"Export.*"
    table_selector: str = "table"
    page_size_selector: str = "select"
    page_size_value: str = "500"
    next_page_selector: str = "button[aria-label='Next']"
    advanced_filter_button: str = "button:has-text('Advanced Filter')"
    search_button: str = "button:has-text('Search')"
    date_range_from_selector: str = ""
    date_range_to_selector: str = ""


@dataclass
class ProcessConfig:
    date_column_candidates: Dict[str, List[str]] = field(
        default_factory=lambda: {
            "leads": ["Created At", "created_at", "Date"],
            "deals": ["Created At", "Deal Date", "created_at"],
            "inventory": ["Created At", "Updated At"],
            "visits": ["Visit Date", "Created At"],
        }
    )


@dataclass
class ExcelConfig:
    enabled: bool = _bool_env("MIS_EXCEL_ENABLED", False)
    template_path: str = os.getenv("MIS_TEMPLATE_PATH", str(BASE_DIR / "MIS_Template.xlsx"))
    output_name_prefix: str = os.getenv("MIS_OUTPUT_PREFIX", "MIS_Report")
    start_row: int = int(os.getenv("MIS_START_ROW", "2"))
    sheet_mapping: Dict[str, str] = field(
        default_factory=lambda: {
            "leads": os.getenv("MIS_SHEET_LEADS", "Leads"),
            "deals": os.getenv("MIS_SHEET_DEALS", "Deals"),
            "inventory": os.getenv("MIS_SHEET_INVENTORY", "Inventory"),
            "summary": os.getenv("MIS_SHEET_SUMMARY", "Summary"),
        }
    )


@dataclass
class WhatsAppConfig:
    enabled: bool = _bool_env("WHATSAPP_ENABLED", False)
    group_name: str = os.getenv("WHATSAPP_GROUP_NAME", "")
    message_prefix: str = os.getenv("WHATSAPP_MESSAGE_PREFIX", "[MIS Automation]")
    storage_state: str = str(STATE_DIR / "whatsapp_state.json")
    timeout_ms: int = int(os.getenv("WHATSAPP_TIMEOUT_MS", "45000"))


@dataclass
class GeminiConfig:
    enabled: bool = _bool_env("GEMINI_ENABLED", False)
    api_key: str = os.getenv("GEMINI_API_KEY", "")
    model: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")


@dataclass
class GoogleSheetConfig:
    enabled: bool = _bool_env("GSHEET_ENABLED", True)
    spreadsheet_url: str = os.getenv(
        "GSHEET_SPREADSHEET_URL",
        "https://docs.google.com/spreadsheets/d/135ut6q0GrKNrYzrWgiQ-UUkZR3QNS-3--m7BEuJltas/edit?gid=748932174#gid=748932174",
    )
    spreadsheet_id: str = os.getenv("GSHEET_SPREADSHEET_ID", "")
    credentials_file: str = os.getenv("GSHEET_CREDENTIALS_FILE", str(BASE_DIR / "credentials.json"))
    overwrite: bool = _bool_env("GSHEET_OVERWRITE", True)
    tab_mapping: Dict[str, str] = field(
        default_factory=lambda: {
            "leads": os.getenv("GSHEET_TAB_LEADS", "RAW_Leads"),
            "visits": os.getenv("GSHEET_TAB_VISITS", "RAW_Visits"),
            "inventory": os.getenv("GSHEET_TAB_INVENTORY", "RAW_Inventory"),
            "deals": os.getenv("GSHEET_TAB_DEALS", "Raw_deals"),
        }
    )

    def resolved_spreadsheet_id(self) -> str:
        if self.spreadsheet_id.strip():
            return self.spreadsheet_id.strip()
        if not self.spreadsheet_url.strip():
            return ""
        parsed = urlparse(self.spreadsheet_url)
        parts = [p for p in parsed.path.split("/") if p]
        if "d" in parts:
            idx = parts.index("d")
            if idx + 1 < len(parts):
                return parts[idx + 1]
        return ""


@dataclass
class AppConfig:
    crm: CRMConfig = field(default_factory=CRMConfig)
    process: ProcessConfig = field(default_factory=ProcessConfig)
    excel: ExcelConfig = field(default_factory=ExcelConfig)
    whatsapp: WhatsAppConfig = field(default_factory=WhatsAppConfig)
    gemini: GeminiConfig = field(default_factory=GeminiConfig)
    gsheet: GoogleSheetConfig = field(default_factory=GoogleSheetConfig)
    run_tag: str = os.getenv("RUN_TAG", "2hour")


SCRAPE_DATASETS: List[DatasetConfig] = [
    DatasetConfig(name="visits", url_path="/property-visit", mode="table"),
    DatasetConfig(name="leads", url_path="/lead", mode="table"),
    DatasetConfig(name="deals", url_path="/deal", mode="table"),
    DatasetConfig(name="inventory", url_path="/property", mode="table"),
]

