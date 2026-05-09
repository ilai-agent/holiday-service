# Holiday Service

A self-hosted, robust public holidays API for IL / US / EU and beyond.
Powered by [`python-holidays`](https://github.com/vacanza/python-holidays) and FastAPI.

> **Why?** Avoid third-party paid APIs. Calendars are mathematical (Gregorian / Hebrew),
> the `holidays` library is actively maintained, and self-hosting guarantees long-term
> availability for client apps.

---

## Live endpoint

After deploying to Render (see below), the API is reachable at:

```
https://holiday-service-3lwd.onrender.com
```

> **Free-tier note:** the service spins down after ~15 minutes of inactivity, but a
> server-side cron pings `/api/holidays` every 10 minutes to keep the instance warm.
> If the keep-warm ping ever lapses, the first request after sleep takes ~30 seconds
> (cold start). Subsequent requests respond in tens of milliseconds.
>
> **Rate limit:** 120 req/min and 2000 req/hour per IP (per `slowapi`). Returns
> `429 Too Many Requests` when exceeded. Far above any realistic browser-side load.

---

## API reference

### `GET /api/holidays`

Returns the public (non-working) holidays for a given country and time window.
Minor observances (Lag B'Omer, Halloween, Valentine's Day, etc.) are filtered out
by passing `categories=("public",)` to the underlying library.

#### Query parameters

You must supply **either** `year` **or** the pair `from_date`+`to_date`.

| Name        | Type   | Required          | Example       | Description                                                              |
|-------------|--------|-------------------|---------------|--------------------------------------------------------------------------|
| `country`   | string | yes               | `IL`          | ISO 3166-1 alpha-2 country code                                          |
| `year`      | int    | one of these two  | `2026`        | Single calendar year                                                     |
| `from_date` | date   | one of these two  | `2026-01-01`  | Range start, inclusive (`YYYY-MM-DD`). Must be paired with `to_date`.    |
| `to_date`   | date   | one of these two  | `2026-12-31`  | Range end, inclusive. Range may span multiple years.                     |
| `subdiv`    | string | no                | `NY`          | Subdivision (US state, German Bundesland, UK constituent country, etc.)  |

#### Response

`200 OK` — array of `{ date, name }` sorted ascending by date:

```json
[
  { "date": "2026-01-01", "name": "New Year's Day" },
  { "date": "2026-07-03", "name": "Independence Day (observed)" }
]
```

* `date` — ISO 8601 (`YYYY-MM-DD`).
* `name` — localized to the country's primary language. Israel returns Hebrew names
  (`פסח`, `יום העצמאות`, `ראש השנה`...). US/UK return English. Germany returns German.

#### Errors

| Status | Body                                                | Cause                                                                |
|--------|-----------------------------------------------------|----------------------------------------------------------------------|
| 400    | `{"detail": "Country '..' is not supported."}`      | Unknown country code or subdivision                                  |
| 400    | `{"detail": "Provide either 'year' or 'from_date'+'to_date'."}` | Neither `year` nor a complete range was supplied         |
| 400    | `{"detail": "Provide both from_date and to_date, or neither."}` | Only one of `from_date`/`to_date` supplied               |
| 400    | `{"detail": "from_date must be <= to_date"}`        | Inverted range                                                       |
| 429    | `{"error": "Rate limit exceeded: 120 per 1 minute"}`| Per-IP rate limit hit (120/min, 2000/hour)                           |
| 500    | `{"detail": "<message>"}`                           | Unexpected server error                                              |

#### Examples

```bash
# Single year — Israel 2026 (Hebrew calendar)
curl "https://holiday-service-3lwd.onrender.com/api/holidays?year=2026&country=IL"

# Single year — US 2026 (federal holidays with observed weekend shifts)
curl "https://holiday-service-3lwd.onrender.com/api/holidays?year=2026&country=US"

# Date range — only July 2026 in the US (returns Independence Day observed)
curl "https://holiday-service-3lwd.onrender.com/api/holidays?country=US&from_date=2026-07-01&to_date=2026-07-31"

# Range that spans calendar years — Christmas 2025 through New Year 2026
curl "https://holiday-service-3lwd.onrender.com/api/holidays?country=US&from_date=2025-12-20&to_date=2026-01-10"

# Subdivisions — Bavaria has Epiphany, Berlin does not
curl "https://holiday-service-3lwd.onrender.com/api/holidays?year=2026&country=DE&subdiv=BY"
curl "https://holiday-service-3lwd.onrender.com/api/holidays?year=2026&country=DE&subdiv=BE"
```

#### Auto-generated docs

FastAPI exposes interactive OpenAPI docs:

* Swagger UI — <https://holiday-service-3lwd.onrender.com/docs>
* ReDoc      — <https://holiday-service-3lwd.onrender.com/redoc>

---

### `GET /api/countries`

Returns the full catalog of supported countries with English names and named
subdivisions. Useful for populating a country/region picker in the client UI
without hard-coding country lists.

No query parameters. Result is cached in-process (`functools.lru_cache`) so
repeat calls are effectively free.

#### Response

`200 OK` — array of country objects, sorted by ISO code:

```json
[
  { "code": "AD", "name": "Andorra",
    "subdivisions": [
      { "code": "02", "name": "Canillo" },
      { "code": "03", "name": "Encamp" }
    ] },
  { "code": "IL", "name": "Israel", "subdivisions": [] },
  { "code": "US", "name": "United States",
    "subdivisions": [
      { "code": "AK", "name": "Alaska" },
      { "code": "AL", "name": "Alabama" }
    ] }
]
```

* `code` — ISO 3166-1 alpha-2 country code, suitable for the `country`
  parameter on `/api/holidays`.
* `name` — English country name (resolved via `pycountry`; Kosovo `XK`
  is hand-mapped). Alias codes such as `UK` (duplicate of `GB`) are deduped out.
* `subdivisions` — empty array when the country has no subdivisions in
  `python-holidays`. Otherwise a list of `{ code, name }` ready for a
  second-level picker; the `code` is suitable for the `subdiv` parameter
  on `/api/holidays`.

#### Example

```bash
curl "https://holiday-service-3lwd.onrender.com/api/countries"
```

---

## Client integration pattern

CORS is open (`*`) — call from any browser origin. Sample JS supporting both modes:

```js
const HOLIDAY_API = 'https://holiday-service-3lwd.onrender.com/api/holidays';

// By single year
async function getHolidaysByYear(country, year, subdiv) {
  const params = new URLSearchParams({ country, year });
  if (subdiv) params.set('subdiv', subdiv);
  const res = await fetch(`${HOLIDAY_API}?${params}`);
  if (!res.ok) return [];                    // graceful degradation
  return res.json();
}

// By arbitrary date range (inclusive)
async function getHolidaysByRange(country, fromDate, toDate, subdiv) {
  const params = new URLSearchParams({
    country,
    from_date: fromDate,                     // 'YYYY-MM-DD'
    to_date: toDate,
  });
  if (subdiv) params.set('subdiv', subdiv);
  const res = await fetch(`${HOLIDAY_API}?${params}`);
  if (!res.ok) return [];
  return res.json();
}
```

A keep-warm cron pings the service every 10 minutes, so cold-starts are not expected
during normal use. The client does not need to cache responses.

---

## Local development

```bash
# 1. clone & enter
git clone https://github.com/ilaiyomsh/holiday-service.git
cd holiday-service

# 2. venv + deps
python3 -m venv venv
source venv/bin/activate         # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 3. run
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 4. open
#    http://localhost:8000          ← demo client
#    http://localhost:8000/docs     ← Swagger UI
```

### Tests

```bash
pytest -v
```

Tests cover:
* Israel — Passover present, Lag B'Omer absent (public-only filtering).
* US — Independence Day shift to Friday 2026-07-03 (observed).
* Germany — regional differences between Bavaria and Berlin.
* Bad country code — returns 400.
* Date-range filtering — single month inclusive, multi-year span.
* Validation — missing range, partial range, inverted range all return 400.

---

## Deploying to Render (free tier)

This repo includes a `render.yaml` blueprint. One-time setup:

1. Push the repo to GitHub (it already is, if you're reading this).
2. Open <https://dashboard.render.com> → **New +** → **Blueprint**.
3. Connect this repo. Render reads `render.yaml` and creates the web service.
4. Wait ~3 minutes for the first build. Done.

After that, every push to `main` triggers an auto-deploy.

### Manual setup (without blueprint)

If you'd rather skip `render.yaml`:

| Field               | Value                                                  |
|---------------------|--------------------------------------------------------|
| Environment         | Python                                                 |
| Build command       | `pip install -r requirements.txt`                      |
| Start command       | `uvicorn main:app --host 0.0.0.0 --port $PORT`         |
| Health check path   | `/api/holidays?year=2026&country=US`                   |
| Python version      | `3.11.9`                                               |
| Plan                | Free                                                   |

---

## Long-term maintenance (the "20-year" protocol)

Calendars don't change, but legislation does. To stay accurate:

1. **Monthly dependency bump.** Schedule `pip install --upgrade holidays` (e.g. via
   GitHub Actions or Renovate). The `holidays` library tracks new global laws.
2. **Keep-warm cron.** A 10-minute ping prevents Render free-tier sleep. Move to
   a paid tier or UptimeRobot if the cron host ever goes away.
3. **Graceful degradation.** Clients should fall back to "all days are workdays"
   if the API is unreachable or returns 429, letting users mark availability manually.

---

## Project structure

```
holiday-service/
├── main.py             # FastAPI app — single endpoint + demo static client
├── test_holidays.py    # pytest suite
├── requirements.txt    # Python dependencies
├── render.yaml         # Render Blueprint (IaaC)
├── client/
│   └── index.html      # standalone demo UI calling the API
└── README.md
```

---

## License

MIT.
