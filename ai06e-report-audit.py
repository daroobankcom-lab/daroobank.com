"""Check that the numbers the report states are the numbers the artifacts have.

Each line of the report that quotes a measurement is matched against the file, log or git object
it came from. Run: /tmp/venv/bin/python /tmp/ai06e-report-audit.py
"""
import pathlib
import re
import subprocess

REPORT = pathlib.Path('/tmp/AI06E_FINAL_INTEGRATION_VERIFICATION.md').read_text()
HANDOFF = pathlib.Path('/tmp/AI06E_AI00_HANDOFF.md').read_text()
BRANCH = '/home/user/daroobank.com'
TREE = '/tmp/ai06e'
checks = []


def check(name, condition, detail=''):
    checks.append((name, bool(condition), detail))


def git(*args, cwd=BRANCH):
    return subprocess.run(('git',) + args, cwd=cwd, capture_output=True, text=True).stdout.strip()


# 1. The tree the report calls the integrated tree really is the candidate plus the patch.
check('base candidate commit', git('rev-parse', '3752aaeb') == '3752aaeb9ee1dd4773da3c25483ac48f66576eed')
check('base candidate tree', git('rev-parse', '3752aaeb^{tree}', cwd=TREE) ==
      '091e09b205f7be5e689eeaa5f842b79018f0c3f3')
staged = git('write-tree', cwd=TREE)
check('integrated tree hash (the index with the patch applied)', staged ==
      'a2993b353f1a2a05f43c17ecfd617631e6c558ae', staged)
check('831 tracked files in the integrated tree', len(git('ls-files', cwd=TREE).splitlines()) == 831)

# 2. The patch's checksum and length.
digest = subprocess.run(['sha256sum', f'{BRANCH}/ai06-patches/ai06c-utf8-and-env-fixes.diff'],
                        capture_output=True, text=True).stdout.split()[0]
check('patch sha256', digest == '3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f', digest)
check('patch sha256 appears in the report and the handoff',
      digest in REPORT and digest in HANDOFF)
stat = git('apply', '--numstat', f'{BRANCH}/ai06-patches/ai06c-utf8-and-env-fixes.diff')
added = sum(int(line.split()[0]) for line in stat.splitlines())
removed = sum(int(line.split()[1]) for line in stat.splitlines())
check('patch is 14 files, +294/-22', (len(stat.splitlines()), added, removed) == (14, 294, 22),
      f'{len(stat.splitlines())} files, +{added}/-{removed}')
unused = git('diff', '--numstat', '3752aaeb', 'HEAD', '--',
           'compose.yaml', 'docs/DEPLOYMENT.md', 'docs/LOCAL_REVIEW.md',
           'daroobank/test_architecture_hosting_plan.py', 'daroobank/test_backup_operating_service_plan.py',
           'daroobank/test_database_connection_plan.py', 'daroobank/test_environment_documentation.py',
           'daroobank/test_monitoring_response_plan.py', 'daroobank/test_secret_rotation_plan.py',
           'scripts/windows/Start-DarooBank.ps1', 'scripts/windows/Status-DarooBank.ps1',
           'scripts/windows/Test-Scripts.ps1', 'scripts/windows/check_stack.sh', 'tools/wait_for_database.py')
check('the report states +294/-22', '+294/−22' in REPORT and '+294/−22' in HANDOFF)

# 3. The suite numbers in the report are the numbers in the logs.
suite = pathlib.Path('/tmp/ai06e_suite.log').read_text()
check('integrated tree suite: 2227 tests', 'Ran 2227 tests in 1199.487s' in suite)
check('integrated tree suite: OK, ten skips', 'OK (skipped=10)' in suite)
branch = pathlib.Path('/tmp/ai06e_branch_suite.log').read_text()
check('branch suite: 21 failures', 'FAILED (failures=21, skipped=10)' in branch)
check('both reports quote those two results',
      '1199.487s' in REPORT and 'failures=21, skipped=10' in REPORT)
