"""One bounded, unauthenticated HTTPS JSON read; reached only through ``run_api_check``.

No redirect is followed, no proxy or credential is used, and only public
addresses are contacted. A source that needs a key fails as ``access_denied``
until a reviewed contract and secret handling exist.
"""
import http.client
import io
import ipaddress
import socket
import ssl
import time
from email.utils import parsedate_to_datetime
from random import SystemRandom
from urllib.parse import urlencode, urlsplit

from django.utils import timezone

from .parsing import MAX_FILE_BYTES

TIMEOUT_SECONDS = 20
TOTAL_SECONDS = 60
TRIES = 3
BACKOFF_BASE = 2
BACKOFF_CAP = 60
RETRY_AFTER_CAP = 24 * 3600
TRANSIENT_STATUSES = frozenset({429, 500, 502, 503, 504})
USER_AGENT = 'Daroobank-source-check/1'
_random = SystemRandom()


class SourceUnavailable(Exception):
    """A failed read. ``retry_after`` is None when repeating it cannot help."""

    def __init__(self, code, retry_after=None):
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


def _public_address(host, port):
    """Resolve once and connect to that address, so a name cannot point inside."""
    found = [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    try:
        addresses = [ipaddress.ip_address(address) for address in found]
    except ValueError:
        raise SourceUnavailable('address_not_public') from None
    if not addresses or any(not address.is_global for address in addresses):
        raise SourceUnavailable('address_not_public')
    return found[0]


class _DeadlineReader(io.RawIOBase):
    """Bound the whole response, headers included; a socket timeout only bounds each wait."""

    def __init__(self, raw, sock):
        self._raw, self._sock, self._deadline = raw, sock, time.monotonic() + TOTAL_SECONDS

    def readable(self):
        return True

    def readinto(self, buffer):
        remaining = self._deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        self._sock.settimeout(min(TIMEOUT_SECONDS, remaining))
        return self._raw.readinto(buffer)

    def close(self):
        self._raw.close()
        super().close()


class _BoundedResponse(http.client.HTTPResponse):
    def __init__(self, sock, *args, **kwargs):
        super().__init__(sock, *args, **kwargs)
        self.fp = io.BufferedReader(_DeadlineReader(self.fp.detach(), sock))


class _PinnedConnection(http.client.HTTPSConnection):
    response_class = _BoundedResponse

    def connect(self):
        raw = socket.create_connection((_public_address(self.host, self.port), self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


def _retry_after(value):
    """Seconds from either header form, capped; unreadable values fall back to normal backoff."""
    if not value:
        return 0
    try:
        seconds = int(value) if value.isascii() and value.isdigit() else (
            parsedate_to_datetime(value) - timezone.now()).total_seconds()
    except (TypeError, ValueError, OverflowError):
        return 0
    return min(max(seconds, 0), RETRY_AFTER_CAP)


def _read(response):
    chunks, size = [], 0
    while chunk := response.read1(65536):
        chunks.append(chunk)
        size += len(chunk)
        if size > MAX_FILE_BYTES:
            raise SourceUnavailable('file_too_large')
    if response.length:
        raise SourceUnavailable('truncated_response', 0)
    return b''.join(chunks)


def fetch_page(endpoint_url, cursor=''):
    """Return the body of one page or raise ``SourceUnavailable`` with a fixed code."""
    parts = urlsplit(endpoint_url)
    target = (parts.path or '/') + ('?' + urlencode({'cursor': cursor}) if cursor else '')
    connection = _PinnedConnection(parts.hostname, parts.port or 443, timeout=TIMEOUT_SECONDS,
                                   context=ssl.create_default_context())
    try:
        connection.request('GET', target, headers={'Accept': 'application/json', 'Accept-Encoding': 'identity',
                                                   'User-Agent': USER_AGENT})
        response = connection.getresponse()
        if response.status in TRANSIENT_STATUSES:
            raise SourceUnavailable('rate_limited' if response.status == 429 else 'source_error',
                                    _retry_after(response.getheader('Retry-After')))
        if response.status in (401, 403):
            raise SourceUnavailable('access_denied')
        if 300 <= response.status < 400:
            raise SourceUnavailable('redirect_refused')
        if response.status != 200:
            raise SourceUnavailable('unexpected_response')
        if response.getheader('Content-Type', '').split(';')[0].strip().lower() != 'application/json':
            raise SourceUnavailable('unexpected_content_type')
        return _read(response)
    except ssl.SSLCertVerificationError:
        raise SourceUnavailable('certificate_invalid') from None
    except TimeoutError:
        raise SourceUnavailable('timeout', 0) from None
    except (OSError, http.client.HTTPException, UnicodeError):
        raise SourceUnavailable('connection_failed', 0) from None
    finally:
        connection.close()


def fetch_with_retry(endpoint_url, cursor='', *, before_request=lambda: None, sleep=time.sleep):
    """Retry transient failures a few times with capped, jittered backoff.

    ``before_request`` runs ahead of every attempt and stops the read by raising.
    """
    for attempt in range(1, TRIES + 1):
        before_request()
        try:
            return fetch_page(endpoint_url, cursor)
        except SourceUnavailable as exc:
            if exc.retry_after is None:
                raise
            delay = max(exc.retry_after, _random.uniform(0.5, 1) * min(BACKOFF_BASE ** attempt, BACKOFF_CAP))
            # A long server-requested wait belongs to a later run, not a sleeping process.
            if attempt == TRIES or delay > BACKOFF_CAP:
                raise SourceUnavailable(exc.code, delay) from None
            sleep(delay)
