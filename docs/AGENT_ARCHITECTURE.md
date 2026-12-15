# Agent & Tool Architecture

```mermaid
flowchart TD
    User["Customer (Voice / Text / API)"] --> Supervisor["Supervisor Node (Intent + EN/ML Constraints)"]
    Supervisor --> Discovery["Vehicle Discovery Agent"]
    Supervisor --> Finance["Finance Agent (Deterministic On-Road + EMI)"]
    Supervisor --> LeadQual["Lead Qualification Agent"]
    Supervisor --> Appt["Appointment Agent (Test Drives & Service)"]
    Supervisor --> Ownership["Ownership Support Agent (Service, Warranty & Recalls)"]
    Supervisor --> Resolution["Customer Resolution Agent (Complaints & Escalation)"]
    Supervisor --> Handoff["Verification & Handoff Agent"]

    Discovery --> Handoff
    Finance --> Handoff
    LeadQual --> Handoff
    Appt --> Handoff
    Ownership --> Handoff
    Resolution --> Handoff

    LeadQual --> ToolExec["Typed ToolExecutor (Permissions, Tenant Guard, Approvals, Audit)"]
    Appt --> ToolExec
    Ownership --> ToolExec
    Resolution --> ToolExec
    Handoff --> ToolExec

    ToolExec --> DB[(PostgreSQL / SQLite)]
    Supervisor <--> Ckpt[(Conversation.state_json Checkpoint)]
```

The supervisor uses `app/agents/discovery.py` for conversational planning. The SQL checkpoint keeps the pending question and previously supplied answers. Specific automotive fact questions use Gemini search grounding when configured. Only the current question is sent for that lookup. Missing grounding produces an explicit unavailable response.

The EMI engine calculates monthly payments locally. Tools for appointments, customer memory, complaints and staff handoff continue through the permission-checked executor.
