# Contributing

## Branching
- `main` is always working. Never commit directly to it.
- Create branches as `feature/<workstream>-<short-name>` (example: `feature/ws2-flood-segmentation`).
- Open a pull request and get at least one review before merging.

## Rules that protect the whole team
1. **The event schema is a contract.** Any change to `src/dmac/events/schema.py` needs a pull request that all workstream owners approve.
2. **No large files in git.** Datasets and model weights stay out of the repository. Document how to obtain them in `docs/`.
3. **Numbers come from code.** Severity and priority are computed by `src/dmac/assessment`, never by the LLM.
4. **Every module ships with tests** in `tests/unit`.
5. **Commit messages:** `type: short summary` (`feat`, `fix`, `docs`, `test`, `refactor`, `data`).

## Local setup
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
```
