from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from typing import List, Dict, Optional
from datetime import date
from functools import lru_cache
import holidays
import pycountry
import os

# python-holidays exposes a few codes that pycountry doesn't recognise
# (Kosovo has no official ISO assignment; UK is an alias for GB).
_COUNTRY_NAME_OVERRIDES: Dict[str, str] = {
    "XK": "Kosovo",
    "UK": "United Kingdom",
}

# Per-IP rate limiter. Defaults are generous for a no-cache client but
# protect the free-tier instance from runaway loops or abuse.
limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute", "2000/hour"])

app = FastAPI(title="Local Holiday API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Allow the HTML client (served from any origin) to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


def _country_display_name(code: str) -> str:
    """Resolve a python-holidays country code to a human-readable English name."""
    if code in _COUNTRY_NAME_OVERRIDES:
        return _COUNTRY_NAME_OVERRIDES[code]
    record = pycountry.countries.get(alpha_2=code)
    return record.name if record else code


@lru_cache(maxsize=1)
def _build_country_catalog() -> List[Dict]:
    """
    Build a sorted catalog of every country python-holidays supports, with
    full English country names and (when available) named subdivisions.

    Subdivision names come from the holidays library's `subdivisions_aliases`
    map (which is `{name: code}`); we invert it. If a subdivision has no
    alias we fall back to the code as the display name.
    """
    supported = holidays.list_supported_countries()
    # python-holidays repeats every country under both alpha-2 and alpha-3;
    # keep only alpha-2 to avoid duplicates in the response.
    alpha2 = {code: subs for code, subs in supported.items() if len(code) == 2}

    catalog: List[Dict] = []
    seen_names: set = set()
    for code in sorted(alpha2):
        subs = alpha2[code]
        display_name = _country_display_name(code)
        # Dedupe alias codes that resolve to a country we've already added
        # (e.g. python-holidays exposes both `GB` and `UK` for United Kingdom).
        if display_name in seen_names:
            continue
        seen_names.add(display_name)
        country_entry: Dict = {
            "code": code,
            "name": display_name,
            "subdivisions": [],
        }
        if subs:
            try:
                instance = holidays.country_holidays(code)
                aliases = getattr(instance, "subdivisions_aliases", {}) or {}
            except Exception:
                aliases = {}
            # Invert alias map to {code: first-seen-name}; preserve subs order.
            code_to_name: Dict[str, str] = {}
            for name, sub_code in aliases.items():
                code_to_name.setdefault(sub_code, name)
            country_entry["subdivisions"] = [
                {"code": sub, "name": code_to_name.get(sub, sub)}
                for sub in subs
            ]
        catalog.append(country_entry)
    return catalog


def _fetch_holidays(country: str, years, subdiv: Optional[str]):
    kwargs = {"years": years, "categories": ("public",)}
    if subdiv:
        kwargs["subdiv"] = subdiv
    return holidays.country_holidays(country, **kwargs)


@app.get("/api/holidays")
@limiter.limit("120/minute")
def get_public_holidays(
    request: Request,
    country: str = Query(..., description="ISO 3166-1 alpha-2 country code (e.g., US, IL, DE)"),
    year: Optional[int] = Query(None, description="Single year. Ignored if from_date/to_date given."),
    from_date: Optional[date] = Query(None, description="Range start (YYYY-MM-DD), inclusive."),
    to_date: Optional[date] = Query(None, description="Range end (YYYY-MM-DD), inclusive."),
    subdiv: Optional[str] = Query(None, description="State/Province code (e.g., NY, BY)"),
) -> List[Dict[str, str]]:
    """
    Fetch only 'public' holidays — actual non-working days, not minor observances.

    Provide either:
      - `year=2026` for a single calendar year, OR
      - `from_date=YYYY-MM-DD&to_date=YYYY-MM-DD` for an arbitrary range (inclusive).
    """
    if from_date and to_date:
        if from_date > to_date:
            raise HTTPException(status_code=400, detail="from_date must be <= to_date")
        years = list(range(from_date.year, to_date.year + 1))
    elif from_date or to_date:
        raise HTTPException(status_code=400, detail="Provide both from_date and to_date, or neither.")
    elif year is not None:
        years = year
    else:
        raise HTTPException(status_code=400, detail="Provide either `year` or `from_date`+`to_date`.")

    try:
        regional_holidays = _fetch_holidays(country, years, subdiv)
    except NotImplementedError:
        raise HTTPException(
            status_code=400,
            detail=f"Country '{country}' or subdivision '{subdiv}' is not supported.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    items = sorted(regional_holidays.items())

    if from_date and to_date:
        items = [(dt, name) for dt, name in items if from_date <= dt <= to_date]

    return [{"date": dt.isoformat(), "name": name} for dt, name in items]


@app.get("/api/countries")
@limiter.limit("120/minute")
def list_countries(request: Request) -> List[Dict]:
    """
    Return every country supported by python-holidays, with full English
    names and a list of named subdivisions (empty when the country has none).

    Response shape:
        [
          {"code": "IL", "name": "Israel", "subdivisions": []},
          {"code": "US", "name": "United States",
           "subdivisions": [{"code": "AK", "name": "Alaska"}, ...]},
          ...
        ]
    """
    return _build_country_catalog()


# Serve the demo client at /
STATIC_DIR = os.path.join(os.path.dirname(__file__), "client")


@app.get("/")
def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


app.mount("/client", StaticFiles(directory=STATIC_DIR), name="client")
