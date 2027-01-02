"""Test the SDK on the Apify platform. Start it with scripts/live-verify.sh, which explains the flags.

With --write it creates a temporary private Actor from live/, builds it, starts it, prints its report and deletes
it again. The output has only fixed words, HTTP status codes and the random name of this test.

A charge that costs money needs an Actor with a price, and only a person gives it one and publishes it:
--prepare-charge creates it, --charge runs it once, and --remove-charge takes its price away and deletes it after it
was unpublished.
"""
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROBE = os.environ.get("VERIFY_PROBE", "/usr/local/bin/live-probe")
PREFIX = "blood-sdk-verify-"
CHARGE_NAME = "blood-sdk-charge-test"
CHARGE_LIMIT_USD = 0.1
TEMPORARY = PREFIX + r"[0-9a-f]{16}(?:-ds|-kv|-rq)?"
NAME = f"{TEMPORARY}|{CHARGE_NAME}"
AREAS = ("input", "environment", "status", "log", "default-storages", "dataset", "records", "queue", "aliases", "state",
         "webhook", "proxy", "charging", "child", "task", "web-server", "reboot", "metamorph", "events",
         "paid-charge", "migration")
# The first needs an Actor with a price for the event `probe`, and only the platform can start the second.
CAN_SKIP = ("paid-charge", "migration")
# The probe names its steps in its source, so nothing else can get into the output.
STEPS = {step for path in (ROOT / "live").glob("*.blood") for step in re.findall(r'step = "([a-z-]+)"', path.read_text())}
REASONS = ("unexpected result", "failed", "missing", "timed out", "refused", "still public")
PLAN_LIMIT = "the plan has no access to Apify Proxy from outside the platform"
# The exit code of the probe if Apify Proxy refuses the access. live/main.blood has it too.
PROXY_REFUSED = 3
STORAGES = (("datasets", "-ds"), ("key-value-stores", "-kv"), ("request-queues", "-rq"))
ENDED = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}
MEMORY_MB = 512
RUN_LIMIT_S = 600
BUILD_LIMIT_S = 1200
OFFLINE = not os.environ.get("APIFY_TOKEN") and os.environ.get("VERIFY_OFFLINE_API", "")
# The fake platform in the offline tests answers at once.
PAUSE_S = 0.02 if OFFLINE else 3
WAIT_S = 0 if OFFLINE else 30


class Failed(Exception):
    """Carries a reason that is safe to print."""


class Skipped(Exception):
    """Carries the reason why a step proves nothing here. It is safe to print."""


# The API answered in a form that nobody expected. The message could quote it.
UNEXPECTED = (KeyError, TypeError, AttributeError, ValueError)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


class Api:
    def __init__(self):
        if OFFLINE and not re.fullmatch(r"http://127\.0\.0\.1:\d+", OFFLINE):
            raise Failed("failed")
        self.base = OFFLINE or "https://api.apify.com"
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)

    def call(self, method, path, body=None):
        """Status and decoded body. Status 0 means that no complete answer came, so the outcome is unknown."""
        request = urllib.request.Request(f"{self.base}/v2/{path}", method=method)
        if not OFFLINE:
            request.add_header("Authorization", f"Bearer {os.environ['APIFY_TOKEN']}")
        if body is not None:
            request.data = json.dumps(body).encode()
            request.add_header("Content-Type", "application/json")
        try:
            with self.opener.open(request, timeout=WAIT_S + 30) as response:
                status, raw = response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, None
        except Exception:
            return 0, None
        if not raw:
            return status, None
        try:
            return status, json.loads(raw)
        except ValueError:
            return 0, None

    def data(self, method, path, body=None):
        status, answer = self.call(method, path, body)
        found = answer.get("data") if isinstance(answer, dict) else None
        if not 200 <= status < 300 or not isinstance(found, dict):
            raise Failed(f"HTTP {status}" if status >= 300 else "failed")
        return found

    def find(self, path):
        """The object, or None if it doesn't exist. A read has no side effects, so it is tried again."""
        for attempt in range(4):
            status, answer = self.call("GET", path)
            if status == 404:
                return None
            if status == 200 and isinstance(answer, dict) and isinstance(answer.get("data"), dict):
                return answer["data"]
            time.sleep(PAUSE_S * attempt)
        raise Failed(f"HTTP {status}" if status >= 300 else "failed")


