"""Read-only comparison with the owner-maintained catalog; clues, never verified identity."""
from collections import defaultdict
from dataclasses import dataclass

from catalog.models import ProductPresentation

from .parsing import comparable

MAX_REFERENCES = 10
COMPARED = ('name_fa', 'name_en', 'manufacturer', 'strength', 'dosage_form')


@dataclass(frozen=True)
class Match:
    category: str
    presentation_ids: tuple = ()
    differences: tuple = ()

    def as_evidence(self):
        return {'category': self.category, 'presentation_ids': list(self.presentation_ids),
                'differences': [dict(item) for item in self.differences]}


class CatalogIndex:
    """One bounded-column pass over the catalog, reused for a whole check or page."""

    def __init__(self):
        self.by_irc = defaultdict(list)
        self.by_attributes = defaultdict(list)
        self.by_name = defaultdict(list)
        rows = ProductPresentation.objects.order_by('pk').values('pk', 'irc', *COMPARED)
        for row in rows.iterator(chunk_size=1000):
            irc = comparable(row['irc'])
            if irc:
                self.by_irc[irc].append(row)
            for name in {comparable(row['name_fa']), comparable(row['name_en'])} - {''}:
                self.by_name[name].append(row['pk'])
                self.by_attributes[(name, *self._attributes(row))].append(row['pk'])

    @staticmethod
    def _attributes(row):
        return tuple(comparable(row.get(name, '')) for name in ('manufacturer', 'strength', 'dosage_form'))

    @staticmethod
    def _differences(fields, row):
        """Fields both sides fill in and that disagree; a missing value is not a conflict."""
        found = []
        names = {comparable(fields.get(name, '')) for name in ('name_fa', 'name_en', 'brand')} - {''}
        internal = {comparable(row['name_fa']), comparable(row['name_en'])} - {''}
        # Script differences are common, so any one shared name is agreement.
        if names and internal and not names & internal:
            found.append((('field', 'name'), ('external', fields.get('name_fa') or fields.get('name_en', '')),
                          ('internal', row['name_fa'])))
        for name in ('manufacturer', 'strength', 'dosage_form'):
            external = {comparable(fields.get(name, ''))} - {''}
            if name == 'manufacturer':
                external |= {comparable(fields.get('license_holder', ''))} - {''}
            if external and comparable(row[name]) and comparable(row[name]) not in external:
                found.append((('field', name), ('external', fields.get(name) or fields.get('license_holder', '')),
                              ('internal', row[name])))
        return tuple(found)

    def match(self, fields):
        irc = comparable(fields.get('irc', ''))
        rows = self.by_irc.get(irc, []) if irc else []
        if len(rows) > 1:
            return Match('ambiguous', tuple(row['pk'] for row in rows[:MAX_REFERENCES]))
        if rows:
            differences = self._differences(fields, rows[0])
            return Match('conflict' if differences else 'identifier', (rows[0]['pk'],), differences)
        names = [name for name in dict.fromkeys(comparable(fields.get(key, ''))
                                                for key in ('name_fa', 'name_en', 'brand')) if name]
        attributes = self._attributes(fields)
        for category, index, keys in (('attributes', self.by_attributes, [(name, *attributes) for name in names]),
                                      ('possible', self.by_name, names)):
            if category == 'attributes' and not all(attributes):
                continue
            found = sorted({pk for key in keys for pk in index.get(key, [])})
            if found:
                return Match(category, tuple(found[:MAX_REFERENCES]))
        return Match('none')


def describe_presentations(ids):
    """Current names for catalog IDs quoted as evidence; the caller checks catalog permission."""
    return list(ProductPresentation.objects.filter(pk__in=ids[:MAX_REFERENCES]).order_by('pk')
                .values('pk', 'name_fa', 'manufacturer', 'strength', 'dosage_form', 'irc'))
