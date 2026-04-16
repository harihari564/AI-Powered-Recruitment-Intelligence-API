import os, json, hashlib, redis
from dotenv import load_dotenv
load_dotenv()

TTLS = {"screen":1200,"interview-pack":1800,"compare":900,"comms":3600}

def _r():
    return redis.from_url(os.getenv("REDIS_URL","redis://localhost:6379"), decode_responses=True)

def make_key(a, b, ep):
    return "tl:" + hashlib.sha256(f"{a.lower()}:{b.lower()}:{ep.lower()}".encode()).hexdigest()

def get_cached(key):
    try:
        r = _r(); val = r.get(key)
        if val:
            ttl = r.ttl(key)
            age = TTLS.get("screen",1200) - ttl
            return json.loads(val), max(0,age)
    except: pass
    return None, None

def set_cached(key, data, ep):
    try: _r().setex(key, TTLS.get(ep,1200), json.dumps(data))
    except: pass

def invalidate_candidate(cid):
    try:
        r = _r(); deleted = 0; cursor = 0
        while True:
            cursor, keys = r.scan(cursor, match="tl:*", count=100)
            for k in keys:
                val = r.get(k)
                if val and cid.lower() in val.lower():
                    r.delete(k); deleted += 1
            if cursor == 0: break
        return deleted
    except: return 0

def flush_all():
    try:
        r = _r(); deleted = 0; cursor = 0
        while True:
            cursor, keys = r.scan(cursor, match="tl:*", count=100)
            for k in keys: r.delete(k); deleted += 1
            if cursor == 0: break
        return deleted
    except: return 0

def redis_ok():
    try: _r().ping(); return True
    except: return False

def incr(ep):
    try: _r().incr(f"usage:{ep}")
    except: pass

def get_usage():
    try:
        r = _r()
        return {k.replace("usage:",""):int(r.get(k) or 0) for k in r.keys("usage:*")}
    except: return {}