class Report:
    def __init__(self):
        self.failures = 0

    def line(self, result, area, *details):
        words = " ".join((result, area, *details))
        failed = rf"FAIL [a-z-]+( at [a-z-]+)?( (HTTP [1-5]\d\d|{'|'.join(REASONS)}))?( ({NAME}))?"
        allowed = rf"(PASS|SKIP) [a-z-]+|SKIP read-proxy {PLAN_LIMIT}|{failed}"
        if not re.fullmatch(allowed, words):
            result, words = "FAIL", "FAIL output failed"
        self.failures += result == "FAIL"
        print(words, flush=True)

    def check(self, area, work, *details):
        """Runs one step and prints its line. Returns what the step returned, or None if it failed."""
        try:
            value = work()
        except Failed as error:
            self.line("FAIL", area, str(error), *details)
            return None
        except Skipped as why:
            self.line("SKIP", area, str(why))
            return None
        except UNEXPECTED:
            self.line("FAIL", area, "unexpected result", *details)
            return None
        self.line("PASS", area)
        return value


def expect(ok, reason="unexpected result"):
    if not ok:
        raise Failed(reason)


def source_files(for_charge=False):
    """The files that .dockerignore lets into the build, with the probe as the program."""
    paths = [ROOT / "workspace.blood", ROOT / "package.lock"]
    for folder in ("sdk", "live", ".actor"):
        paths += sorted((ROOT / folder).glob("*.blood"))
    files = {str(path.relative_to(ROOT)): path.read_text() for path in paths}
    dockerfile = (ROOT / ".actor/Dockerfile").read_text()
    expect(dockerfile.count("ARG PROGRAM=example.main\n") == 1)
    files[".actor/Dockerfile"] = dockerfile.replace("ARG PROGRAM=example.main\n", "ARG PROGRAM=live_probe.main\n")
    actor = {"actorSpecification": 1, "name": "blood-sdk-verify", "version": "0.1", "dockerfile": "./Dockerfile"}
    if for_charge:
        actor.update(name=CHARGE_NAME, input="./input_schema.json", output="./output_schema.json", readme="./README.md")
        for name in ("README.md", "input_schema.json", "output_schema.json"):
            files[f".actor/{name}"] = (ROOT / "live/charge" / name).read_text()
    files[".actor/actor.json"] = json.dumps(actor)
    return [{"name": name, "format": "TEXT", "content": text} for name, text in files.items()]


def wait_for(api, path, limit_s):
    """Polls a build or a run until it has ended."""
    deadline = time.monotonic() + limit_s
    while time.monotonic() < deadline:
        found = api.find(f"{path}?waitForFinish={WAIT_S}")
        expect(found, "missing")
        if found.get("status") in ENDED:
            return found
        time.sleep(PAUSE_S)
    raise Failed("timed out")


