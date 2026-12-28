from datetime import date

from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(title="SENSORE API", description="API for SENSORE project", version="1.0.0")

@app.get("/visitors")
def get_visitors(date: date, hour: int=0) -> JSONResponse:
    from src.sensor import visitor

    sim = visitor(avg_visitors=120, std_visitors=0.25, seed=2)
    visitors_count = sim.get_visitors(date, hour)

    return JSONResponse(content={"date": str(date), "hour": hour, "visitors": visitors_count})