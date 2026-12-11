# Contributing to `MobileProxy`

Contributions, bug reports, and firmware compatibility reports are welcome!

## Development Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run unit tests with coverage
pytest -v --cov=huawei_modem_dhcp_ip_range_change --cov-report=term-missing

# Lint
ruff check .
```

All automated tests use mocked HTTP responses and run without a physical modem.

## Pull Request Guidelines

1. Keep the utility lightweight — avoid adding dependencies beyond `requests` unless essential.
2. Add tests in `tests/` for any new CLI flag, parser edge case, or bug fix.
3. Note in your PR description whether changes were verified with mocks only or also against a physical Huawei modem (and include model/firmware if tested).
4. Never print or commit session tokens or personal network details.
