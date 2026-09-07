import sys

import requests
from bs4 import BeautifulSoup

DEFAULT_CURRENT_OCTET = "8"
DEFAULT_NEW_OCTET = "1"


def prompt_octet(message, default):
    while True:
        value = input(message) or default
        if value.isdigit() and 1 <= int(value) <= 254:
            return int(value)
        print(
            f"Invalid input: '{value}'. "
            "Please enter a number between 1 and 254."
        )


def build_xml_payload(octet):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<request>
<DhcpIPAddress>192.168.{octet}.1</DhcpIPAddress>
<DhcpLanNetmask>255.255.255.0</DhcpLanNetmask>
<DhcpStatus>1</DhcpStatus>
<DhcpStartIPAddress>192.168.{octet}.100</DhcpStartIPAddress>
<DhcpEndIPAddress>192.168.{octet}.200</DhcpEndIPAddress>
<DhcpLeaseTime>86400</DhcpLeaseTime>
<DnsStatus>1</DnsStatus>
<PrimaryDns>192.168.{octet}.1</PrimaryDns>
<SecondaryDns>192.168.{octet}.1</SecondaryDns>
</request>"""


def fetch_session_token(modem_ip):
    response = requests.get(
        f"http://{modem_ip}/api/webserver/SesTokInfo", timeout=10
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.content, "html.parser")
    ses_info = soup.find("sesinfo").text
    tok_info = soup.find("tokinfo").text
    return ses_info, tok_info


def change_ip_address():
    current_octet = prompt_octet(
        "Current IP address value? >192.168.?.1 (default:192.168.8.1): ",
        DEFAULT_CURRENT_OCTET,
    )
    modem_ip = f"192.168.{current_octet}.1"

    new_octet = prompt_octet(
        "New ip address range value? 192.168.?.1: ", DEFAULT_NEW_OCTET
    )

    headers = {
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,"
            "image/webp,image/apng,/;q=0.8,application/signed-exchange;"
            "v=b3;q=0.7"
        ),
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en-GB,en-US;q=0.9,en;q=0.8",
        "Cache-Control": "max-age=0",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "User-Agent": (
            "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
    }

    try:
        ses_info, tok_info = fetch_session_token(modem_ip)
        headers["__RequestVerificationToken"] = tok_info
        headers["Cookie"] = ses_info
        headers["Host"] = modem_ip

        response = requests.post(
            f"http://{modem_ip}/api/dhcp/settings",
            headers=headers,
            data=build_xml_payload(new_octet),
            timeout=10,
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as error:
        print(f"Failed to change the modem IP settings: {error}")
        return 1

    print(response.text)
    print(
        "Finished the change. Your device will now show up "
        "under the newly applied settings"
    )
    return 0


if __name__ == "__main__":
    sys.exit(change_ip_address())
