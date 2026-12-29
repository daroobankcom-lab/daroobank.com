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

failed = [c for c in checks if not c[1]]
for name, ok, detail in checks:
    print(('ok   ' if ok else 'FAIL ') + name + (f'   [{detail}]' if detail and not ok else ''))
print()
print(f'{len(checks) - len(failed)} passed, {len(failed)} failed')
raise SystemExit(1 if failed else 0)
