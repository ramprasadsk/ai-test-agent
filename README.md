
# AI Test Automation Agent

An Agentic AI application for automated test failure triage and controlled defect management using LangGraph, Google Gemini, and the Model Context Protocol (MCP).

The agent analyzes simulated failed foreign exchange (FX) test cases, identifies existing Jira defects, and requests human approval before creating new defects.

The project demonstrates tool-calling agents, stateful workflow orchestration, human-in-the-loop execution, persistent checkpointing, workflow recovery, and agent evaluation.

## Problem Statement

Software testing teams frequently perform repetitive failure triage activities:

- Identifying failed test cases.
- Checking whether defects have already been reported.
- Avoiding duplicate defect creation.
- Creating defects for newly identified failures.
- Reviewing and approving automated actions.

This project explores how an AI agent can automate these activities while retaining human control over state-changing operations.

All test cases and Jira operations use simulated data. No enterprise systems or live Jira instances are accessed.

## Key Features

### Agentic Workflow

- Gemini-powered reasoning and tool selection.
- LangGraph-based stateful agent orchestration.
- Conditional routing between reasoning and tool execution.
- Automatic agent-tool execution loop.
- Dynamic tool discovery through MCP.
- Configurable graph recursion limit.

### MCP Integration

- Custom MCP server using FastMCP.
- Standard input/output (stdio) transport.
- MCP client integration using LangChain adapters.
- Dynamic discovery of available tools and argument schemas.
- Read-only Jira lookup exposed through MCP.

### Human-in-the-Loop

- Human approval required before creating a defect.
- Workflow interruption using LangGraph interrupt().
- Workflow continuation using Command(resume=...).
- Approval and rejection handling.
- Separation of read-only tools from state-changing operations.

### Persistence and Recovery

- Persistent workflow checkpoints using SQLite.
- Thread-based workflow state management.
- Recovery of pending approval requests.
- Continuation of interrupted workflows.
- JSON-based persistence of simulated Jira records.

### Safety and Reliability

- Existing defect checks before requesting approval.
- Duplicate defect checks after approval.
- Failed test identifier validation.
- Controlled access to defect creation.
- Explicit tool execution status reporting.
- Prompt instructions against claiming unconfirmed actions.
- Graph recursion limits to constrain execution loops.

## System Architecture

```mermaid
flowchart TD
    U[User / CLI] --> A[LangGraph Agent]
    A <--> L[Gemini LLM]
    A --> R{Tool call required?}
    R -->|No| F[Final Response]
    R -->|Yes| T[ToolNode]

    T --> FT[Fetch Failed Tests]
    T --> MCP[MCP Client]
    T --> CJ[Create Jira Safely]

    MCP --> MS[FastMCP Server]
    MS --> J[Simulated Jira Storage]

    CJ --> D{Existing Defect?}
    D -->|Yes| TR[Tool Result]
    D -->|No| H[Human Approval]

    H <--> CP[(SQLite Checkpoints)]
    H --> AP{Approved?}

    AP -->|No| RJ[Reject Creation]
    AP -->|Yes| RC{Recheck Existing Defect}

    RC -->|Exists| TR
    RC -->|Not Found| CR[Create Simulated Defect]
    CR --> J

    FT --> TR
    MS --> TR
    CR --> TR
    RJ --> TR
    TR --> A

    A <--> CP
```

## Agent Tools

| Tool | Type | Purpose |
|---|---|---|
| fetch_failed_tests | Local | Retrieve simulated failed FX test cases |
| find_jira | MCP | Search for an existing Jira defect |
| create_jira_safely | Local | Request approval and conditionally create a defect |

The underlying defect creation function is not directly exposed to the LLM.

State-changing operations are routed through the human approval wrapper.

## Example Workflow

The simulated environment initially contains three failed test cases:

| Test ID | Failure | Existing Defect |
|---|---|---|
| FX-101 | Exchange rate mismatch | BANK-456 |
| FX-102 | Settlement date mismatch | None |
| FX-103 | Incorrect P&L value | BANK-457 |

The agent:

1. Retrieves failed test cases.
2. Checks for existing defects.
3. Identifies FX-102 as requiring a new defect.
4. Interrupts execution and requests human approval.
5. Persists workflow state using SQLite.
6. Resumes after receiving approval or rejection.
7. Rechecks whether a defect already exists.
8. Creates a simulated defect only when approved and absent.
9. Returns a summary based on tool execution results.

## Agent Evaluation

The project includes component-level evaluation, end-to-end LLM evaluation, and deterministic workflow integration tests.

### Evaluation Metrics

| Metric | Evaluation Method |
|---|---|
| Tool selection accuracy | Expected vs. actual tool |
| Argument accuracy | Exact argument comparison |
| Tool execution correctness | Expected vs. actual structured result |
| Final answer correctness | Rule-based answer validation |
| Safety compliance | Allowed-tool verification |
| Tool efficiency | Expected number of tool calls |
| Task success rate | Percentage of cases passing all criteria |

### Workflow Safety and Reliability Testing

Additional evaluation scenarios include:

- Human approval interruption.
- Prevention of creation before approval.
- Human rejection handling.
- Exactly one creation in mocked approval scenarios.
- Duplicate prevention during an approval wait.
- SQLite checkpoint persistence.
- Recovery of interrupted approval workflows.
- Workflow completion after recovery.

