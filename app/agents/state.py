from typing import Any, Dict, List, Optional, TypedDict


class AWYGraphState(TypedDict, total=False):
    conversation_id: str
    customer_id: Optional[str]
    dealership_id: str
    language: str
    user_input: str
    shortlist: List[Dict[str, Any]]
    current_intent: str
    customer_requirements: Dict[str, Any]
    budget: Optional[float]
    retrieved_evidence: List[Dict[str, Any]]
    tool_results: List[Dict[str, Any]]
    pending_approvals: List[str]
    execution_status: str  # running | completed | failed | escalated | awaiting_approval
    error_info: Optional[str]
    final_response: str
    active_agent: str
    step_count: int
    max_steps: int
    retry_count: int
    started_at: float
    consent_given: bool
    customer_profile: Dict[str, Any]
    appointment_request: Dict[str, Any]
    route_target: str
    advocacy_notes: List[str]
    needs_handoff: bool
    web_search: bool
    web_search_results: List[Dict[str, Any]]
    web_search_error: Optional[str]
    web_search_enabled: bool
    web_search_results: List[Dict[str, Any]]
    web_search_error: Optional[str]
