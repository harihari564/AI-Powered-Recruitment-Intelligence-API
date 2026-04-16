from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import health, index, screen, interview, compare, comms, chat, shortlist, admin

app = FastAPI(title="TalentLens", version="1.0.0")

@app.exception_handler(Exception)
async def err(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"error":"Internal error","detail":str(exc),"status_code":500})

app.include_router(health.router)
app.include_router(index.router)
app.include_router(screen.router)
app.include_router(interview.router)
app.include_router(compare.router)
app.include_router(comms.router)
app.include_router(chat.router)
app.include_router(shortlist.router)
app.include_router(admin.router)
