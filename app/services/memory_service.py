import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_ops import ApprovalRequest, AuditLog
from app.models.customer import (
    ConsentRecord,
    Conversation,
    ConversationMessage,
    Customer,
    CustomerPreference,
)
from app.models.lead import Lead
from app.models.operations import Appointment, FollowUpTask


class MemoryService:
    """Consent-aware Working, Episodic, Semantic, and Task memory manager."""

    async def get_or_create_conversation(
        self,
        db: AsyncSession,
        conversation_id: str,
        dealership_id: str = "apex-kerala-01",
        language: str = "en",
        channel: str = "voice",
        customer_id: Optional[uuid.UUID] = None,
    ) -> Conversation:
        conv = await db.get(Conversation, conversation_id)
        if conv is None:
            conv = Conversation(
                id=conversation_id,
                dealership_id=dealership_id,
                customer_id=customer_id,
                language=language,
                channel=channel,
                status="active",
                state_json={},
            )
            db.add(conv)
            await db.flush()
        else:
            conv.language = language or conv.language
            if customer_id and not conv.customer_id:
                conv.customer_id = customer_id
        return conv

    async def append_message(
        self,
        db: AsyncSession,
        conversation_id: str,
        dealership_id: str,
        role: str,
        content: str,
        language: str = "en",
        metadata_json: Optional[Dict[str, Any]] = None,
    ) -> ConversationMessage:
        await self.get_or_create_conversation(
            db, conversation_id=conversation_id, dealership_id=dealership_id, language=language
        )
        msg = ConversationMessage(
            conversation_id=conversation_id,
            dealership_id=dealership_id,
            role=role,
            content=content,
            language=language,
            metadata_json=metadata_json,
        )
        db.add(msg)
        await db.flush()
        return msg

    async def save_checkpoint_state(
        self,
        db: AsyncSession,
        conversation_id: str,
        dealership_id: str,
        state_payload: Dict[str, Any],
        language: str = "en",
        customer_id: Optional[uuid.UUID] = None,
    ) -> None:
        conv = await self.get_or_create_conversation(
            db,
            conversation_id=conversation_id,
            dealership_id=dealership_id,
            language=language,
            customer_id=customer_id,
        )
        conv.state_json = state_payload
        conv.updated_at = datetime.now(timezone.utc)
        await db.flush()

    async def load_checkpoint_state(
        self, db: AsyncSession, conversation_id: str, dealership_id: str
    ) -> Dict[str, Any]:
        conv = await db.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.dealership_id == dealership_id,
            )
        )
        return dict(conv.state_json or {}) if conv else {}

    async def has_active_consent(
        self,
        db: AsyncSession,
        customer_id: uuid.UUID,
        dealership_id: str,
        purpose: str = "persistent_memory",
    ) -> bool:
        latest = await db.scalar(
            select(ConsentRecord)
            .where(
                ConsentRecord.customer_id == customer_id,
                ConsentRecord.dealership_id == dealership_id,
                ConsentRecord.purpose == purpose,
            )
            .order_by(ConsentRecord.created_at.desc())
        )
        if latest is None:
            return False
        return bool(latest.granted and latest.withdrawn_at is None)

    async def set_consent(
        self,
        db: AsyncSession,
        customer_id: uuid.UUID,
        dealership_id: str,
        purpose: str,
        granted: bool,
        source_channel: str = "api",
    ) -> ConsentRecord:
        now = datetime.now(timezone.utc)
        record = ConsentRecord(
            customer_id=customer_id,
            dealership_id=dealership_id,
            purpose=purpose,
            granted=granted,
            granted_at=now if granted else None,
            withdrawn_at=None if granted else now,
            source_channel=source_channel,
        )
        db.add(record)

        if not granted and purpose == "persistent_memory":
            # Immediately deactivate stored semantic preferences on consent withdrawal
            prefs = (
                await db.execute(
                    select(CustomerPreference).where(
                        CustomerPreference.customer_id == customer_id,
                        CustomerPreference.dealership_id == dealership_id,
                    )
                )
            ).scalars().all()
            for pref in prefs:
                pref.is_active = False
                pref.updated_at = now

        db.add(
            AuditLog(
                dealership_id=dealership_id,
                actor_id=str(customer_id),
                actor_type="customer",
                action="consent.granted" if granted else "consent.withdrawn",
                resource_type="consent_record",
                resource_id=purpose,
                details_json={"purpose": purpose, "granted": granted},
            )
        )
        await db.commit()
        await db.refresh(record)
        return record

    async def get_customer_preferences(
        self,
        db: AsyncSession,
        customer_id: uuid.UUID,
        dealership_id: str,
        include_inferred: bool = True,
    ) -> Dict[str, Any]:
        if not await self.has_active_consent(db, customer_id, dealership_id, "persistent_memory"):
            return {"consent_active": False, "preferences": []}

        now = datetime.now(timezone.utc)
        rows = (
            await db.execute(
                select(CustomerPreference).where(
                    CustomerPreference.customer_id == customer_id,
                    CustomerPreference.dealership_id == dealership_id,
                    CustomerPreference.is_active.is_(True),
                )
            )
        ).scalars().all()

        items: List[Dict[str, Any]] = []
        for row in rows:
            if row.expires_at:
                exp = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
                if exp <= now:
                    continue
            if not include_inferred and row.source == "inferred":
                continue
            items.append(
                {
                    "key": row.key,
                    "value": row.value_json,
                    "source": row.source,
                    "confidence": row.confidence,
                    "updated_at": row.updated_at.isoformat(),
                }
            )
        return {"consent_active": True, "preferences": items}

    async def upsert_customer_preference(
        self,
        db: AsyncSession,
        customer_id: uuid.UUID,
        dealership_id: str,
        key: str,
        value: Any,
        source: str = "confirmed",
        confidence: float = 1.0,
        retention_days: Optional[int] = 180,
    ) -> Optional[CustomerPreference]:
        if not await self.has_active_consent(db, customer_id, dealership_id, "persistent_memory"):
            return None

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=retention_days) if retention_days else None
        payload = value if isinstance(value, dict) else {"value": value}

        existing = await db.scalar(
            select(CustomerPreference).where(
                CustomerPreference.customer_id == customer_id,
                CustomerPreference.key == key,
            )
        )
        if existing is None:
            existing = CustomerPreference(
                customer_id=customer_id,
                dealership_id=dealership_id,
                key=key,
                value_json=payload,
                source=source,
                confidence=confidence,
                is_active=True,
                expires_at=expires_at,
            )
            db.add(existing)
        else:
            existing.value_json = payload
            existing.source = source
            existing.confidence = confidence
            existing.is_active = True
            existing.expires_at = expires_at
            existing.updated_at = now

        await db.commit()
        await db.refresh(existing)
        return existing

    async def delete_customer_memory(
        self, db: AsyncSession, customer_id: uuid.UUID, dealership_id: str
    ) -> Dict[str, int]:
        pref_res = await db.execute(
            delete(CustomerPreference).where(
                CustomerPreference.customer_id == customer_id,
                CustomerPreference.dealership_id == dealership_id,
            )
        )
        conv_ids = (
            await db.execute(
                select(Conversation.id).where(
                    Conversation.customer_id == customer_id,
                    Conversation.dealership_id == dealership_id,
                )
            )
        ).scalars().all()
        msg_count = 0
        if conv_ids:
            msg_res = await db.execute(
                delete(ConversationMessage).where(ConversationMessage.conversation_id.in_(conv_ids))
            )
            msg_count = msg_res.rowcount or 0
        await db.commit()
        return {
            "preferences_deleted": pref_res.rowcount or 0,
            "messages_deleted": msg_count,
        }

    async def get_episodic_and_task_context(
        self,
        db: AsyncSession,
        customer_id: uuid.UUID,
        dealership_id: str,
    ) -> Dict[str, Any]:
        if not await self.has_active_consent(db, customer_id, dealership_id, "persistent_memory"):
            return {"consent_active": False, "recent_conversations": [], "appointments": [], "tasks": []}

        convs = (
            await db.execute(
                select(Conversation)
                .where(
                    Conversation.customer_id == customer_id,
                    Conversation.dealership_id == dealership_id,
                )
                .order_by(Conversation.updated_at.desc())
                .limit(5)
            )
        ).scalars().all()
        apts = (
            await db.execute(
                select(Appointment)
                .where(
                    Appointment.customer_id == customer_id,
                    Appointment.dealership_id == dealership_id,
                )
                .order_by(Appointment.created_at.desc())
                .limit(5)
            )
        ).scalars().all()
        leads = (
            await db.execute(
                select(Lead)
                .where(
                    Lead.customer_id == customer_id,
                    Lead.dealership_id == dealership_id,
                )
                .order_by(Lead.created_at.desc())
                .limit(5)
            )
        ).scalars().all()
        lead_ids = [l.id for l in leads]
        tasks = []
        if lead_ids:
            tasks = (
                await db.execute(
                    select(FollowUpTask).where(
                        FollowUpTask.dealership_id == dealership_id,
                        FollowUpTask.lead_id.in_(lead_ids),
                        FollowUpTask.status.in_(["pending", "approved"]),
                    )
                )
            ).scalars().all()
        approvals = (
            await db.execute(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.dealership_id == dealership_id,
                    ApprovalRequest.status == "pending",
                )
                .limit(5)
            )
        ).scalars().all()

        return {
            "consent_active": True,
            "recent_conversations": [
                {"id": c.id, "language": c.language, "status": c.status, "state": c.state_json}
                for c in convs
            ],
            "appointments": [
                {
                    "id": str(a.id),
                    "vehicle": a.vehicle_label,
                    "date": a.preferred_date,
                    "time_slot": a.preferred_time_slot,
                    "status": a.status,
                }
                for a in apts
            ],
            "tasks": [{"id": str(t.id), "title": t.title, "status": t.status} for t in tasks],
            "pending_approvals": [{"id": str(p.id), "action_type": p.action_type} for p in approvals],
        }


memory_service = MemoryService()
