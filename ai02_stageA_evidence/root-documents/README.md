# AI-02 documents that used to sit at the repository root

Thirteen AI-02 documents were committed at the repository root by earlier rounds of this mission.
They are evidence-adjacent cover documents, not application material, and their presence at the root
made the application tree differ from the tree the patch series produces — which the repository's
own tree-count pins noticed (`daroobank.test_database_connection_plan.TREE_FILE_COUNT`, 13 files
over). They were moved here, unedited, so that:

* the application paths of the branch are **byte-identical** to the verified replay tree
  `72e9d329dbd00c4f99b65d92619ca35b26ea3aca` (840 paths, same modes, same blob hashes), and
* the application tree can be extracted with one rule that needs no exceptions:

  ```
  git archive <candidate commit> | tar -x -C /tmp/review --exclude='ai02_*'
  ```

| File | What it is |
|---|---|
| `AI02_CANDIDATE_B_INDEPENDENT_VALIDATION.md` | independent validation of candidate B |
| `AI02_CATALOG_CONCURRENCY_AND_DATA_INTEGRITY_REPORT.md` | catalog concurrency and data-integrity report |
| `AI02_CONCURRENCY_REMEDIATION_COMPARISON.md` | remediation comparison |
| `AI02_EVIDENCE_REGISTER.md` | evidence register |
| `AI02_FINAL_IRC_CONCURRENCY_AUDIT.md` | final IRC concurrency audit |
| `AI02_FINAL_UNIVERSAL_IRC_INTEGRITY_ARCHITECTURE.md` | the architecture this stage implements |
| `AI02_HANDOFF.md` | the earlier handoff |
| `AI02_IRC_ARCHITECTURE_COMPARISON.md` | architecture comparison |
| `AI02_IRC_REGRESSION_TEST_MATRIX.md` | regression matrix |
| `AI02_OWNER_DECISION_REGISTER.md` | earlier owner register |
| `AI02_PR42_DJANGO_520_FINAL_VALIDATION.md` | Django 5.2.0 validation |
| `AI02_UNIVERSAL_CLOSEOUT.md` | closeout note |
| `AI02_UNIVERSAL_WRITER_INVENTORY.csv` | writer inventory |

**What did not change.** The files are byte-identical to the versions that were at the root; their
history (`git log --follow`) still reaches the commits that created them. Mentions of these names in
other documents — including one in `AI00_OWNER_DECISIONS_AND_EXCLUSIONS.md`, which is a main-branch
file and was deliberately left untouched — are prose, not links, and now resolve here.

Stage-A documents for this delivery are the `AI02_STAGEA_*` files one directory up; this folder is
the earlier round's set.
