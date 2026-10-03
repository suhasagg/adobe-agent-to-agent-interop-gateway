from sqlalchemy import select
from app.models import Agent,Skill
class Registry:
    def __init__(self,db): self.db=db
    async def discover(self,tenant):
        q=select(Agent).where(Agent.tenant_id==tenant,Agent.enabled.is_(True))
        return (await self.db.execute(q)).scalars().all()
    async def resolve(self,tenant,agent_name,skill_name):
        q=(select(Agent,Skill).join(Skill,Skill.agent_id==Agent.id).where(
          Agent.tenant_id==tenant,Agent.name==agent_name,Agent.enabled.is_(True),
          Skill.name==skill_name,Skill.enabled.is_(True)))
        return (await self.db.execute(q)).first()
