def evaluate_tool_calls(actual_calls, expected_calls):
    return {
        "passed": actual_calls == expected_calls,
        "expected": expected_calls,
        "actual": actual_calls
    }

if __name__ == "__main__":
    actual_calls = [
        {"name": "find_jira", "args": {"test_id": "FX-101"}}
    ]

    expected_calls = [
        {"name": "find_jira", "args": {"test_id": "FX-102"}}
    ]

    print(evaluate_tool_calls(actual_calls, expected_calls))