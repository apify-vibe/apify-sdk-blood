# Live tests on the Apify platform

`scripts/live-verify.sh` tests the SDK against the real platform with the token in `APIFY_TOKEN`. First it runs the
offline suites, with a [fake platform](../scripts/fake_platform.py) on loopback.

| Command | What it does | What stays |
|---|---|---|
| `scripts/live-verify.sh` | Checks the token and the access to Apify Proxy, and looks for leftovers of earlier tests | Nothing. It only reads |
| `scripts/live-verify.sh --write` | Builds a private Actor from this folder and runs it. The Actor tests each area of the SDK and starts itself as a child | Nothing. It deletes the Actor, its task, its builds and its storages, also after a failure |

`--write` starts up to 10 runs with 512 MB each and one build. That's about one compute unit by our estimate. The time limits are 10
minutes for the main run, 3 minutes for a child and 20 minutes for the build.

Each line starts with `PASS`, `SKIP` or `FAIL`. If a deletion fails, the line ends with the name to look for in Console.
`migration` is always skipped, because only the platform can start one. The offline suite imitates it.
`read-proxy` is skipped if your plan has no access to Apify Proxy from outside the platform. The check `proxy` inside
the run doesn't need that access.

## What the tests call

| Address | When | What for |
|---|---|---|
| `https://api.apify.com` | Always | The Apify API. Every request with your token goes there |
| `http://proxy.apify.com`, through Apify Proxy | Always, and in the main run | Asks if the account may use the proxy. No other page is loaded through it |
| The container URL of a child run | `--write` | One small page from the web server of the SDK |
| The events socket of the run, from `ACTOR_EVENTS_WEBSOCKET_URL` | `--write` | The events of the platform, such as `aborting` |
| `https://example.com/` | `--write`, only if the main run reaches its time limit | The address of a webhook. The platform sends it, and a run that ends in time never does |

The image builds also download the pinned toolchain and packages from Docker Hub, Debian and GitHub, without your token.
Other `example.com` addresses are only entries in a request queue. Nothing opens them.

## Charge a real event

An event that costs money needs an Actor with a price, and a person has to publish it. The scripts never
publish, unpublish or raise a price. They only make the Actor free again at the end.

1. Run `scripts/live-verify.sh --prepare-charge`. It creates the private Actor `blood-sdk-charge-test` and builds it.
2. In Console, set pay-per-event pricing with one event called `probe`, and publish the Actor. One run may charge $0.10 at most,
   so keep the price below that.
3. Run `scripts/live-verify.sh --charge`. `PASS paid-charge` means that the SDK charged one event and the platform counted it.
4. Run `scripts/live-verify.sh --remove-charge`. It makes the Actor free, because Apify refuses to unpublish or delete an Actor
   with a price. Then it ends with `FAIL unpublished still public`, because the Actor is still in Apify Store.
5. Unpublish the Actor in Console.
6. Run `scripts/live-verify.sh --remove-charge` again. Now it deletes the Actor.

The [README](charge/README.md), the [input schema](charge/input_schema.json) and the [output schema](charge/output_schema.json)
of that Actor are in `charge/`. Apify Store takes no Actor without an output schema.
