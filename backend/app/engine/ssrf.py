import ipaddress
import socket
from urllib.parse import urlsplit


_METADATA_IPS = {ipaddress.ip_address("169.254.169.254")}


def validate_url(url: str) -> None:
    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Invalid URL") from exc

    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS URLs are allowed")
    if not hostname:
        raise ValueError("URL must include a hostname")

    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        try:
            resolved = socket.getaddrinfo(
                hostname,
                port or (443 if parsed.scheme.lower() == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        except OSError as exc:
            raise ValueError("URL hostname could not be resolved") from exc
        addresses = {ipaddress.ip_address(item[4][0].split("%", 1)[0]) for item in resolved}
    else:
        addresses = {literal_ip}

    if not addresses:
        raise ValueError("URL hostname did not resolve to an IP address")

    for address in addresses:
        checked_address = address
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            checked_address = address.ipv4_mapped
        if (
            address in _METADATA_IPS
            or checked_address in _METADATA_IPS
            or not checked_address.is_global
        ):
            raise ValueError("URL resolves to a non-public IP address")