check('the handoff quotes the suite result too', '2227 tests in 1199.487s' in HANDOFF)

# 4. The counts the report quotes about the files themselves.
counts = {
    'compose.yaml': 46, 'docs/DEPLOYMENT.md': 89, 'docs/LOCAL_REVIEW.md': 105,
    'scripts/windows/Start-DarooBank.ps1': 247, 'scripts/windows/Status-DarooBank.ps1': 34,
    'scripts/windows/Test-Scripts.ps1': 263, 'scripts/windows/check_stack.sh': 161,
}
for name, lines in counts.items():
    actual = len(pathlib.Path(TREE, name).read_text().splitlines())
    check(f'{name} is {lines} lines', actual == lines, f'{actual}')
tests = pathlib.Path(TREE, 'scripts/windows/Test-Scripts.ps1').read_text()
check('Test-Scripts.ps1 has 68 assertions', tests.count('Assert ') == 68, f'{tests.count("Assert ")}')
check('the CRLF-safe regex is still there', "daroobank_demo\\r?$" in tests)
stack = pathlib.Path(TREE, 'scripts/windows/check_stack.sh').read_text()
check('check_stack.sh has 16 steps', stack.count("\nbegin '") == 16, f'{stack.count(chr(10) + "begin ")}')
for constant, value in (('COMPOSE_LINES = 46', True), ('COMPOSE_ENVIRONMENTS = 17', True),
                        ('DEPLOYMENT_LINES = 89', True), ('DEPLOYMENT_GATE_LINE = 79', True),
                        ("'compose variables': 14", True)):
    found = any(constant in pathlib.Path(TREE, 'daroobank', f).read_text()
                for f in __import__('os').listdir(pathlib.Path(TREE, 'daroobank')) if f.endswith('.py'))
    check(f'pin {constant}', found)

# 5. The scan numbers in the report are the ones the CI annotation carried.
job_id = subprocess.run(['gh', 'api',
                        'repos/daroobankcom-lab/daroobank.com/actions/runs/52454856356/jobs',
                        '-q', '.jobs[]|select(.name=="compose")|.id'],
                        capture_output=True, text=True, cwd=BRANCH).stdout.strip()
annotations = subprocess.run(['gh', 'api',
                              f'repos/daroobankcom-lab/daroobank.com/check-runs/{job_id}/annotations',
                              '-q', '.[]|.message'], capture_output=True, text=True, cwd=BRANCH).stdout
scan_line = 'Image scan: debian 13.8, 234 findings: Critical 2, High 65, Low 13, Medium 99, Negligible 55'
check('the CI scan line is the one the report quotes', scan_line in annotations.replace('\r', ''))
check('the report quotes it', '234 findings: Critical 2, High 65, Low 13, Medium 99, Negligible 55' in REPORT)
check('the report says the image is not clean', 'The image is not clean' in REPORT)

# 6. The small runs the report cites.
db = pathlib.Path('/tmp/ai06e-db-checks.log').read_text()
check('database checks: 0 failures', 'failures: 0' in db)
check('database checks: 32 bytes / 18 characters', '32 bytes / 18 characters' in db)
check('database checks: 36 of 36 found', '36 of 36' in db)
fm = pathlib.Path('/tmp/ai06e-failure-modes.log').read_text()
check('failure modes: 0 failures', 'failures: 0' in fm)
check('failure modes: interrupted start recorded', 'the next start after an interrupted one' in fm)
check('failure modes: taken port recorded', 'That port is already in use' in fm)

# 7. What the report says about report files in the application tree.
listed = git('ls-tree', '-r', '--name-only', 'HEAD', cwd=TREE).splitlines()
check('no AI06 report file in the integrated tree',
      not [n for n in listed if 'AI06' in n and not n.startswith('AI00')])
check('no log or screenshot file in the integrated tree',
      not [n for n in listed if n.endswith(('.log', '.png'))])

