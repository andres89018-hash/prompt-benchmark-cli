# AGENTS.md

- **Stack**: Python >=3.9, stdlib only (0 external deps).
- **Layout**: `src/pbench/` (`auditor.py`, `cli.py`, `__main__.py`), `tests/test_pbench.py`, `examples/`.
- **CLI**: `pbench audit <file> [--json] [--fail-below <score>]` | `pbench diff <v1> <v2> [--json]`.
- **Tests**: `PYTHONPATH=src python -m unittest discover -s tests -v`
- **Rules**: Keep 0 external dependencies; preserve the 6 scored prompt dimensions and deterministic offline scoring.
