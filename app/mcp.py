from fastapi import APIRouter,Depends
from pydantic import BaseModel
from typing import Any
from app.security import identity
from app.db import Session
from app.registry import Registry
router=APIRouter()
class RPC(BaseModel):
    jsonrpc:str="2.0"; id:str|int|None=None; method:str; params:dict[str,Any]={}
@router.post("/mcp")
async def mcp(req:RPC,i=Depends(identity)):
    async with Session() as db:
        if req.method=="initialize":
            result={"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"agent-interop-gateway","version":"1.0"}}
        elif req.method=="tools/list":
            agents=await Registry(db).discover(i["tenant_id"])
            result={"tools":[{"name":f"delegate.{a.name}","description":f"Delegate to {a.name} ({a.provider})",
                              "inputSchema":{"type":"object"}} for a in agents]}
        else:
            return {"jsonrpc":"2.0","id":req.id,"error":{"code":-32601,"message":"method not found"}}
        return {"jsonrpc":"2.0","id":req.id,"result":result}
