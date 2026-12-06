# farm_trellis

A farmOS 4.x module that gives the Trellis integration its own OAuth2 client, role and scope on a farmOS:
Conservation Planner (`farm_rcd`) instance. It replaces the interim arrangement where Trellis signs in as a
service user holding the `rcd_staff` role.

| Thing | Name |
|---|---|
| Module | `farm_trellis` |
| OAuth2 client (consumer) | `trellis` |
| Role | `trellis_integration` |
| Scope | `trellis` |

Naming follows Mike Stenta's advice (Farmier, 2026-10-04): one client, role and scope per integration, named for
that integration, rather than a general-purpose `rcd_integration`.

## Status

**Scaffold only.** The module installs and uninstalls cleanly, and installing it enables `farm_activity`. It does
not yet create a client, a role or a scope, and it grants no permissions. There is no `farm_trellis.install`
yet: Drupal's coding standard rejects empty `hook_install()`/`hook_uninstall()` stubs, so the file arrives with
the code that creates and removes the client, role and scope. That work is
[epearse/trellis#140](https://github.com/epearse/trellis/issues/140); repository setup was
[epearse/trellis#141](https://github.com/epearse/trellis/issues/141).

## What it will grant (summary of #140)

- **Create:** `activity` logs (and update its own, so files can be uploaded into them) and `rcd_intake` logs.
- **Read:** farm organizations, land assets, `rcd_intake` / `rcd_site_assessment` / `activity` logs, RCP and
  practice-implementation plans, taxonomy terms.
- **Never:** anything on plans beyond viewing, `create log` across all types, `update any …`, `delete …`.

The client secret is generated on each instance and kept in Trellis's secret store. It is never committed here.

## Requirements

- farmOS 4.x (Drupal 11). Tested locally on farmOS `4.x-dev` with Drupal 11.4.14 and PHP 8.4.
- `farm_rcd` 1.4 or later (tested on the `1.x` branch at 1.4.0, `f58bbb6`).
- `farm_activity`, which ships with farmOS. Installing this module enables it; uninstalling this module leaves it
  enabled, because other logs may use it.

## Install for development (Composer path repo)

The same method as `farm_rcd` on the Trellis local instance (Trellis repo,
`docs/reference/local-farmos-instance.md`).

```bash
cd ~/source/farmOS/www/repos
git clone https://github.com/epearse/farm_trellis.git
```

In `www/composer.json`, put `{"type": "path", "url": "repos/farm_trellis"}` at the top of `repositories` and add
`"drupal/farm_trellis": "*"` to `require`. Then:

```bash
cd ~/source/farmOS
docker compose exec -T -u www-data -e COMPOSER_HOME=/tmp/composer www \
  composer update drupal/farm_trellis --no-interaction
docker compose exec -T -u www-data www drush cr
docker compose exec -T -u www-data www drush en farm_trellis -y
```

## Decisions (recorded 2026-12-06, epearse/trellis#141)

1. **Repository:** `epearse/farm_trellis` for now. Transfer it to the organization that will own Trellis before
   Gate A; GitHub redirects the old URL after a transfer.
2. **Licence:** GPL-2.0-or-later, the same as farmOS and `farm_rcd`. Drupal modules must be GPL-compatible.
3. **Visibility:** public. This is the farmOS norm and makes a Composer install simple for Farmier. Nothing
   secret belongs in the module.
4. **Hard dependency on `farm_rcd`:** yes. The role's permissions (`create rcd_intake log`, `view any rcd_* …`)
   only exist when `farm_rcd` is enabled, and every target instance has it. Still to confirm with Farmier,
   together with enabling `farm_activity` ([epearse/trellis#38](https://github.com/epearse/trellis/issues/38)).

## Licence

GPL-2.0-or-later. See `LICENSE.txt`.
