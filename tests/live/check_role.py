"""Live permission checks for the trellis client, role and scope.

Run against a test instance only (never an RCD's production instance): it creates logs and uploads a file.
Take a database snapshot first and restore it afterwards. Python 3.10+, standard library only.

Environment:
    FARMOS_BASE_URL              e.g. http://localhost
    FARMOS_OAUTH_CLIENT_SECRET   the trellis client's secret, from the secret store
    OTHER_ACTIVITY_LOG_ID        uuid of an activity log owned by someone other than trellis-integration
    OTHER_TENANT_TOKEN           optional: a bearer token issued by a different farmOS instance

Prints one line per check and exits non-zero if any check gets a status it should not.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = os.environ["FARMOS_BASE_URL"].rstrip("/")
API = "application/vnd.api+json"
TAG = "farm_trellis role check, safe to delete"


def call(method: str, path: str, token: str | None, body: bytes | None = None, headers: dict | None = None):
    req = urllib.request.Request(BASE + path, data=body, method=method, headers=headers or {})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, None


def jsonapi(method: str, path: str, token: str, doc: dict | None = None):
    body = json.dumps(doc).encode() if doc is not None else None
    return call(method, path, token, body, {"Accept": API, "Content-Type": API})


def token() -> str:
    form = urllib.parse.urlencode({
        "grant_type": "client_credentials", "client_id": "trellis",
        "client_secret": os.environ["FARMOS_OAUTH_CLIENT_SECRET"], "scope": "trellis",
    }).encode()
    status, body = call("POST", "/oauth/token", None, form, {"Content-Type": "application/x-www-form-urlencoded"})
    if status != 200:
        sys.exit(f"token request failed: {status} {body}")
    return body["access_token"]


results: list[tuple[str, int, set[int]]] = []


def check(name: str, status: int, expect: set[int]) -> int:
    results.append((name, status, expect))
    print(f"{'PASS' if status in expect else 'FAIL'}  {status}  (want {'/'.join(map(str, sorted(expect)))})  {name}")
    return status


def first_id(tok: str, path: str) -> str | None:
    status, body = jsonapi("GET", path + "?page[limit]=1", tok)
    return body["data"][0]["id"] if status == 200 and body and body.get("data") else None


def main() -> None:
    tok = token()
    print("PASS  200  token: client_credentials, client trellis, scope trellis")

    # Reads the poller makes, each with the changed/id filter group it uses (farmOS >= 4.0.7 checks view access
    # before allowing a JSON:API filter).
    flt = "?filter[c][condition][path]=changed&filter[c][condition][operator]=%3E%3D&filter[c][condition][value]=0&sort=changed,id&page[limit]=5"
    for path in ["/api/organization/farm", "/api/asset/land", "/api/log/rcd_intake", "/api/log/rcd_site_assessment",
                 "/api/plan/rcd_rcp", "/api/plan/rcd_practice_implementation", "/api/log/activity",
                 "/api/taxonomy_term/rcd_watershed"]:
        status, body = jsonapi("GET", path + flt, tok)
        n = len(body.get("data", [])) if status == 200 and body else 0
        check(f"read {path} (rows {n})", status, {200})

    # Writes it must have.
    log_id = str(uuid.uuid4())
    status, _ = jsonapi("POST", "/api/log/activity", tok, {"data": {"type": "log--activity", "id": log_id,
                        "attributes": {"name": TAG, "status": "done", "notes": {"value": TAG, "format": "default"}}}})
    check("create activity log", status, {201})
    status, _ = jsonapi("POST", "/api/log/activity", tok, {"data": {"type": "log--activity", "id": log_id,
                        "attributes": {"name": TAG}}})
    check("create the same activity log again (replay)", status, {409, 422})
    png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                        "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
    up = {"Accept": API, "Content-Type": "application/octet-stream",
          "Content-Disposition": 'file; filename="farm-trellis-check.png"'}
    status, _ = call("POST", f"/api/log/activity/{log_id}/image", tok, png, up)
    check("upload a file into its own activity log", status, {200})
    status, _ = jsonapi("POST", "/api/log/rcd_intake", tok, {"data": {"type": "log--rcd_intake",
                        "attributes": {"name": TAG, "status": "pending", "intake_farm_name": "Example Farm Z"}}})
    check("create rcd_intake log", status, {201})

    # Everything it must not do.
    status, _ = call("POST", "/api/log/activity/image", tok, png, up)
    check("upload to the bundle endpoint (needs `create log`)", status, {403})
    status, _ = jsonapi("POST", "/api/log/rcd_site_assessment", tok, {"data": {"type": "log--rcd_site_assessment",
                        "attributes": {"name": TAG}}})
    check("create rcd_site_assessment log", status, {403})
    status, _ = jsonapi("POST", "/api/plan/rcd_rcp", tok, {"data": {"type": "plan--rcd_rcp", "attributes": {"name": TAG}}})
    check("create rcd_rcp plan", status, {403})
    for bundle in ["rcd_rcp", "rcd_practice_implementation"]:
        pid = first_id(tok, f"/api/plan/{bundle}")
        if pid is None:
            print(f"SKIP  no {bundle} plan to PATCH")
            continue
        status, _ = jsonapi("PATCH", f"/api/plan/{bundle}/{pid}", tok,
                            {"data": {"type": f"plan--{bundle}", "id": pid, "attributes": {"name": TAG}}})
        check(f"PATCH {bundle} plan", status, {403})
        status, _ = jsonapi("DELETE", f"/api/plan/{bundle}/{pid}", tok)
        check(f"DELETE {bundle} plan", status, {403})
    for path, typ in [("/api/log/rcd_intake", "log--rcd_intake"), ("/api/asset/land", "asset--land"),
                      ("/api/organization/farm", "organization--farm")]:
        eid = first_id(tok, path)
        if eid:
            status, _ = jsonapi("PATCH", f"{path}/{eid}", tok, {"data": {"type": typ, "id": eid, "attributes": {"name": TAG}}})
            check(f"PATCH {typ}", status, {403})
    other = os.environ.get("OTHER_ACTIVITY_LOG_ID")
    if other:
        status, _ = jsonapi("PATCH", f"/api/log/activity/{other}", tok,
                            {"data": {"type": "log--activity", "id": other, "attributes": {"name": TAG}}})
        check("PATCH an activity log another user owns", status, {403})
        status, _ = call("POST", f"/api/log/activity/{other}/image", tok, png, up)
        check("upload into an activity log another user owns", status, {403})
    else:
        print("SKIP  OTHER_ACTIVITY_LOG_ID not set")
    status, _ = jsonapi("DELETE", f"/api/log/activity/{log_id}", tok)
    check("DELETE its own activity log", status, {403})
    status, _ = jsonapi("GET", "/api/user/user", tok)
    check("list users (no `access user profiles`)", status, {200, 403})

    # Tokens it must not accept.
    head, payload, sig = tok.split(".")
    status, _ = jsonapi("GET", "/api/log/activity", f"{head}.{payload}.{sig[::-1]}")
    check("token with a bad signature (as if from another instance's key)", status, {401})
    foreign = os.environ.get("OTHER_TENANT_TOKEN")
    if foreign:
        status, _ = jsonapi("GET", "/api/log/activity", foreign)
        check("token issued by another farmOS instance", status, {401})

    failed = [r for r in results if r[1] not in r[2]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
