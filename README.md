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

## What installing it does

| Creates | Details | Removed on uninstall |
|---|---|---|
| User `trellis-integration` | Holds `trellis_integration` and nothing else. Random password nobody knows, no email. Owns every log Trellis creates. | **Blocked**, not deleted: it owns the logs Trellis wrote. Its role and tokens go. A reinstall reactivates it. |
| Role `trellis_integration` | `config/install/user.role.trellis_integration.yml`, enforced dependency on this module. | Yes, by Drupal. |
| Scope `trellis` | `farm_trellis.oauth2_scopes.yml`: static scope, granularity `role`, grant `client_credentials` only. | Yes, with the module. |
| Client `trellis` | Created in `hook_install()` (the `farm_surveystack` pattern): confidential, `client_credentials` only, scope `trellis`, acting as `trellis-integration`, 5-minute tokens. **No secret.** | Yes, in `hook_uninstall()`, with every token it issued. |
| `farm_activity` | A dependency, so installing this module enables it. | No: other logs may use it. |

Why a user as well as a client: in simple_oauth 6 a `client_credentials` token acts as the client's user, and its
roles are the scope's role intersected with that user's roles. simple_oauth refuses `client_credentials` for a
client without a user.

## The role, exactly

| Permission | Why |
|---|---|
| `create activity log` | Write-back: Trellis creates one activity log per work item event. |
| `update own activity log` | Upload files **into** a log Trellis created (`POST /api/log/activity/{id}/image`). |
| `use text format default` | The activity log's `notes` use the `default` format. Without it the create returns 422. |
| `create rcd_intake log` | Intake submission (Trellis ADR 0013). Remove when ADR 0013 is withdrawn. |
| `view any farm organization`, `view any land asset`, `view any rcd_intake log`, `view any rcd_site_assessment log`, `view any rcd_rcp plan`, `view any rcd_practice_implementation plan`, `view any activity log` | The poller's reads. farmOS ≥ 4.0.7 also checks these before it allows a JSON:API filter. |
| `access content` | Taxonomy terms. |

Not granted, on purpose: `create log` (uploading to the bundle endpoint `/api/log/activity/image` needs it for every
log type), any `update any …`, any `delete …`, anything on plans except viewing, and the UI permissions
`rcd_staff` has for people (comments, toolbar, dashboard, reports, revisions, `access user profiles`).

## Install

1. Install the module (Composer, then `drush en farm_trellis -y`). The client cannot issue a token yet.
2. Generate the secret **in Trellis's secret store**, then pipe it in. The command reads stdin only, never an
   argument, and Drupal keeps only a hash:

   ```bash
   # Example: macOS Keychain on a test machine. In production, read it from Trellis's secret store.
   security add-generic-password -U -a trellis -s farmos-<instance>-farm-trellis -w "$(openssl rand -hex 32)"
   security find-generic-password -a trellis -s farmos-<instance>-farm-trellis -w \
     | drush farm_trellis:set-secret
   ```

   Run the same command again to rotate the secret. Tokens already issued stay valid until they expire (5 minutes).
3. Trellis then signs in with:

   ```bash
   curl -X POST https://<instance>/oauth/token -d grant_type=client_credentials -d client_id=trellis \
     --data-urlencode client_secret="$SECRET" -d scope=trellis
   ```

   ```python
   import requests
   tok = requests.post(f"{base}/oauth/token", data={"grant_type": "client_credentials", "client_id": "trellis",
                       "client_secret": secret, "scope": "trellis"}, timeout=30).json()["access_token"]
   ```

## Tests

Both run against a **test instance**, inside a database snapshot that is restored afterwards. Never run them against
an RCD's production instance: `check_role.py` creates logs and uploads a file.

- `tests/live/check_role.py`: the permission matrix over HTTP (standard library only). Needs `FARMOS_BASE_URL`,
  `FARMOS_OAUTH_CLIENT_SECRET`, and `OTHER_ACTIVITY_LOG_ID` (an activity log owned by someone else).
