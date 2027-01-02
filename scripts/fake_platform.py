"""Just enough of the Apify API for scripts/test_live_verify.py. A run is a real process of the probe.

The SDK's loopback client calls its default storages `ds`, `kv` and `rq`, so each run talks to a port of its own.
"""
import base64
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

USER = "some.user"
KINDS = ("datasets", "key-value-stores", "request-queues")
ENDED = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}


def request_id(key):
    digest = base64.b64encode(hashlib.sha256(key.encode()).digest()).decode()
    return re.sub("[+/]", "", digest)[:15]


def project(rows, query):
    """The parts of the dataset query that the probe uses."""
    given = lambda name: [value for value in query.get(name, "").split(",") if value]
    for field in given("unwind"):
        expanded = []
        for row in rows:
            items = row.get(field)
            expanded += [{**row, field: item} for item in items] if isinstance(items, list) else [row]
        rows = expanded
    result = []
    for row in rows:
        if query.get("clean"):
            row = {key: value for key, value in row.items() if not key.startswith("#")}
        for field in given("flatten"):
            if isinstance(row.get(field), dict):
                row = {**row, **{f"{field}.{key}": value for key, value in row[field].items()}}
                del row[field]
        if given("fields"):
            row = {key: row[key] for key in given("fields") if key in row}
        result.append(row)
    return result


