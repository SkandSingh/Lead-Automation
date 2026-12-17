import json
import sqlite3
from html import escape

from pydantic import BaseModel, Field

from lead_automation.crm import audit
from lead_automation.scoring import transition


class ReviewAction(BaseModel):
    owner: str = Field(min_length=1, max_length=80, pattern=r"\S")
    resolve: bool = False


def review_action(db: sqlite3.Connection, lead_id: str, action: ReviewAction) -> None:
    lead = db.execute("SELECT owner,status FROM leads WHERE id=?", (lead_id,)).fetchone()
    if lead is None:
        raise LookupError("Lead not found")
    if lead["status"] != "handed_over":
        raise ValueError("Only handed-over leads can be reviewed")
    owner = action.owner.strip()
    if lead["owner"] and lead["owner"] != owner:
        raise ValueError("This lead has already been claimed")
    if action.resolve and lead["owner"] != owner:
        raise ValueError("Claim the lead before resolving it")
    if action.resolve:
        transition(db, lead_id, "closed")
        audit(db, lead_id, "review_resolved", owner=owner)
    elif not lead["owner"]:
        db.execute("UPDATE leads SET owner=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (owner, lead_id))
        audit(db, lead_id, "review_claimed", owner=owner)


def dashboard(db: sqlite3.Connection) -> str:
    leads = db.execute("SELECT * FROM leads ORDER BY updated_at DESC, rowid DESC LIMIT 100").fetchall()
    errors = db.execute("SELECT stage,reason,created_at FROM errors ORDER BY id DESC LIMIT 30").fetchall()
    rows = []
    for lead in leads:
        identifier = escape(lead["id"])
        activity = db.execute(
            "SELECT kind,details FROM activity WHERE lead_id=? ORDER BY id DESC LIMIT 1", (lead["id"],)
        ).fetchone()
        last = json.loads(activity["details"]) if activity else {}
        detail = last.get("action") or last.get("reason") or (activity["kind"] if activity else "")
        controls = ""
        if lead["status"] == "handed_over":
            controls = f'<button data-id="{identifier}" data-resolve="{str(bool(lead["owner"])).lower()}">{"Resolve" if lead["owner"] else "Claim"}</button>'
        cells = [lead["id"][:8], lead["source"], lead["score"] or "Pending", lead["status"],
                 lead["owner"] or "—", lead["reason"] or "", detail]
        rows.append("<tr>" + "".join(f"<td>{escape(value)}</td>" for value in cells) + f"<td>{controls}</td></tr>")
    error_rows = "".join(
        "<li>" + escape(f'{row["created_at"]} · {row["stage"]} · {row["reason"]}') + "</li>"
        for row in errors
    )
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lead Automation</title>
<style>
body{font:16px system-ui,sans-serif;color:#182434;background:#f4f6fa;margin:0}
main{max-width:1100px;margin:3rem auto;padding:0 1.5rem}h1{font-size:2.5rem;margin:0 0 1rem}
section{background:white;border:1px solid #dce2eb;border-radius:12px;padding:1.2rem;margin:1.3rem 0;overflow:auto}
table{width:100%;border-collapse:collapse;text-align:left}td,th{padding:.7rem;border-bottom:1px solid #e2e8f0}
button{background:#1749a3;color:white;border:0;border-radius:5px;padding:.5rem .8rem;cursor:pointer}
input{padding:.45rem;border:1px solid #a3aec0;border-radius:4px}
@media(max-width:1050px){
  main{margin:1rem auto;padding:0 .8rem}h1{font-size:1.75rem}section{padding:.75rem;margin:.8rem 0}
  table{table-layout:fixed;min-width:585px}td,th{padding:.5rem .38rem;font-size:13px}
  td{overflow-wrap:anywhere}th:nth-child(6){width:22%}th:nth-child(7){width:16%}
  th:nth-child(8){width:11%}button{padding:.43rem .45rem}
}
</style><main><h1>Lead Automation</h1>
<label>Reviewer name <input id="reviewer" maxlength="80"></label>
<p id="feedback" role="status"></p>
<section><h2>Leads</h2><table><thead><tr><th>ID</th><th>Source</th><th>Score</th><th>Status</th>
<th>Owner</th><th>Score reason</th><th>Latest activity</th><th>Review</th></tr></thead><tbody>""" + (
        "".join(rows) or '<tr><td colspan="8">No leads yet.</td></tr>'
    ) + """</tbody></table></section><section><h2>Error queue</h2><ul>""" + (
        error_rows or "<li>No queued errors.</li>"
    ) + """</ul></section></main><script>
const reviewer = document.querySelector("#reviewer");
const reviewerKey = "lead-automation-reviewer";
try { reviewer.value = sessionStorage.getItem(reviewerKey) || ""; } catch {}
document.querySelectorAll("button[data-id]").forEach(button => button.addEventListener("click", async () => {
  const status = document.querySelector("#feedback");
  const owner = reviewer.value.trim();
  if (!owner) { status.textContent = "Enter a reviewer name."; return; }
  button.disabled = true;
  try {
    const response = await fetch("/review/" + button.dataset.id, {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({owner, resolve:button.dataset.resolve === "true"})
    });
    if (!response.ok) {
      const result = await response.json();
      status.textContent = typeof result.detail === "string" ? result.detail : "Review action failed.";
    } else {
      try { sessionStorage.setItem(reviewerKey, owner); } catch {}
      location.reload();
    }
  } catch { status.textContent = "Could not reach the service."; }
  finally { button.disabled = false; }
}));
</script></html>"""
