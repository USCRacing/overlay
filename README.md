# Telemetry Video Overlay

Parse MoTeC `.ld` telemetry, preview overlays in the browser, and render MP4 overlays via Remotion.

## Architecture

- `telemetry-service` (FastAPI, port `8001`)
  - Reads `.ld` files and normalizes telemetry into a shared response shape.
  - GPS track and samples are generated here.
- `frontend` (React + Konva)
  - Uploads `.ld` files, previews overlays, edits layout.
  - Port `5173` in dev, `8080` in Docker.
- `render-service` (Node + Remotion, port `8002`)
  - Renders overlay-only MP4s using the same telemetry data.
- `packages/telemetry-core`
  - Shared interpolation utilities and telemetry types.

## Data Flow

1. Frontend uploads `.ld` to `telemetry-service`.
2. Telemetry service parses, resamples, and returns:
   - `samples` (time-aligned objects, used for GPS and per-frame values)
   - `track` (normalized GPS track)
   - `channels` (metadata)
   - `timebase` + `series` (optional per-channel series for graphs)
3. Frontend previews overlay using `telemetry-core` interpolation.
4. Render service receives a slim telemetry payload and produces MP4.

## Telemetry Parsing (Correct Implementation)

The `.ld` file is small on disk but expands in memory when resampled to a fixed rate and converted to Python lists. To keep RAM and CPU bounded while preserving GPS:

- Always resample to a fixed rate (`downsample` query param). Lower values reduce memory and CPU.
- Only build `series` for channels that the UI needs. GPS does not require full series.
- Keep `samples` as the primary source for GPS/preview. `series` is only for widget graphs.

The parser already supports modes that reflect the correct approach:

- `series=core` (default for frontend): only the channels used by the default widgets.
- `series=all`: full per-channel series (largest memory use).
- `series=none`: no per-channel series (smallest memory use).

## API

Telemetry service:

- `GET /api/health`
- `POST /api/telemetry/parse`
  - Multipart form: `file` (a `.ld` file)
  - Query params:
    - `downsample` (1-120, default `120`)
    - `series` (`all` | `core` | `none`, default `all`)

Render service:

- `POST /api/render`
  - JSON body:
    - `fps`
    - `durationInFrames`
    - `props.videoSrc`
    - `props.telemetry`
    - `props.layout`
    - `props.offset`

## Quick Start (Local)

From `overlay/`:

1. Install workspace dependencies:
   - `npm install`
2. Start telemetry service:
   - `cd telemetry-service`
   - `pip install -r requirements.txt`
   - `uvicorn app.main:app --reload --host 0.0.0.0 --port 8001`
3. Start frontend:
   - `npm run -w frontend dev`
4. Start render service:
   - `npm run -w render-service dev`

## Docker

From `overlay/`:

- `docker compose up --build`

Services:

- Frontend: `http://localhost:8080`
- Telemetry: `http://localhost:8001`
- Render: `http://localhost:8002`

## Performance Guidance

If you hit OOM or high CPU during parse:

- Lower `downsample` (e.g., `30` or `10`).
- Use `series=core` or `series=none` unless you need all channels.
- Keep `.ld` parsing in the telemetry service and only return the fields you actually render.

## Telemetry Parser Notes

`telemetry-service/app/ld_processor.py` loads a parser module in this order:

1. `LD_PARSER_PATH` env var (absolute path to `ldparser.py`)
2. `telemetry-service/app/ldparser.py`
3. `moteci2/ldparser.py` in parent directories

## Troubleshooting

- Exit code `137` means OOM. Reduce `downsample` or avoid `series=all`.
- If GPS is missing, confirm the `.ld` file has valid `lat/lng` channels.
- If the frontend shows no channels, ensure `telemetry-service` is reachable on `8001`.
