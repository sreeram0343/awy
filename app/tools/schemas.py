from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ToolMetadata(BaseModel):
    name: str
    description: str
    required_permission: Literal["public", "customer_consent", "staff_viewer", "staff_manager"]
    access_mode: Literal["read", "write"]
    requires_approval: bool = False
    timeout_seconds: float = 5.0
    max_retries: int = 1
    requires_idempotency: bool = False


class SearchVehiclesInput(BaseModel):
    query: Optional[str] = None
    make: Optional[str] = None
    category: Optional[str] = None
    body_type: Optional[str] = None
    fuel_type: Optional[str] = None
    transmission: Optional[str] = None
    min_price: Optional[float] = Field(default=None, ge=0)
    max_price: Optional[float] = Field(default=None, gt=0)
    min_ncap: Optional[int] = Field(default=None, ge=1, le=5)
    min_seating: Optional[int] = Field(default=None, ge=1, le=12)
    dealership_id: str = "apex-kerala-01"
    limit: int = Field(default=10, ge=1, le=50)


class GetVehicleDetailsInput(BaseModel):
    vehicle_id: str
    dealership_id: str = "apex-kerala-01"


class CompareVehiclesInput(BaseModel):
    vehicle_ids: List[str] = Field(min_length=2, max_length=4)
    dealership_id: str = "apex-kerala-01"


class DealershipInventoryInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    fuel_type: Optional[str] = None
    limit: int = Field(default=20, ge=1, le=100)


class VehicleAvailabilityInput(BaseModel):
    vehicle_id: str
    dealership_id: str = "apex-kerala-01"


class OnRoadPriceToolInput(BaseModel):
    state_code: str = Field(default="KL", min_length=2, max_length=5)
    category: str = "4W"
    fuel_type: str = "Petrol"
    ex_showroom_price: float = Field(gt=0)
    engine_capacity_cc: Optional[float] = None
    motor_power_kw: Optional[float] = None


class EMIToolInput(BaseModel):
    total_price: float = Field(gt=0)
    down_payment: float = Field(default=0.0, ge=0)
    tenure_months: int = Field(default=60, ge=6, le=120)
    annual_interest_rate: float = Field(default=9.5, ge=0, le=36)
    include_schedule: bool = False


class FinanceEstimateInput(BaseModel):
    vehicle_id: Optional[str] = None
    ex_showroom_price: Optional[float] = Field(default=None, gt=0)
    state_code: str = "KL"
    category: str = "4W"
    fuel_type: str = "Petrol"
    down_payment: float = Field(default=300000.0, ge=0)
    tenure_months: int = Field(default=60, ge=6, le=120)
    annual_interest_rate: float = Field(default=9.5, ge=0, le=36)
    dealership_id: str = "apex-kerala-01"


class CustomerPreferencesReadInput(BaseModel):
    customer_id: str
    dealership_id: str = "apex-kerala-01"
    include_inferred: bool = True


class CustomerPreferencesUpdateInput(BaseModel):
    customer_id: str
    dealership_id: str = "apex-kerala-01"
    key: str = Field(min_length=1, max_length=80)
    value: Any
    source: Literal["confirmed", "inferred"] = "confirmed"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class LeadWriteInput(BaseModel):
    variant_id: str
    user_name: str = Field(min_length=2, max_length=100)
    user_email: str
    user_phone: str = Field(min_length=10, max_length=15)
    state_code: str = "KL"
    dealership_id: str = "apex-kerala-01"
    computed_on_road_price: float = Field(gt=0)
    consent_given: bool
    vehicle_name: Optional[str] = None
    qualification_score: Optional[int] = Field(default=None, ge=0, le=100)
    qualification_reason: Optional[str] = None
    purchase_timeline: Optional[str] = None
    budget_inr: Optional[float] = None
    idempotency_key: Optional[str] = None


class LeadStatusInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    status_filter: Optional[str] = None
    search: Optional[str] = None


class TestDriveAvailabilityInput(BaseModel):
    vehicle_model: str
    preferred_date: str
    preferred_time_slot: str
    dealership_id: str = "apex-kerala-01"
    dealership_location: str = "Apex Motors Kochi Central"


class RequestTestDriveInput(BaseModel):
    customer_name: str = Field(min_length=2, max_length=100)
    customer_phone: str = Field(min_length=10, max_length=15)
    customer_email: Optional[str] = None
    vehicle_model: str
    dealership_id: str = "apex-kerala-01"
    dealership_location: str = "Apex Motors Kochi Central"
    preferred_date: str
    preferred_time_slot: str
    consent_given: bool
    notes: Optional[str] = None
    idempotency_key: Optional[str] = None


class CancelTestDriveInput(BaseModel):
    appointment_id: str
    dealership_id: str = "apex-kerala-01"
    reason: Optional[str] = None


class RescheduleTestDriveInput(BaseModel):
    appointment_id: str
    dealership_id: str = "apex-kerala-01"
    new_date: str
    new_time_slot: str
    notes: Optional[str] = None


class HumanHandoffInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    conversation_id: str
    reason: str
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None


class FollowUpTaskInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    title: str = Field(min_length=3, max_length=200)
    channel: Literal["internal", "email", "sms", "whatsapp", "call"] = "internal"
    lead_id: Optional[str] = None
    appointment_id: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    idempotency_key: Optional[str] = None


class RecordFeedbackInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    conversation_id: Optional[str] = None
    query: str
    response_text: str
    rating: Literal["positive", "negative"]
    category: str = "accuracy"
    notes: Optional[str] = None
    language: str = "en"


class ServiceScheduleInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    customer_id: Optional[str] = None
    vehicle_label: Optional[str] = None
    category: str = "4W"
    fuel_type: str = "Petrol"
    odometer_km: Optional[int] = Field(None, ge=0, le=2000000)


class WarrantyInfoInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    customer_id: Optional[str] = None
    vehicle_label: Optional[str] = None
    category: str = "4W"
    fuel_type: str = "Petrol"


class RequestServiceAppointmentInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=10, max_length=25)
    customer_email: Optional[str] = None
    customer_id: Optional[str] = None
    owned_vehicle_id: Optional[str] = None
    vehicle_label: str = Field(min_length=2, max_length=160)
    dealership_location: str = "Apex Motors Kochi Service Center"
    service_type: Literal["routine_service", "warranty_claim", "repair", "recall_inspection", "diagnostic"] = "routine_service"
    reported_issue: Optional[str] = None
    odometer_km: Optional[int] = None
    preferred_date: str
    preferred_time_slot: str
    consent_given: bool
    idempotency_key: Optional[str] = None


class CreateComplaintInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=10, max_length=25)
    customer_email: Optional[str] = None
    customer_id: Optional[str] = None
    owned_vehicle_id: Optional[str] = None
    vehicle_label: Optional[str] = None
    category: Literal[
        "service_quality",
        "warranty_dispute",
        "billing",
        "delivery_delay",
        "vehicle_defect",
        "staff_behavior",
        "other",
    ] = "service_quality"
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    title: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=8, max_length=3000)
    idempotency_key: Optional[str] = None


class GetComplaintStatusInput(BaseModel):
    dealership_id: str = "apex-kerala-01"
    complaint_id: Optional[str] = None
    customer_id: Optional[str] = None
    customer_phone: Optional[str] = None


class ToolResult(BaseModel):
    tool_name: str
    status: Literal["success", "failed", "denied", "awaiting_approval"]
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    approval_request_id: Optional[str] = None
