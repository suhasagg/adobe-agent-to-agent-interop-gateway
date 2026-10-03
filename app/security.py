import hashlib,hmac,json
from fastapi import Header,HTTPException
from app.config import settings
def digest(v:dict)->str:
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":")).encode()).hexdigest()
async def identity(x_agent_id:str=Header(...),x_tenant_id:str=Header(...),x_a2a_secret:str=Header(...)):
    if not hmac.compare_digest(x_a2a_secret,settings.a2a_shared_secret):
        raise HTTPException(401,"invalid agent credential")
    return {"agent_id":x_agent_id,"tenant_id":x_tenant_id}
