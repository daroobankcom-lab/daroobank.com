# Run DarooBank on a Windows 11 computer

This is a local review build with Django's development server and debug pages. It is **not** a public or production site. Only the computer it runs on can open it: the site and PostgreSQL both listen on `127.0.0.1`.

## Before the first start

- Windows 11 with virtualization turned on, and [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) with its WSL 2 engine, set to Linux containers (the default).
- An internet connection for the first build, and about 3 GB of free disk space.
- This repository on the computer, by `git clone` or as an unpacked ZIP file.

Python, PostgreSQL and Node.js are not needed.

## Start

Start Docker Desktop and wait until it says that the engine is running. Open PowerShell in the repository folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -Demo
```

Then open <http://127.0.0.1:8000>. The first start takes several minutes; later ones are much shorter.

`-ExecutionPolicy Bypass` applies to this one command. Windows otherwise refuses downloaded scripts.

The script checks Docker, creates `.env` with random secrets if there is none, validates the Compose settings, builds the image, starts PostgreSQL, checks that the database can store Persian text in UTF-8, starts the application, and waits until a page that reads the database answers. It never prints a secret, and Git ignores `.env`.

`-Demo` uses a separate database, `daroobank_demo`, filled with 36 fabricated products. Without it the site starts with the empty `daroobank_dev` database. The choice is stored in `.env`, so later starts do not need `-Demo`. To go back, set `POSTGRES_DB=daroobank_dev` in `.env` and start again: the script turns the demo flag off by itself and says so, because demo data is never written into a database that is not a demo one. Both databases keep their data.

## Status, logs and stop

The status command also prints each container's state, and says whether a site that does not answer
is still starting or stopped. The stack's readiness gate is the start script itself: it asks for a
database-backed page, so "DarooBank is ready" means the migrations have run. The database keeps its
health check; the application has none, and that absence is a pinned decision of ADR 0237.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1
```

Add `-Lines 200` to the status command for more of the log.

## Your data

PostgreSQL stores its data in a Docker volume, not in a container. It survives stopping, restarting, updating the code and replacing the containers. After restarting Windows or Docker Desktop, or updating the code with `git pull`, run the start command again.

The data belongs to `.env`, not to the folder name. If you move the repository or unpack a newer ZIP file into another folder, stop the old copy first and copy its `.env` across; without it the new folder starts with an empty database of its own.

Safe to run at any time, and none of them removes records:

- `Start-DarooBank.ps1`, with or without `-Demo` or `-SkipBuild`;
- `Status-DarooBank.ps1` (it only reads);
- `Stop-DarooBank.ps1` (it stops the containers and keeps the volume);
- `docker compose stop`, `docker compose start`, `docker compose restart`, `git pull`;
- stopping or restarting Docker Desktop, or the computer.

These remove the data, and no script runs them for you: `docker compose down -v`, `docker volume rm`, "Clean / Purge data" or a factory reset in Docker Desktop, and uninstalling Docker Desktop. A volume is not a backup.

Keep `.env`. The scripts read it the way Compose does, so a line written as `export POSTGRES_DB="daroobank_dev"` and a file saved by a Windows editor with a byte order mark both work. The volume opens only with the password it was created with, so the start script refuses to make a new `.env` while the volume exists. If `.env` is lost and the data does not matter, delete the volume that the message names with `docker volume rm NAME` and start again. If the data matters, do not delete anything; the password can be reset from inside the database container.

## If the database was created with the wrong encoding

PostgreSQL stores text in an encoding chosen when the database is first created. DarooBank needs UTF-8: Persian product names and search terms cannot be stored in a database with another encoding, and the error PostgreSQL gives names no cause. A database that this stack creates is UTF-8; one created by hand, or by an older setup, may not be.

A start against such a database stops with a message that begins `The database was created with the text encoding` and names the encoding it found. Nothing is written to the database and no volume is removed.

