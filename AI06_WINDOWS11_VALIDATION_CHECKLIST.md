# AI-06 — Windows 11 + Docker Desktop validation checklist (PR #36)

**Status of this document:** procedure for the owner. **The Windows 11 run has not been performed —
it is `NOT TESTED`.** Windows Server 2025 CI (PowerShell 5.1, real `docker.exe`, Linux containers in
WSL 2, Microsoft Edge) is evidence for the *scripts*, not for *Windows 11 with Docker Desktop*, and is
not accepted as a substitute.

**Target commit:** `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` (PR #36), optionally plus the AI-06
patches (`ai06-patches/ai06-script-fixes.diff`). Record which one you tested.

**Time:** about 25 minutes on a machine that already has Docker Desktop and a first build cached, 40–60
minutes for a cold first build.

Fill in the result table at the end and send it back with the six artefacts named in §10.

---

## 0. Before you begin

* Windows 11 with virtualization enabled (Task Manager → Performance → CPU → "Virtualization: Enabled").
* Docker Desktop installed with the **WSL 2** engine, set to **Linux containers** (the default).
* ~3 GB free disk and an internet connection for the first build.
* Nothing else may hold TCP 8000. Check with `Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue`.

This procedure creates **one** Docker volume and two containers. It never runs
`docker compose down -v`, `docker volume prune`, `docker system prune`, or Docker Desktop's
"Clean / Purge data". Cleanup in §9 touches only this project.

---

## 1. Capture the environment (artefact 1)

```powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture
docker version
docker compose version
$PSVersionTable | Format-List
wsl --status
wsl --list --verbose
docker context ls
```

Record verbatim. Expected shape:

* `WindowsProductName` = `Windows 11 …`, `OsBuildNumber` ≥ 22000.
* `docker version` prints a **Server** section with `OS/Arch: linux/amd64`. `Server: ERROR` means the
  engine is not running — start Docker Desktop and wait for "Engine running".
* `docker compose version` ≥ v2.
* `$PSVersionTable.PSVersion` = 5.1.x (Windows PowerShell) — that is the interpreter the scripts are
  tested against. PowerShell 7 also works.
* `wsl --list --verbose` lists `docker-desktop` with `VERSION 2`.
* `docker context ls` shows `desktop-linux` as the current context.

---

## 2. Get the code into a path with a space and Persian characters (artefact 2)

```powershell
$root  = Join-Path $env:USERPROFILE 'داریو بانک\daroo review'
New-Item -ItemType Directory -Force $root | Out-Null
git clone https://github.com/daroobankcom-lab/daroobank.com.git (Join-Path $root 'daroobank.com')
Set-Location (Join-Path $root 'daroobank.com')
git checkout arena/c7918616-daroobank-com
git rev-parse HEAD
```

`git rev-parse HEAD` must print `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` unless you applied the
patches, in which case record the new SHA. **Keep this window open** — every later command runs here.

---

## 3. Refusals before the first start

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1 ; "status exit=$LASTEXITCODE"
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1   ; "stop exit=$LASTEXITCODE"
```

Expected: both print `STOPPED: There is no .env file…` and both report **exit=1**. Nothing is created.

Optional, and worth doing once — the message a machine *without* Docker shows:

1. Quit Docker Desktop completely (tray → Quit Docker Desktop).
2. `powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1` → expect
   `STOPPED: Docker Desktop is not running…` and exit 1.
3. Start Docker Desktop again and wait for the engine.

If Docker itself were missing from `PATH`, the message is `STOPPED: Docker was not found. Install
Docker Desktop, start it, then open a new PowerShell window.` — that branch is now covered by
`Test-Scripts.ps1` on CI, but a real machine is the better proof.

---

## 4. First start with fabricated data (artefact 3)

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -Demo
"start exit=$LASTEXITCODE"
```

Expected, in order: `Created .env with new random secrets. They stay on this computer and are not
shown.` → `Building the application…` (first time only) → `Waiting for the application and its
database.` → `DarooBank is ready: http://127.0.0.1:8000` → **exit 0**. No secret value may appear in
the output.

Check `.env` was written correctly, without values:

```powershell
(Get-Content .env) -replace '(?m)^(DAROOBANK_SECRET_KEY|POSTGRES_PASSWORD)=.*', '$1=<redacted>'
(Get-Item .env).Length
[IO.File]::ReadAllBytes('.env')[0..1]      # must not be 239 187 191 (no BOM)
```

---

## 5. The demo build in the browser

Open <http://127.0.0.1:8000> and confirm, writing down what you see:

1. **Red banner** at the top of every page: Persian sentence first, then
   `Demo: every record here is fabricated.`
2. Search `ساختگی` → 36 fabricated products over two pages (`/search/?q=ساختگی`).
3. One product page: IRC `DEMO-0001`, source link `https://demo.example/fabricated` (a reserved address
   that never resolves) and the Persian source name `منبع ساختگی (دادهٔ نمایشی)`.
4. `/prices/`: exactly one row, `۱۱۱٬۰۰۰ ریال`, labelled `مبلغ ساختگی، تأییدنشده`, plus the note that
   the row is not stored in the database.
5. `/staff/login/` shows the staff sign-in page (debug build only) and carries the banner too.
6. A wrong address (`/no-such-page/`) shows Django's own debug 404 — expected in this build, and the
   one page without the banner; the guide says so.
7. Resize to a narrow window (or DevTools device mode at 390 px): the layout stays right-to-left and
   does not scroll sideways.

---

## 6. Loopback only

```powershell
docker compose port web 8000        # must print 127.0.0.1:8000
docker compose port db 5432         # must print 127.0.0.1:<POSTGRES_PORT from .env>
Get-NetIPAddress -AddressFamily IPv4 |
  Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
  ForEach-Object {
    $ip = $_.IPAddress
    try { $r = (Invoke-WebRequest "http://${ip}:8000/" -TimeoutSec 3 -UseBasicParsing).StatusCode }
    catch { $r = 'refused' }
    "$ip -> $r"
  }
```

Expected: every non-loopback address reports `refused`. Any `200` here is a finding — stop and report.

---

## 7. Status, stop, restart, persistence (artefact 4)

```powershell
# a) status while running
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1 ; "status exit=$LASTEXITCODE"
# b) second start is a no-op
$before = (Get-FileHash .env).Hash
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -SkipBuild ; "second start exit=$LASTEXITCODE"
$before -eq (Get-FileHash .env).Hash          # must print True

# c) stop keeps everything
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1 ; "stop exit=$LASTEXITCODE"
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1 ; "status after stop exit=$LASTEXITCODE"
docker volume ls                              # the project volume must still be listed

# d) restart finds the same data
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -SkipBuild ; "restart exit=$LASTEXITCODE"
```

Expected: (a) exit 0 and `DarooBank works, with its database`; (b) True, exit 0; (c) exit 0 then
**exit 1** with `nothing answers`, and the volume listed; (d) exit 0, and the same 36 products in the
browser.

---

## 8. Going back to the normal database (the behaviour this mission changed)

```powershell
# change only the database line, and leave the demo flag behind on purpose
(Get-Content .env -Raw).Replace('POSTGRES_DB=daroobank_demo', 'POSTGRES_DB=daroobank_dev') |
  Set-Content .env -NoNewline -Encoding ASCII   # .env is ASCII; keep it that way, and without a BOM
Select-String -Path .env -Pattern '^POSTGRES_DB=|^DAROOBANK_DEMO_DATA='
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -SkipBuild ; "switch back exit=$LASTEXITCODE"
Select-String -Path .env -Pattern '^POSTGRES_DB=|^DAROOBANK_DEMO_DATA='
```

**With the AI-06 patch applied**, expected: `Turned demo data off: this .env names a database that is
not a demo one.`, **exit 0**, and `DAROOBANK_DEMO_DATA=0` on the second `Select-String`; the site then
serves the empty development database with **no** demo banner, and `daroobank_demo` keeps its 36 rows.

**Without the patch** (plain `7ccb0d7`), expected instead: the site comes up, then
`STOPPED: The site runs, but the demo data was refused…` and **exit 1**. Both outcomes write nothing
to `daroobank_dev`; record which one you saw, since it tells us whether the patch is in your tree.

---

## 9. Final cleanup — only this project

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1
docker compose ps -a
docker compose config --format json | ConvertFrom-Json | ForEach-Object { $_.volumes }   # the one named volume
docker volume ls
```

Leaving the volume is the safe default: it costs disk, not data. **Only** if the review data is
genuinely disposable and you are inside this project folder, the deliberate act is:

```powershell
docker compose down --volumes     # deletes exactly daroobankcom_postgres_data, nothing else
```

The name comes from `COMPOSE_PROJECT_NAME=daroobankcom`, which `Start-DarooBank.ps1` writes into `.env`.
The repository's own harnesses (`Test-RealStack.ps1`, `check_stack.sh`) also end with `down -v`, but only
in a throwaway checkout: `Test-RealStack.ps1` throws unless `CI=true`, and `check_stack.sh` refuses to
run at all if a `.env` already exists. Neither can touch this machine's volume, and neither is part of
this procedure.

Never `docker volume prune`, `docker system prune`, `docker image prune -a`, or Docker Desktop's
"Clean / Purge data" — they reach other projects' volumes and images.

---

## 10. What to send back

| Artefact | From |
|---|---|
| 1. Environment block | §1, verbatim |
| 2. `git rev-parse HEAD` line | §2 |
| 3. First-start output, with `.env` values redacted as in §4 | §4 |
| 4. Exit codes of: status, second start, stop, status-after-stop, restart | §7 |
| 5. `docker compose port` lines and the non-loopback probe | §6 |
| 6. Screenshot of the home page with the red banner (and one at 390 px if convenient) | §5 |

## 11. Result table (fill in)

| Step | Expected | Observed | Pass? |
|---|---|---|---|
| Refusals before first start | 2 × exit 1, no `.env` | | |
| Missing / stopped Docker message | exit 1, message names Docker | | |
| First start `-Demo` | exit 0, ready banner, no secret printed | | |
| `.env` shape | no BOM, no CRLF, hex secrets | | |
| Red banner on every page | yes, Persian + English | | |
| 36 fabricated products, `DEMO-0001`, `demo.example` | yes | | |
| Sample price `۱۱۱٬۰۰۰` marked unverified | yes | | |
| Narrow layout stays RTL, no sideways scroll | yes | | |
| Loopback only | both ports `127.0.0.1`, others refused | | |
| Status running / after stop | exit 0 / exit 1 | | |
| Stop keeps volume and data | volume listed, data intact | | |
| Restart | exit 0, same data, same `.env` hash | | |
| Switch back to normal database | patch: exit 0 + flag cleared / plain: exit 1 with refusal | | |
| Cleanup touches only this project | yes | | |

**Any row that does not match is a finding to report before the local review is called done.**
