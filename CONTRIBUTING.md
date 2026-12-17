# Contributing

DMAC is built by **one lead developer**. Club members take part as **mini helpers** (see the [README](README.md#team-and-roles)). This file explains how work flows so the process is easy to learn from.

## For the lead developer

### Workflow (one small step at a time)
1. Open an **issue** describing the step.
2. Create a branch: `feature/<short-name>` (example: `feature/severity-engine`).
3. Make small commits: `type: short summary` (`feat`, `fix`, `docs`, `test`, `refactor`, `data`).
4. Open a **pull request** linked to the issue and describe what changed and why.
5. Merge to `main`, then add a short entry to [`docs/devlog.md`](docs/devlog.md).

`main` is always working. Do not commit directly to it.

### Rules that protect the project
1. **The event schema is a contract.** Change `src/dmac/events/schema.py` only through a reviewed pull request, and note the change in the devlog.
2. **No large files in git.** Datasets and model weights stay out of the repository. Document how to obtain them in `docs/`.
3. **Numbers come from code.** Severity and priority are computed by `src/dmac/assessment`, never by the LLM.
4. **Every module ships with tests** in `tests/unit` and, where useful, a demo notebook in `notebooks/`.
5. **Write for learners.** Small functions, clear names, comments that explain *why*.

### Local setup
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
```

## For mini helpers

You do not need to write code to take part. Helpful things to do:

- **Follow and ask:** read the devlog and notebooks, and open an issue labelled `question` for anything unclear.
- **Docs readers:** comment on unclear or confusing parts of the README, overview or devlog.
- **Scenario idea providers:** open an issue describing a realistic disaster scenario or edge case in plain words.
- **Demo testers:** run a demo notebook and report what confused you or broke.

Please do not push to `main`. Use issues and comments, and the lead will take it from there.
