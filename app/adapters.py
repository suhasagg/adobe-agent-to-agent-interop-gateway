import httpx
class A2AAdapter:
    async def invoke(self,endpoint:str,task:dict):
        # Production adapters should implement the exact protocol/version negotiated
        # with each target agent and use workload identity/mTLS rather than shared secrets.
        async with httpx.AsyncClient(timeout=45) as c:
            r=await c.post(endpoint,json=task)
            r.raise_for_status()
            return r.json()
