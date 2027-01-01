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

## Tests

Run `CONTAINER_ENGINE=podman scripts/test.sh`. The first image build fetches the compiler and pinned dependencies. The tests run offline with in-memory storage and a loopback API fixture. They need no credentials and make no live platform calls.