- **If the database holds nothing you need**, recreate the volume on purpose. `docker compose down -v` removes that one volume; the next start creates a UTF-8 database and new containers. It is the only command in this guide that removes data, and you have to type it yourself.
- **If it holds records you want to keep**, copy them out first, then load them into a fresh volume:
  1. `docker compose exec -T db pg_dump -U $env:POSTGRES_USER -d $env:POSTGRES_DB > copy.sql` in PowerShell, or use the name and password from `.env`;
  2. recreate the volume as above and run the start command once, so the database exists;
  3. `docker compose exec -T db psql -U $env:POSTGRES_USER -d $env:POSTGRES_DB < copy.sql`;
  4. start again and check with `Status-DarooBank.ps1`, which prints the encoding of the database it reaches.

`Status-DarooBank.ps1` prints `Database text encoding:` on every run, so the encoding of a working stack is always visible. Reading it changes nothing.

## What the demo contains

- A red banner on every page says that the records are fabricated. The database name controls it: every database whose name ends in `_demo` has the banner, and the application refuses to open one with debug off.
- Product names, manufacturers and codes are visibly invented, and the source link uses `demo.example`, a reserved address that never opens.
- **There are no demo prices and no clinical text.** A stored price is public only once a reviewer has approved it, and a fabricated one must not look approved. The price page shows one fixed sample, marked as unverified, that is not in the database.
- No account is created. `seed_demo_data` refuses to run without `DAROOBANK_DEMO_DATA=1`, outside debug, in a database without the demo name, or in one that already holds other records.

## Staff pages

Create an account yourself; PowerShell asks for the password without showing it:

```powershell
docker compose exec web python manage.py createsuperuser
```

Then open <http://127.0.0.1:8000/staff/login/>. The staff portal works only in this debug build. It has no second sign-in factor, so do not enter real data or reuse a password.

## Step by step, with the output you should see

This is the same routine, written out for someone who does not program. After each step you can
compare what you see.

**Before the first start**

