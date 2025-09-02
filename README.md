## Repository Structure
- src/     # Library code (shared): telemetry, io, utils, schemas
- services/
  - client/            # Reads sources and sends via gRPC (python -m services.client)
  - ingest_services/   # Receives/validates/writes to DB (python -m services.ingest_services)
  - simulator/         # (planned) GPU fake data generator
- protos/              # .proto sources (+ generated code under protos)
- tests/               # Unit/integration/e2e tests (optional per-service tests inside services/*/tests)
- configs/             # Runtime config (YAML/ENV). Keep secrets out of git.
- docs/                # Architecture & runbooks (optional)
### Where to put new files?
- New shared logic → `src/telecrunch/<module>/`
- New schema JSON used at runtime → `src/telecrunch/schemas/`
- New service/daemon → `services/<name>/`
- New proto → `protos/*.proto` (generate to `protos/` or `protos/gen/`)
- Tests for library → `tests/unit` (mirror package path)
- Integration/E2E → `tests/integration` / `tests/e2e`