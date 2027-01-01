# Apify SDK for BLOOD

**This is an unofficial, pre-alpha SDK.** Its API can change. The client uses BLOOD's unaudited TLS implementation. Keep it off production traffic.

The SDK reads [Apify Actor](https://docs.apify.com/platform/actors) input and appends JSON objects to the default dataset. It uses `apify_client` for platform storage and runs locally without Crawlee or credentials.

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
- `ACTOR_INPUT_KEY` selects the record, followed by `APIFY_INPUT_KEY` and then `INPUT`. Keys accept ASCII letters, digits, underscores and hyphens. The SDK reads `<key>.json` first, then an extensionless record with `<key>.__metadata__.json`.
- `APIFY_IS_AT_HOME` selects local storage when absent, `0` or `false`. A value of `1` or `true` selects the platform client. Invalid settings or missing platform credentials and storage IDs fail initialization.

`actor.is_at_home()` reports whether the Actor has a platform client. `actor.get_input()` fails if the input is missing or malformed. `actor.push_data(item)` accepts one JSON object. Both operations return errors after `actor.exit()`. Calling `exit()` twice is safe.

## Events

Use `actor.on(name, handler)?` to subscribe and `actor.off(id)` to unsubscribe. A handler takes `(apify_sdk.ActorEvent, mut std.json.Value)` and returns `()`. Handlers run synchronously in registration order and share `actor.event_state`. Save application data explicitly. Handlers can update this in-memory value but cannot perform I/O.

Call `actor.tick()?` in your work loop to emit `persistState` every 60 seconds, starting from the first subscription. A long pause produces one notification on the next tick. A migration or graceful abort triggers a final notification, with `isMigrating` set only for migration. Otherwise, `exit()` sends the final notification.

`actor.handle_event(json)?` accepts one [platform event](https://docs.apify.com/actors/development/programming-interface/system-events). `actor.open_events(config)?` connects to `ACTOR_EVENTS_WEBSOCKET_URL`. Keep this socket open across batches. Call `actor.read_events(mut socket, max_events, timeout_ms)?` to dispatch a bounded batch and call `tick()` while waiting. The caller must close the socket with `defer socket.close(http.WsClose.normal(), 500)` under `tls.Unaudited`. BLOOD's default `http.WsDialConfig` refuses plaintext and private addresses. No background listener or automatic reconnection runs.

## Proxy URLs

`apify_sdk.ProxyConfiguration.custom(urls)?` takes a list of HTTP or HTTPS proxy URLs. Call `config.new_url()?` for round-robin selection or `config.new_url(.Some("session1"))?` to reuse an endpoint. The configuration remembers each session for its lifetime.

`apify_sdk.ProxyConfiguration.apify(groups, country_code)?` builds [Apify Proxy](https://docs.apify.com/proxy) URLs using the run's proxy hostname, port and password. Pass an empty list and an empty country code for automatic selection. This supports two-letter countries and [session IDs](https://docs.apify.com/sdk/python/reference/class/ProxyConfiguration) of up to 50 letters, digits, dots, underscores or tildes. URLs can contain credentials. Keep them out of logs. The caller supplies the URL to a proxy-capable transport.

## Charges and run transitions

These operations require an active platform Actor with `ACTOR_RUN_ID`. Tests exercise them against a local stub only.

1. For pay-per-event runs, call `actor.configure_charging(remaining_microusd, prices)?` once. Supply the available budget and a `Map<str, u64>` of positive event prices in millionths of a US dollar. The [charge endpoint](https://docs.apify.com/api/v2/post-charge-run) does not enforce the user's budget. Account for earlier charges and other spending yourself.
2. Call `actor.charge(event_name, count, idempotency_key, request_id)?` with a unique key for each batch across the run. Supply a request ID for multi-tenant Server Actors. Work only on the returned `charged_count` units, which can be fewer than requested or zero. `actor.remaining_microusd()` includes the effect of pending reservations.
3. Use a single writer. Before submitting, durably record the key and planned cost. The SDK reserves both before sending and keeps the reservation on error because the outcome may be unknown. It never retries automatically. The idempotency key expires after **three minutes**. After a failure or restart, reconcile the run's charges before resuming. In-memory reservations and keys disappear on restart. Reusing an expired key can double-charge the user.

Save any state you need before calling [`actor.metamorph(target_actor_id, input, build)?`](https://docs.apify.com/api/v2/actor-run-metamorph-post) or [`actor.reboot()?`](https://docs.apify.com/api/v2/actor-run-reboot-post). While events are active, each operation emits `persistState` before the request. Success returns the run details, closes this Actor handle and leaves the caller responsible for returning from `main`. On error the handle stays open. Check the run status before retrying.

After `migrating` or `aborting`, the SDK sends one final `persistState` and stops dispatching events. While the handle remains open, you can still charge for completed work or request a reboot. The platform may reject a request if the run has stopped. The SDK rejects metamorph at this point. Neither reboot nor exit repeats the final notification.

## Tests

Run `CONTAINER_ENGINE=podman scripts/test.sh`. The first image build fetches the pinned compiler and dependencies. Tests run offline with in-memory storage, simulated settings and clocks, and loopback HTTP and WebSocket servers. They need no credentials and make no live platform calls.
