# Security Policy

## Reporting a Vulnerability

Please do not open a public issue for security vulnerabilities. Report them privately via GitHub's Security Advisories tab on this repository or via https://tohfaakib.com/.

## Safe Usage Notes

- Only run this utility against Huawei modems you own or are authorized to manage.
- Session cookies (`SesInfo`) and CSRF tokens (`TokInfo`) are never printed to stdout/stderr.
- Use `--dry-run` first to inspect the target URL and XML payload before modifying modem settings.
