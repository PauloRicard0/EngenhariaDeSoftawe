"""Configuration for the local HTTP server and its IIS proxy."""

import argparse
import logging
import re
from ipaddress import IPv6Address, ip_address
from logging.handlers import RotatingFileHandler
from urllib.parse import urlsplit


PROXY_IP_HEADER = 'X-PCM-Client-IP'
DNS_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')


def https_origin(value):
    """Normalize the configured origin to the form sent by browsers."""
    error = argparse.ArgumentTypeError('Informe uma origem HTTPS, por exemplo https://pcm.empresa.example.')
    if any(c.isspace() or ord(c) < 32 or c in '\\?#' for c in value):
        raise error
    try:
        url = urlsplit(value)
        host, port = url.hostname, url.port
        if (url.scheme != 'https' or not host or port == 0 or url.path not in ('', '/') or
                not re.fullmatch(r'(?:\[[0-9a-fA-F:.]+\]|[^:\[\]@]+)(?::[0-9]+)?', url.netloc)):
            raise ValueError
        if url.netloc.startswith('['):
            host = f'[{IPv6Address(host).compressed}]'
        else:
            host = host.encode('idna').decode('ascii').lower()
            if len(host) > 253 or not all(DNS_LABEL.fullmatch(label) for label in host.removesuffix('.').split('.')):
                raise ValueError
    except ValueError:
        raise error from None
    return f'https://{host}' if port in (None, 443) else f'https://{host}:{port}'


def operational_origin(value, mode, bind=None):
    if mode != 'http':
        return https_origin(value)
    from hosting_manager import private_ipv4
    try:
        u = urlsplit(value)
        host = private_ipv4(u.hostname)
        if u.scheme != 'http' or u.username or u.password or u.query or u.fragment or u.path not in ('', '/') or u.port == 0 or (bind is not None and host != bind):
            raise ValueError
        if u.netloc != host + (f':{u.port}' if u.port is not None else ''):
            raise ValueError
        return f'http://{host}' + (f':{u.port}' if u.port not in (None, 80) else '')
    except (ValueError, TypeError, AttributeError):
        raise ValueError('HTTP operacional exige URL com IPv4 privado igual ao IP de escuta, sem caminho ou credenciais.') from None


def request_client_ip(peer, headers, proxy_enabled):
    """Use the IP that IIS writes after replacing the incoming header."""
    if proxy_enabled and peer == '127.0.0.1' and headers is not None:
        values = headers.get_all(PROXY_IP_HEADER, [])
        if len(values) == 1 and '%' not in values[0]:
            try:
                address = ip_address(values[0].strip())
            except ValueError:
                return peer
            if isinstance(address, IPv6Address) and address.ipv4_mapped:
                address = address.ipv4_mapped
            return str(address)
    return peer


def configure_server_logging(db_path):
    folder = db_path.resolve().parent / 'logs'
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / 'pcm.log', maxBytes=2 * 1024 * 1024, backupCount=5, encoding='utf-8')
    logging.basicConfig(
        level=logging.INFO, handlers=[handler],
        format='%(asctime)s %(levelname)s %(name)s %(message)s',
        datefmt='%Y-%m-%dT%H:%M:%S%z',
    )