def read_checks(api, report):
    """Changes nothing. Returns the name of the user, which is never printed."""
    def user():
        found = api.data("GET", "users/me")
        name = found.get("username")
        expect(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_.-]+", name))
        return found

    def has_plan_limit():
        """Only if the API says so. Apify Proxy can refuse for other reasons, such as a wrong password."""
        try:
            return account["effectivePlatformFeatures"]["PROXY_EXTERNAL_ACCESS"]["isEnabled"] is False
        except UNEXPECTED:
            return False

    def leftovers():
        for kind, query in (("actors", "my=1&"), *((kind, "") for kind, _ in STORAGES)):
            offset = 0
            while True:
                page = api.data("GET", f"{kind}?{query}desc=1&limit=1000&offset={offset}")
                items = page.get("items")
                expect(isinstance(items, list))
                for item in items:
                    if re.fullmatch(TEMPORARY, str(item.get("name"))):
                        report.line("FAIL", "read-leftover", item["name"])
                offset += len(items)
                if not items or offset >= page.get("total", 0):
                    break

    def proxy():
        """The SDK itself, as a local program with a token."""
        with tempfile.TemporaryDirectory() as folder:
            store = Path(folder, "key_value_stores/default")
            store.mkdir(parents=True)
            (store / "INPUT.json").write_text('{"mode":"read"}')
            try:
                done = subprocess.run([PROBE], env={**os.environ, "APIFY_LOCAL_STORAGE_DIR": folder},
                                      capture_output=True, timeout=60)
            except (OSError, subprocess.TimeoutExpired):
                raise Failed("failed") from None
            if done.returncode == PROXY_REFUSED:
                raise Skipped(PLAN_LIMIT) if has_plan_limit() else Failed("refused")
            expect(done.returncode == 0)

    account = report.check("read-token", user)
    report.check("read-storages", leftovers)
    report.check("read-proxy", proxy)
    return account and account["username"]


def create_actor(api, name, user, for_charge=False):
    version = {"versionNumber": "0.1", "buildTag": "latest", "sourceType": "SOURCE_FILES", "sourceFiles": source_files(for_charge)}
    # Runs with limited permissions can't abort or resurrect other runs. The charge needs none of that.
    level = "LIMITED_PERMISSIONS" if for_charge else "FULL_PERMISSIONS"
    body = {"name": name, "isPublic": False, "actorPermissionLevel": level, "versions": [version]}
    if for_charge:
        body.update(title="BLOOD SDK charge test", description="Charges one event to test the unofficial Apify SDK for BLOOD.")
    status, _ = api.call("POST", "actors", body)
    if 400 <= status < 500:
        raise Failed(f"HTTP {status}")
    # The answer can get lost after the Actor was made, so its name decides.
    found = api.find(f"actors/{user}~{name}")
    expect(found and found.get("name") == name and found.get("isPublic") is not True, "missing")
    return found["id"]


def build_actor(api, actor_id):
    started = api.data("POST", f"actors/{actor_id}/builds?version=0.1&tag=latest")
    expect(wait_for(api, f"actor-builds/{started['id']}", BUILD_LIMIT_S)["status"] == "SUCCEEDED")
    return True


def finish_run(api, run_id, limit_s):
    ended = wait_for(api, f"actor-runs/{run_id}", limit_s)
    expect(ended["status"] != "TIMED-OUT", "timed out")
    expect(ended["status"] == "SUCCEEDED" and ended.get("statusMessage") == "Probe finished")


def read_report(api, store_id):
    status, saved = api.call("GET", f"key-value-stores/{store_id}/records/REPORT")
    saved = saved if status == 200 and isinstance(saved, dict) else {}
    return saved, {row["area"]: row for row in saved.get("areas", []) if isinstance(row, dict) and "area" in row}


def print_area(report, area, row, can_skip=CAN_SKIP):
    if not row:
        report.line("FAIL", area, "missing")
    elif row.get("result") == "PASS" or (row.get("result") == "SKIP" and area in can_skip):
        report.line(row["result"], area)
    else:
        step, reason = row.get("step"), str(row.get("reason"))
        known = [f"at {step}"] if step in STEPS else []
        report.line("FAIL", area, *known, reason if reason in REASONS or re.fullmatch(r"HTTP [1-5]\d\d", reason) else "failed")


