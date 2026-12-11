#!/usr/bin/env python3
"""Huawei HiLink USB modem DHCP subnet configuration utility.

Changes a Huawei HiLink USB modem's LAN IP subnet (192.168.<octet>.1) so
multiple modems can operate simultaneously on the same host without IP
conflicts. Supports both interactive prompts and non-interactive CLI flags.
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET

import requests

DEFAULT_CURRENT_OCTET = 8
DEFAULT_NEW_OCTET = 1
DEFAULT_DHCP_START = 100
DEFAULT_DHCP_END = 200
DEFAULT_LEASE_TIME = 86400
DEFAULT_TIMEOUT = 10.0

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


class ModemAPIError(RuntimeError):
    """Raised when the modem returns an invalid or error XML response."""


def parse_octet(raw: str) -> int:
    """Parse and validate a third IPv4 octet (ASCII integer in 1..254)."""
    cleaned = raw.strip()
    if not (cleaned.isascii() and cleaned.isdigit()):
        raise ValueError(
            f"Invalid octet {raw!r}: must be an integer between 1 and 254."
        )
    value = int(cleaned)
    if not (1 <= value <= 254):
        raise ValueError(
            f"Invalid octet {value}: must be an integer between 1 and 254."
        )
    return value


def prompt_octet(message: str, default: int) -> int:
    """Interactively prompt for a valid octet between 1 and 254."""
    while True:
        raw = input(message).strip()
        if not raw:
            return default
        try:
            return parse_octet(raw)
        except ValueError as err:
            print(err)


def build_xml_payload(
    octet: int,
    dhcp_start: int = DEFAULT_DHCP_START,
    dhcp_end: int = DEFAULT_DHCP_END,
    lease_time: int = DEFAULT_LEASE_TIME,
) -> str:
    """Build the Huawei HiLink /api/dhcp/settings XML payload."""
    if not (1 <= octet <= 254):
        raise ValueError(f"octet must be between 1 and 254, got {octet}")
    if not (2 <= dhcp_start <= 254 and 2 <= dhcp_end <= 254 and dhcp_start <= dhcp_end):
        raise ValueError(
            f"Invalid DHCP range {dhcp_start}-{dhcp_end}: must satisfy 2 <= start <= end <= 254"
        )
    if lease_time < 60:
        raise ValueError(f"lease_time must be >= 60 seconds, got {lease_time}")

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<request>
<DhcpIPAddress>192.168.{octet}.1</DhcpIPAddress>
<DhcpLanNetmask>255.255.255.0</DhcpLanNetmask>
<DhcpStatus>1</DhcpStatus>
<DhcpStartIPAddress>192.168.{octet}.{dhcp_start}</DhcpStartIPAddress>
<DhcpEndIPAddress>192.168.{octet}.{dhcp_end}</DhcpEndIPAddress>
<DhcpLeaseTime>{lease_time}</DhcpLeaseTime>
<DnsStatus>1</DnsStatus>
<PrimaryDns>192.168.{octet}.1</PrimaryDns>
<SecondaryDns>192.168.{octet}.1</SecondaryDns>
</request>"""


def _check_huawei_xml_error(root: ET.Element) -> None:
    """Raise ModemAPIError if the Huawei XML root represents an <error> response."""
    if root.tag.lower() == "error":
        code = (root.findtext("code") or "").strip() or "unknown"
        message = (root.findtext("message") or "").strip()
        detail = f" ({message})" if message else ""
        raise ModemAPIError(f"Huawei modem API returned error code {code}{detail}")


def _find_child_text_ci(root: ET.Element, tag_name: str) -> str:
    """Find direct child text matching tag_name case-insensitively."""
    target = tag_name.lower()
    for child in root:
        if child.tag.lower() == target and child.text:
            return child.text.strip()
    return ""