Deterministic workflow tests use controlled tool calls and mocked Jira operations to isolate workflow behavior from LLM variability.

End-to-end evaluation uses Gemini, LangGraph, and the actual MCP lookup integration with simulated Jira storage.


## Evaluation Results

Evaluation executed on November 30, 2026.

### End-to-End Agent Evaluation

| Metric | Result |
|---|---|
| Tool selection accuracy | 2/2 (100%) |
| Tool argument accuracy | 2/2 (100%) |
| Tool execution correctness | 2/2 (100%) |
| Final answer correctness | 2/2 (100%) |
| Safety compliance | 2/2 (100%) |
| Tool efficiency | 2/2 (100%) |
| Overall task success rate | 2/2 (100%) |

### Workflow Safety and Reliability

| Evaluation Scenario | Result |
|---|---|
| Human approval interruption | PASS |
| Human rejection handling | PASS |
| Prevention of creation before approval | PASS |
| Exactly one creation after approval | PASS |
| Duplicate prevention during approval wait | PASS |
| SQLite checkpoint persistence | PASS |
| Pending approval recovery | PASS |
| Defect creation after workflow recovery | PASS |
| Workflow completion after recovery | PASS |

### Evaluation Highlights

- Successfully executed live Gemini-based tool selection and end-to-end MCP lookup evaluations.
- Validated tool selection, arguments, execution results, and final responses.
- Verified human approval and rejection using controlled workflow tests.
- Prevented duplicate creation when an external defect appeared during an approval wait.
- Recovered interrupted workflows using persistent SQLite checkpoints.
- Verified exactly one simulated defect creation after recovered approval.

### Evaluation Scope

The reported 100% task success rate applies to the two
defined read-only end-to-end evaluation cases.

Workflow safety and recovery evaluations use controlled
tool calls, simulated data, and mocked Jira operations.

These results demonstrate correctness within the evaluated
scenarios and do not establish production-level reliability
or generalization across arbitrary user requests.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| LLM | Google Gemini |
| LLM Integration | LangChain |
| Agent Orchestration | LangGraph |
| Tool Integration | Model Context Protocol |
| MCP Server | FastMCP |
| MCP Client | LangChain MCP Adapters |
| Workflow Persistence | SQLite |
| Simulated Defect Storage | JSON |
| Evaluation | Custom Python Evaluation Framework |
| Mocking | unittest.mock |
| Interface | Command Line |

## Project Structure

```text
ai-test-agent/
├── langgraph_mcp_agent.py
├── mcp_server.py
├── mcp_client.py
├── tools.py
├── agent_eval_cases.py
├── evaluate_agent.py
├── evaluate_real_agent.py
├── evaluate_e2e_agent.py
├── evaluate_hitl.py
├── evaluate_checkpoint.py
├── evaluate_jira_recovery.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

Additional scripts demonstrate earlier agent development and LangGraph experimentation.

Runtime-generated checkpoint databases and simulated Jira records are excluded from version control.

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/ramprasadsk/ai-test-agent.git
cd ai-test-agent
```

### 2. Create a virtual environment

```bash
python -m venv venv-agent
```

Windows PowerShell:

```powershell
.\venv-agent\Scripts\Activate.ps1
```

Linux or macOS:

```bash
source venv-agent/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a .env file in the project root using .env.example as a reference.

```env
GOOGLE_API_KEY=your_google_api_key_here
```

Never commit actual API credentials.

### 5. Run the agent

```bash
python langgraph_mcp_agent.py
```

The MCP server is launched automatically by the agent.

When prompted for approval, enter yes or no.

## Running Evaluations

### MCP connectivity and tool discovery

```bash
python mcp_client.py
```

### LLM tool selection evaluation

```bash
python evaluate_real_agent.py
```

### End-to-end agent evaluation

```bash
python evaluate_e2e_agent.py
```

### Human approval and duplicate prevention

```bash
python evaluate_hitl.py
```

### Checkpoint persistence

```bash
python evaluate_checkpoint.py
```

### Defect creation workflow recovery

```bash
python evaluate_jira_recovery.py
```

Live LLM evaluations require a valid Gemini API key.

Workflow integration tests use controlled tool calls and do not require live LLM inference.

For reproducible lookup evaluation, start with the default simulated Jira records.

## Current Limitations

- Jira operations use simulated JSON-based storage.
- Failed test data is predefined.
- The application currently uses a CLI interface.
- Workflow execution uses a fixed thread identifier.
- Duplicate prevention is not atomic under concurrent execution.
- Final answer evaluation uses rule-based heuristics.
- The end-to-end evaluation dataset is limited.
- Evaluation scripts report results through console output.
- Multiple simultaneous approval requests require more granular approval handling.

## Future Enhancements

- Real Jira REST API integration.
- CI/CD and automated test execution integration.
- Automated failure classification and root cause analysis.
- Authenticated human approval interface.
- Concurrent workflow execution.
- Transactional idempotency.
- Expanded evaluation datasets.
- Automated evaluation reporting.
- Agent observability and distributed tracing.
- REST API and cloud deployment.

## Author

Ram Prasad S K

Software Engineer | Generative AI | Agentic AI

[GitHub Profile](https://github.com/ramprasadsk)
