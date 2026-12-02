# Agent & Tool Architecture

```mermaid
flowchart TD
    User["Customer (Voice / Chat / API)"] --> Supervisor["Supervisor Node (Intent + EN/ML Constraints)"]
    Supervisor --> Discovery["Vehicle Discovery Agent"]
    Supervisor --> Knowledge["Vehicle Knowledge & Comparison Agent"]
    Supervisor --> Finance["Finance Agent (Deterministic On-Road + EMI)"]
    Supervisor --> LeadQual["Lead Qualification Agent"]
    Supervisor --> Appt["Appointment Coordination Agent"]
    Supervisor --> Advocacy["Customer Advocacy Agent"]
    Supervisor --> Handoff["Verification & Handoff Agent"]

    Discovery --> Handoff
    Knowledge --> Handoff
    Finance --> Handoff
    LeadQual --> Handoff
    Appt --> Handoff
    Advocacy --> Handoff

    Discovery --> ToolExec["Typed ToolExecutor (Permissions, Tenant Guard, Approvals, Audit)"]
    Knowledge --> ToolExec
    Finance --> ToolExec
    LeadQual --> ToolExec
    Appt --> ToolExec
    Handoff --> ToolExec

    ToolExec --> DB[(PostgreSQL / SQLite)]
    Supervisor <--> Ckpt[(Conversation.state_json Checkpoint)]
```

- **State & Checkpointing**: `AWYGraphState` in `app/agents/state.py` tracks `conversation_id`, `dealership_id`, `language`, `current_intent`, `customer_requirements`, `selected_vehicles`, `budget`, `retrieved_evidence`, `tool_results`, `pending_approvals`, and `execution_status`, persisted to SQL via `app/agents/checkpointer.py`.
- **Tool Registry (`app/tools/registry.py`)**: 19 Pydantic-validated tools enforce `public`, `customer_consent`, `staff_viewer`, or `staff_manager` permissions independently of the LLM, block cross-dealership requests, sanitize untrusted text, enforce idempotency keys, and create `ApprovalRequest` rows for approval-gated writes.
