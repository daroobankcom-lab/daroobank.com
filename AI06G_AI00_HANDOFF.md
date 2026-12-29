# AI-06 (addendum) → AI-00 — what to take, and what stands

**One paragraph.** The addendum's premise was right: the delivery needed the corrected Stage-A baseline,
the AI-02 F-7 fix alone, and the UTF-8 port re-based onto them. That is now built, measured and pushed.
Take **the corrected tree**, not the branch head: `13b1406` plus eighteen changed files, tree
`52d3c9927d6bce9236974ec6e6353b01e970dd9e`, 842 files, green in full (`Ran 2279 tests in 1237.164s` on the delivered tree, OK).
The branch head additionally carries this delivery's reports, patches and worklog, and *those* are the
twenty-five Django failures — measured, not assumed, and unchanged from the register you already have.

## The change, in two parts

1. **The AI-02 F-7 fix, two files, +67 lines**, from `997065d`: `catalog/projection_repair.py` and
   `catalog/test_projection_repair.py`. A row that states a package quantity stores a `Decimal`; the
   signed payload now serialises it instead of raising `TypeError`. Nothing else from `997065d` (355 other
   files, 50,633 lines) was taken, and its evidence directory was not copied.
2. **The UTF-8 port, sixteen files, +299/−24**, on top of the corrected baseline: `compose.yaml`,
   `tools/wait_for_database.py`, the four PowerShell scripts, `check_stack.sh`, `docs/LOCAL_REVIEW.md`,
   `docs/DEPLOYMENT.md`, `docs/SECRET_ROTATION_PLAN.md`, `AI00_LOCAL_REVIEW_HANDOFF.md` (three lines pointing
   at the encoding section), `test_environment_documentation.py`, and the five pin modules AI-01 had edited. Nine of these files are byte-identical to the previous delivery; the five
   pin modules carry the same constants; one pin genuinely changed and was re-measured (`:75` → `:76`).

## The one real conflict, and how it was settled

F-7 adds an import line, so the keyed digest in `catalog/projection_repair.py` moved from line 75 to 76.
`docs/SECRET_ROTATION_PLAN.md` and `KEYED_SITES` both said 75 and the first measurement of the combined
tree failed on exactly that. Both now say 76, measured on the tree. No assertion was relaxed and no test
was deleted.

## The register, and why it is not a defect in the change

Twenty-five tests fail on any tree that contains this delivery's evidence. Measured twice — on `d202705`
(`Ran 2227 tests in 1160.338s`, `FAILED (failures=25)`) and on the pushed tip (`Ran 2279 tests in
1346.426s`, `FAILED (failures=25)`) — the list of failing names is **identical**. Twenty-two are document
and file populations the reports enlarge; three are the same non-test module count, moved by
`ai06e-report-audit.py`, which the assertion text names outright:
`Lists differ: ['ai06e-report-audit.py', 'daroobank/manage…py'] != [...]`.

Reproduced from nothing: a fresh worktree at `13b1406` with both patches applied by plain `git apply`, in
either order, gives tree `52d3c9927d6bce9236974ec6e6353b01e970dd9e` — the tree that was measured, exactly.

Practical consequence: **do not merge this branch into a product tree.** Apply
`ai06-patches/ai06f-f7-projection-repair.diff` and
`ai06-patches/ai06g-utf8-corrected-baseline.diff` to `13b1406` (checksums in
`ai06-patches/ai06fg.sha256`), or copy the eighteen files from the corrected tree. Then the inventory
pins hold.

## What is proven here, and what is not

Proven on the corrected tree: the full suite OK; the database encoding, collation, demo rows, Persian
round-trip and search, the refusal of a `SQL_ASCII` database before any write, idempotent seeding, data
surviving a stop and a start, an interrupted start recovering, a taken port refused with a sentence a
pharmacist can act on; the demo site passing the browser checks and the empty site passing 30 of 30.

Also measured: the branch tip minus the **29 evidence files** it adds is **byte-identical** to the
corrected tree — 842 files, zero differing blobs — so taking the branch's product files gives you exactly
the tree that was measured.

Not proven, and not to be claimed: anything about Windows 11 with Docker Desktop (**NOT TESTED** — the CI
Windows job is Windows Server 2025 and runs the scripts under Windows PowerShell 5.1, which is a different
Docker, a different desktop stack and a different Windows), PowerShell 7 (**NOT TESTED** — no `pwsh` here
and no job runs the scripts under 7), a real Docker Compose run (no engine here), or image cleanliness (last scan 234 findings, Critical 2, High 65; base image unpinned).
Nothing was deployed, published or merged, and `main` is still `ba774e8`.