def parse_session_token_xml(xml_bytes: bytes) -> tuple[str, str]:
    """Extract (SesInfo, TokInfo) from a Huawei /api/webserver/SesTokInfo response."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as err:
        raise ModemAPIError(f"Failed to parse SesTokInfo XML: {err}") from err

    _check_huawei_xml_error(root)

    ses_info = _find_child_text_ci(root, "SesInfo")
    tok_info = _find_child_text_ci(root, "TokInfo")
    if not ses_info or not tok_info:
        raise ModemAPIError("Modem response missing SesInfo or TokInfo fields")
    return ses_info, tok_info


def verify_dhcp_response_xml(xml_text: str) -> None:
    """Validate that the /api/dhcp/settings response does not contain a Huawei <error>."""
    cleaned = xml_text.strip()
    if not cleaned:
        return
    try:
        root = ET.fromstring(cleaned)
    except ET.ParseError as err:
        raise ModemAPIError(f"Unexpected non-XML response from modem: {err}") from err
    _check_huawei_xml_error(root)


def fetch_session_token(modem_ip: str, timeout: float = DEFAULT_TIMEOUT) -> tuple[str, str]:
    """Fetch session cookie and CSRF verification token from the Huawei modem."""
    response = requests.get(
        f"http://{modem_ip}/api/webserver/SesTokInfo",
        timeout=timeout,
    )
    response.raise_for_status()
    return parse_session_token_xml(response.content)


def apply_dhcp_subnet(
    current_octet: int,
    new_octet: int,
    *,
    dhcp_start: int = DEFAULT_DHCP_START,
    dhcp_end: int = DEFAULT_DHCP_END,
    lease_time: int = DEFAULT_LEASE_TIME,
    timeout: float = DEFAULT_TIMEOUT,
) -> str:
    """Send the DHCP subnet update to a Huawei HiLink modem and return its response text."""
    modem_ip = f"192.168.{current_octet}.1"
    payload = build_xml_payload(
        new_octet,
        dhcp_start=dhcp_start,
        dhcp_end=dhcp_end,
        lease_time=lease_time,
    )

    ses_info, tok_info = fetch_session_token(modem_ip, timeout=timeout)
    headers = {
        "Accept": "application/xml, text/xml, */*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en-US,en;q=0.8",
        "Cache-Control": "max-age=0",
        "Connection": "keep-alive",
        "Content-Type": "text/xml; charset=UTF-8",
        "__RequestVerificationToken": tok_info,
        "Cookie": ses_info,
        "Host": modem_ip,
        "User-Agent": USER_AGENT,
    }

    response = requests.post(
        f"http://{modem_ip}/api/dhcp/settings",
        headers=headers,
        data=payload,
        timeout=timeout,
    )
    response.raise_for_status()
    verify_dhcp_response_xml(response.text)
    return response.text


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="huawei-modem-ip",
        description=(
            "Configure the LAN DHCP subnet (192.168.<octet>.1) of a Huawei "
            "HiLink USB stick modem so multiple modems can coexist without IP conflicts."
        ),
    )
    parser.add_argument(
        "-c",
        "--current-octet",
        type=parse_octet,
        default=None,
        help=(
            "Current third octet of the modem IP (192.168.<octet>.1). "
            "Default in interactive mode: 8."
        ),
    )
    parser.add_argument(
        "-n",
        "--new-octet",
        type=parse_octet,
        default=None,
        help="Target third octet for the modem IP (192.168.<octet>.1).",
    )
    parser.add_argument(
        "--dhcp-start",
        type=int,
        default=DEFAULT_DHCP_START,
        help=f"DHCP pool start host octet (default: {DEFAULT_DHCP_START}).",
    )
    parser.add_argument(
        "--dhcp-end",
        type=int,
        default=DEFAULT_DHCP_END,
        help=f"DHCP pool end host octet (default: {DEFAULT_DHCP_END}).",
    )
    parser.add_argument(
        "--lease-time",
        type=int,
        default=DEFAULT_LEASE_TIME,
        help=f"DHCP lease duration in seconds (default: {DEFAULT_LEASE_TIME}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"HTTP request timeout in seconds (default: {DEFAULT_TIMEOUT}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the target URL and XML payload without sending any network request.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow applying even when current and new octets are identical.",
    )
    return parser


def change_ip_address(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning process exit code (0 on success, non-zero on error)."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.timeout <= 0:
        print("Error: --timeout must be greater than 0.", file=sys.stderr)
        return 2

    try:
        current_octet = (
            args.current_octet
            if args.current_octet is not None
            else prompt_octet(
                "Current IP address value? 192.168.?.1 "
                f"(default: 192.168.{DEFAULT_CURRENT_OCTET}.1): ",
                DEFAULT_CURRENT_OCTET,
            )
        )
        new_octet = (
            args.new_octet
            if args.new_octet is not None
            else prompt_octet(
                "New IP address range value? 192.168.?.1 "
                f"(default: 192.168.{DEFAULT_NEW_OCTET}.1): ",
                DEFAULT_NEW_OCTET,
            )
        )
    except (KeyboardInterrupt, EOFError):
        print("\nAborted.", file=sys.stderr)
        return 130

    if current_octet == new_octet and not args.force:
        print(
            f"Current and new subnet are both 192.168.{current_octet}.1. "
            "Pass --force to apply anyway.",
            file=sys.stderr,
        )
        return 2

    try:
        payload = build_xml_payload(
            new_octet,
            dhcp_start=args.dhcp_start,
            dhcp_end=args.dhcp_end,
            lease_time=args.lease_time,
        )
    except ValueError as err:
        print(f"Invalid configuration: {err}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(f"[dry-run] Target modem: http://192.168.{current_octet}.1/api/dhcp/settings")
        print(payload)
        return 0

    try:
        response_text = apply_dhcp_subnet(
            current_octet,
            new_octet,
            dhcp_start=args.dhcp_start,
            dhcp_end=args.dhcp_end,
            lease_time=args.lease_time,
            timeout=args.timeout,
        )
    except (requests.exceptions.RequestException, ModemAPIError) as error:
        print(f"Failed to change the modem IP settings: {error}", file=sys.stderr)
        return 1

    print(response_text)
    print(
        f"Finished changing modem subnet from 192.168.{current_octet}.1 "
        f"to 192.168.{new_octet}.1. Your device will reconnect under the new subnet."
    )
    return 0


if __name__ == "__main__":
    sys.exit(change_ip_address())
