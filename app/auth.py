import os
from fastapi import Header, HTTPException
from dotenv import load_dotenv
load_dotenv()

def require_api_key(x_api_key: str = Header(None)):
    keys = [k.strip() for k in os.getenv("API_KEYS","").split(",") if k.strip()]
    if not x_api_key or x_api_key not in keys:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")
    return x_api_key

def require_admin_key(x_api_key: str = Header(None), x_admin_key: str = Header(None)):
    require_api_key(x_api_key)
    if not x_admin_key or x_admin_key != os.getenv("ADMIN_KEY",""):
        raise HTTPException(status_code=403, detail="Invalid or missing X-Admin-Key")
    return x_admin_key
