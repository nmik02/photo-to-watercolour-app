# Watercolour

Turn a photo into a watercolour painting. Upload a PNG or JPEG in the browser and download the painted result.

- **Frontend:** React + Vite (`src/`)
- **Backend:** FastAPI + OpenCV (`servers/`), exposing `POST /watercolour`
- **Limits:** PNG/JPEG only, up to 10 MB, 8000 px per side and 40 megapixels

## Run with Docker

```
docker compose up --build
```

Open http://localhost:5173. nginx serves the frontend and proxies `/api/*` to the backend (see `nginx.conf`).
The backend's interactive docs are at http://localhost:8080/docs.

## Run locally

Backend (needs [uv](https://docs.astral.sh/uv/)):

```
cd servers
uv run uvicorn main:app --port 8080 --reload
```

Frontend, in a second terminal:

```
npm install
npm run dev
```

Open the URL Vite prints. In dev, Vite proxies `/api/*` to `localhost:8080` (see `vite.config.js`).

## Command-line use

```
cd servers
uv run python watercolour.py input.jpg output.png
```

## License

MIT, see [LICENSE](LICENSE).
