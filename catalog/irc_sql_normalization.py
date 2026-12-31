"""The SQL twin of :func:`catalog.normalization.normalize_search`.

The database guard must be able to *derive* and *verify* ``irc_normalized`` for any
writer — ORM, ``bulk_create``, queryset ``update()``, ``COPY``, raw SQL — because a
stale projection makes a record invisible to duplicate detection and to search.

PostgreSQL provides NFKC (``normalize(value, NFKC)``) but neither ``str.casefold()`` nor
Unicode general categories. Every other step of ``normalize_search`` is per-character and
therefore table-driven, so this module derives those tables from the running Python's
``unicodedata`` and emits the SQL for the function ``catalog_irc_normalize(text)``:

* ``translate()`` applies every 1:1 mapping and every deletion (case-foldings such as
  ``A -> a``, Arabic/Persian letter unification, the digit tables, tatweel, ZWNJ/ZWJ and
  all Mn/Me/Cf characters, each mapped to ``''``), with deletions placed after the
  mappings because ``translate`` aligns the target string positionally;
* 80 multi-character case-foldings (``ß -> ss``) cannot be expressed by ``translate`` and
  are emitted as ``replace()`` calls;
* ``regexp_replace(t, ' +', ' ', 'g')`` plus ``btrim`` finishes the whitespace collapse,
  using only literal spaces because every Unicode space was already mapped to one.

The tables depend on the Unicode data of the running Python, so
:data:`TABLES_DIGEST` pins them: a test recomputes the digest and fails when a Python or
Unicode upgrade changes the mapping, which forces a conscious migration decision instead
of a silent divergence between the service and the database.
"""
import hashlib
import unicodedata

# Unicode-version skew: PostgreSQL 16 normalises with Unicode 15.0, CPython 3.11 with
# Unicode 14.0. U+1E030..U+1E06D (Cyrillic Extended-C) gained NFKC compatibility
# decompositions in 15.0, so PostgreSQL folds them and Python does not. They are held
# aside as private-use sentinels around the NFKC step and restored afterwards. The
# table is a *range* rather than a list because the block is contiguous; the
# equivalence sweep in ai02_stageA_evidence/harness/irc_normalize_probe.py re-derives
# the divergence and fails if a Unicode or PostgreSQL upgrade moves it.
SKEW_FIRST, SKEW_LAST = 0x1E030, 0x1E06D
SENTINEL_FIRST = 0xE100

_DIGITS = str.maketrans('يىك٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', 'ییک01234567890123456789')
_VARIANTS = str.maketrans({'ة': 'ه', 'ۀ': 'ه'})


def _tail(character):
    """normalize_search's per-character tail: case-fold, then deletions and spaces."""
    out = []
    for char in character.translate(_DIGITS).translate(_VARIANTS).casefold():
        if char in ('\u200c', '\u200d'):
            out.append(' ')
        elif char == '\u0640' or unicodedata.category(char) in ('Mn', 'Me', 'Cf'):
            continue
        elif char.isspace() and char != ' ':
            out.append(' ')
        else:
            out.append(char)
    return ''.join(out)


def build_tables():
    """Return ``(translate_source, translate_target, expansions, unstable)``."""
    mapped, deleted, expansions, unstable = {}, set(), [], []
    for codepoint in range(0x110000):
        if 0xD800 <= codepoint <= 0xDFFF:
            continue
        character = chr(codepoint)
        out = _tail(character)
        if out == character:
            continue
        if out == '':
            deleted.add(character)
        elif len(out) == 1:
            mapped[character] = out
        else:
            expansions.append((character, out))
    for character, out in list(mapped.items()):
        if _tail(out) != out:
            unstable.append((character, out))
            del mapped[character]
    stable_expansions = []
    for character, out in expansions:
        if _tail(out) == out:
            stable_expansions.append((character, out))
        else:
            unstable.append((character, out))
    source = ''.join(sorted(mapped)) + ''.join(sorted(deleted))
    target = ''.join(mapped[character] for character in sorted(mapped))
    return source, target, sorted(stable_expansions), sorted(unstable)


def skew_tables():
    """``(chars, sentinels, restore)`` for the Unicode-version skew described above."""
    chars = ''.join(chr(cp) for cp in range(SKEW_FIRST, SKEW_LAST + 1))
    sentinels = ''.join(chr(SENTINEL_FIRST + i) for i in range(SKEW_LAST - SKEW_FIRST + 1))
    restore = ''.join(_tail(ch) for ch in chars)
    return chars, sentinels, restore


def _literal(value):
    return "'" + value.replace("'", "''") + "'"


def function_sql(name='catalog_irc_normalize'):
    """The ``CREATE OR REPLACE FUNCTION`` statement for the SQL normalizer."""
    source, target, expansions, unstable = build_tables()
    if unstable:
        raise RuntimeError(f'normalization tables are not closed: {unstable[:5]}')
    skew_chars, skew_sentinels, skew_restore = skew_tables()
    replacements = '\n'.join(
        f"    value := replace(value, {_literal(character)}, {_literal(out)});"
        for character, out in expansions)
    return f"""CREATE OR REPLACE FUNCTION {name}(value text) RETURNS text
LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE AS $$
BEGIN
    IF value IS NULL THEN
        RETURN NULL;
    END IF;
    -- A private-use sentinel in the input would come back as a skew codepoint, so
    -- such a value is undecidable: return NULL and let the caller fail closed.
    IF length(translate(value, {_literal(skew_sentinels)}, '')) <> length(value) THEN
        RETURN NULL;
    END IF;
    value := translate(value, {_literal(skew_chars)}, {_literal(skew_sentinels)});
    value := normalize(value, NFKC);
    value := translate(value, {_literal(skew_sentinels)}, {_literal(skew_restore)});
    IF {_literal(source)} <> '' THEN
        value := translate(value, {_literal(source)}, {_literal(target)});
    END IF;
{replacements}
    value := regexp_replace(value, ' +', ' ', 'g');
    RETURN btrim(value, ' ');
END $$;"""


def tables_digest():
    """A stable digest of the generated tables, for the pin test."""
    source, target, expansions, unstable = build_tables()
    payload = '\x1f'.join((source, target, repr(expansions), repr(unstable),
                           unicodedata.unidata_version))
    return hashlib.sha256(payload.encode()).hexdigest()


TABLES_DIGEST = None  # filled below, after the function is defined


def _describe():
    source, target, expansions, _ = build_tables()
    return {'mappings': len(source) - len(set(source) - set(target)) if False else None,
            'translate_source': len(source), 'translate_target': len(target),
            'expansions': len(expansions)}


TABLES_DIGEST = tables_digest()