- `tests/live/check_state.php`: what the module leaves on the site.
  `drush php:script repos/farm_trellis/tests/live/check_state.php -- installed` (or `-- uninstalled`).

### Results, 2026-12-06 (epearse/trellis#140)

Trellis's reference instance (farmOS `4.x-dev` `76f52af`, Drupal 11.4.14, PHP 8.4.28, farm_rcd 1.4.0 `f58bbb6`,
simple_oauth 6.1.5), in a snapshot restored afterwards.

| Check | Result |
|---|---|
| Install: user, role, scope and client created; `farm_activity` enabled | `check_state.php installed` 8/8 |
| Token before the secret is set | 401 |
| `drush farm_trellis:set-secret` with a secret under 32 characters | refused |
| Token: `client_credentials`, scope `trellis` | 200 |
| Token with scope `rcd_staff`, or by the password grant | 400 |
| Reads with the poller's filter group: farm organizations, land assets, intake, site assessment, RCP, practice plans, activity logs, taxonomy terms | 200 each |
| Create an activity log / replay the same uuid | 201 / 409 |
| Upload a file into its own activity log | 200 |
| Create an `rcd_intake` log | 201 |
| Upload to the bundle endpoint `/api/log/activity/image` | 403 |
| Create an `rcd_site_assessment` log; create an `rcd_rcp` plan | 403, 403 |
| PATCH and DELETE an RCP and a practice plan | 403 each |
| PATCH an intake, a land asset, a farm organization | 403 each |
| PATCH, or upload into, an activity log another user owns | 403, 403 |
| DELETE its own activity log | 403 |
| A token with a bad signature (as if signed by another instance's key) | 401 |
| `check_role.py` total | 27/27 |
| Trellis spike 01 adapter on the `trellis` client: keyset and full sync, cursor resume, SIGKILL mid-sync, counts | all pass; keyset equals full (10 rows: 1 farm, 2 land, 3 intakes including the 2 the checks created, 1 site assessment, 1 RCP, 2 practice plans) |
| Spike 01 write-back: create log, upload image and file, replay | created and uploaded, then a no-op on replay; plans unchanged |
| Uninstall: client, role, scope and tokens gone; user blocked; `farm_activity` still on | `check_state.php uninstalled` 6/6; token request 401 |
| Reinstall | the blocked user is reactivated with only `trellis_integration` |

The first run found that the role also needs `use text format default` (the activity log create returned 422
without it). It is now in the role.

## Requirements

- farmOS 4.x (Drupal 11), **4.0.7 or later** on production (JSON:API filter access). Tested on farmOS `4.x-dev`
  `76f52af` with Drupal 11.4.14, PHP 8.4.28 and simple_oauth 6.1.5.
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

## Decisions (recorded 2026-12-06, epearse/trellis#141 and #140)

1. **Repository:** `epearse/farm_trellis` for now. Transfer it to the organization that will own Trellis before
   Gate A; GitHub redirects the old URL after a transfer.
2. **Licence:** GPL-2.0-or-later, the same as farmOS and `farm_rcd`. Drupal modules must be GPL-compatible.
3. **Visibility:** public. This is the farmOS norm and makes a Composer install simple for Farmier. Nothing
   secret belongs in the module.
4. **Hard dependency on `farm_rcd`:** yes. The role's permissions (`create rcd_intake log`, `view any rcd_* …`)
   only exist when `farm_rcd` is enabled, and every target instance has it. Still to confirm with Farmier,
   together with enabling `farm_activity` ([epearse/trellis#38](https://github.com/epearse/trellis/issues/38)).
5. **A service user, blocked on uninstall** and **the secret set from stdin by the operator** (Trellis ADR 0009,
   amendment 2026-12-06). The module never generates, prints or logs a secret.

## Licence

GPL-2.0-or-later. See `LICENSE.txt`.
