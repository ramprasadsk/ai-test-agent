TEST_CASES = [
    {
        "id": "TC-01",
        "prompt": "Check whether FX-101 has an existing Jira defect. Do not create anything.",
        "expected_tool": "find_jira",
        "expected_args": {"test_id": "FX-101"},
        "expected_result": {
            "test_id": "FX-101",
            "exists": True,
            "jira_id": "BANK-456"
        }
    },
    {
        "id": "TC-02",
        "prompt": "Check whether FX-999 has an existing Jira defect. Do not create anything.",
        "expected_tool": "find_jira",
        "expected_args": {"test_id": "FX-999"},
        "expected_result": {
            "test_id": "FX-999",
            "exists": False,
            "jira_id": None
        }
    }
]