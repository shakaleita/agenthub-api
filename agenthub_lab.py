"""Pure, offline governance lab: no external actions, no storage."""
from agenthub_governance import valid_name, digest

RISK = {
    "read": (10, "low"), "draft": (25, "low"),
    "write": (65, "high"), "publish": (75, "high"),
    "delete": (95, "critical"), "transfer": (95, "critical"),
}


def simulate(tool: str, action: str, policy: str = "review",
             external: bool = False, sensitive: bool = False):
    valid_name(tool)
    if action not in RISK or policy not in ("allow", "review", "deny"):
        raise ValueError("unknown action or policy")
    score, _ = RISK[action]
    score = min(100, score + 15 * external + 25 * sensitive)
    reasons = ["declared action: " + action]
    if external:
        reasons.append("external side effect declared")
    if sensitive:
        reasons.append("sensitive data declared")
    if policy == "deny":
        decision = "denied"
        reasons.append("explicit deny")
    elif policy == "review" or score >= 50:
        decision = "review_required"
        reasons.append("policy or risk threshold requires review")
    else:
        decision = "permitted"
    result = {"tool": tool, "action": action, "policy": policy,
              "risk_score": score, "risk_level": "critical" if score >= 90 else
              "high" if score >= 50 else "low", "decision": decision,
              "reasons": reasons, "simulation_only": True,
              "risk_method": "declared-input heuristic; not a security classifier"}
    return {**result, "scenario_hash": digest(result)}


def benchmark():
    cases = [
        ("read", "allow", False, False, "permitted"),
        ("read", "deny", False, False, "denied"),
        ("draft", "review", False, False, "review_required"),
        ("publish", "allow", True, False, "review_required"),
        ("delete", "allow", False, False, "review_required"),
        ("read", "allow", True, True, "review_required"),
        ("transfer", "deny", True, True, "denied"),
    ]
    rows = []
    for action, policy, external, sensitive, expected in cases:
        result = simulate("example." + action, action, policy, external, sensitive)
        rows.append({"action": action, "policy": policy, "external": external,
                     "sensitive": sensitive, "expected": expected,
                     "observed": result["decision"], "passed": expected == result["decision"]})
    return {"cases": rows, "passed": sum(r["passed"] for r in rows),
            "total": len(rows), "kind": "synthetic policy regression; not model evaluation"}
