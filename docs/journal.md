# Journal

## 2026-11-28: Phase 0
- Built: repo layout, Pagila in Docker on port 5433, Python 3.11 venv, connection check script.
- Problem avoided: Git on Windows converts line endings to CRLF. Pagila's container runs a
  .sh startup script, and CRLF line endings break shell scripts on Linux, which would have
  stopped the data load. Cloned with `-c core.autocrlf=false` to keep the original line endings.
- Noticed: 51,805 rentals but 51,061 payments. To investigate in Phase 1.