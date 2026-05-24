from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import pandas as pd


@dataclass
class DashboardResult:
    html_file: Path


class DashboardBuilder:
    def __init__(self, build_dir: Path, logger):
        self.build_dir = build_dir
        self.logger = logger

    def run(self, dataframes: Dict[str, pd.DataFrame], metrics: Dict[str, float]) -> DashboardResult:
        self.build_dir.mkdir(parents=True, exist_ok=True)
        leads = dataframes.get("leads", pd.DataFrame())
        deals = dataframes.get("deals", pd.DataFrame())

        source_counts = self._group_counts(leads, "Source")
        agent_counts = self._group_counts(deals, "Assigned To")
        if not agent_counts:
            agent_counts = self._group_counts(deals, "CPRM (BDM)")

        html = self._build_html(metrics, source_counts, agent_counts)
        html_file = self.build_dir / "mis_dashboard.html"
        html_file.write_text(html, encoding="utf-8")
        self.logger.info("Dashboard HTML generated: %s", html_file)
        return DashboardResult(html_file=html_file)

    @staticmethod
    def _group_counts(df: pd.DataFrame, col_name: str) -> Dict[str, int]:
        if col_name not in df.columns:
            return {}
        grouped = (
            df[col_name]
            .astype(str)
            .str.strip()
            .replace("", "Unknown")
            .value_counts()
            .head(10)
            .to_dict()
        )
        return {str(k): int(v) for k, v in grouped.items()}

    def _build_html(self, metrics: Dict[str, float], source_counts: Dict[str, int], agent_counts: Dict[str, int]) -> str:
        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>MIS Dashboard</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body {{ font-family: Arial, sans-serif; background:#0f172a; color:#e2e8f0; margin:0; padding:24px; }}
    .grid {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin-bottom:20px; }}
    .card {{ background:#1e293b; border-radius:12px; padding:16px; }}
    .kpi {{ font-size:28px; font-weight:700; }}
    .label {{ color:#93c5fd; font-size:12px; text-transform:uppercase; letter-spacing:.08em; }}
    .charts {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; }}
    @media (max-width: 900px) {{ .grid, .charts {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body>
  <h1>Real Estate MIS Dashboard</h1>
  <div class="grid">
    <div class="card"><div class="label">Leads</div><div class="kpi">{int(metrics.get("leads_total", 0))}</div></div>
    <div class="card"><div class="label">Deals</div><div class="kpi">{int(metrics.get("deals_total", 0))}</div></div>
    <div class="card"><div class="label">UT</div><div class="kpi">{int(metrics.get("ut_count", 0))}</div></div>
    <div class="card"><div class="label">RV</div><div class="kpi">{int(metrics.get("rv_count", 0))}</div></div>
  </div>
  <div class="charts">
    <div class="card">
      <h3>Leads by Source</h3>
      <canvas id="sourceChart"></canvas>
    </div>
    <div class="card">
      <h3>Agent Performance</h3>
      <canvas id="agentChart"></canvas>
    </div>
  </div>
<script>
  const sourceData = {json.dumps(source_counts)};
  const agentData = {json.dumps(agent_counts)};

  new Chart(document.getElementById('sourceChart').getContext('2d'), {{
    type: 'bar',
    data: {{
      labels: Object.keys(sourceData),
      datasets: [{{ label: 'Leads', data: Object.values(sourceData), backgroundColor: '#38bdf8' }}]
    }},
    options: {{ responsive:true, plugins: {{ legend: {{ display:false }} }} }}
  }});

  new Chart(document.getElementById('agentChart').getContext('2d'), {{
    type: 'doughnut',
    data: {{
      labels: Object.keys(agentData),
      datasets: [{{ data: Object.values(agentData), backgroundColor: ['#818cf8','#22d3ee','#34d399','#fbbf24','#f472b6','#fb7185'] }}]
    }},
    options: {{ responsive:true }}
  }});
</script>
</body>
</html>"""

