"""The live suite without the platform: scripts/live_verify.py and the probe against scripts/fake_platform.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import live_verify
from fake_platform import Platform

PROBE = live_verify.PROBE
SCRIPT = Path(__file__).with_name("live_verify.py")
READS = ["PASS read-token", "PASS read-storages", "PASS read-proxy"]
SETUP = ["PASS create-actor", "PASS build-actor", "PASS create-task", "PASS start-run", "PASS main-run"]
CLEANUP = [f"PASS cleanup-{name}" for name in (
    "runs", "default-storages", "task", "datasets", "key-value-stores", "request-queues", "actor")]
LOCAL = {"input", "default-storages", "dataset", "records", "queue", "aliases", "state"}
AREAS = [f"{'SKIP' if area in live_verify.CAN_SKIP else 'PASS'} {area}" for area in live_verify.AREAS]
NAME = r"blood-sdk-verify-[0-9a-f]{16}"


def canned(status="SUCCEEDED", **changes):
    """A report that passes, except for the areas in `changes`."""
    rows = [{"area": area, "result": "SKIP" if area in live_verify.CAN_SKIP else "PASS", "step": "", "reason": "",
             **changes.get(area.replace("-", "_"), {})} for area in live_verify.AREAS]
    return {"status": status, "report": {"areas": rows, "linkedRun": "", "finished": True}}


class LiveVerifyTests(unittest.TestCase):
    maxDiff = None

    def verify(self, *flags, left_over=0, **options):
        """Runs the script against a fresh fake platform. Nothing may stay behind, and nothing secret may be printed."""
        migration = options.pop("migration", False)
        prepare = options.pop("prepare", None)
        password = options.pop("password", "SECRETpassword")
        platform = Platform(PROBE, **options)
        self.addCleanup(platform.close)
        if prepare:
            prepare(platform)
        port = platform.server.server_port
        env = {"PATH": os.environ["PATH"], "HOME": "/tmp", "VERIFY_PROBE": PROBE, "VERIFY_OFFLINE_API": f"http://127.0.0.1:{port}",
               "VERIFY_OFFLINE_PORT": str(port), "APIFY_PROXY_HOSTNAME": "127.0.0.1", "APIFY_PROXY_PORT": str(port),
               "APIFY_PROXY_PASSWORD": password,
               **({"VERIFY_MIGRATION": "1"} if migration else {})}
        done = subprocess.run([sys.executable, "-B", str(SCRIPT), *flags], env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.stderr, "")
        self.assertNotIn("SECRET", done.stdout)
        self.assertEqual(len(platform.left_over()), left_over, platform.left_over())
        self.assertFalse(any(has_token for _, has_token in platform.calls))
        lines = done.stdout.splitlines()
        self.assertEqual(done.returncode, 1 if any(line.startswith("FAIL") for line in lines) else 0)
        return lines, platform

    def test_without_a_flag_it_only_reads(self):
        lines, platform = self.verify()
        self.assertEqual(lines, READS)
        self.assertEqual({where.split(" ")[0] for where, _ in platform.calls}, {"GET"})

    def test_every_area_passes_and_nothing_is_left(self):
        lines, platform = self.verify("--write")
        self.assertEqual(lines, [*READS, *SETUP, *AREAS, "PASS linked-child", *CLEANUP])
        self.assertLessEqual(len(platform.runs), 10)
        [webhook] = platform.webhooks
        self.assertEqual((webhook["eventTypes"], webhook["isAdHoc"], webhook["requestUrl"]),
                         (["ACTOR.RUN.TIMED_OUT"], True, "https://example.com/"))

    def test_a_price_and_a_migration_are_used_if_they_exist(self):
        lines, platform = self.verify("--write", paid=True, migration=True)
        self.assertEqual(lines, [*READS, *SETUP, *(line.replace("SKIP", "PASS") for line in AREAS), "PASS linked-child", *CLEANUP])
        self.assertEqual(sum(run.counts.get("probe", 0) for run in platform.runs.values()), 1)

    def test_a_create_without_an_answer_is_found_by_name(self):
        for fault in ("POST actors", "POST actor-tasks", r"POST actors/\w+/runs"):
            with self.subTest(fault):
                lines, _ = self.verify("--write", canned=canned(), faults={fault: None})
                if fault == "POST actors":
                    self.assertEqual(lines[3], "PASS create-actor")
                else:
                    self.assertIn("FAIL create-task failed" if "tasks" in fault else "FAIL start-run failed", lines)
                self.assertEqual(lines[-len(CLEANUP):], CLEANUP)

    def test_a_refused_create_stops_and_a_failed_build_is_cleaned_up(self):
        lines, platform = self.verify("--write", faults={"POST actors": 403})
        self.assertEqual(lines, [*READS, "FAIL create-actor HTTP 403", *CLEANUP])
        self.assertFalse(platform.runs)
        lines, platform = self.verify("--write", build_status="FAILED")
        self.assertEqual(lines, [*READS, "PASS create-actor", "FAIL build-actor unexpected result", *CLEANUP])
        self.assertFalse(platform.runs)

    def test_a_run_that_times_out_names_the_areas_that_are_missing(self):
        report = canned("TIMED-OUT")
        report["report"]["areas"] = report["report"]["areas"][:2]
        lines, _ = self.verify("--write", canned=report)
        self.assertIn("FAIL main-run timed out", lines)
        self.assertIn("PASS environment", lines)
        self.assertIn("FAIL status missing", lines)
        self.assertIn("FAIL linked-child missing", lines)
        self.assertEqual(lines[-len(CLEANUP):], CLEANUP)

    def test_only_known_words_of_a_report_are_printed(self):
        lines, _ = self.verify("--write", canned=canned(
            dataset={"result": "FAIL", "step": "push", "reason": "HTTP 500"},
            queue={"result": "FAIL", "step": "apify_api_SECRET", "reason": "apify_api_SECRET"},
            child={"result": "SKIP"}))
        self.assertIn("FAIL dataset at push HTTP 500", lines)
        self.assertIn("FAIL queue failed", lines)
        self.assertIn("FAIL child failed", lines)

    def test_a_failed_deletion_prints_the_name(self):
        lines, _ = self.verify("--write", canned=canned(), faults={r"DELETE actors/\w+": 500}, left_over=1)
        self.assertRegex(lines[-1], f"^FAIL cleanup-actor HTTP 500 {NAME}$")
        # The deletion worked and only its answer got lost.
        lines, _ = self.verify("--write", canned=canned(), faults={r"DELETE actors/\w+": None})
        self.assertEqual(lines[-1], "PASS cleanup-actor")

    def test_a_failed_cleanup_step_does_not_stop_the_others(self):
        lines, platform = self.verify("--write", canned=canned(), faults={r"DELETE datasets/\w+": 500}, left_over=1)
        self.assertRegex(lines[-len(CLEANUP) + 1], f"^FAIL cleanup-default-storages HTTP 500 {NAME}$")
        self.assertEqual([len(platform.stores[kind]) for kind, _ in live_verify.STORAGES], [1, 0, 0])
        lines, platform = self.verify("--write", canned=canned(), faults={r"GET actors/\w+/builds": 500})
        self.assertRegex(lines[-len(CLEANUP)], f"^FAIL cleanup-runs HTTP 500 {NAME}$")
        self.assertEqual(lines[-len(CLEANUP) + 1:], CLEANUP[1:])

    def test_leftovers_of_an_earlier_run_are_reported_and_kept(self):
        name = "blood-sdk-verify-0123456789abcdef"
        lines, platform = self.verify(left_over=2, prepare=lambda fake: (
            fake.create("datasets", f"{name}-ds"), fake.create("datasets", "my-own-data")))
        self.assertEqual(lines, ["PASS read-token", f"FAIL read-leftover {name}-ds", "PASS read-storages", "PASS read-proxy"])
        self.assertEqual(len(platform.stores["datasets"]), 2)

    def test_an_invalid_token_stops_before_any_write(self):
        lines, platform = self.verify("--write", faults={"GET users/me": 401})
        self.assertEqual(lines[0], "FAIL read-token HTTP 401")
        self.assertEqual(len(lines), len(READS))
        self.assertFalse(platform.actors)

    def test_the_charge_actor_is_prepared_used_once_and_removed(self):
        name = live_verify.CHARGE_NAME
        lines, prepared = self.verify("--prepare-charge", left_over=1)
        self.assertEqual(lines, [*READS, "PASS create-actor", "PASS build-actor"])
        [actor] = prepared.actors.values()
        self.assertEqual((actor["name"], actor["isPublic"], actor["actorPermissionLevel"]), (name, False, "LIMITED_PERMISSIONS"))
        files = {item["name"]: item["content"] for item in actor["versions"][0]["sourceFiles"]}
        self.assertLessEqual({".actor/README.md", ".actor/input_schema.json"}, files.keys())
        # Apify Store takes no Actor without an output schema.
        self.assertEqual(json.loads(files[".actor/actor.json"])["output"], "./output_schema.json")
        [output] = json.loads(files[".actor/output_schema.json"])["properties"].values()
        self.assertEqual(output["template"], "{{links.apiDefaultKeyValueStoreUrl}}/records/REPORT")

        def publish(platform, public=True):
            platform.actors["act1"] = {**actor, "isPublic": public}

        lines, platform = self.verify("--charge", paid=True, prepare=publish, left_over=1)
        self.assertEqual(lines, [*READS, "PASS start-run", "PASS main-run", "PASS paid-charge", *CLEANUP[:2]])
        [run] = platform.runs.values()
        self.assertEqual(run.counts, {"probe": 1})
        # Without a price there is nothing to prove.
        lines, _ = self.verify("--charge", prepare=publish, left_over=1)
        self.assertIn("FAIL paid-charge failed", lines)
        lines, _ = self.verify("--charge", paid=True)
        self.assertEqual(lines[-3:], [f"FAIL start-run missing {name}", *CLEANUP[:2]])
        # The run started, but nobody heard of it.
        lines, platform = self.verify("--charge", paid=True, prepare=publish, left_over=1, faults={r"POST actors/\w+/runs": None})
        self.assertEqual(lines[-3:], [f"FAIL start-run failed {name}", *CLEANUP[:2]])
        self.assertEqual(len(platform.runs), 1)

    def test_the_price_goes_before_the_actor(self):
        name = live_verify.CHARGE_NAME
        paid = {"pricingModel": "PAY_PER_EVENT", "apifyMarginPercentage": 0.2, "createdAt": "2027-01-01T00:00:00.000Z",
                "startedAt": "2027-01-01T00:00:00.000Z", "pricingPerEvent": {"actorChargeEvents": {"probe": {"eventPriceUsd": 0.01}}}}

        def actor(public, *prices):
            return lambda platform: platform.actors.update(act1={"name": name, "isPublic": public, "pricingInfos": list(prices)})

        def puts(platform):
            return [where for where, _ in platform.calls if where.startswith("PUT ")]

        # The first call makes it free. It stays until a person has unpublished it.
        lines, platform = self.verify("--remove-charge", prepare=actor(True, paid), left_over=1)
        self.assertEqual(lines, [*READS, "PASS remove-price", f"FAIL unpublished still public {name}"])
        [before, free] = platform.actors["act1"]["pricingInfos"]
        self.assertEqual(before, paid)
        self.assertEqual((free["pricingModel"], free["apifyMarginPercentage"], free["createdAt"]), ("FREE", 0.2, free["startedAt"]))
        self.assertGreater(free["startedAt"], paid["startedAt"])
        done = ["PASS remove-price", "PASS unpublished", *CLEANUP[:2], "PASS cleanup-actor"]
        for prices, changes in (((paid, free), 0), ((), 0), ((paid,), 1)):
            lines, platform = self.verify("--remove-charge", prepare=actor(False, *prices))
            self.assertEqual((lines[len(READS):], len(puts(platform))), (done, changes))
        # The change worked and only its answer got lost.
        lines, _ = self.verify("--remove-charge", prepare=actor(False, paid), faults={r"PUT actors/\w+": None})
        self.assertEqual(lines[len(READS):], done)
        lines, _ = self.verify("--remove-charge", prepare=actor(False, paid), faults={r"PUT actors/\w+": 400}, left_over=1)
        self.assertEqual(lines[len(READS):], [f"FAIL remove-price HTTP 400 {name}"])
        # Nothing to remove.
        lines, _ = self.verify("--remove-charge")
        self.assertEqual(lines[len(READS):], done)

    def test_a_plan_without_external_proxy_access_does_not_fail_the_run(self):
        limit = "SKIP read-proxy the plan has no access to Apify Proxy from outside the platform"
        lines, _ = self.verify(external=False)
        self.assertEqual(lines, [*READS[:2], limit])
        lines, _ = self.verify("--write", external=False, canned=canned())
        self.assertEqual(lines[2:4], [limit, "PASS create-actor"])
        # Anything else is an error: another refusal, a missing password, or an account that can't be read.
        lines, _ = self.verify(refuses=True)
        self.assertEqual(lines, [*READS[:2], "FAIL read-proxy refused"])
        lines, _ = self.verify(external=False, password="")
        self.assertEqual(lines, [*READS[:2], "FAIL read-proxy unexpected result"])
        lines, _ = self.verify(external=False, faults={"GET users/me": 500})
        self.assertEqual(lines, ["FAIL read-token HTTP 500", "PASS read-storages", "FAIL read-proxy refused"])

    def test_the_launcher_keeps_the_token_out_of_builds_and_arguments(self):
        with tempfile.TemporaryDirectory() as folder:
            log, engine = Path(folder, "log"), Path(folder, "podman")
            engine.write_text("#!/bin/sh\n"
                              f'echo "${{APIFY_TOKEN:+token}} $*" >> {log}\n'
                              '[ "$1" = build ] && echo image\ncase "$*" in *APIFY_TOKEN*) exit "${END:-0}";; esac\nexit 0\n')
            engine.chmod(0o755)
            env = {"PATH": f"{folder}:{os.environ['PATH']}", "HOME": "/tmp"}
            launcher = SCRIPT.with_name("live-verify.sh")

            def launch(*flags, **extra):
                log.write_text("")
                done = subprocess.run(["bash", str(launcher), *flags], env={**env, **extra}, capture_output=True, text=True, timeout=60)
                return done, log.read_text().splitlines()

            done, calls = launch("--write", APIFY_TOKEN="SECRET")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertNotIn("SECRET", "".join(calls) + done.stdout + done.stderr)
            # Only the last call may see the token, after the offline suites and the build.
            self.assertEqual([call.startswith("token ") for call in calls], [False] * (len(calls) - 1) + [True])
            self.assertRegex(calls[-1], r"^token run .* -e APIFY_TOKEN .* image --write$")
            self.assertTrue(any("scrapy" in call for call in calls))
            done, _ = launch("--write", APIFY_TOKEN="SECRET", END="137")
            self.assertEqual(done.returncode, 137)
            self.assertIn("names that start with blood-sdk-verify-", done.stderr)
            for flags, extra in (((), {}), (("--write", "--write"), {"APIFY_TOKEN": "SECRET"}), (("--publish",), {"APIFY_TOKEN": "SECRET"})):
                done, calls = launch(*flags, **extra)
                self.assertEqual((done.returncode, calls), (2, []))

    def test_the_source_holds_the_probe_and_no_other_files(self):
        files = {item["name"]: item["content"] for item in live_verify.source_files()}
        self.assertIn("ARG PROGRAM=live_probe.main\n", files[".actor/Dockerfile"])
        for name in files:
            self.assertRegex(name, r"^(workspace\.blood|package\.lock|\.actor/(Dockerfile|actor\.json)|(sdk|live|\.actor)/\w+\.blood)$")
        self.assertLess(len(json.dumps(files)), 3_000_000)

    def test_the_probe_checks_local_files_too(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Path(folder, "key_value_stores/default")
            store.mkdir(parents=True)
            (store / "INPUT.json").write_text('{"mode":"main","prefix":"probe"}')
            done = subprocess.run([PROBE], env={"APIFY_LOCAL_STORAGE_DIR": folder}, cwd=folder, capture_output=True, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            rows = {row["area"]: row for row in json.loads((store / "REPORT.json").read_text())["areas"]}
        for area in live_verify.AREAS:
            self.assertEqual(rows[area]["result"], "PASS" if area in LOCAL else "SKIP", rows[area])


if __name__ == "__main__":
    unittest.main()