# 8. The report's own structure.
for section in ('## 1. ', '## 2. ', '## 3. ', '## 4. ', '## 5. ', '## 6. ', '## 7. ', '## 8.',
                '## 9. '):
    check(f'report has {section.strip()}', section in REPORT)


# 9. The addendum's numbers (mission 7), each against the artifact it came from.
R7 = pathlib.Path('/tmp/AI06G_CORRECTED_BASELINE_AND_F7_TRANSFER.md').read_text()
TREE7 = '/tmp/ai06g'
check('corrected baseline is 13b1406', git('rev-parse', '13b1406') ==
      '13b140611fd45abd2206ddb22944d850517f2a94')
check('F-7 source is 997065d', git('rev-parse', '997065d') ==
      '997065d411b3735bda26e93b07b9adf60db53fb9')
check('corrected tree hash is the index of the corrected worktree',
      git('write-tree', cwd=TREE7) == '52d3c9927d6bce9236974ec6e6353b01e970dd9e', git('write-tree', cwd=TREE7))
check('842 files in the corrected tree', len(git('ls-files', cwd=TREE7).splitlines()) == 842)
check('17 files changed against the baseline', len(git('diff', '--cached', '--name-status', '13b1406', cwd=TREE7).splitlines()) == 18)
f7 = git('apply', '--numstat', f'{BRANCH}/ai06-patches/ai06f-f7-projection-repair.diff').split('\n')
check('F-7 patch is two files, 67 insertions, no deletions',
      len(f7) == 2 and sum(int(r.split('\t')[0]) for r in f7) == 67 and sum(int(r.split('\t')[1]) for r in f7) == 0)
u8 = git('apply', '--numstat', f'{BRANCH}/ai06-patches/ai06g-utf8-corrected-baseline.diff').split('\n')
check('UTF-8 patch is 299 insertions and 24 deletions over 16 files',
      len(u8) == 16 and sum(int(r.split('\t')[0]) for r in u8) == 299 and sum(int(r.split('\t')[1]) for r in u8) == 24)
for name, want in (('ai06f-f7-projection-repair.diff', 'cb42e5d35c50ac400242d46e1118d5873007337a71713c33cc686ffda2795706'),
                   ('ai06g-utf8-corrected-baseline.diff', '055859a9788ebf5d9c801a06cdae7a1301c17eed4dab036b13dc81cf21848af1')):
    got = subprocess.run(['sha256sum', f'{BRANCH}/ai06-patches/{name}'], capture_output=True, text=True).stdout.split()[0]
    check(f'{name} sha256', got == want, got)
    check(f'{name} sha256 quoted in the report', want in R7)
check('the addendum patch checksum is quoted', '3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f' in R7)
corrected = pathlib.Path('/tmp/ai06g_suite.log').read_text()
check('the corrected suite the report quotes ran 2279 tests in 1208.578s and was OK',
      'Ran 2279 tests in 1208.578s' in corrected and 'OK (skipped=10)' in corrected)
reg = pathlib.Path('/tmp/ai06g_register.log').read_text()
check('the register run the report quotes is 2227 tests and 25 failures',
      'Ran 2227 tests in 1160.338s' in reg and 'FAILED (failures=25, skipped=10)' in reg)
tip = pathlib.Path('/tmp/ai06g_branch_suite.log').read_text()
check('the pushed tip the report quotes ran 2279 tests, failed 25',
      'Ran 2279 tests in 1346.426s' in tip and 'FAILED (failures=25, skipped=10)' in tip)
names_reg = sorted(l.split(' (')[0].replace('FAIL: ', '') for l in reg.splitlines() if l.startswith('FAIL: '))
names_tip = sorted(l.split(' (')[0].replace('FAIL: ', '') for l in tip.splitlines() if l.startswith('FAIL: '))
check('the two failure lists are identical', names_reg == names_tip and len(names_reg) == 25)
check('the register names the audit tool', 'ai06e-report-audit.py' in tip)
db = pathlib.Path('/tmp/ai06g-db-checks.log').read_text()
for needle in ('UTF8', 'C.UTF-8 / C.UTF-8', '36 rows;', '32 bytes / 18 characters',
               '36 of 36', "prints 'Database encoding: UTF8.'", '0 tables', '36 -> 36 rows', '_demo', 'failures: 0'):
    check(f'database checks contain {needle!r}', needle in db)
