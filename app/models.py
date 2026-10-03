import uuid
from datetime import datetime
from sqlalchemy import String,Text,DateTime,Boolean,Integer,ForeignKey
from sqlalchemy.dialects.postgresql import UUID,JSONB
from sqlalchemy.orm import Mapped,mapped_column
from sqlalchemy.sql import func
from app.db import Base
def uid(): return uuid.uuid4()

class Agent(Base):
    __tablename__="agents"
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uid)
    tenant_id:Mapped[str]=mapped_column(String(128),index=True)
    name:Mapped[str]=mapped_column(String(160),index=True)
    provider:Mapped[str]=mapped_column(String(64),index=True)
    endpoint:Mapped[str]=mapped_column(String(512))
    trust_level:Mapped[str]=mapped_column(String(32),default="STANDARD")
    enabled:Mapped[bool]=mapped_column(Boolean,default=True)
    metadata_json:Mapped[dict]=mapped_column(JSONB,default=dict)

class Skill(Base):
    __tablename__="skills"
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uid)
    agent_id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),ForeignKey("agents.id"),index=True)
    name:Mapped[str]=mapped_column(String(160),index=True)
    description:Mapped[str]=mapped_column(Text)
    input_schema:Mapped[dict]=mapped_column(JSONB,default=dict)
    risk:Mapped[str]=mapped_column(String(24),default="READ")
    version:Mapped[str]=mapped_column(String(32),default="1.0.0")
    enabled:Mapped[bool]=mapped_column(Boolean,default=True)

class Delegation(Base):
    __tablename__="delegations"
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uid)
    tenant_id:Mapped[str]=mapped_column(String(128),index=True)
    caller_agent:Mapped[str]=mapped_column(String(160))
    target_agent:Mapped[str]=mapped_column(String(160))
    skill:Mapped[str]=mapped_column(String(160))
    scope:Mapped[dict]=mapped_column(JSONB,default=dict)
    status:Mapped[str]=mapped_column(String(24),default="ACTIVE")
    expires_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)

class Task(Base):
    __tablename__="tasks"
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uid)
    tenant_id:Mapped[str]=mapped_column(String(128),index=True)
    caller_agent:Mapped[str]=mapped_column(String(160),index=True)
    target_agent:Mapped[str]=mapped_column(String(160),index=True)
    skill:Mapped[str]=mapped_column(String(160))
    idempotency_key:Mapped[str]=mapped_column(String(256),unique=True,index=True)
    request_hash:Mapped[str]=mapped_column(String(64))
    status:Mapped[str]=mapped_column(String(32),index=True)
    request:Mapped[dict]=mapped_column(JSONB)
    response:Mapped[dict|None]=mapped_column(JSONB,nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())

class Audit(Base):
    __tablename__="audit_events"
    id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uid)
    tenant_id:Mapped[str]=mapped_column(String(128),index=True)
    actor:Mapped[str]=mapped_column(String(160))
    event_type:Mapped[str]=mapped_column(String(96),index=True)
    data:Mapped[dict]=mapped_column(JSONB,default=dict)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