def run_probe(api, report, name, user):
    def run():
        query = f"memory={MEMORY_MB}&timeout={RUN_LIMIT_S}&build=latest"
        started = api.data("POST", f"actors/{actor_id}/runs?{query}", {
            "mode": "main", "prefix": name, "taskId": task_id, "migration": bool(OFFLINE and os.environ.get("VERIFY_MIGRATION"))})
        return started["id"], started["defaultKeyValueStoreId"]

    actor_id = report.check("create-actor", lambda: create_actor(api, name, user))
    if not actor_id or not report.check("build-actor", lambda: build_actor(api, actor_id)):
        return
    task_id = report.check("create-task", lambda: api.data(
        "POST", "actor-tasks", {"actId": actor_id, "name": name, "options": {"memoryMbytes": MEMORY_MB, "timeoutSecs": 180}})["id"])
    started = task_id and report.check("start-run", run)
    if not started:
        return
    run_id, store_id = started
    report.check("main-run", lambda: finish_run(api, run_id, RUN_LIMIT_S + 60))
    saved, rows = read_report(api, store_id)
    for area in AREAS:
        print_area(report, area, rows.get(area))

    def linked():
        """`Actor.finish` stops this child, and the child hears about it from the platform."""
        child = str(saved.get("linkedRun"))
        expect(re.fullmatch(r"[A-Za-z0-9_-]+", child), "missing")
        ended = wait_for(api, f"actor-runs/{child}", 240)
        expect(ended["status"] == "ABORTED")
        expect(api.call("GET", f"key-value-stores/{ended['defaultKeyValueStoreId']}/records/OUT") == (200, "aborting"))

    report.check("linked-child", linked)


def delete(api, path):
    found = api.find(path)
    if found:
        status, _ = api.call("DELETE", f"{path.split('/')[0]}/{found['id']}")
        # A lost answer counts if the object is gone.
        expect(api.find(path) is None, f"HTTP {status}" if status >= 300 else "failed")


def try_all(work, items):
    """Goes on after a failure, so that one of them leaves nothing else behind, and raises the first one at the end."""
    first = None
    for item in items:
        try:
            work(item)
        except Failed as error:
            first = first or error
        except UNEXPECTED:
            first = first or Failed("unexpected result")
    if first:
        raise first


def stop_actor(api, report, name, user):
    """Ends all builds and runs of the Actor and deletes the default storages of the runs."""
    runs = []

    def stop_runs():
        actor = api.find(f"actors/{user}~{name}")
        if actor:
            try_all(lambda kind: stop_kind(actor["id"], kind), ("runs", "builds"))

    def stop_kind(actor_id, kind):
        listed = api.data("GET", f"actors/{actor_id}/{kind}?desc=1&limit=100")["items"]
        if kind == "runs":
            runs.extend(item["id"] for item in listed)
        active = [item["id"] for item in listed if item["status"] not in ENDED]
        for item in active:
            api.call("POST", f"actor-{kind}/{item}/abort")
        try_all(lambda item: wait_for(api, f"actor-{kind}/{item}", 120), active)

    def delete_defaults(run_id):
        # A list can leave fields out.
        run = api.data("GET", f"actor-runs/{run_id}")
        try_all(lambda pair: delete(api, f"{pair[0]}/{run[f'default{pair[1]}Id']}"),
                (("datasets", "Dataset"), ("key-value-stores", "KeyValueStore"), ("request-queues", "RequestQueue")))

    report.check("cleanup-runs", stop_runs, name)
    report.check("cleanup-default-storages", lambda: try_all(delete_defaults, runs), name)


def clean_up(api, report, name, user):
    """Looks everything up by name, so it also finds what an unclear request left behind."""
    stop_actor(api, report, name, user)
    report.check("cleanup-task", lambda: delete(api, f"actor-tasks/{user}~{name}"), name)
    for kind, suffix in STORAGES:
        report.check(f"cleanup-{kind}", lambda k=kind, s=suffix: delete(api, f"{k}/{user}~{name}{s}"), name + suffix)
    report.check("cleanup-actor", lambda: delete(api, f"actors/{user}~{name}"), name)