1. Windows 11 with virtualization on (Task Manager, Performance, CPU shows "Virtualization:
   Enabled"), and Docker Desktop installed with its WSL 2 engine set to Linux containers.
2. About 3 GB free disk, and an internet connection for the first build.
3. The repository in a folder you will keep, for example `C:\Users\<your name>\Documents\daroobank.com`.
   Do not rename or move that folder after the first start without copying its `.env` file with it,
   and never delete `.env`: the database only opens with the password it holds.

**Start**

4. In the folder, open PowerShell and run the start command above with `-Demo`. The first start
   takes minutes; later ones take seconds. You should see, in this order:

   ```
   Using the existing .env file.            (the first time: Created .env with new random secrets.)
   Building the application. The first time takes several minutes.
   Waiting for the application and its database.
   DarooBank is ready: http://127.0.0.1:8000
   The page above read the database, so the migrations have run. Status-DarooBank.ps1 shows the same state.
   ```

   If Docker Desktop was still starting, two extra lines appear first:

   ```
   Waiting for Docker Desktop to finish starting. This can take a minute after you sign in.
   Docker Desktop is ready.
   ```

   No password is ever printed.

5. Open <http://127.0.0.1:8000>. The home page carries a red banner saying the records are
   fabricated. `127.0.0.1` means this computer only: nothing is reachable from your network or the
   internet, and no tunnel or proxy should be put in front of it.

**Check, stop, restart**

6. Run the status command. It prints the two containers with their state (the database also shows
   its health check), the database text encoding, which must be `UTF8`, the last log lines, and one
   of these sentences:

   - `DarooBank works, with its database: http://127.0.0.1:8000`
   - `... is not working: the application container is running but does not answer yet, so it is
     probably still starting. Run Start-DarooBank.ps1.` — usually a start in progress.
   - `... is not working: nothing answers. Run Start-DarooBank.ps1.` — it is stopped.
   - `... is not working: it answers with an error (500). ...` — running but broken; the log lines
     above say why, most often a stopped database.

   `-Lines 200` shows more of the log. Everything, in one stream:
   `docker compose logs --no-color --tail 200` (add `web` or `db` for one container).

7. Run the stop command. It prints `DarooBank is stopped. All data is kept; Start-DarooBank.ps1
   continues where it was.` and verifies that no container is left running.

8. Run the start command again — `-Demo` is remembered in `.env`, so it is not needed twice. After a
   Windows restart or a Docker Desktop restart, the same command is all that is needed. The records
   and any staff account are still there.

**Proving it on your own Windows 11 machine**

The automated checks below run on Linux and on Windows Server, not on Windows 11 with Docker
Desktop. The whole loop takes about ten minutes to verify once:

1. Docker Desktop installed but closed; run the start command. It starts the engine or says what to
   do, then ends with `DarooBank is ready`.
2. Open the site: the home page with the red banner.
3. Run the status command: `Database text encoding: UTF8`, both services running, and
   `DarooBank works, with its database`.
4. Create a staff account and sign in at `/staff/login/`.
5. Run the stop command; reload the site — it must not answer.
6. Run the status command: `nothing answers`.
7. Run the start command again without `-Demo`: the site is back with the same records and the same
   staff account.
8. Optional: restart Windows, start Docker Desktop, run the start command; the records remain.

If any step behaves differently, keep the text the script printed: it names the step that failed.

## If something goes wrong

| Message or symptom | What to do |
|---|---|
| Docker Desktop is not running | Start it and wait for the engine |
| `Waiting for Docker Desktop to finish starting.` then it works | Normal for a minute after signing in; nothing to do |
| `Docker Desktop is still not ready after 60 seconds.` | The engine is stuck: open Docker Desktop, choose Restart, run the start command again |
| `Docker Desktop is set to Windows containers.` | Choose "Switch to Linux containers" in Docker's tray menu |
| `.env sets no value for: ...` | A line was deleted from `.env`: add it back (compare with `.env.example`); never delete the volume |
| `The application container stopped while it was starting; its log above says why.` | Read the log lines above it; the message names the cause |
| Windows containers | Choose "Switch to Linux containers" in Docker's tray menu |
| Port 8000 is used by another program | Close that program |
| `The database was created with the text encoding ...` | The volume predates this stack or was made by hand: see "If the database was created with the wrong encoding" above |
| `POSTGRES_DB is "..." ... the name must end in "_demo"` | The demo rule is lower case: write `daroobank_demo`, or choose a name that does not end in `_demo` |
| The PostgreSQL port is not available | Change `POSTGRES_PORT` in `.env`, for example to `5440` |
| The build failed without an internet connection | Add `-SkipBuild` to start the version built last time |
| An unknown address shows an English "Page not found" page | Expected: debug mode uses Django's own page |

## How this is tested

The `local-review` job in [`checks.yml`](../.github/workflows/checks.yml) runs these scripts with PowerShell 7 on Linux against the real containers (`scripts/windows/check_stack.sh`), with HTTP and Chromium checks. The `windows-scripts` job runs them in Windows PowerShell 5.1 on Windows Server 2025: once with a stand-in for Docker, and once with the real `docker.exe`, real Linux containers in WSL 2 and Microsoft Edge. Docker Desktop and Windows 11 themselves are not part of any automated test.

| Check | Runs on | Status |
|---|---|---|
| the three scripts with a stand-in for Docker: `.env` creation, refusals, exit codes, paths with a space and Persian letters | Windows Server 2025, Windows PowerShell 5.1 | automated, passing |
| the same scripts against the real containers, then every page over HTTP | Linux, PowerShell 7, real Docker | automated, passing |
| the documented commands with the real `docker.exe`, real Linux containers in WSL 2, Microsoft Edge | Windows Server 2025, Windows PowerShell 5.1 | automated, passing |
| `docker compose config`, a start, and the volume surviving a normal shutdown | Linux, real Docker | automated, passing |
| this guide, end to end | a real Windows 11 desktop with Docker Desktop | **not yet performed**; the ten-minute list above is the check |

What still separates this from a public site is in the [production deployment plan](PRODUCTION_DEPLOYMENT_PLAN.md).
