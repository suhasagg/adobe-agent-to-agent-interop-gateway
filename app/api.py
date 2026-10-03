from fastapi import APIRouter,Depends,Header,HTTPException
from pydantic import BaseModel,Field
from typing import Any
from app.db import Session
from app.security import identity
from app.registry import Registry
from app.service import InteropService
router=APIRouter(prefix="/v1")
class Delegate(BaseModel):
    target_agent:str
    skill:str
    arguments:dict[str,Any]=Field(default_factory=dict)
@router.get("/agents")
async def agents(i=Depends(identity)):
    async with Session() as db:
        xs=await Registry(db).discover(i["tenant_id"])
        return [{"name":x.name,"provider":x.provider,"trust":x.trust_level} for x in xs]
@router.post("/delegate")
async def delegate(body:Delegate,i=Depends(identity),x_idempotency_key:str=Header(...)):
    async with Session() as db:
        try: t=await InteropService(db).delegate(i,body.target_agent,body.skill,body.arguments,x_idempotency_key)
        except LookupError as e: raise HTTPException(404,str(e))
        except PermissionError as e: raise HTTPException(403,str(e))
        except RuntimeError as e: raise HTTPException(429,str(e))
        return {"task_id":str(t.id),"status":t.status,"response":t.response}
