"""Layer 4: (status, day offset) -> message ids. Config-driven."""


def select_messages(status, d, cfg):
    if status == "SKIP" or d > cfg["finance"]["max_automation_overdue_days"]:
        return []
    return [m["id"] for m in cfg["messages"] if status in m["statuses"] and d in m["days"]]
