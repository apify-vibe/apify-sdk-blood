#!/usr/bin/env bash
# Tests the SDK on the Apify platform. Needs APIFY_TOKEN in the environment.
#
#   scripts/live-verify.sh           the offline suites, then reads only
#   scripts/live-verify.sh --write   the same, then a temporary private Actor that tests the SDK from inside a run
#
# The charge that costs money needs an Actor that a person gives a price and publishes. See live/README.md.
#   --prepare-charge                 create and build that Actor, private and without a price
#   --charge                         run it once and check that the platform counted one event
#   --remove-charge                  make it free, and delete it after it was unpublished
#
# The token goes by name into the running container, never into a build, a file or the output.
set +x
set -euo pipefail

case "$#${1:-}" in
    0|1--write|1--prepare-charge|1--charge|1--remove-charge) ;;
    *) echo 'Usage: scripts/live-verify.sh [--write | --prepare-charge | --charge | --remove-charge]' >&2; exit 2 ;;
esac
if [[ -z ${APIFY_TOKEN:-} ]]; then
    echo 'Expected APIFY_TOKEN in the environment.' >&2
    exit 2
fi
export -n APIFY_TOKEN
cd "$(dirname "${BASH_SOURCE[0]}")/.."
engine=${CONTAINER_ENGINE:-podman}
case "$engine" in
    podman|docker) ;;
    *) echo 'Expected podman or docker.' >&2; exit 2 ;;
esac

scripts/test.sh >&2
scripts/test.sh scrapy >&2
image=$("$engine" build -q --target verify -f Containerfile .)
export APIFY_TOKEN
status=0
"$engine" run --rm --init --read-only --cap-drop ALL --security-opt no-new-privileges \
    --memory 1g --cpus 1 --pids-limit 128 --tmpfs /tmp:rw,nosuid,nodev,size=64m \
    -e APIFY_TOKEN -v "$PWD:/work:ro" "$image" "$@" 2>/dev/null || status=$?
if ((status >= 125)); then
    echo 'The live test did not start, or something killed it. With --write, look in Console for names that start with blood-sdk-verify-.' >&2
fi
exit "$status"
