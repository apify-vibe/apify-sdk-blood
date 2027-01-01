# BLOOD SDK example Actor

Build from the repository root. The Dockerfile checks the compiler digest, fetches locked dependencies and builds a release binary offline. The runtime starts it as UID 1000.

```sh
podman build -t localhost/apify-sdk-blood-example -f .actor/Dockerfile .
```

## Check locally

The SDK reads input and writes its dataset in a temporary directory. The last check intentionally sends blank input and expects the Actor to reject it.

```sh
podman run --rm --init --read-only --cap-drop ALL --security-opt no-new-privileges --memory 512m --cpus 1 --pids-limit 128 --tmpfs /tmp:rw,nosuid,nodev,size=64m --network none -e APIFY_LOCAL_STORAGE_DIR=/tmp/storage localhost/apify-sdk-blood-example sh -ec '
  test "$(id -u)" = 1000
  input=/tmp/storage/key_value_stores/default
  mkdir -p "$input"
  printf "%s\n" "{\"text\":\"Apify\\nčaj\"}" > "$input/INPUT.json"
  actor
  cat /tmp/storage/datasets/default/0*.json
  printf "%s\n" "{\"text\":\"  \"}" > "$input/INPUT.json"
  if actor; then exit 1; fi
  test ! -f /tmp/storage/datasets/default/000000003.json
'
```

## Check an Apify run

Select this repository root as the Actor source. Use the prefilled input.

```json
{"text":"Apify\nčaj"}
```

Expect two dataset rows, `{"line":1,"bytes":5}` and `{"line":2,"bytes":4}`. The SDK reads the run input, pushes each nonblank line’s metrics and exits.

The Actor logs completion without printing input. BLOOD is pre-alpha and its crypto and TLS implementations are unaudited.
