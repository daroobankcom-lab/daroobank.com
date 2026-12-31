"""IRC handling. The official IRC format is not documented in any source reached so far.

We therefore never reformat an IRC. ``irc_key`` only removes separators for comparison,
and ``format_verified`` stays False until an official specification or export confirms it.
Any IRC that is not purely alphanumeric after the key is sent to manual review.
"""
import re

from .text import search_key

_KEY_STRIP = re.compile(r'[\s\-‐‑‒–—_/.]+')
_IRC_SHAPE = re.compile(r'^[0-9A-Z]{1,20}$')


def irc_key(irc):
    if not irc:
        return ''
    return _KEY_STRIP.sub('', search_key(irc)).upper()


def irc_shape_ok(irc):
    """True only for the conservative alphanumeric shape. Not evidence of an official format."""
    return bool(_IRC_SHAPE.fullmatch(irc_key(irc)))
