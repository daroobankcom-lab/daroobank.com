"""AI-07 official Iranian catalogue acquisition pipeline.

Pure-Python core (no Django import) so discovery, normalization, matching,
validation, batching and clinical-draft checks can be tested without a
database. Integration with the existing staging services happens only through
CSV files that match the documented staging formats of ``catalog.intake`` and
``pricing.importer``, uploaded by an authorised staff user through the existing
attested staging path. Nothing in this package approves or publishes anything.
"""
