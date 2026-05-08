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

> **Free-tier note:** the service spins down after ~15 minutes of inactivity.
> The first request after sleep takes ~30 seconds (cold start). Subsequent requests
> respond in tens of milliseconds. Combine with **client-side yearly caching**
> (localStorage / IndexedDB) for zero perceived latency.

---

## API reference

### `GET /api/holidays`

Returns the public (non-working) holidays for a given country/year.
Minor observances (Lag B'Omer, Halloween, Valentine's Day, etc.) are filtered out
by passing `categories=("public",)` to the underlying library.

#### Query parameters

| Name      | Type   | Required | Example | Description                                                              |
|-----------|--------|----------|---------|--------------------------------------------------------------------------|
| `year`    | int    | yes      | `2026`  | Calendar year                                                            |
| `country` | string | yes      | `IL`    | ISO 3166-1 alpha-2 country code                                          |
| `subdiv`  | string | no       | `NY`    | Subdivision (US state, German Bundesland, UK constituent country, etc.)  |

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

| Status | Body                                      | Cause                                  |
|--------|-------------------------------------------|----------------------------------------|
| 400    | `{"detail": "Country '..' is not supported."}` | Unknown country code or subdivision    |
| 500    | `{"detail": "<message>"}`                 | Unexpected server error                |

#### Examples

```bash
# Israel 2026 — Hebrew calendar
curl "https://holiday-service-3lwd.onrender.com/api/holidays?year=2026&country=IL"

# US 2026 — federal holidays with observed weekend shifts
curl "https://holiday-service-3lwd.onrender.com/api/holidays?year=2026&country=US"

# Germany — Bavaria has Epiphany (Heilige Drei Könige), Berlin does not
curl "https://holiday-service-3lwd.onrender.com/api/holidays?year=2026&country=DE&subdiv=BY"
curl "https://holiday-service-3lwd.onrender.com/api/holidays?year=2026&country=DE&subdiv=BE"
```

#### Auto-generated docs

FastAPI exposes interactive OpenAPI docs:

* Swagger UI — <https://holiday-service-3lwd.onrender.com/docs>
* ReDoc      — <https://holiday-service-3lwd.onrender.com/redoc>

---

## Client integration pattern

Recommended: query the API **once per (country, year)** per user, cache locally for
that calendar year. Sample JS:

```js
async function getHolidays(country, year, subdiv) {
  const cacheKey = `holidays:${country}:${year}:${subdiv ?? ''}`;
  const cached = localStorage.getItem(cacheKey);
  if (cached) return JSON.parse(cached);

  const params = new URLSearchParams({ year, country });
  if (subdiv) params.set('subdiv', subdiv);

  const res = await fetch(`https://holiday-service-3lwd.onrender.com/api/holidays?${params}`);
  if (!res.ok) {
    // Graceful degradation — treat all days as workdays
    return [];
  }
  const data = await res.json();
  localStorage.setItem(cacheKey, JSON.stringify(data));
  return data;
}
```

CORS is open (`*`) — call from any origin.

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
2. **Client-side caching.** Cache responses per `(country, subdiv, year)` for the
   full calendar year. Minimizes load and removes cold-start pain on free tier.
3. **Graceful degradation.** Clients should fall back to "all days are workdays"
   if the API is unreachable, letting users mark availability manually.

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
