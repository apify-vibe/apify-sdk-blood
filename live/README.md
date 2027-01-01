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

## Charge a real event

An event that costs money needs an Actor with a price, and a person has to publish it. The scripts never publish, unpublish or set a price.

1. Run `scripts/live-verify.sh --prepare-charge`. It creates the private Actor `blood-sdk-charge-test` and builds it.
2. In Console, set pay-per-event pricing with one event called `probe`, and publish the Actor. One run may charge $0.10 at most,
   so keep the price below that.
3. Run `scripts/live-verify.sh --charge`. `PASS paid-charge` means that the SDK charged one event and the platform counted it.
4. Unpublish the Actor in Console.
5. Run `scripts/live-verify.sh --remove-charge`. It refuses while the Actor is public.

The [README](charge/README.md) and the [input schema](charge/input_schema.json) of that Actor are in `charge/`.
