# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Non-interactive CLI arguments (`--current-octet`, `--new-octet`, `--dhcp-start`, `--dhcp-end`, `--lease-time`, `--timeout`, `--dry-run`, `--force`) while preserving interactive mode by default.
- Detection of Huawei XML `<error><code>` responses returned on HTTP 200.
- `pyproject.toml` for editable/local CLI installation (`huawei-modem-ip`) and `ruff`/`pytest` configuration.
- Automated `pytest` test suite with mocked Huawei modem responses and PR #1 regression coverage.
- GitHub Actions CI (`ruff`, `pytest` across Python 3.10–3.13, `pip-audit`) and open-source governance files.

### Changed
- Replaced `BeautifulSoup` with Python's standard library `xml.etree.ElementTree`, eliminating `XMLParsedAsHTMLWarning` and reducing runtime dependencies to `requests` only.
- Trimmed `requirements.txt` to direct dependency `requests>=2.31.0,<3.0.0`.
- Hardened octet validation to strip whitespace and reject non-ASCII Unicode digits.

### Fixed
- Fixed hardcoded `Host: 192.168.8.1` header, added IP octet validation, added 10s request timeouts and clean error exit codes, dropped undeclared `lxml` dependency, and removed sensitive session/token console output (contributed by [@SadmaFaahiim](https://github.com/SadmaFaahiim) in PR #1).
