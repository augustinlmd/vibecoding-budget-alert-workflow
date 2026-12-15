import os
from datetime import datetime, timezone

from pydantic import BaseModel

import mistralai.workflows as workflows

GW = "https://internal-ai-gateway.mistralai.com"
TEAM = "a-science@mistral.ai"


class ReportInput(BaseModel):
    team_id: str = TEAM


@workflows.activity()
async def team_info(team_id: str) -> dict:
    import httpx
    key = os.environ["LITELLM_MGMT_KEY"]
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(f"{GW}/team/info", params={"team_id": team_id},
                             headers={"Authorization": f"Bearer {key}"})
        r.raise_for_status()
        return r.json().get("team_info", {})


@workflows.activity()
async def user_mtd(team_id: str, start_date: str) -> list:
    """Per-user spend since start_date via /spend/logs (start_date only; end_date param is broken)."""
    key = os.environ["LITELLM_MGMT_KEY"]
    per_user: dict = {}
    async with httpx.AsyncClient(timeout=60.0) as client:
        page = 1
        while page <= 200:
            r = await client.get(
                f"{GW}/spend/logs", params={"team_id": team_id, "start_date": start_date, "limit": 100, "page": page},
                headers={"Authorization": f"Bearer {key}"},
            )
            r.raise_for_status()
            logs = r.json()
            if not isinstance(logs, list) or not logs:
                break
            for l in logs:
                u = l.get("user_id") or l.get("end_user") or "?"
                per_user[u] = per_user.get(u, 0.0) + float(l.get("spend") or 0.0)
            if len(logs) < 100:
                break
            page += 1
    rows = [{"user": u, "mtd_usd": round(v, 2), "over_20k": v > 20000.0} for u, v in per_user.items()]
    rows.sort(key=lambda x: -x["mtd_usd"])
    return rows


@workflows.workflow.define(name="vibecoding-usage-daily-report")
class VibecodingUsageDailyReport:
    @workflows.workflow.entrypoint
    async def run(self, inp: ReportInput) -> dict:
        team = await team_info(inp.team_id)
        month_start = (team.get("budget_reset_at") or "")[:10] or datetime.now(timezone.utc).strftime("%Y-%m-01")
        users = await user_mtd(inp.team_id, month_start)
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "team": team.get("team_alias"),
            "team_mtd_usd": round(float(team.get("spend") or 0), 2),
            "team_max_budget_usd": team.get("max_budget"),
            "users_over_20k": sum(1 for u in users if u["over_20k"]),
            "top_users": users[:50],
            "all_users": users,
            "full_table_csv": "https://drive.google.com/file/d/1bZUBNo5aNITtqJswqz0LWsX3-gMSRb_Q/view?usp=drivesdk",
        }
