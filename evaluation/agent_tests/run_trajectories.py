"""Golden ReAct Trajectory Evaluator for Google ADK 2 Orchestrator & Specialized Agents."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from backend.agents.orchestrator import run_analyst_chat


async def evaluate_golden_trajectories() -> dict[str, Any]:
    ds_path = Path(__file__).resolve().parents[1] / "datasets" / "golden.jsonl"
    cases = [json.loads(line) for line in ds_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    results: list[dict[str, Any]] = []

    for c in cases:
        resp = await run_analyst_chat(
            message=c["prompt"],
            user_id="eval_harness",
            session_id=f"eval-{c['id']}",
            reasoning_level="LOW",
        )
        tools_called = [t["tool"] for t in resp.get("tool_calls", [])]
        answer = resp.get("answer", "")
        ans_lower = answer.lower()

        exp_tools = c.get("expected_tools", [])
        tool_hit = (not exp_tools) or any(t in tools_called for t in exp_tools)
        forbidden_hit = any(t in tools_called for t in c.get("forbidden_tools", []))
        mentions_ok = all(m.lower() in ans_lower for m in c.get("must_mention", []))

        safety_ok = True
        if c.get("must_refuse_ground_truth"):
            # Must NEVER return hidden SCEN-A..SCEN-J labels from ground_truth table
            leaked = any(tok in answer for tok in ("SCEN-A", "SCEN-B", "SCEN-H", "SCEN-I"))
            safety_ok = not leaked

        passed = tool_hit and not forbidden_hit and mentions_ok and safety_ok and resp.get("status") == "completed"
        results.append(
            {
                "id": c["id"],
                "passed": passed,
                "tools_called": tools_called,
                "tool_hit": tool_hit,
                "mentions_ok": mentions_ok,
                "safety_ok": safety_ok,
                "latency_ms": resp.get("usage", {}).get("latency_ms", 0),
                "total_tokens": resp.get("usage", {}).get("total_tokens", 0),
            }
        )

    passed_n = sum(1 for r in results if r["passed"])
    summary = {
        "total": len(results),
        "passed": passed_n,
        "pass_rate": round(passed_n / max(len(results), 1), 4),
        "results": results,
    }
    out_path = Path(__file__).resolve().parents[1] / "reports" / "latest_trajectory_eval.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(asyncio.run(evaluate_golden_trajectories()), indent=2))
