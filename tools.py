
# tools.py
import json
import sys
from pathlib import Path


FAILED_TESTS = [
    {
        "test_id": "FX-101",
        "name": "FX trade creation validation",
        "status": "FAILED",
        "error": "Exchange rate mismatch"
    },
    {
        "test_id": "FX-102",
        "name": "FX settlement validation",
        "status": "FAILED",
        "error": "Settlement date mismatch"
    },
    {
        "test_id": "FX-103",
        "name": "FX P&L calculation",
        "status": "FAILED",
        "error": "Incorrect P&L value"
    }
]

JIRA_FILE = Path(__file__).resolve().parent / "jira_defects.json"

DEFAULT_JIRA_DEFECTS = {
    "FX-101": "BANK-456",
    "FX-103": "BANK-457"
}


def load_jira_defects():
    """Load Jira defects from persistent storage."""
    if not JIRA_FILE.exists():
        save_jira_defects(DEFAULT_JIRA_DEFECTS)

    with JIRA_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_jira_defects(defects):
    """Save Jira defects to persistent storage."""
    with JIRA_FILE.open("w", encoding="utf-8") as file:
        json.dump(defects, file, indent=4)


def get_failed_tests():
    """Return simulated failed test cases."""
    print("\n[TOOL CALLED] get_failed_tests()")
    print("[TOOL RESULT]", FAILED_TESTS)
    return FAILED_TESTS



def search_jira(test_id: str):
    """Find an existing Jira defect for a test case."""
    print(
        f"\n[TOOL CALLED] search_jira(test_id='{test_id}')",
        file=sys.stderr
    )

    defects = load_jira_defects()
    ticket_id = defects.get(test_id)

    result = {
        "test_id": test_id,
        "exists": bool(ticket_id),
        "jira_id": ticket_id
    }

    print("[TOOL RESULT]", result, file=sys.stderr)
    return result


if __name__ == "__main__":
    print("Failed tests:")
    print(get_failed_tests())

    print("\nJira search:")
    print(search_jira("FX-102"))



def create_jira(test_id: str):
    """Create a simulated Jira defect for a failed test."""
    print(f"\n[TOOL CALLED] create_jira(test_id='{test_id}')")

    defects = load_jira_defects()

    # Check again to prevent duplicate creation.
    if test_id in defects:
        return {
            "status": "ALREADY_EXISTS",
            "test_id": test_id,
            "jira_id": defects[test_id]
        }

    failed_test_ids = {
        test["test_id"] for test in FAILED_TESTS
    }

    if test_id not in failed_test_ids:
        return {
            "status": "REJECTED",
            "reason": "Unknown failed test"
        }

    existing_numbers = [
        int(ticket.split("-")[1])
        for ticket in defects.values()
        if ticket.startswith("BANK-")
        and ticket.split("-")[1].isdigit()
    ]

    next_number = max(existing_numbers, default=457) + 1
    ticket_id = f"BANK-{next_number}"

    defects[test_id] = ticket_id
    save_jira_defects(defects)

    result = {
        "status": "CREATED",
        "test_id": test_id,
        "jira_id": ticket_id
    }

    print("[TOOL RESULT]", result)
    return result
