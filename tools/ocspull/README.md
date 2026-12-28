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

Edit `/etc/ocspull.env`, then run it once by hand:

```bash
set -a; . /etc/ocspull.env; set +a
/opt/ocspull/ocspull.py
```

Expected output:

```text
12 inventories synchronized, 0 errors, 12 assets on the source
```

Schedule it in `/etc/cron.d/ocspull`, here every 15 minutes:

```text
*/15 * * * * root set -a; . /etc/ocspull.env; flock -n /run/ocspull.lock /opt/ocspull/ocspull.py >> /var/log/ocspull.log 2>&1
```

## Behavior

- An asset is copied once its last inventory is at least 10 minutes old, so a
  half received inventory is never pulled.
- The first time an asset is seen, it is skipped if the destination already
  holds a more recent inventory.
- `ERROR` lines are retried on the next run, and the exit code is 1.
- `PARTIAL` lines mean that a section or a field is missing from the destination
  template. The rest is stored, and the asset is only sent again after its next
  inventory.
- Deletions, administrative data and deployments are not synchronized.
