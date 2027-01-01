#!/usr/bin/env bash
# Resolve pinned dependencies in the image build. Tests use loopback only.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
engine=${CONTAINER_ENGINE:-podman}
# Other worktrees can update this tag between the build and the run.
image=$("$engine" build -q -t localhost/apify-sdk-blood-tests -f Containerfile .)
"$engine" run --rm --init --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --memory 2g --memory-swap 2g --cpus 2 \
    --pids-limit 256 --tmpfs /tmp:rw,exec,nosuid,nodev,size=1g \
    -e BLOOD_OFFLINE=1 -v "$PWD:/work:ro" "$image" bash -ec '
        export HOME=/tmp/home
        install -d -m 700 "$HOME" "$HOME/.cache" "$HOME/.cache/blood"
        blood check --offline
        blood lint
        blood test --offline "$@"
    ' test "$@"
