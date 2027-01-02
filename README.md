# Apify SDK for BLOOD

This unofficial experimental fork of the SDK from [Crawlee in BLOOD](https://github.com/apify-vibe/crawlee-blood) uses the [Apache-2.0 license](LICENSE). See [NOTICE](NOTICE) for credits to Crawlee and Apify. Apify's Rust client and SDK informed the design.

**BLOOD is pre-alpha. Its cryptography and TLS implementations are unaudited.** The SDK's API can change. Keep it off production traffic.

Build an [Apify Actor](https://docs.apify.com/platform/actors) that reads input, writes datasets, queues requests, and responds to platform events. Start with the [example Actor](.actor/README.md) or check the [feature inventory](docs/coverage.md) against the JavaScript and Python SDKs.

## Run locally

Place `{"title":"First row"}` in `storage/key_value_stores/default/INPUT.json`. In an Actor with the SDK and HTTP dependencies, the following entry point copies that object into the dataset.

```blood
namespace example

pub fn main() -> u8 {
    provide { std.sys.Host, http.DnsLookup } {
        let .Ok(actor) = try apify_sdk.Actor.init() else { return 1 }
        let result = try {
            let item = actor.get_input()?
            actor.push_data(item)?
        }
        actor.exit()
        if result is .Err(_) { return 1 }
        0
    }
}
```

The first row goes to `storage/datasets/default/000000001.json`. Another run appends a row after the highest existing number, even if the sequence has gaps. Use one writer per dataset. Each push writes the row and then updates `__metadata__.json`. A metadata write failure can leave the row on disk, so check before retrying.

## Configuration

- `APIFY_LOCAL_STORAGE_DIR` changes the local storage root. It defaults to `storage`.
- `ACTOR_INPUT_KEY` selects the record, followed by `APIFY_INPUT_KEY` and then `INPUT`. Keys accept ASCII letters, digits, underscores, and hyphens. Keep one input file in the default key-value store or working directory, either `<key>.json` or `<key>`. A JSON file takes precedence over an older record with a metadata sidecar in the same store.
- `APIFY_IS_AT_HOME` selects local storage when absent, `0` or `false`. A value of `1` or `true` selects the platform client. Invalid settings or missing platform credentials and storage IDs fail initialization.

`actor.is_at_home()` reports whether the Actor has a platform client. `actor.get_input()` fails with a message that starts with `NOT_FOUND` if the input is missing and with `PARSE_FAILED` if it isn't JSON or text. The content type of the record decides: text stays text, and other types are only available from `get_input_bytes()`. `actor.push_data(item)` accepts one JSON object. Both operations return errors after `actor.exit()`. Calling `exit()` twice is safe.

Use `get_input_bytes()` for binary input. Local JSON input supports top-level schema defaults and Google Sheets link normalization. Use `validate_input` for explicit schema checks. It compares numbers by their decimal value, so 0.3 is a multiple of 0.1 and 1 equals 1.0. JSON5 parsing and automatic decryption of encrypted input fields are unavailable.

## Storage

`Actor.init()` keeps local data between runs. `Actor.init_with_storage()` clears the default local stores on startup while preserving input, unless you set `APIFY_PURGE_ON_START=false`. Both leave named stores in place.

Open the default dataset with `actor.open_dataset()?` or pass a name. Use `open_dataset_by_id` for an ID and `open_dataset_alias` for a run-scoped alias. Key-value stores and request queues follow the same naming pattern. Unnamed aliases use the default key-value store to survive restarts. Use one writer for local storage and alias registration.

Pass the Actor handle to each storage operation. For example, `dataset.push_data(mut actor, rows)?` accepts one object or an array of objects. Use `store.set_record` for bytes with a content type. Setting a JSON value to null deletes the key. `actor.use_state` saves each callback's result synchronously.

A platform queue locks one request at a time and reads its full record before returning it. Mark the request handled or reclaim it before the lock expires. The local queue uses a single-writer JSON file and remembers active leases in memory. Reopening the queue makes unfinished work available again. Request lists can save and restore their position against the same resolved sources.

Use `dataset.get_page(actor, query)` to select, omit, flatten or unwind fields. Named views require the platform. Each dataset, key-value store and queue handle exposes a `stats()` snapshot. Reopening storage starts new counters.

## Events

Use `actor.on(name, handler)?` to subscribe and `actor.off(id)` to unsubscribe. A handler takes `(apify_sdk.ActorEvent, mut std.json.Value)` and returns `()`. Handlers run synchronously in registration order and share `actor.event_state`. Save application data explicitly. Handlers can update this in-memory value but cannot perform I/O.

Call `actor.tick()?` in your work loop to emit `persistState` every 60 seconds, starting from the first subscription. A long pause produces one notification on the next tick. A migration or graceful abort triggers a final notification, with `isMigrating` set only for migration. Otherwise, `exit()` sends the final notification.

`actor.handle_event(json)?` accepts one [platform event](https://docs.apify.com/actors/development/programming-interface/system-events). `actor.open_events(config)?` connects to `ACTOR_EVENTS_WEBSOCKET_URL`. Keep this socket open across batches. Call `actor.read_events(mut socket, max_events, timeout_ms)?` to dispatch a bounded batch and call `tick()` while waiting. The caller must close the socket with `defer socket.close(http.WsClose.normal(), 500)` under `tls.Unaudited`. BLOOD's default `http.WsDialConfig` refuses plaintext and private addresses. For a single listening session with reconnects, use `actor.listen_events(config, max_events, timeout_ms, max_reconnects)?`. It owns the socket, processes status and migration events and closes the socket on return. Use `read_events` when you need to keep unread frames between batches.

On graceful abort, `actor.is_aborting()` becomes true. Stop taking new work, settle completed work and call `actor.finish()?`. Finishing stops linked children even after a migration notice. A successful reboot closes the handle and leaves the children running.

## Child runs

Use a stable run name for work that must survive a restart. If the registry write fails after a successful start, the SDK returns the run and sets `actor.child_save_pending()`. Retry `actor.save_child_runs()?` on that handle. Starting again without a name can launch a second paid run. A call polls for at most 20 seconds per request. By default, it retries a failed poll up to four times on network errors, 404, 408, 429 and 5xx responses. It never repeats the start POST. If polling fails, use `actor.child_runs()` to find the accepted run ID and check its status. A timeout or unreadable response to a start POST can leave a running child without a known ID. Check the platform before trying another start.

Use `ChildOptions.raw_input` with a `StorageRecord` for bytes and a content type. Leave the JSON argument null. Set `timeout` to `inherit` in the query to use the parent’s remaining time. Without a parent deadline the SDK omits this option. Resurrection also accepts build, memory, maxItems, maxTotalChargeUsd and restartOnError.

For a named child, `abort_with_parent: .None` preserves the previous setting and `.Some(false)` unlinks it. Set `replace_deleted` only if a 404 for a named run should start a new paid run. The default is false. Replacement and slot release require five consecutive 404 responses over at least three seconds.

Use `actor.set_read_retries(n)?` to retry HTTP 502, 503 and 504 responses to SDK GET requests up to five times. This includes the Actor input. Outside child polling, the default is zero and a Retry-After header leaves scheduling to the caller. Child polling accepts numeric retry delays of up to eight seconds. Writes and direct client calls keep their own behavior.

## Proxy URLs

`apify_sdk.ProxyConfiguration.custom(urls)?` takes a list of HTTP or HTTPS proxy URLs. Call `config.new_url()?` for round-robin selection or `config.new_url(.Some("session1"))?` to reuse an endpoint. The configuration remembers each session for its lifetime.

`apify_sdk.ProxyConfiguration.apify(groups, country_code)?` builds [Apify Proxy](https://docs.apify.com/proxy) URLs using the run's proxy hostname, port, and password. Only the host and port default to `proxy.apify.com:8000`. Supply a password through the `password` argument or `APIFY_PROXY_PASSWORD`. The argument takes precedence. Group names accept ASCII letters, digits, dots, underscores, and tildes. Pass an empty list and an empty country code for automatic selection. This supports two-letter countries and [session IDs](https://docs.apify.com/sdk/python/reference/class/ProxyConfiguration) of up to 50 letters, digits, dots, underscores, or tildes. URLs can contain credentials. Keep them out of logs. The caller supplies the URL to a proxy-capable transport.

These calls send nothing. If you call `actor.initialize_proxy(options)?` without a password, the SDK looks it up using the current token. Then it asks Apify Proxy whether the account can use the selected groups. If not, or if there is no password, a run on the platform fails. A local run logs a warning and gets `.None`, which means that it goes on without a proxy. If the check gets no answer in two attempts of four seconds each, the run keeps the proxy. Pass `check_access: false` to skip the check. `APIFY_PROXY_STATUS_URL` changes its address.

For the proxy field of an Actor input, use `actor.proxy_from_input(field)?`, or pass the result of `ProxyOptions.from_input(field)?` to `initialize_proxy`. Null fields count as absent. If `useApifyProxy` is true, the SDK ignores `proxyUrls`, and if it is false, it ignores the Apify Proxy fields. Without `useApifyProxy`, an input with both is an error.

Use `ProxyConfiguration.tiered(urls)?` to group custom URLs by tier. Pass a zero-based tier to `new_proxy_info(tier, session_id)?`. Each tier rotates independently and keeps its own session assignments.

## Charges and run transitions

Call `actor.prepare()?` before writing platform data to restore child runs, prices, and event counts. `Actor.main` does this for you.

`load_charging()` can read prices, counts, and the budget from `APIFY_ACTOR_PRICING_INFO`, `APIFY_CHARGED_ACTOR_EVENT_COUNTS`, and `ACTOR_MAX_TOTAL_CHARGE_USD`. For pay-per-event runs on the platform, it merges counts from `APIFY_ACTOR_CHARGING_STATE`. For `STANDBY` runs without a pricing model, it can fetch pricing and select the latest multi-tenant entry whose `startedAt` has passed.

A missing spending limit allows up to `u64.MAX` microdollars. An explicit zero permits only free events in a single-tenant run. The SDK accepts decimal and scientific notation in USD, rounds the budget down to whole microdollars, and rejects prices with nonzero sub-microdollar digits.

When a single-tenant run meters default dataset items, a regular write reserves the full batch cost before submission. Use `push_data_with_charging` to submit the affordable portion. A named event charge follows a successful write. With an empty `event_name`, the result can report that you reached the `apify-default-dataset-item` limit.

For offline testing, set `ACTOR_TEST_PAY_PER_EVENT=true` and optionally `ACTOR_MAX_TOTAL_CHARGE_USD`. The SDK simulates one dollar per named event in memory. Ordinary local runs store the data and charge nothing.

1. To configure a budget manually instead of loading prices, call `actor.configure_charging(remaining_microusd, prices)?` once. Supply the available budget and a `Map<str, u64>` of positive event prices in millionths of a US dollar. Account for earlier charges and other spending yourself.
2. Call `actor.charge(event_name, count, idempotency_key, request_id)?` with a unique key per batch. For multi-tenant Server Actors, supply a request ID for flat or tiered events. With a loaded catalog, the SDK skips unknown events. For a metered event, perform only the returned `charged_count` units of work. Ordinary local runs and other pricing models return zero.
3. Use a single writer. Record the key and planned cost durably before sending. The SDK reserves the key in memory and, for single-tenant charges, deducts the reserved cost from `actor.remaining_microusd()`. It keeps reservations on error, including after a rejected metered dataset write. The SDK never retries a charge automatically. After a failure or restart, reconcile the run's charges before resuming. In-memory reservations and keys disappear on restart.

Save any state you need before calling [`actor.metamorph(target_actor_id, input, build)?`](https://docs.apify.com/api/v2/actor-run-metamorph-post) or [`actor.reboot()?`](https://docs.apify.com/api/v2/actor-run-reboot-post). Omit `input` (or pass `.Null`) to send no body, or supply `raw_input` for non-JSON content types. Both operations honor `APIFY_METAMORPH_AFTER_SLEEP_MILLIS` (default 300,000 ms on platform runs) or an explicit `after_sleep_ms` override after a successful transition so the process does not exit before the platform replaces the container. While events are active, each operation emits `persistState` before the request. Success returns the run details, closes this Actor handle and leaves the caller responsible for returning from `main`. On error the handle and its listeners stay open and usable. Check the run status before retrying.

After `migrating` or `aborting`, the SDK sends one final `persistState` and stops dispatching events. On `aborting`, managed event handlers immediately abort linked (`abort_with_parent`) child runs and flush any pending child registry save; `finish()` also persists pending child state and still sends terminal status text if another teardown step fails. Status message updates use a 1-second timeout and are best effort. Call `actor.set_auto_reboot(false)?` if you need to persist `event_state` after `migrating` (`actor.is_migrating()`) before calling `actor.reboot()` explicitly. While the handle remains open during graceful abort, you can still charge for completed work, but the SDK rejects both `metamorph` and `reboot`. Neither reboot nor exit repeats the final notification.

## Tests

Run `CONTAINER_ENGINE=podman scripts/test.sh`. The first image build fetches the pinned compiler and dependencies. Tests run offline with in-memory storage, simulated settings and clocks, and loopback HTTP and WebSocket servers. They need no credentials and make no live platform calls.

The suite checks the [feature inventory](docs/coverage.md) and runs the [live test scenarios](live/README.md) against a fake platform on loopback. A mapping means the entry point exists and has tests in that feature area. Defaults and errors can differ across SDKs.

Public record URLs are unsigned, and named dataset views require the platform. You must select proxy tiers explicitly. The SDK doesn't parse JSON5 or decrypt input fields automatically.

Run `scripts/test.sh scrapy` separately to test the optional Python bridge. The [example image smoke test](.actor/README.md) checks the compiled Actor as a nonroot process.

## Live checks

`scripts/live-verify.sh` requires `APIFY_TOKEN` and runs both offline suites first. By default, it checks the account, looks for leftover resources, and tests external Apify Proxy access. A plan restriction gives `SKIP` for that proxy check.

- `--write` builds and runs a private Actor. The script attempts cleanup even after failures. Check reported names in Apify Console for leftover Actors, tasks, or storages.
- The [paid event test](live/README.md#charge-a-real-event) uses a separate Actor. `--prepare-charge` creates and builds it. A person sets the price and publishes it. `--charge` can incur a real charge. Run `--remove-charge` to make the Actor free, unpublish it manually, then repeat `--remove-charge` to delete it.

At [1073278](https://github.com/apify-vibe/apify-sdk-blood/commit/10732788cfa2f5d19c470cf23761e12c76d6b7d0), the live run passed storage, lifecycle, events, child runs, webhook, web server, on-platform proxy, and cleanup checks. External proxy access failed under the account's plan. The live run skipped migration, which the offline suite simulates.

The separate paid event test passed after the tester added an output schema to the deployed Actor. The repository now includes that schema. The updated charge cleanup has offline coverage.
