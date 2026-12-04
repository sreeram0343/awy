# Agent & Tool Architecture

```mermaid
flowchart TD
    User["Customer (Voice / Text / API)"] --> Supervisor["Supervisor Node (Intent + EN/ML Constraints)"]
    Supervisor --> Advocacy["Customer Advocacy Agent"]
    Supervisor --> Discovery["Vehicle Discovery Agent"]
    Supervisor --> Knowledge["Vehicle Knowledge & Comparison Agent"]
    Supervisor --> Finance["Finance Agent (Deterministic On-Road + EMI)"]
    Supervisor --> LeadQual["Lead Qualification Agent"]
    Supervisor --> Appt["Appointment Agent (Test Drives & Service)"]
    Supervisor --> Ownership["Ownership Support Agent (Service, Warranty & Recalls)"]
    Supervisor --> Resolution["Customer Resolution Agent (Complaints & Escalation)"]
    Supervisor --> Handoff["Verification & Handoff Agent"]

    Advocacy --> Handoff
    Discovery --> Handoff
    Knowledge --> Handoff
    Finance --> Handoff
    LeadQual --> Handoff
    Appt --> Handoff
    Ownership --> Handoff
    Resolution --> Handoff

    Discovery --> ToolExec["Typed ToolExecutor (Permissions, Tenant Guard, Approvals, Audit)"]
    Knowledge --> ToolExec
    Finance --> ToolExec
    LeadQual --> ToolExec
    Appt --> ToolExec
    Ownership --> ToolExec
    Resolution --> ToolExec
    Handoff --> ToolExec

    ToolExec --> DB[(PostgreSQL / SQLite)]
    Supervisor <--> Ckpt[(Conversation.state_json Checkpoint)]
```

- **10-Node StateGraph (`app/agents/graph.py`)**: Orchestrates `supervisor`, `customer_advocacy`, `vehicle_discovery`, `vehicle_knowledge`, `finance`, `lead_qualification`, `appointment_coordination`, `ownership_support`, `customer_resolution`, and `verification_handoff` via SQL checkpoints (`app/agents/checkpointer.py`).
- **Typed Tool Registry (`app/tools/registry.py`)**: Registers Pydantic-validated pre-purchase and post-purchase tools (`search_vehicles`, `get_vehicle_details`, `compare_vehicles`, `check_inventory`, `calculate_on_road_price`, `calculate_emi`, `get_customer_preferences`, `update_customer_preferences`, `create_lead`, `check_test_drive_availability`, `request_test_drive`, `get_vehicle_service_schedule`, `get_warranty_information`, `request_service_appointment`, `create_customer_complaint`, `get_complaint_status`, `create_follow_up_task`, `request_human_handoff`, `record_customer_feedback`) plus compatibility aliases.
- **Advocacy & Safety Guards**: Commute suitability analysis (`daily_km` -> running-cost comparison), commercial conflict disclosure, safety-critical vehicle fault escalation (`brake fail`, `airbag warning`, `thermal`), and mandatory verification against database/tool evidence before response synthesis.
