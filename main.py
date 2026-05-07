from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from typing import List, Dict, Optional
import holidays
import os

app = FastAPI(title="Local Holiday API")

# Allow the HTML client (served from any origin) to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/holidays")
def get_public_holidays(
    year: int = Query(..., description="The year to fetch holidays for"),
    country: str = Query(..., description="ISO 3166-1 alpha-2 country code (e.g., US, IL, DE)"),
    subdiv: Optional[str] = Query(None, description="State/Province code (e.g., NY, BY)"),
) -> List[Dict[str, str]]:
    """Fetch only 'public' holidays — actual non-working days, not minor observances."""
    try:
        kwargs = {"years": year, "categories": ("public",)}
        if subdiv:
            kwargs["subdiv"] = subdiv

        regional_holidays = holidays.country_holidays(country, **kwargs)

        return [
            {"date": dt.isoformat(), "name": name}
            for dt, name in sorted(regional_holidays.items())
        ]

    except NotImplementedError:
        raise HTTPException(
            status_code=400,
            detail=f"Country '{country}' or subdivision '{subdiv}' is not supported.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Serve the demo client at /
STATIC_DIR = os.path.join(os.path.dirname(__file__), "client")


@app.get("/")
def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


app.mount("/client", StaticFiles(directory=STATIC_DIR), name="client")