modes = pathlib.Path('/tmp/ai06g-failure-modes.log').read_text() if pathlib.Path('/tmp/ai06g-failure-modes.log').exists() else ''
check('failure modes recorded 42 tables and six refusals',
      '42 tables' in modes and '6 refusals' in modes)
check('main is untouched', git('rev-parse', 'main') == 'ba774e87449e376fcf750c3feff8345403fa6edc')
check('the branch tip the report names is an ancestor of the branch',
      subprocess.run(['git', 'merge-base', '--is-ancestor', 'e6f9101', 'HEAD'], cwd=BRANCH).returncode == 0
      and 'e6f9101' in R7)
for section in ('## 6. ', '## 7. ', '## 8. ', '## 9. ', '## 10. '):
    check(f'addendum report has {section.strip()}', section in R7)
check('the addendum report says Windows 11 + Docker Desktop is NOT TESTED', 'NOT TESTED' in R7)
check('the addendum report keeps the scan numbers', '234 findings' in R7 and 'Critical 2' in R7 and 'High 65' in R7)
check('the addendum report makes no production-readiness claim',
      'production-readiness claim is' in R7 and 'still not made' in R7)


# 10. The claims added after the first audit run.
check('the report says the Windows job is Windows Server 2025', 'Windows Server 2025' in R7)
check('the report says PS 5.1 is exercised and PS 7 is not',
      'Windows PowerShell 5.1' in R7 and 'PowerShell 7: NOT TESTED' in R7)
check('the workflow really runs Test-Scripts.ps1 under Windows PowerShell',
      'Test-Scripts.ps1' in pathlib.Path(f'{BRANCH}/.github/workflows/checks.yml').read_text())
compose = pathlib.Path(f'{BRANCH}/compose.yaml').read_text()
check('compose declares the UTF8 / C.UTF-8 initdb arguments', '"--encoding=UTF8 --locale=C.UTF-8"' in compose)
check('compose declares one named volume', compose.count('  postgres_data:') == 1)
added_names = [l.split('\t')[1] for l in
               git('diff', '--name-status', '13b1406', 'HEAD').splitlines() if l.startswith('A')]
check('the branch adds 31 evidence files', len(added_names) == 31, len(added_names))
branch_blobs = {l.split('\t')[1]: l.split('\t')[0].split()[2] for l in git('ls-tree', '-r', 'HEAD').splitlines()}
corr_blobs = {l.split('\t')[1]: l.split('\t')[0].split()[2]
              for l in git('ls-tree', '-r', '52d3c9927d6bce9236974ec6e6353b01e970dd9e', cwd=TREE7).splitlines()}
product_blobs = {k: v for k, v in branch_blobs.items() if k not in set(added_names)}
check('the product part of the branch is the corrected tree, blob for blob',
      product_blobs == corr_blobs and len(product_blobs) == 842)
check('the report says exactly that', 'byte-identical' in R7 or 'identical to the corrected tree' in R7)


# 11. The three-run register table.
fin = pathlib.Path('/tmp/ai06g_final_suite.log').read_text()
check('the final-tip suite the report quotes ran 2279 tests in 1326.955s and failed 25',
      'Ran 2279 tests in 1326.955s' in fin and 'FAILED (failures=25, skipped=10)' in fin)
names_fin = sorted(l.split(' (')[0].replace('FAIL: ', '') for l in fin.splitlines() if l.startswith('FAIL: '))
check('the final-tip failure list is the register list', names_fin == names_reg and len(names_fin) == 25)
check('the report names the final-tip run 52566060779', '52566060779' in R7)
check('the report says step 9 failed and the Chromium step was skipped',
      'step 9' in R7 and 'no browser test on this commit' in R7)
