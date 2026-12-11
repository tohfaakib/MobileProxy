from unittest.mock import MagicMock, patch

import pytest
import requests

import huawei_modem_dhcp_ip_range_change as mod

VALID_SES_TOK_XML = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b"<response><SesInfo>SessionID=SECRET_SESSION_VALUE</SesInfo>"
    b"<TokInfo>SECRET_TOKEN_VALUE</TokInfo></response>"
)
OK_XML = '<?xml version="1.0" encoding="UTF-8"?><response>OK</response>'
ERROR_XML = '<?xml version="1.0" encoding="UTF-8"?><error><code>125002</code></error>'


def _mock_response(*, content: bytes = b"", text: str = "", status_err: Exception | None = None):
    resp = MagicMock()
    resp.content = content
    resp.text = text
    if status_err is not None:
        resp.raise_for_status.side_effect = status_err
    else:
        resp.raise_for_status.return_value = None
    return resp


# --- Input Validation Tests ---


@pytest.mark.parametrize("raw,expected", [("1", 1), ("8", 8), (" 69 ", 69), ("254", 254)])
def test_parse_octet_valid(raw, expected):
    assert mod.parse_octet(raw) == expected


@pytest.mark.parametrize("raw", ["0", "255", "-1", "abc", "", "8.1", "²", "1000"])
def test_parse_octet_invalid(raw):
    with pytest.raises(ValueError):
        mod.parse_octet(raw)


def test_build_xml_payload_valid_and_invalid():
    xml = mod.build_xml_payload(69, dhcp_start=100, dhcp_end=200, lease_time=86400)
    assert "<DhcpIPAddress>192.168.69.1</DhcpIPAddress>" in xml
    assert "<DhcpStartIPAddress>192.168.69.100</DhcpStartIPAddress>" in xml
    assert "<DhcpEndIPAddress>192.168.69.200</DhcpEndIPAddress>" in xml

    with pytest.raises(ValueError):
        mod.build_xml_payload(0)
    with pytest.raises(ValueError):
        mod.build_xml_payload(10, dhcp_start=200, dhcp_end=100)
    with pytest.raises(ValueError):
        mod.build_xml_payload(10, lease_time=10)


# --- XML Parsing Tests ---


def test_parse_session_token_xml():
    ses, tok = mod.parse_session_token_xml(VALID_SES_TOK_XML)
    assert ses == "SessionID=SECRET_SESSION_VALUE"
    assert tok == "SECRET_TOKEN_VALUE"


def test_parse_session_token_xml_errors():
    with pytest.raises(mod.ModemAPIError, match="125002"):
        mod.parse_session_token_xml(ERROR_XML.encode())

    with pytest.raises(mod.ModemAPIError, match="missing SesInfo"):
        mod.parse_session_token_xml(b"<response><SesInfo>only</SesInfo></response>")

    with pytest.raises(mod.ModemAPIError, match="Failed to parse"):
        mod.parse_session_token_xml(b"<html>not valid xml")


def test_verify_dhcp_response_xml():
    mod.verify_dhcp_response_xml(OK_XML)
    with pytest.raises(mod.ModemAPIError, match="125002"):
        mod.verify_dhcp_response_xml(ERROR_XML)


# --- Regression Tests Covering PR #1 ---


def test_pr1_regression_dynamic_host_header_and_no_secret_output(capsys):
    get_resp = _mock_response(content=VALID_SES_TOK_XML)
    post_resp = _mock_response(text=OK_XML)

    with (
        patch("builtins.input", side_effect=["69", "79"]),
        patch("requests.get", return_value=get_resp) as mget,
        patch("requests.post", return_value=post_resp) as mpost,
    ):
        rc = mod.change_ip_address([])

    assert rc == 0
    assert mget.call_args.args[0] == "http://192.168.69.1/api/webserver/SesTokInfo"
    assert mget.call_args.kwargs["timeout"] == 10.0
    assert mpost.call_args.args[0] == "http://192.168.69.1/api/dhcp/settings"
    assert mpost.call_args.kwargs["timeout"] == 10.0
    assert mpost.call_args.kwargs["headers"]["Host"] == "192.168.69.1"
    assert mpost.call_args.kwargs["headers"]["Cookie"] == "SessionID=SECRET_SESSION_VALUE"
    assert mpost.call_args.kwargs["headers"]["__RequestVerificationToken"] == "SECRET_TOKEN_VALUE"

    captured = capsys.readouterr()
    assert "SECRET_SESSION_VALUE" not in captured.out
    assert "SECRET_TOKEN_VALUE" not in captured.out


def test_pr1_regression_reprompts_on_invalid_input():
    get_resp = _mock_response(content=VALID_SES_TOK_XML)
    post_resp = _mock_response(text=OK_XML)

    with (
        patch("builtins.input", side_effect=["0", "255", "abc", "²", "8", "12"]),
        patch("requests.get", return_value=get_resp),
        patch("requests.post", return_value=post_resp),
    ):
        rc = mod.change_ip_address([])

    assert rc == 0


def test_pr1_regression_network_error_returns_nonzero(capsys):
    with patch("requests.get", side_effect=requests.exceptions.ConnectTimeout("timed out")):
        rc = mod.change_ip_address(["--current-octet", "8", "--new-octet", "12"])

    assert rc == 1
    assert "Failed to change the modem IP settings" in capsys.readouterr().err


# --- Non-Interactive CLI & Error Handling Tests ---


def test_cli_dry_run_makes_no_network_calls(capsys):
    with patch("requests.get") as mget, patch("requests.post") as mpost:
        rc = mod.change_ip_address(["-c", "8", "-n", "69", "--dry-run"])

    assert rc == 0
    mget.assert_not_called()
    mpost.assert_not_called()
    out = capsys.readouterr().out
    assert "http://192.168.8.1/api/dhcp/settings" in out
    assert "<DhcpIPAddress>192.168.69.1</DhcpIPAddress>" in out


def test_cli_rejects_same_subnet_without_force(capsys):
    rc = mod.change_ip_address(["-c", "8", "-n", "8"])
    assert rc == 2
    assert "--force" in capsys.readouterr().err


def test_cli_huawei_error_xml_on_http_200_fails(capsys):
    get_resp = _mock_response(content=VALID_SES_TOK_XML)
    post_resp = _mock_response(text=ERROR_XML)

    with (
        patch("requests.get", return_value=get_resp),
        patch("requests.post", return_value=post_resp),
    ):
        rc = mod.change_ip_address(["-c", "8", "-n", "69"])

    assert rc == 1
    assert "125002" in capsys.readouterr().err


def test_keyboard_interrupt_returns_130():
    with patch("builtins.input", side_effect=KeyboardInterrupt):
        rc = mod.change_ip_address([])
    assert rc == 130
