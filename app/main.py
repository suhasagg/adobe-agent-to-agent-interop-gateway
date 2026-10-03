from fastapi import FastAPI
from sqlalchemy import select
from app.db import Base,engine,Session
from app.models import Agent,Skill
from app.api import router as api
from app.mcp import router as mcp
app=FastAPI(title="Adobe Agent Interop Gateway",version="1.0.0")
app.include_router(api);app.include_router(mcp)
@app.on_event("startup")
async def startup():
    async with engine.begin() as c: await c.run_sync(Base.metadata.create_all)
    async with Session() as db:
        if not (await db.execute(select(Agent))).scalars().first():
            for name,provider,endpoint in [
              ("audience-agent","Adobe","http://mock-agents:9000/audience"),
              ("journey-agent","Adobe","http://mock-agents:9000/journey"),
              ("content-agent","Adobe","http://mock-agents:9000/content")]:
                a=Agent(tenant_id="acme",name=name,provider=provider,endpoint=endpoint)
                db.add(a);await db.flush()
                db.add(Skill(agent_id=a.id,name="analyze",description=f"Analyze using {name}",
                             input_schema={"type":"object"},risk="READ"))
            await db.commit()
@app.get("/health")
async def health(): return {"status":"ok"}
