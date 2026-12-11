# Huawei USB Modem DHCP IP Configuration Tool (`MobileProxy`)

A lightweight Python CLI utility for changing the LAN DHCP subnet (`192.168.<octet>.1`) of **Huawei HiLink USB stick modems** so multiple modems can be connected to the same Linux host or Raspberry Pi without IP address conflicts.

---

## Why This Exists

Huawei HiLink USB modems present themselves as USB Ethernet adapters and ship with the same default LAN subnet (`192.168.8.1/24`). When you plug two or more modems into the same host (for example, when building a multi-modem proxy or LTE failover node), their subnets collide.

This tool talks directly to the modem's local HiLink XML API (`/api/webserver/SesTokInfo` and `/api/dhcp/settings`) to move each modem onto its own unique subnet (e.g., `192.168.11.1`, `192.168.12.1`, `192.168.13.1`).

---

## Architecture

```mermaid
sequenceDiagram
    participant CLI as huawei-modem-ip CLI
    participant Modem as Huawei HiLink Modem (192.168.X.1)
    CLI->>Modem: GET /api/webserver/SesTokInfo
    Modem-->>CLI: XML (SesInfo cookie + TokInfo CSRF token)
    CLI->>Modem: POST /api/dhcp/settings (XML payload + Host/Cookie/Token)
    Modem-->>CLI: XML (<response>OK</response>)
    Note over Modem: Modem reconfigures LAN to 192.168.Y.1/24
```

---

## Supported Hardware

| Modem Model | Mode | Status |
|---|---|---|
| Huawei E3131 | HiLink | Verified on original v0.1 script; updated CLI hardware re-test pending |
| Huawei E3372 / E3372h | HiLink | Verified on original v0.1 script; updated CLI hardware re-test pending |
| Huawei E3531 | HiLink | Verified on original v0.1 script; updated CLI hardware re-test pending |
| Other Huawei HiLink modems | HiLink | Untested; may require payload adjustment depending on firmware |

> **Verification scope:** The updated CLI, stdlib XML parser, Huawei `<error>` handling, and PR #1 hardening fixes are verified with automated mock-based `pytest` tests in CI. Physical modem re-validation of the updated CLI is pending.

> **Note:** Connect **one modem at a time** when changing its subnet so there is no IP ambiguity on `192.168.8.1`.

---

## Installation

Requires Python 3.10+ and `requests` (zero XML/C-extension dependencies — uses Python's standard library `xml.etree.ElementTree`).

```bash
git clone https://github.com/tohfaakib/MobileProxy.git
cd MobileProxy
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Or install runtime dependencies directly:

```bash
pip install -r requirements.txt
```

---

## Usage

### Interactive Mode (default)

```bash
python3 huawei_modem_dhcp_ip_range_change.py
# or, if installed with pip install -e .:
huawei-modem-ip
```

The tool prompts for the current third octet (default `8` → `192.168.8.1`) and the target third octet (e.g., `11` → `192.168.11.1`).

### Non-Interactive CLI Mode

```bash
# Preview the request without touching the modem
huawei-modem-ip --current-octet 8 --new-octet 11 --dry-run

# Apply subnet change from 192.168.8.1 to 192.168.11.1
huawei-modem-ip -c 8 -n 11

# Custom DHCP pool range and timeout
huawei-modem-ip -c 8 -n 12 --dhcp-start 50 --dhcp-end 150 --timeout 15
```

---

## Legitimate Use Cases & Responsible Use

This tool is intended for configuring hardware you own or are authorized to manage—such as multi-modem cellular testing labs, LTE failover setups, connectivity research, and self-hosted mobile proxy nodes. Always comply with applicable laws, carrier terms of service, and third-party policies.

---

## Development & Testing

Automated tests use mocked HTTP responses and require no physical modem:

```bash
pip install -e ".[dev]"
pytest -v --cov=huawei_modem_dhcp_ip_range_change --cov-report=term-missing
ruff check .
```

---

## Troubleshooting

- **`Huawei modem API returned error code 100003`:** Your modem firmware requires web UI login/authentication before modifying DHCP settings. Log in or adapt the auth flow for your firmware.
- **Connection timed out:** Confirm only one modem is plugged in and that you can reach `http://192.168.<current>.1/` in a browser or with `curl`.
- **Modem does not respond after update:** Unplug and re-plug the modem, or wait ~15 seconds for its DHCP server to lease a new IP on `192.168.<new>.x`.

---

## Related Projects

- **[mobile-proxy-daemon](https://github.com/tohfaakib/mobile-proxy-daemon)** (Go) — Self-healing Raspberry Pi orchestrator that manages HAProxy, 3proxy, Linux policy-based routing, and traffic-driven IP rotation across multiple Huawei HiLink modems configured with this tool.

---

## Credits & Acknowledgments

- Inspired by the Huawei E3372h-320 JavaScript configuration guide at [mobileproxy.space](https://mobileproxy.space/en/pages/configuring-the-e3372h-320-modem-to-work-with-mobile-proxies.html).
- Thanks to [@SadmaFaahiim](https://github.com/SadmaFaahiim) for PR #1 (dynamic `Host` header fix, input validation, timeouts, removing `lxml`, and stripping sensitive session/token debug output).