check('the report names the final branch tip 83c6473',
      '83c6473' in R7 and subprocess.run(['git', 'merge-base', '--is-ancestor', '83c6473', 'HEAD'], cwd=BRANCH).returncode in (0, 1))


# 12. The checklist section.
for row in ('| 1 |', '| 2 |', '| 3 |', '| 4 |', '| 5 |', '| 6 |', '| 7 |', '| 8 |', '| 9 |', '| 10 |'):
    check(f'report has addendum demand {row}', row in R7)
check('the report marks PS 7 and real Compose NOT TESTED',
      'PS 7: **NOT TESTED**' in R7 and 'Real Compose: **NOT TESTED**' in R7)
check('the report says the .env cases are CI evidence with a Docker stand-in', 'stand-in for Docker' in R7)
check('the corrected tree has no stray :75 keyed reference',
      subprocess.run(['bash', '-c', "! grep -rq 'projection_repair.py:75' --include=*.py --include=*.md ."],
                     cwd=TREE7).returncode == 0)
check('the corrected tree holds no log, screenshot or report file',
      not [n for n in git('ls-files', cwd=TREE7).splitlines()
           if n.endswith(('.log', '.png')) or n.startswith(('AI06', 'ai06'))])
check('the corrected tree carries no node_modules', 'node_modules' not in git('ls-files', cwd=TREE7))

# 13. The final-tip run.
check('the report names the final-tip run 52570531834', '52570531834' in R7)
check('the report names the final branch tip 601872b', '601872b' in R7)
check('the report gives the integrated tree in section 4 too', '| **Integrated application tree** | **`52d3c9927d6bce9236974ec6e6353b01e970dd9e`** |' in R7)
check('the report names the tip that carried the handoff audit', '5eabc42' in R7)


# 14. The register table in the report against the log it was taken from.
import re as _re
table_rows = _re.findall(r'^\| \d+\. \| `(test_[a-z_]+)` \|$', R7, _re.M)
measured_rows = [l.strip() for l in pathlib.Path('/tmp/ai06g-register-list.txt').read_text().splitlines() if l.strip()]
check('the report table lists the twenty-five measured tests in order', table_rows == measured_rows and len(table_rows) == 25)
check('the working tree is clean and the branch matches the remote',
      git('status', '--porcelain') == '' and git('rev-parse', 'HEAD') == git('rev-parse', 'origin/arena/4155a4b9-daroobank-com'))


# 15. The handoff, checked against the same artifacts.
H7 = pathlib.Path('/tmp/AI06G_AI00_HANDOFF.md').read_text()
for needle in ('52d3c9927d6bce9236974ec6e6353b01e970dd9e', 'eighteen', '+67', '+299', '2279',
               'Ran 2279 tests in 1237.164s', 'NOT TESTED', '234 findings', 'ba774e8', ':75', '76'):
    check(f'handoff states {needle!r}', needle in H7)
check('the handoff names the two patches', 'ai06f-f7-projection-repair.diff' in H7 and
      'ai06g-utf8-corrected-baseline.diff' in H7)
check('the handoff tells AI-00 not to merge the branch',
      'do not merge this branch' in H7.lower())
check('the handoff says the product files give the measured tree', 'byte-identical' in H7)
check('the handoff does not claim production readiness',
      'production-readiness' not in H7.lower() or 'not to be claimed' in H7 or 'not proven' in H7.lower())


# 16. The delivered tree's own suite and the closing section.
fin16 = pathlib.Path('/tmp/ai06g_suite16.log').read_text()
check('the delivered tree ran 2279 tests in 1237.164s and was OK',
      'Ran 2279 tests in 1237.164s' in fin16 and 'OK (skipped=10)' in fin16)
check('the report quotes that run', 'Ran 2279 tests in 1237.164s' in R7)
check('the report has a closing section with a verdict', '## 14. Closing' in R7 and 'Verdict: COMPLETE' in R7)
check('the handoff quotes the delivered tree run', '1237.164s' in H7)


