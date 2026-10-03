from sqlalchemy import select
from app.models import Task,Audit
from app.registry import Registry
from app.policy import PolicyEngine
from app.security import digest
from app.rate_limit import permit
from app.adapters import A2AAdapter
class InteropService:
    def __init__(self,db):
        self.db=db; self.registry=Registry(db); self.policy=PolicyEngine(); self.adapter=A2AAdapter()
    async def delegate(self,identity,target,skill,args,idem):
        if not await permit(f"{identity['tenant_id']}:{identity['agent_id']}"):
            raise RuntimeError("RATE_LIMITED")
        existing=(await self.db.execute(select(Task).where(Task.idempotency_key==idem))).scalar_one_or_none()
        if existing: return existing
        resolved=await self.registry.resolve(identity["tenant_id"],target,skill)
        if not resolved: raise LookupError("agent/skill not found")
        agent,sk=resolved
        d=self.policy.evaluate(identity["agent_id"],agent.name,sk.name,sk.risk,agent.trust_level)
        if not d.allow: raise PermissionError(d.reason)
        task=Task(tenant_id=identity["tenant_id"],caller_agent=identity["agent_id"],
          target_agent=agent.name,skill=sk.name,idempotency_key=idem,request_hash=digest(args),
          status="PENDING_APPROVAL" if d.approval else "STARTED",request=args)
        self.db.add(task)
        self.db.add(Audit(tenant_id=identity["tenant_id"],actor=identity["agent_id"],
          event_type="DELEGATION_REQUESTED",data={"target":target,"skill":skill}))
        await self.db.commit()
        if d.approval: return task
        try:
            task.response=await self.adapter.invoke(agent.endpoint,{"skill":skill,"arguments":args,
              "context":{"tenant_id":identity["tenant_id"],"caller_agent":identity["agent_id"]}})
            task.status="SUCCEEDED"
        except Exception as e:
            task.status="FAILED";task.response={"error":type(e).__name__}
        await self.db.commit()
        return task
