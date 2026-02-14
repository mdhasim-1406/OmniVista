from __future__ import annotations

import asyncio
import json
from collections.abc import Iterable

import httpx

GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
CYAN = "\033[96m"
RESET = "\033[0m"


def _format_cost(cost_cents: float | int | None) -> str:
    value = float(cost_cents or 0.0) / 100.0
    return f"${value:.4f}"


def _print_step(step: dict) -> None:
    stage = str(step.get("stage", "UNKNOWN"))
    action = str(step.get("action", ""))
    model = step.get("model_used") or "fallback"
    cost = _format_cost(step.get("cost_cents"))
    duration_ms = step.get("duration_ms")
    duration_display = f"{duration_ms}ms" if duration_ms is not None else "n/a"
    print(f"{CYAN}⏳ {stage}{RESET}", flush=True)
    print(f"   ├── Model: {model}", flush=True)
    print(f"   ├── Action: {action}", flush=True)
    print(f"   ├── Cost: {cost}", flush=True)
    print(f"   └── Duration: {duration_display}", flush=True)


def _new_steps(trace: Iterable[dict], seen_sequences: set[int]) -> list[dict]:
    unseen: list[dict] = []
    for step in trace:
        sequence = int(step.get("sequence", 0))
        if sequence and sequence not in seen_sequences:
            seen_sequences.add(sequence)
            unseen.append(step)
    return unseen


async def main() -> None:
    base_http = "http://127.0.0.1:8001/api/v1"
    async with httpx.AsyncClient(base_url=base_http, timeout=5.0) as client:
        print(f"{CYAN}🔍 Submitting error to Synapse...{RESET}", flush=True)
        payload = {
            "raw_error": (
                "Traceback (most recent call last):\n"
                "  File '/srv/app/worker.py', line 88, in run\n"
                "    warnings.warn('legacy adapter', DeprecationWarning)\n"
                "DeprecationWarning: legacy adapter"
            ),
            "source": "API",
            "repo_url": "owner/repo",
            "branch": "main",
            "metadata": {"demo": True, "service": "billing-api", "environment": "production"},
        }

        created = await client.post("/incidents", json=payload)
        created.raise_for_status()
        incident = created.json()
        incident_id = incident["id"]
        print(f"{GREEN}📋 Incident created: {incident_id}{RESET}", flush=True)

        trigger = await client.post(f"/incidents/{incident_id}/investigate")
        trigger.raise_for_status()
        trigger_payload = trigger.json()
        investigation_id = trigger_payload["investigation_id"]
        print(f"{GREEN}🚀 Investigation started: {investigation_id}{RESET}", flush=True)

        seen_sequences: set[int] = set()

        final = None
        timed_out = True
        max_duration_seconds = 120
        poll_interval_seconds = 3
        attempts = max_duration_seconds // poll_interval_seconds

        for _ in range(attempts):
            details = await client.get(f"/investigations/{investigation_id}")
            details.raise_for_status()
            final = details.json()

            trace = await client.get(f"/investigations/{investigation_id}/trace")
            trace.raise_for_status()
            for step in _new_steps(trace.json(), seen_sequences):
                _print_step(step)

            status = final["status"]
            if status in {"COMPLETED", "FAILED", "ABORTED"}:
                timed_out = False
                break
            await asyncio.sleep(poll_interval_seconds)

        if final is None:
            print(f"{RED}❌ Investigation polling did not return data{RESET}", flush=True)
            return

        if timed_out:
            print(f"{YELLOW}⚠️ Investigation polling timeout reached ({max_duration_seconds}s){RESET}", flush=True)
            print(f"Current status: {final.get('status')}", flush=True)
            print("Trace steps received so far:", flush=True)
            for step in final.get("trace_steps", []):
                _print_step(step)
            return

        if final["status"] != "COMPLETED":
            print(f"{RED}❌ Investigation ended with status: {final['status']}{RESET}", flush=True)
            print(final.get("error_message"), flush=True)
            print("Trace steps received:", flush=True)
            for step in final.get("trace_steps", []):
                _print_step(step)
            return

        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", flush=True)
        print(f"{GREEN}📊 Investigation Complete{RESET}", flush=True)
        print(f"   ├── Root Cause: {final.get('root_cause')}", flush=True)
        print(f"   ├── Fix: {final.get('fix_suggestion')}", flush=True)
        print(f"   ├── Confidence: {round(float(final.get('confidence') or 0.0) * 100, 2)}%", flush=True)
        print(f"   ├── Total Cost: {_format_cost(final.get('total_cost_cents'))}", flush=True)
        print(f"   ├── Duration: {final.get('duration_ms')}ms", flush=True)
        print(f"   ├── Models Used: {len(final.get('models_used', []))}", flush=True)
        print(f"   └── Trace Steps: {len(final.get('trace_steps', []))}", flush=True)
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
