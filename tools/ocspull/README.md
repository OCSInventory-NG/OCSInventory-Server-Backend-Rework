# ocspull

Copies the inventories of a **source** OCS Inventory backend into a
**destination** backend, through their REST API.

Use it when agents report to a backend that is not allowed to open connections
to the main one (a DMZ, for example): the destination side connects to the
source and pulls the new and updated inventories.

```text
agents --> source backend <-- ocspull --> destination backend
```

## Requirements

- Python 3, no additional package.
- HTTP(S) access from the host running the script to both backends.
- One database per backend.
- The same section and field names in the templates of both backends. Ids may
  differ.
- `client_max_body_size 64m;` in the Nginx configuration of the destination, so
  large inventories are not rejected with an HTTP 413.

Create one account on each backend:

| Backend     | Permissions                                                         |
| ----------- | ------------------------------------------------------------------- |
| Source      | View assets (all of them), view inventory sections, view templates  |
| Destination | View, add and change assets                                         |

## Setup

Run as root on the destination server, from this directory:

```bash
install -D -m 755 ocspull.py /opt/ocspull/ocspull.py
install -m 600 ocspull.env.example /etc/ocspull.env
```

Edit `/etc/ocspull.env`, then check the connection and the permissions of both
accounts. Nothing is copied or stored:

```bash
set -a; . /etc/ocspull.env; set +a
/opt/ocspull/ocspull.py --test
```

Expected output:

```text
[INFO][2026-01-01 12:00:00,000]: SRC connection: OK (https://source.example.com)
[INFO][2026-01-01 12:00:00,100]: SRC view assets: OK (12 visible)
[INFO][2026-01-01 12:00:00,200]: SRC view inventory sections: OK
[INFO][2026-01-01 12:00:00,300]: SRC view templates: OK
[INFO][2026-01-01 12:00:00,400]: DST connection: OK (http://127.0.0.1:8081)
[INFO][2026-01-01 12:00:00,500]: DST view assets: OK (40 visible)
[INFO][2026-01-01 12:00:00,600]: DST add assets: OK
[INFO][2026-01-01 12:00:00,700]: DST change assets: OK
[INFO][2026-01-01 12:00:00,800]: Test passed
```

If fewer assets than expected are visible on the source, the account is limited
to some asset groups.

Run the first synchronization:

```bash
/opt/ocspull/ocspull.py
```

Schedule it in `/etc/cron.d/ocspull`, here every 15 minutes:

```text
*/15 * * * * root set -a; . /etc/ocspull.env; flock -n /run/ocspull.lock /opt/ocspull/ocspull.py > /dev/null
```

## Options

Every setting can come from the environment (`/etc/ocspull.env` above) or from the
command line. The command line wins when both are set.

| Option           | Variable       | Setting                                             |
| ---------------- | -------------- | --------------------------------------------------- |
| `--src-url`      | `SRC_URL`      | Backend the inventories are read from               |
| `--src-user`     | `SRC_USER`     | Account on the source                               |
| `--src-password` | `SRC_PASSWORD` | Password on the source                              |
| `--dst-url`      | `DST_URL`      | Backend the inventories are written to              |
| `--dst-user`     | `DST_USER`     | Account on the destination                          |
| `--dst-password` | `DST_PASSWORD` | Password on the destination                         |
| `--ca-file`      | `CA_FILE`      | Additional CA certificate to trust                  |
| `--state-file`   | `STATE_FILE`   | What was already pulled, defaults to `/usr/lib/ocsinventory-backend/ocspull-state.json` |
| `--log-file`     | `LOG_FILE`     | Log file, defaults to `/usr/share/ocsinventory-backend/logs/ocspull.log` |
| `--test`         |                | Check the connection and the permissions, then exit |

Example without any environment file:

```bash
/opt/ocspull/ocspull.py --test \
  --src-url https://source.example.com --src-user ocspull --src-password 'xxx' \
  --dst-url http://127.0.0.1:8081 --dst-user ocspull --dst-password 'xxx'
```

Passwords given on the command line are visible to the other users of the server (`ps`) and kept in the shell history: prefer the environment file for them.

The exit code is 0 on success and 1 when a check or an asset failed. Logs are
printed on the console and appended to the log file, which is not rotated by the
script. The directory of the log file must exist: set `LOG_FILE` when the script
runs on a server without the backend package.

## Behavior

- An asset is copied once its last inventory is at least 10 minutes old, so a
  half received inventory is never pulled.
- The first time an asset is seen, it is skipped if the destination already
  holds a more recent inventory.
- Assets logged as `ERROR` are retried on the next run.
- `PARTIAL` warnings mean that a section or a field is missing from the destination
  template. The rest is stored, and the asset is only sent again after its next
  inventory.
- Deletions, administrative data and deployments are not synchronized.
