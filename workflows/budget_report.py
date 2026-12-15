import os
import socket
from datetime import datetime, timezone

from pydantic import BaseModel

import mistralai.workflows as workflows

GW = "https://internal-ai-gateway.mistralai.com"
TEAM = "a-science@mistral.ai"


class ReportInput(BaseModel):
    team_id: str = TEAM


@workflows.activity()
async def net_probe() -> dict:
    out = {}
    for host in ["internal-ai-gateway.mistralai.com", "grafana-infra.cheetah-koi.ts.net", "api.mistral.ai"]:
        try:
            out[host] = socket.gethostbyname(host)
        except Exception as e:
            out[host] = "ERR " + str(e)
    out["env_keys"] = sorted(k for k in os.environ if "KEY" in k or "TOKEN" in k)
    return out


@workflows.activity()
async def team_info(team_id: str) -> dict:
    import httpx
    key = os.environ["LITELLM_MGMT_KEY"]
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(f"{GW}/team/info", params={"team_id": team_id},
                             headers={"Authorization": f"Bearer {key}"})
        r.raise_for_status()
        return r.json().get("team_info", {})


@workflows.workflow.define(name="vibecoding-usage-daily-report")
class VibecodingUsageDailyReport:
    @workflows.workflow.entrypoint
    async def run(self, inp: ReportInput) -> dict:
        probe = await net_probe()
        try:
            team = await team_info(inp.team_id)
            team_mtd = round(float(team.get("spend") or 0), 2)
            team_budget = team.get("max_budget")
        except Exception as e:
            team_mtd, team_budget = None, str(e)[:200]
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "net": probe,
            "team_mtd_usd": team_mtd,
            "team_max_budget_usd": team_budget,
        }