def prepare_charge(api, report, user):
    """A private Actor that waits for its price. Nothing is published here."""
    def create():
        expect(api.find(f"actors/{user}~{CHARGE_NAME}") is None)
        return create_actor(api, CHARGE_NAME, user, for_charge=True)

    actor_id = report.check("create-actor", create, CHARGE_NAME)
    if actor_id:
        report.check("build-actor", lambda: build_actor(api, actor_id), CHARGE_NAME)


def charge(api, report, user):
    """One run that charges one event. The limit holds even if somebody set a high price."""
    def start():
        actor = api.find(f"actors/{user}~{CHARGE_NAME}")
        expect(actor, "missing")
        query = f"memory={MEMORY_MB}&timeout=180&build=latest&maxTotalChargeUsd={CHARGE_LIMIT_USD}"
        started = api.data("POST", f"actors/{actor['id']}/runs?{query}", {"mode": "charge"})
        return started["id"], started["defaultKeyValueStoreId"]

    try:
        started = report.check("start-run", start, CHARGE_NAME)
        if started:
            run_id, store_id = started
            report.check("main-run", lambda: finish_run(api, run_id, 240))
            # Without a price the probe skips the charge, and then this test has proven nothing.
            print_area(report, "paid-charge", read_report(api, store_id)[1].get("paid-charge"), can_skip=())
    finally:
        # Also finds a run whose start got no answer.
        stop_actor(api, report, CHARGE_NAME, user)


def remove_charge(api, report, user):
    """Apify refuses to unpublish or delete an Actor with a price, so the price goes first."""
    def find():
        return api.find(f"actors/{user}~{CHARGE_NAME}")

    def last_price(actor):
        return max(actor.get("pricingInfos") or [], key=lambda price: price["startedAt"], default=None)

    def remove_price():
        actor = find()
        price = last_price(actor) if actor else None
        if price and price["pricingModel"] != "FREE":
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            # The record that Apify accepted on 2027-01-02. It answers 400 if the list is empty or a record lacks a field.
            free = {"pricingModel": "FREE", "apifyMarginPercentage": 0, "createdAt": now, "startedAt": now}
            # The list replaces the old one, so the records that are there go along as they came.
            status, _ = api.call("PUT", f"actors/{actor['id']}", {"pricingInfos": [*actor["pricingInfos"], free]})
            # The answer can get lost, so the Actor itself decides.
            expect(last_price(find())["pricingModel"] == "FREE", f"HTTP {status}" if status >= 300 else "failed")
        return True

    def is_private():
        actor = find()
        expect(not actor or actor.get("isPublic") is False, "still public")
        return True

    if report.check("remove-price", remove_price, CHARGE_NAME) and report.check("unpublished", is_private, CHARGE_NAME):
        stop_actor(api, report, CHARGE_NAME, user)
        report.check("cleanup-actor", lambda: delete(api, f"actors/{user}~{CHARGE_NAME}"), CHARGE_NAME)


def stop(*_):
    raise KeyboardInterrupt


def main(arguments):
    signal.signal(signal.SIGTERM, stop)
    report = Report()
    api = Api()
    user = read_checks(api, report)
    if arguments == ["--write"] and user:
        name = PREFIX + secrets.token_hex(8)
        try:
            run_probe(api, report, name, user)
        except KeyboardInterrupt:
            report.line("FAIL", "interrupted")
        except Exception:
            report.line("FAIL", "script", "failed")
        finally:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            clean_up(api, report, name, user)
    elif arguments and user:
        {"--prepare-charge": prepare_charge, "--charge": charge, "--remove-charge": remove_charge}[arguments[0]](api, report, user)
    return 1 if report.failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Exception, KeyboardInterrupt):
        # A traceback could quote an answer of the API.
        print("FAIL script failed", flush=True)
        sys.exit(1)
