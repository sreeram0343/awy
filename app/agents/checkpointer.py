from typing import Any, Dict, Optional
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.memory_service import memory_service


class SQLCheckpointStore:
    """Persists conversation LangGraph state snapshots into the authoritative SQL database."""

    async def load(
        self, db: AsyncSession, conversation_id: str, dealership_id: str
    ) -> Dict[str, Any]:
        return await memory_service.load_checkpoint_state(db, conversation_id, dealership_id)

    async def save(
        self,
        db: AsyncSession,
        conversation_id: str,
        dealership_id: str,
        state: Dict[str, Any],
        language: str = "en",
        customer_id: Optional[str] = None,
    ) -> None:
        persisted = {
            "current_intent": state.get("current_intent"),
            "customer_requirements": state.get("customer_requirements") or {},
            "selected_vehicles": state.get("selected_vehicles") or [],
            "budget": state.get("budget"),
            "active_agent": state.get("active_agent"),
            "execution_status": state.get("execution_status"),
            "pending_approvals": state.get("pending_approvals") or [],
            "last_referenced_vehicle_id": (
                state["selected_vehicles"][0]["id"]
                if state.get("selected_vehicles")
                else None
            ),
            "last_referenced_vehicle_name": (
                f"{state['selected_vehicles'][0]['make']} {state['selected_vehicles'][0]['model']}"
                if state.get("selected_vehicles")
                else None
            ),
        }
        parsed_customer = uuid.UUID(customer_id) if customer_id else None
        await memory_service.save_checkpoint_state(
            db=db,
            conversation_id=conversation_id,
            dealership_id=dealership_id,
            state_payload=persisted,
            language=language,
            customer_id=parsed_customer,
        )


sql_checkpoint_store = SQLCheckpointStore()
