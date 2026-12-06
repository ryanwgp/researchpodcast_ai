# Desktop analysis database (airlocked Postgres)

This folder sets up the **analysis copy** of the paper pool on Ryan's Windows 11
desktop (DECISIONS D32). The weekly pipeline never depends on it: the pool of record is
the SQLite file in S3, and this database is a read-mostly copy for ad hoc SQL.

Goals, in Ryan's words: an "airlocked container", isolated from the rest of the PC,
with no inbound ports, and kept away from the Windows UI so it runs as a true
background service that Windows does not index, scan into its own views, or surface.

Setting this up on the desktop is a separate, later session with a local clone. This
file is the plan for that session.

## Two layers of isolation

```
Windows 11 (desktop, UI, user folders)
 └── Layer 1: dedicated WSL2 Linux distro "rp-analysis" (locked down, no Docker Desktop)
      └── Layer 2: Docker Engine + compose.yaml in this folder
           ├── db    (Postgres 18, internal network only, no ports)
           ├── psql  (client, started on demand)
           └── sync  (later PR: the only container allowed outbound, to S3)
```

Layer 1 keeps Windows away from the database. Layer 2 keeps the database away from
everything else, including the Linux distro it runs in. No Docker Desktop: it adds a
tray app, a Windows UI and Explorer integration, which is the opposite of the goal.
(Hyper-V VM was considered and not needed.)

## Layer 1: the WSL2 distro

WSL2 runs Linux distros inside a lightweight hidden VM. By default it is wired *into*
Windows for convenience: Windows drives are mounted inside Linux, Linux can launch
Windows programs, and Explorer shows Linux files. Each step below turns one of those
links off.

| Step | What it does |
|---|---|
| 1. Own distro, own folder | `wsl --install Ubuntu-24.04 --name rp-analysis --location D:\WSL\rp-analysis` (any folder outside your user profile). A distro used only for this, so other WSL work never shares its files or packages. |
| 2. Exclude from indexing | *Settings > Privacy & security > Searching Windows > Add an excluded folder*: that folder. Windows Search never reads the virtual disk. |
| 3. `[automount] enabled=false` | Linux cannot see `C:\` or `D:\`; the container side has no path into your Windows files. |
| 4. `[interop] enabled=false`, `appendWindowsPath=false` | Linux cannot launch Windows programs, and your Windows PATH is not exposed inside Linux. |
| 5. `[boot] systemd=true` | Lets Docker Engine run as a Linux service. |
| 6. `.wslconfig`: `localhostForwarding=false`, `firewall=true` | Linux ports are not forwarded to Windows localhost, and the Hyper-V firewall blocks inbound traffic to WSL. This file applies to every distro you have. |
| 7. Hide the Explorer "Linux" entry | A registry setting removes the Linux node from File Explorer's side pane. Exact key to be checked on current Windows 11 during setup. |
| 8. Docker Engine, not Docker Desktop | Installed inside the distro from Docker's apt repository. No Windows component at all. |
| 9. Hidden keep-alive task | WSL stops a distro shortly after its last Windows-side process exits, even with services running. A Task Scheduler task "At startup", "Run whether user is logged on or not", runs `wsl.exe -d rp-analysis --exec sleep infinity`, with no window. |

`/etc/wsl.conf` inside the distro (then `wsl --terminate rp-analysis`):

```ini
[boot]
systemd = true
[automount]
enabled = false
mountFsTab = false
[interop]
enabled = false
appendWindowsPath = false
```

`%UserProfile%\.wslconfig` on Windows:

```ini
[wsl2]
localhostForwarding = false
firewall = true
```

Known limits, accepted: all WSL2 distros share one hidden VM and kernel, so isolation
between distros is weaker than between VMs; a WSL update can change defaults, so the
setup session ends with a check script that confirms each setting; the keep-alive task
is the least robust part.

## Layer 2: the container controls (compose.yaml)

| Control | What it does |
|---|---|
| No `ports:` section | Nothing in the distro, on Windows or on the LAN can open a connection to Postgres; there is no listening port outside Docker's private network. |
| `networks: airlock` with `internal: true` | The network has no gateway, so the database cannot reach the internet or your LAN even if something inside it tried. |
| Named volume `pgdata` | Data lives in a Docker-managed volume inside the distro's virtual disk, never in a folder you browse. |
| No host bind mounts | The container sees none of the distro's files, so it can't read or change anything outside its own volume. |
| `user: postgres` | The database runs as an unprivileged user, never root. |
| `read_only: true` + `tmpfs` | The container's own filesystem can't be modified; only the data volume and two in-memory scratch folders are writable. |
| `cap_drop: [ALL]` | Removes every Linux kernel privilege (raw network, changing file owners, and so on). |
| `no-new-privileges` | No process inside can gain more rights later, e.g. through a setuid program. |
| `mem_limit`, `cpus`, `pids_limit` | Caps memory, CPU and process count, so a runaway query can't starve the desktop. |
| `POSTGRES_PASSWORD_FILE` + secret | The password is a file in the distro, mounted read-only into the container; never in the repo, an environment variable or `docker inspect`. |
| `psql` service on demand | You query from a client container on the same private network, so no port is ever needed. |
| `sync` (later PR) | The only container with outbound access: it downloads the pool file from S3 with a read-only IAM key scoped to that one object, and loads it here. Outbound only; nothing calls in. |

## Running it (inside the distro, not Windows)

```bash
git clone https://github.com/ryanwgp/researchpodcast_ai.git && cd researchpodcast_ai/desktop/analysis
mkdir -m 700 secrets && openssl rand -base64 24 > secrets/pg_password.txt && chmod 600 secrets/pg_password.txt
docker compose up -d            # starts db; restarts with Docker (restart: unless-stopped)
docker compose run --rm psql    # SQL prompt; \q to leave
```

You open a shell in the distro only when you want to query: `wsl -d rp-analysis` from
a terminal. Nothing else on Windows shows it.

Want a GUI tool such as DBeaver later? That needs a port, which breaks "no open ports".
The narrow version is `ports: ["127.0.0.1:5432:5432"]`, reachable only inside the
distro while `localhostForwarding=false`. That would be a separate decision.

Status: compose file validated with `docker compose config`; not yet run on a real
host (no Docker daemon in the build sandbox).
