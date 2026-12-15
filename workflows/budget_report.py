import os
from datetime import datetime, timezone

import httpx
from pydantic import BaseModel

import mistralai.workflows as workflows

# Grafana Mimir (read via GRAFANA_TOKEN secret bound at deploy time)
GRAFANA = os.environ.get("GRAFANA_URL", "https://grafana-infra.cheetah-koi.ts.net")
DS = os.environ.get("GRAFANA_DS_UID", "17540100-48ea-4637-bfe1-2ef50e76363f")
TEAM = "VIBE CODING - SCIENCE"


class ReportInput(BaseModel):
    team: str = TEAM


@workflows.activity()
async def grafana_query(expr: str) -> float:
    token = os.environ["GRAFANA_TOKEN"]
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            f"{GRAFANA}/api/ds/query",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "queries": [{
                    "datasource": {"type": "prometheus", "uid": DS},
                    "expr": expr, "instant": True, "refId": "A",
                    "intervalMs": 60000, "maxDataPoints": 100,
                }],
                "from": "now-16d", "to": "now",
            },
        )
        r.raise_for_status()
        data = r.json()
        frames = data.get("results", {}).get("A", {}).get("frames", [])
        for fr in frames:
            for f in fr.get("data", {}).get("values", [[]])[1] if False else fr.get("data", {}).get("values", []):
                pass
        vals = data.get("results", {}).get("A", {})
        # parse prometheus instant response
        try:
            result = data["results"]["A"]
            if "table" in result:
                return float(result["table"]["rows"][0][1])
            if "frames" in result:
                fr = result["frames"][0]
                v = fr["data"]["values"][1]
                return float(v[0]) if v else 0.0
        except Exception:
            pass
        return 0.0


@workflows.workflow.define(name="vibecoding-usage-daily-report")
class VibecodingUsageDailyReport:
    @workflows.workflow.entrypoint
    async def run(self, inp: ReportInput) -> dict:
        t = inp.team
        team_mtd = await grafana_query(f'sum(increase(litellm_key_db_spend{{team="{t}"}}[16d]))')
        team_24h = await grafana_query(f'sum(increase(litellm_key_db_spend{{team="{t}"}}[24h]))')
        over20k = await grafana_query(f'count(sum by (user_email) (increase(litellm_key_db_spend{{team="{t}"}}[16d])) > 20000)')
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "team": t,
            "team_mtd_usd": round(team_mtd, 2),
            "team_last24h_usd": round(team_24h, 2),
            "users_over_20k": int(over20k),
            "full_table_csv": "https://drive.google.com/file/d/1bZUBNo5aNITtqJswqz0LWsX3-gMSRb_Q/view?usp=drivesdk",
        }