class Run:
    def __init__(self, platform, actor, input_bytes):
        self.platform, self.actor = platform, actor
        self.id = platform.new_id("run")
        self.status, self.message, self.log = "RUNNING", None, b""
        self.defaults = {kind: platform.create(kind, None) for kind in KINDS}
        platform.stores["key-value-stores"][self.defaults["key-value-stores"]]["data"]["INPUT"] = ("application/json", input_bytes)
        self.counts = {}
        self.event, self.replaced = None, False
        self.server = platform.serve(self)
        with socket.create_server(("127.0.0.1", 0)) as probe:
            self.web_port = probe.getsockname()[1]
        self.start()

    def start(self):
        self.status, self.event, self.replaced = "RUNNING", None, False
        port = self.server.server_port
        env = {"PATH": os.environ["PATH"], "HOME": "/tmp", "VERIFY_OFFLINE_PORT": str(port), "ACTOR_RUN_ID": self.id,
               "ACTOR_ID": self.actor, "ACTOR_WEB_SERVER_PORT": str(self.web_port), "APIFY_IS_AT_HOME": "1",
               "ACTOR_EVENTS_WEBSOCKET_URL": f"ws://127.0.0.1:{port}/events", "APIFY_PROXY_HOSTNAME": "127.0.0.1",
               "APIFY_PROXY_PORT": str(port), "APIFY_PROXY_PASSWORD": "SECRETpassword", "ACTOR_DEFAULT_KEY_VALUE_STORE_ID": "kv"}
        self.process = subprocess.Popen([self.platform.probe], env=env, cwd="/tmp", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        threading.Thread(target=self.watch, args=(self.process,), daemon=True).start()

    def watch(self, process):
        with process.stdout:
            for line in process.stdout:
                self.log += line
        code = process.wait()
        if self.replaced:
            self.start()
        else:
            self.status = "ABORTED" if self.status == "ABORTING" else "FAILED" if code else "SUCCEEDED"

    def replace(self):
        """A reboot or a metamorph: the container goes away and another one starts with the same storages."""
        self.replaced = True
        threading.Timer(0.05, self.process.kill).start()

    def abort(self, gracefully):
        if self.status in ENDED:
            return
        self.status = "ABORTING"
        if gracefully:
            self.event = "aborting"
            threading.Timer(10, self.process.kill).start()
        else:
            self.process.kill()

    def view(self):
        default = {f"default{name}Id": self.defaults[kind] for kind, name in zip(KINDS, ("Dataset", "KeyValueStore", "RequestQueue"))}
        pricing = {"pricingModel": "PAY_PER_EVENT", "pricingPerEvent": {"actorChargeEvents": {"probe": {"eventPriceUsd": 0.01}}}}
        return {"id": self.id, "actId": self.actor, "status": self.status, "statusMessage": self.message, **default,
                "containerUrl": f"http://127.0.0.1:{self.web_port}", "options": {"maxTotalChargeUsd": 1},
                **({"pricingInfo": pricing, "chargedEventCounts": self.counts} if self.platform.paid else {})}


class CannedRun(Run):
    """Ends at once with a report that the test wrote."""
    def start(self):
        self.status, self.message = self.platform.canned["status"], "Probe finished"
        self.platform.stores["key-value-stores"][self.defaults["key-value-stores"]]["data"]["REPORT"] = (
            "application/json", json.dumps(self.platform.canned["report"]).encode())


class Platform:
    """`faults` maps a method and a path pattern to a status, or to None for a lost answer. Each is used once."""
    def __init__(self, probe, paid=False, canned=None, faults=None, build_status="SUCCEEDED", external=True, refuses=False):
        self.probe, self.paid, self.canned, self.build_status = probe, paid, canned, build_status
        # Whether the plan has access to Apify Proxy from outside, and whether the proxy refuses it anyway.
        self.external, self.refuses = external, refuses
        self.faults = dict(faults or {})
        self.lock = threading.RLock()
        self.serial = 0
        self.actors, self.tasks, self.builds, self.runs, self.webhooks = {}, {}, {}, {}, []
        self.stores = {kind: {} for kind in KINDS}
        self.calls, self.servers = [], []
        self.server = self.serve(None)

    def new_id(self, prefix):
        with self.lock:
            self.serial += 1
            return f"{prefix}SECRET{self.serial}"

    def create(self, kind, name):
        with self.lock:
            for key, store in self.stores[kind].items():
                if name and store["name"] == name:
                    return key
            key = self.new_id(kind[:2])
            self.stores[kind][key] = {"name": name, "data": [] if kind == "datasets" else {}, "order": [], "locked": set()}
            return key

    def serve(self, run):
        handler = type("Handler", (Handler,), {"platform": self, "run": run})
        server = Server(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.servers.append(server)
        return server

    def close(self):
        for run in self.runs.values():
            if run.status not in ENDED:
                run.replaced = False
                run.process.kill()
        for server in self.servers:
            server.shutdown()
            server.server_close()

    def left_over(self):
        return [*self.actors, *self.tasks, *(key for kind in KINDS for key in self.stores[kind]),
                *(run.id for run in self.runs.values() if run.status not in ENDED)]


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        """A killed run or a client that has read enough closes its connection. That is no error here."""
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def reply(self, status, body=None, kind="application/json"):
        raw = b"" if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)
        self.close_connection = True

    def data(self, value, status=200):
        self.reply(status, {"data": value})

    def handle_any(self):
        url = urlsplit(self.path)
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path.startswith("http://"):
            allowed = self.run or (self.platform.external and not self.platform.refuses)
            return self.reply(200, {"connected": bool(allowed and "Proxy-Authorization" in self.headers), "connectionError": "SECRET"})
        if url.path == "/events":
            return self.events()
        self.query = {key: values[0] for key, values in parse_qs(url.query).items()}
        parts = [unquote(part) for part in url.path.removeprefix("/v2/").split("/")]
        where = f"{self.command} {'/'.join(parts)}"
        self.platform.calls.append((where, "Authorization" in self.headers))
        fault = next((rule for rule in self.platform.faults if re.fullmatch(rule, where)), None)
        status = self.platform.faults.pop(fault) if fault else 0
        if status:
            return self.reply(status, {"error": {"message": "SECRET"}})
        if fault:
            # The work is done, but the answer gets lost.
            self.wfile, lost = open(os.devnull, "wb"), self.wfile
            try:
                self.route(parts, raw)
            finally:
                self.wfile.close()
                self.wfile = lost
                self.close_connection = True
            return None
        return self.route(parts, raw)

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = handle_any

    def events(self):
        """A WebSocket that repeats one platform event, and adds another when the run has to end."""
        key = self.headers["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
        accept = base64.b64encode(hashlib.sha1(key.encode()).digest()).decode()
        self.wfile.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                          f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())
        self.close_connection = True
        mode = json.loads(self.platform.stores["key-value-stores"][self.run.defaults["key-value-stores"]]["data"]["INPUT"][1])["mode"]
        try:
            for turn in range(2000):
                name = self.run.event or ("migrating" if mode == "migration" and turn == 3 else "systemInfo")
                text = json.dumps({"name": name, "data": {}}).encode()
                self.wfile.write(bytes([0x81, len(text)]) + text)
                if name != "systemInfo":
                    break
                time.sleep(0.05)
            time.sleep(1)
        except OSError:
            pass

    def route(self, parts, raw):
        head, rest = parts[0], parts[1:]
        if parts == ["users", "me"]:
            return self.data({"username": USER, "proxy": {"password": "SECRETpassword"},
                              "effectivePlatformFeatures": {"PROXY_EXTERNAL_ACCESS": {"isEnabled": self.platform.external}}})
        if head in KINDS:
            return self.storage(head, rest, raw)
        with self.platform.lock:
            return {"actors": self.actor, "actor-builds": self.build, "actor-tasks": self.task, "actor-runs": self.a_run,
                    "logs": self.a_log, "webhooks": self.webhook}[head](rest, raw)

    def listing(self, items):
        start = int(self.query.get("offset", 0))
        self.data({"items": items[start:start + int(self.query.get("limit", 1000))], "total": len(items)})

    def named(self, table, key):
        """By ID or as owner~name."""
        if key in table:
            return key
        owner, _, name = key.partition("~")
        return next((found for found, item in table.items() if owner == USER and name and item["name"] == name), None)

    def actor(self, rest, raw):
        platform = self.platform
        if not rest:
            if self.command == "GET":
                return self.listing([{"id": key, "name": item["name"]} for key, item in platform.actors.items()])
            body = json.loads(raw)
            key = platform.new_id("act")
            platform.actors[key] = body
            return self.data({"id": key, "name": body["name"]}, 201)
        key = self.named(platform.actors, rest[0])
        if not key:
            return self.reply(404, {"error": {}})
        if len(rest) == 1:
            actor = platform.actors[key]
            prices = actor.get("pricingInfos", [])
            if self.command == "DELETE":
                if prices and prices[-1]["pricingModel"] != "FREE":
                    return self.reply(400, {"error": {"message": "SECRET"}})
                del platform.actors[key]
                return self.reply(204)
            if self.command == "PUT":
                change = json.loads(raw)
                needed = {"pricingModel", "apifyMarginPercentage", "createdAt", "startedAt"}
                if not change["pricingInfos"] or any(needed - price.keys() for price in change["pricingInfos"]):
                    return self.reply(400, {"error": {"message": "SECRET"}})
                actor.update(change)
            return self.data({"id": key, "name": actor["name"], "isPublic": actor["isPublic"], "pricingInfos": actor.get("pricingInfos", [])})
        if rest[1] == "builds" and self.command == "POST":
            build = platform.new_id("build")
            platform.builds[build] = {"id": build, "actId": key, "status": platform.build_status}
            return self.data(platform.builds[build], 201)
        if rest[1] == "runs" and self.command == "POST":
            return self.start_run(key, raw)
        table = platform.builds.values() if rest[1] == "builds" else [run.view() for run in platform.runs.values()]
        return self.listing([item for item in table if item["actId"] == key])

    def start_run(self, actor, raw):
        run = (CannedRun if self.platform.canned else Run)(self.platform, actor, raw)
        self.platform.runs[run.id] = run
        self.data(run.view(), 201)

    def build(self, rest, _):
        build = self.platform.builds[rest[0]]
        if rest[1:] == ["abort"]:
            build["status"] = "ABORTED"
        self.data(build)

    def task(self, rest, raw):
        platform = self.platform
        if not rest:
            key = platform.new_id("task")
            platform.tasks[key] = json.loads(raw)
            return self.data({"id": key}, 201)
        key = self.named(platform.tasks, rest[0])
        if not key:
            return self.reply(404, {"error": {}})
        if rest[1:] == ["runs"]:
            return self.start_run(platform.tasks[key]["actId"], raw)
        if self.command == "DELETE":
            del platform.tasks[key]
            return self.reply(204)
        return self.data({"id": key})

    def a_run(self, rest, raw):
        run = self.platform.runs.get(rest[0])
        if not run:
            return self.reply(404, {"error": {}})
        action = rest[1] if len(rest) > 1 else ""
        if action == "abort":
            run.abort(self.query.get("gracefully") == "true")
        elif action == "resurrect":
            run.start()
        elif action == "charge":
            body = json.loads(raw)
            run.counts[body["eventName"]] = run.counts.get(body["eventName"], 0) + body["count"]
            return self.reply(201, {})
        elif action in ("reboot", "metamorph"):
            if action == "metamorph":
                self.platform.stores["key-value-stores"][run.defaults["key-value-stores"]]["data"]["INPUT"] = ("application/json", raw)
            run.replace()
        elif self.command == "PUT":
            run.message = json.loads(raw)["statusMessage"]
        return self.data(run.view())

    def a_log(self, rest, _):
        self.reply(200, self.platform.runs[rest[0]].log, "text/plain")

    def webhook(self, _, raw):
        self.platform.webhooks.append(json.loads(raw))
        self.data({"id": self.platform.new_id("hook")}, 201)

    def storage(self, kind, rest, raw):
        platform = self.platform
        if not rest:
            if self.command == "GET":
                return self.listing([{"id": key, "name": item["name"]} for key, item in platform.stores[kind].items() if item["name"]])
            key = platform.create(kind, self.query.get("name"))
            return self.data({"id": key, "name": platform.stores[kind][key]["name"]}, 201)
        key = self.run.defaults[kind] if self.run and rest[0] in ("ds", "kv", "rq") else self.named(platform.stores[kind], rest[0])
        with platform.lock:
            store = platform.stores[kind].get(key)
            if not store:
                return self.reply(404, {"error": {}})
            if len(rest) > 1:
                return {"items": self.items, "keys": self.keys, "records": self.record, "requests": self.requests,
                        "head": self.queue_head}[rest[1]](store, rest[2:], raw)
            if self.command == "DELETE":
                del platform.stores[kind][key]
                return self.reply(204)
            requests = store["data"].values() if kind == "request-queues" else ()
            handled = sum(1 for item in requests if item.get("handledAt"))
            return self.data({"id": key, "name": store["name"], "totalRequestCount": len(requests),
                              "handledRequestCount": handled, "pendingRequestCount": len(requests) - handled})

    def items(self, store, _, raw):
        if self.command == "POST":
            body = json.loads(raw)
            store["data"] += body if isinstance(body, list) else [body]
            return self.reply(201, {})
        rows = store["data"][::-1] if self.query.get("desc") else store["data"]
        start = int(self.query.get("offset", 0))
        return self.reply(200, project(rows[start:start + int(self.query.get("limit", 1000))], self.query))

    def keys(self, store, *_):
        self.data({"items": [{"key": key} for key in sorted(store["data"])], "isTruncated": False})

    def record(self, store, rest, raw):
        if self.command == "PUT":
            store["data"][rest[0]] = (self.headers["Content-Type"], raw)
            return self.reply(201, {})
        if rest[0] not in store["data"]:
            return self.reply(404, {"error": {}})
        if self.command == "DELETE":
            del store["data"][rest[0]]
            return self.reply(204)
        kind, body = store["data"][rest[0]]
        return self.reply(200, body, kind)

    def add_to_queue(self, store, request):
        key = request_id(request["uniqueKey"])
        present = key in store["data"]
        if not present:
            store["data"][key] = {**request, "id": key}
            store["order"].append(key)
        return {"requestId": key, "uniqueKey": request["uniqueKey"], "wasAlreadyPresent": present, "wasAlreadyHandled": False}

    def requests(self, store, rest, raw):
        if not rest:
            if self.command == "POST":
                return self.data(self.add_to_queue(store, json.loads(raw)), 201)
            return self.data({"items": [store["data"][key] for key in store["order"]][:int(self.query.get("limit", 1000))]})
        if rest == ["batch"]:
            if self.command == "POST":
                done = [self.add_to_queue(store, request) for request in json.loads(raw)]
            else:
                done = json.loads(raw)
                for item in done:
                    del store["data"][item["id"]]
                    store["order"].remove(item["id"])
            return self.data({"processedRequests": done, "unprocessedRequests": []})
        key = rest[0]
        if key not in store["data"]:
            return self.reply(404, {"error": {}})
        if rest[1:] == ["lock"]:
            if self.command == "DELETE":
                store["locked"].discard(key)
                return self.reply(204)
            return self.data({"lockExpiresAt": "2027-01-01T00:00:00.000Z"})
        if self.command == "PUT":
            store["data"][key] = json.loads(raw)
            if self.query.get("forefront") == "true":
                store["order"].remove(key)
                store["order"].insert(0, key)
            return self.data({"requestId": key})
        return self.data(store["data"][key])

    def queue_head(self, store, rest, _):
        ready = [key for key in store["order"] if key not in store["locked"] and not store["data"][key].get("handledAt")]
        ready = ready[:int(self.query.get("limit", 100))]
        if rest == ["lock"]:
            store["locked"].update(ready)
        self.data({"items": [{"id": key, "uniqueKey": store["data"][key]["uniqueKey"]} for key in ready]})
