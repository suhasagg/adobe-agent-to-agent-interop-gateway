import time
import redis.asyncio as redis
from app.config import settings
r=redis.from_url(settings.redis_url,decode_responses=True)
async def permit(key:str,limit=120,window=60):
    b=int(time.time()//window); k=f"a2arl:{key}:{b}"
    n=await r.incr(k)
    if n==1: await r.expire(k,window+2)
    return n<=limit
