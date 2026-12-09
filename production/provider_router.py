"""Fail-closed provider selection for the zero-spend studio."""
import json
from pathlib import Path

def select_provider(provider_id, policy=None):
    if policy is None:
        policy=json.loads(Path(__file__).with_name("studio-budget.json").read_text())
    if policy.get("monthly_budget_minor") != 0 or policy.get("allow_paid") is not False:
        raise ValueError("Zero-spend policy required")
    for provider in policy["providers"]:
        if provider["id"] == provider_id:
            if provider.get("enabled") is True and type(provider.get("cost_minor")) is int and provider["cost_minor"] == 0:
                return provider
            break
    raise PermissionError("Provider unavailable or cost not verified as zero")

if __name__ == "__main__":
    import sys
    print(select_provider(sys.argv[1])["id"])
