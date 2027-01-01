#!/usr/bin/env bash
# Resolve pinned dependencies in the image build. Tests use loopback only.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
engine=${CONTAINER_ENGINE:-podman}
# Other worktrees can update this tag between the build and the run.
image=$("$engine" build -q -t localhost/apify-sdk-blood-tests -f Containerfile .)
if [[ ${1:-} == scrapy ]]; then
    python_image=$("$engine" build -q -t localhost/apify-sdk-blood-scrapy-tests -f integrations/scrapy/Containerfile integrations/scrapy)
    isolated=("$engine" run --rm --init --network none --read-only --cap-drop ALL
        --security-opt no-new-privileges --memory 2g --memory-swap 2g --cpus 2
        --pids-limit 256 --tmpfs /tmp:rw,exec,nosuid,nodev,size=1g -v "$PWD:/work:ro")
    "${isolated[@]}" "$python_image" python /work/integrations/scrapy/test_bridge.py emit |
        "${isolated[@]}" -i -e BLOOD_OFFLINE=1 "$image" bash -ec '
            export HOME=/tmp/home
            install -d -m 700 "$HOME/.cache/blood"
            mkdir /tmp/exchange-project
            cp -R sdk package.lock integrations/scrapy /tmp/exchange-project/
            sed "s/^    members:.*/    members: [\"sdk\", \"scrapy\"]/" workspace.blood >/tmp/exchange-project/workspace.blood
            cd /tmp/exchange-project
            blood build --release --offline exchange.main -o /tmp/exchange >&2
            exec /tmp/exchange
        ' |
        "${isolated[@]}" -i "$python_image" python /work/integrations/scrapy/test_bridge.py verify
    exit 0
fi
"$engine" run --rm --init --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --memory 2g --memory-swap 2g --cpus 2 \
    --pids-limit 256 --tmpfs /tmp:rw,exec,nosuid,nodev,size=1g \
    -e BLOOD_OFFLINE=1 -v "$PWD:/work:ro" "$image" bash -ec '
        export HOME=/tmp/home
        install -d -m 700 "$HOME" "$HOME/.cache" "$HOME/.cache/blood"
        python3 -B scripts/sdk_coverage.py
        blood check --offline
        blood lint
        blood test --offline "$@"
    ' test "$@"