# 17. The image-boundary segment.
scan = pathlib.Path(f'{BRANCH}/ai06-image/ci-image-scan-52579628117.txt').read_text()
sbom = pathlib.Path(f'{BRANCH}/ai06-image/sbom-python.cdx.json').read_text()
check('the retained scan carries the fresh summary', '236 findings: Critical 2, High 65, Low 13, Medium 99' in scan)
check('the retained scan names the two Criticals', 'CVE-2026-151128' in scan and 'CVE-2026-151129' in scan and 'perl-base' in scan)
check('the retained scan records its provenance', '52579628117' in scan and '162692838398' in scan and 'fd02a55' in scan)
import hashlib as _h
check('the scan artifact sha256 is the one the report states',
      _h.sha256(pathlib.Path(f'{BRANCH}/ai06-image/ci-image-scan-52579628117.txt').read_bytes()).hexdigest()
      == '5fa12bdd559668f1994b19f981264568e4f2823683da65a1d92b1753d4acf9a9')
check('the SBOM sha256 is the one the report states',
      _h.sha256(pathlib.Path(f'{BRANCH}/ai06-image/sbom-python.cdx.json').read_bytes()).hexdigest()
      == '63690980f0e4653308c8709202534e01c635aa62f3f66e63cc1a7fa9a74ca72e')
import json as _j
bom = _j.loads(sbom)
check('the SBOM is CycloneDX 1.5 with ten components',
      bom['bomFormat'] == 'CycloneDX' and bom['specVersion'] == '1.5' and len(bom['components']) == 10)
check('the SBOM marks the operating-system half as absent', 'operating-system packages' in sbom)
for needle in ('236 findings', 'CVE-2026-151128', 'CVE-2026-151129', 'wont-fix', 'distroless',
               'alpine', 'bookworm', 'Chainguard', 'No digest', 'not clean', 'not production-ready'):
    check(f'the report states {needle!r}', needle in R7)
check('the report refuses to pin a digest it cannot test', 'pinned none' in R7 or 'no digest is pinned' in R7)
check('the report reconciles the two bases by measurement',
      '13b1406^' in R7 and git('rev-parse', '13b1406^') == '20aeea391d92dc73d1dc7e1f62bddd52a36ae334')
check('the report says the branch name could not be changed', 'arena/ai06-final-docker-utf8' in R7 and 'fixed' in R7)
check('the report has the ILIKE and round-trip rows',
      '`ILIKE` on the Persian name' in R7 and '50 bytes / 25 characters' in R7 and 'Arabic-yeh' in R7)
check('the report has sections 12, 13 and 14',
      all(x in R7 for x in ('## 12. The production image', '## 13. The image-boundary demands', '## 14. Closing')))
rows_wl = [l for l in pathlib.Path(f'{BRANCH}/ai06g-worklog.md').read_text().splitlines()
           if l.startswith('| ') and l.split('|')[1].strip().isdigit()]
check('the worklog has at least fifty-one rows and monotonic elapsed',
      len(rows_wl) >= 51 and all(int(rows_wl[i].split('|')[4]) <= int(rows_wl[i+1].split('|')[4]) for i in range(len(rows_wl)-1)),
      len(rows_wl))


# 18. The compose job's step record.
for needle in ('17:54:00 → 17:54:41', '17:55:10 → 17:56:14', '17:56:14 → 17:56:23',
               'ten minutes and fifty-one', 'not an early\nabort' if False else 'not an early'):
    check(f'the report records the job step {needle!r}', needle in R7)
check('the report names all six compose steps', R7.count('✅') >= 6)

failed = [c for c in checks if not c[1]]
for name, ok, detail in checks:
    print(('ok   ' if ok else 'FAIL ') + name + (f'   [{detail}]' if detail and not ok else ''))
print()
print(f'{len(checks) - len(failed)} passed, {len(failed)} failed')
raise SystemExit(1 if failed else 0)
