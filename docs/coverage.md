# SDK coverage

We compared [Apify SDK for JavaScript at 55382e5](https://github.com/apify/apify-sdk-js/tree/55382e5c967571b7c54612775dca08a6ff13d9f7/src) and [Apify SDK for Python at 523d6b0](https://github.com/apify/apify-sdk-python/tree/523d6b03de103d517dd9a93d12bbd29031daa8dd/src/apify). The [pinned inventory](../spec/sdk.json) groups overloads, static and instance forms, type exports and options with their operations. It covers the Actor API, supporting services, storage operations and optional request integrations.

**200 of 200 mappings implemented.** A done row means the entry point exists and links to a test suite for the feature area. The guard checks the pinned digest, public declarations, matching calls in test sources and the generated table. The test suites check behavior. A row does not guarantee identical defaults, errors, third-party APIs or live platform behavior.

- BLOOD uses explicit handles and callbacks. Call tick while doing work, close the event socket yourself, and use finish for child cleanup. Named children require a trusted default store with one writer.
- Once you load pricing, Actor and Dataset writes reserve the full cost of default dataset items. Use `push_data_with_charging` to submit just the affordable prefix and bill a named event after the write succeeds.
- A missing spending limit permits charges up to the integer maximum. An explicit zero blocks paid events, as in Python. JavaScript treats zero as unlimited. `load_charging` reads `APIFY_ACTOR_PRICING_INFO` and `APIFY_CHARGED_ACTOR_EVENT_COUNTS` directly (falling through on Standby runs with empty pricing), resolves multi-tenant Actor `pricingInfos` by `startedAt <= now`, and parses decimal and scientific-notation USD amounts to six decimal places. Single-tenant runs refuse explicit tier-priced charges; multi-tenant runs bill flat and tiered events with `request_id` and skip unknown events. A local test event costs one simulated dollar.
- Use `child_save_pending` after a start. If true, retry `save_child_runs` with the same handle. Retrying an unnamed start could launch another paid run. The SDK uses the current platform credentials for child operations. Read child logs explicitly. Metamorph accepts omitted, JSON, or raw typed input. After a successful reboot or metamorph request, the SDK closes the handle, sleeps for `APIFY_METAMORPH_AFTER_SLEEP_MILLIS` (or `after_sleep_ms`), and returns control to the caller. A failed reboot keeps the handle and listeners intact.
- The SDK expects strict JSON and leaves encrypted input fields untouched. Use `listen_events` for bounded reconnection (stopping on permanent close codes) and `set_auto_reboot(false)` with `is_migrating()` to persist `event_state` before rebooting. Use `set_read_retries` for transient GET responses in the SDK transport. Use `initialize_proxy` for the password lookup and the access check of Apify Proxy. Select proxy tiers explicitly.
- Storage counters track calls per handle. Named dataset views require platform storage. The transport limits response size to 8 MiB. Keep dataset batches below 9 MB and split large reads into smaller pages. Public record URLs are unsigned.
- Request filters accept glob wildcards and bracketed BLOOD regular expressions. Save a request list position explicitly and restore it against the same source list.
- The [Scrapy bridge](../integrations/scrapy/bridge.py) runs Python plugins in a Python process. The optional Scrapy suite checks registration, logging, the runner and a request round trip through a compiled BLOOD executable.

| JavaScript feature | Python feature | Entry point | Status | Test suite |
|---|---|---|---|---|
| init | init | `Actor.init` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| main | context_manager | `Actor.main` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| exit | exit | `Actor.exit` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| fail | fail | `Actor.fail` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| exit | exit | `Actor.finish` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| initialized | - | `Actor.initialized` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| - | exit_code | `Actor.exit_code` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| - | status_message | `Actor.status_message` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| setStatusMessage | set_status_message | `Actor.set_status_message` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| configuration | configuration | `Actor.configuration` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| - | get_env | `Actor.get_env` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| isAtHome | is_at_home | `Actor.is_at_home` | done | [actor](../sdk/tests/actor_tests.blood) |
| apifyClient | apify_client | `Actor.apify_client` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| newClient | new_client | `Actor.new_client` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| getDefaultInstance | - | `ActorContext.get_default_instance` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| setDefaultInstance | - | `ActorContext.set_default_instance` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| getCurrentRun | - | `Actor.get_current_run` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| abort | abort | `Actor.abort` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| resurrect | resurrect | `Actor.resurrect` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| addWebhook | add_webhook | `Actor.add_webhook` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| metamorph | metamorph | `Actor.metamorph` | done | [run](../sdk/tests/run_tests.blood) |
| reboot | reboot | `Actor.reboot` | done | [run](../sdk/tests/run_tests.blood) |
| start | start | `Actor.start` | done | [child](../sdk/tests/child_tests.blood) |
| call | call | `Actor.call` | done | [child](../sdk/tests/child_tests.blood) |
| startTask | start_task | `Actor.start_task` | done | [child](../sdk/tests/child_tests.blood) |
| callTask | call_task | `Actor.call_task` | done | [child](../sdk/tests/child_tests.blood) |
| childRuns | child_runs | `Actor.child_runs` | done | [child](../sdk/tests/child_tests.blood) |
| on | on | `Actor.on` | done | [events](../sdk/tests/events_tests.blood) |
| off | off | `Actor.off` | done | [events](../sdk/tests/events_tests.blood) |
| eventManager | event_manager | `Actor.handle_event` | done | [events](../sdk/tests/events_tests.blood) |
| PlatformEventManager | ApifyEventManager | `Actor.open_events` | done | [event_stream](../sdk/tests/event_stream_tests.blood) |
| PlatformEventManager | ApifyEventManager | `Actor.read_events` | done | [event_stream](../sdk/tests/event_stream_tests.blood) |
| persistState | persist_state | `Actor.tick` | done | [events](../sdk/tests/events_tests.blood) |
| Server Actor readiness | Server Actor readiness | `Actor.serve_standby` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| Configuration.containerPort | Configuration.web_server_port | `Actor.standby_port` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| createProxyConfiguration | create_proxy_configuration | `Actor.create_proxy_configuration` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| proxyUrls | proxy_urls | `ProxyConfiguration.custom` | done | [proxy](../sdk/tests/proxy_tests.blood) |
| groups | groups | `ProxyConfiguration.apify` | done | [proxy](../sdk/tests/proxy_tests.blood) |
| newUrl | new_url | `ProxyConfiguration.new_url` | done | [proxy](../sdk/tests/proxy_tests.blood) |
| newProxyInfo | new_proxy_info | `ProxyConfiguration.new_proxy_info` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| initialize | initialize | `ProxyConfiguration.initialize` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| charge | charge | `Actor.charge` | done | [charging](../sdk/tests/charging_tests.blood) |
| ChargingManager.init | ChargingManager | `Actor.configure_charging` | done | [charging](../sdk/tests/charging_tests.blood) |
| getChargingManager | get_charging_manager | `Actor.get_charging_manager` | done | [child](../sdk/tests/child_tests.blood) |
| getPricingInfo | get_pricing_info | `Actor.get_pricing_info` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| getChargedEventCount | get_charged_event_count | `Actor.get_charged_event_count` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| calculateMaxEventChargeCountWithinLimit | calculate_max_event_charge_count_within_limit | `Actor.chargeable_within_limit` | done | [child](../sdk/tests/child_tests.blood) |
| isEventChargeLimitReached | is_event_charge_limit_reached | `Actor.is_event_charge_limit_reached` | done | [child](../sdk/tests/child_tests.blood) |
| getMaxTotalChargeUsd | get_max_total_charge_usd | `Actor.max_total_charge` | done | [child](../sdk/tests/child_tests.blood) |
| - | calculate_total_charged_amount | `Actor.total_charged` | done | [child](../sdk/tests/child_tests.blood) |
| pushData(eventName) | push_data(charged_event_name) | `Actor.push_data_with_charging` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| getInput | get_input | `Actor.get_input` | done | [actor](../sdk/tests/actor_tests.blood) |
| pushData | push_data | `Actor.push_data` | done | [actor](../sdk/tests/actor_tests.blood) |
| openDataset | open_dataset | `Actor.open_dataset` | done | [storage](../sdk/tests/storage_tests.blood) |
| openKeyValueStore | open_key_value_store | `Actor.open_key_value_store` | done | [storage](../sdk/tests/storage_tests.blood) |
| openRequestQueue | open_request_queue | `Actor.open_request_queue` | done | [storage](../sdk/tests/storage_tests.blood) |
| getValue | get_value | `Actor.get_value` | done | [storage](../sdk/tests/storage_tests.blood) |
| setValue | set_value | `Actor.set_value` | done | [storage](../sdk/tests/storage_tests.blood) |
| useState | use_state | `Actor.use_state` | done | [storage](../sdk/tests/storage_tests.blood) |
| Input schema constraints | Input schema constraints | `Actor.validate_input` | done | [schema](../sdk/tests/schema_tests.blood) |
| getData | get_data | `Dataset.get_data` | done | [storage](../sdk/tests/storage_tests.blood) |
| forEach | iterate_items | `Dataset.iterate_items` | done | [storage](../sdk/tests/storage_tests.blood) |
| exportTo | export_to | `Dataset.export_to` | done | [storage](../sdk/tests/storage_tests.blood) |
| pushData | push_data | `Dataset.push_data` | done | [storage](../sdk/tests/storage_tests.blood) |
| getValue | get_value | `KeyValueStore.get_value` | done | [storage](../sdk/tests/storage_tests.blood) |
| setValue | set_value | `KeyValueStore.set_value` | done | [storage](../sdk/tests/storage_tests.blood) |
| setValue | delete_value | `KeyValueStore.delete` | done | [storage](../sdk/tests/storage_tests.blood) |
| forEachKey | iterate_keys | `KeyValueStore.list_keys` | done | [storage](../sdk/tests/storage_tests.blood) |
| getPublicUrl | get_public_url | `KeyValueStore.get_public_url` | done | [storage](../sdk/tests/storage_tests.blood) |
| addRequest | add_request | `RequestQueue.add_request` | done | [storage](../sdk/tests/storage_tests.blood) |
| fetchNextRequest | fetch_next_request | `RequestQueue.fetch_next_request` | done | [storage](../sdk/tests/storage_tests.blood) |
| markRequestAsHandled | mark_request_as_handled | `RequestQueue.mark_request_handled` | done | [storage](../sdk/tests/storage_tests.blood) |
| reclaimRequest | reclaim_request | `RequestQueue.reclaim_request` | done | [storage](../sdk/tests/storage_tests.blood) |
| debug | debug | `Logger.debug` | done | [storage](../sdk/tests/storage_tests.blood) |
| info | info | `Logger.info` | done | [storage](../sdk/tests/storage_tests.blood) |
| warning | warning | `Logger.warning` | done | [storage](../sdk/tests/storage_tests.blood) |
| error | error | `Logger.error` | done | [storage](../sdk/tests/storage_tests.blood) |
| exception | exception | `Logger.exception` | done | [storage](../sdk/tests/storage_tests.blood) |
| createTransformRequestFunction | - | `create_transform_request_function` | done | [request_loader](../sdk/tests/request_loader_tests.blood) |
| - | ApifyRequestList.open | `ApifyRequestList.open` | done | [request_loader](../sdk/tests/request_loader_tests.blood) |
| ActorInputError | Input retrieval errors | `Actor.get_input` | done | [input](../sdk/tests/input_tests.blood) |
| getInput (binary) | get_input (binary) | `Actor.get_input_bytes` | done | [input](../sdk/tests/input_tests.blood) |
| init (platform state) | init (platform state) | `Actor.prepare` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| init (local storage) | init (local storage) | `Actor.init_with_storage` | done | [storage](../sdk/tests/storage_tests.blood) |
| purgeOnStart | purge_on_start | `Actor.purge_default_storages` | done | [storage](../sdk/tests/storage_tests.blood) |
| getGlobalConfiguration | Configuration | `Actor.configuration` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| log | log | `Actor.log` | done | [storage](../sdk/tests/storage_tests.blood) |
| warningOnce | - | `Logger.warning_once` | done | [storage](../sdk/tests/storage_tests.blood) |
| softFail | - | `Logger.soft_fail` | done | [storage](../sdk/tests/storage_tests.blood) |
| perf | - | `Logger.perf` | done | [storage](../sdk/tests/storage_tests.blood) |
| off(event) | off(event) | `Actor.off_event` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| gracefulShutdown | migrating and aborting handlers | `Actor.process_event` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| statusMessage | set_status_message | `Actor.process_event` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| PlatformEventManager dispatch | ApifyEventManager dispatch | `Actor.read_platform_event` | done | [event_stream](../sdk/tests/event_stream_tests.blood) |
| trackChildRuns | child_runs | `Actor.configure_children` | done | [child](../sdk/tests/child_tests.blood) |
| maxConcurrentChildRuns | max_concurrent_child_runs | `Actor.configure_children` | done | [child](../sdk/tests/child_tests.blood) |
| autoMemoizeChildRuns | auto_memoize_child_runs | `Actor.configure_children` | done | [child](../sdk/tests/child_tests.blood) |
| runName | run_name | `Actor.load_child_runs` | done | [child](../sdk/tests/child_tests.blood) |
| childRuns persistence | child_runs persistence | `Actor.save_child_runs` | done | [child](../sdk/tests/child_tests.blood) |
| abortWithParent | abort_with_parent | `Actor.abort_child_runs` | done | [child](../sdk/tests/child_tests.blood) |
| Child run logs | redirected logs | `Actor.child_log` | done | [child](../sdk/tests/child_tests.blood) |
| newUrlFunction | new_url_function | `Actor.create_proxy_configuration` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| subdivisionCode | subdivision_code | `ProxyConfiguration.apify` | done | [proxy](../sdk/tests/proxy_tests.blood) |
| apifyProxyGroups / apifyProxyCountry / apifyProxySubdivision | proxy input | `Actor.proxy_from_input` | done | [proxy](../sdk/tests/proxy_tests.blood) |
| calculateChargeableWithinLimit | compute_chargeable | `Actor.get_charging_manager` | done | [child](../sdk/tests/child_tests.blood) |
| calculatePushDataLimit | compute_push_data_limit | `Actor.compute_push_data_limit` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| apify-default-dataset-item | apify-default-dataset-item | `Actor.push_data_with_charging` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| isMultiTenant | is_multi_tenant | `Actor.restore_charging` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| isInitialized / isPayPerEvent | pricing_model | `Actor.get_pricing_info` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| ChargingManager.init (run prices) | pricing_info | `Actor.load_charging` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| chargedEventCounts | charged_event_counts | `Actor.restore_charging` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| ChargingManager.teardown | charging state persistence | `Actor.teardown_charging` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| openDataset by ID | open_dataset by ID | `Actor.open_dataset_by_id` | done | [storage](../sdk/tests/storage_tests.blood) |
| openKeyValueStore by ID | open_key_value_store by ID | `Actor.open_key_value_store_by_id` | done | [storage](../sdk/tests/storage_tests.blood) |
| openRequestQueue by ID | open_request_queue by ID | `Actor.open_request_queue_by_id` | done | [storage](../sdk/tests/storage_tests.blood) |
| openDataset by alias | open_dataset by alias | `Actor.open_dataset_alias` | done | [storage](../sdk/tests/storage_tests.blood) |
| openKeyValueStore by alias | open_key_value_store by alias | `Actor.open_key_value_store_alias` | done | [storage](../sdk/tests/storage_tests.blood) |
| openRequestQueue by alias | open_request_queue by alias | `Actor.open_request_queue_alias` | done | [storage](../sdk/tests/storage_tests.blood) |
| Dataset.getInfo | Dataset.get_metadata | `Dataset.get_info` | done | [storage](../sdk/tests/storage_tests.blood) |
| Dataset.drop | Dataset.drop | `Dataset.drop` | done | [storage](../sdk/tests/storage_tests.blood) |
| KeyValueStore.getInfo | KeyValueStore.get_metadata | `KeyValueStore.get_info` | done | [storage](../sdk/tests/storage_tests.blood) |
| KeyValueStore.drop | KeyValueStore.drop | `KeyValueStore.drop` | done | [storage](../sdk/tests/storage_tests.blood) |
| KeyValueStore.recordExists | record_exists | `KeyValueStore.record_exists` | done | [storage](../sdk/tests/storage_tests.blood) |
| KeyValueStore.getRecord | get_record | `KeyValueStore.get_record` | done | [storage](../sdk/tests/storage_tests.blood) |
| KeyValueStore.setRecord | set_record | `KeyValueStore.set_record` | done | [storage](../sdk/tests/storage_tests.blood) |
| RequestQueue.getInfo | RequestQueue.get_metadata | `RequestQueue.get_info` | done | [storage](../sdk/tests/storage_tests.blood) |
| RequestQueue.drop | RequestQueue.drop | `RequestQueue.drop` | done | [storage](../sdk/tests/storage_tests.blood) |
| addRequests | add_requests | `RequestQueue.add_requests` | done | [storage](../sdk/tests/storage_tests.blood) |
| getRequest | get_request | `RequestQueue.get_request_by_unique_key` | done | [storage](../sdk/tests/storage_tests.blood) |
| isEmpty | is_empty | `RequestQueue.is_empty` | done | [storage](../sdk/tests/storage_tests.blood) |
| isFinished | is_finished | `RequestQueue.is_finished` | done | [storage](../sdk/tests/storage_tests.blood) |
| globs and pseudoUrls | - | `RequestTransform.apply` | done | [request_loader](../sdk/tests/request_loader_tests.blood) |
| - | ApifyRequestList.fetch_next_request | `ApifyRequestList.fetch_next_request` | done | [request_loader](../sdk/tests/request_loader_tests.blood) |
| - | Request list checkpoints | `ApifyRequestList.save_state` | done | [storage](../sdk/tests/storage_tests.blood) |
| - | Request list resumption | `ApifyRequestList.restore_state` | done | [storage](../sdk/tests/storage_tests.blood) |
| - | scrapy.to_apify_request | `bridge.encode_request` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.to_scrapy_request | `bridge.decode_request` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | Scrapy request exchange | `scrapy_request` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.run_scrapy_actor | `bridge.run` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.initialize_logging | `bridge.run` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.apply_apify_settings | `bridge.settings` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.ApifyScheduler | `bridge.settings` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.ApifyHttpProxyMiddleware | `bridge.settings` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.ActorDatasetPushPipeline | `bridge.settings` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.ApifyCacheStorage | `bridge.settings` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| - | scrapy.ApifyGracefulStopExtension | `bridge.settings` | done | [scrapy](../integrations/scrapy/test_bridge.py) |
| KeyValueStore.entries | - | `KeyValueStore.entries` | done | [store_more](../sdk/tests/store_more_tests.blood) |
| KeyValueStore.[asyncIterator] | - | `KeyValueStore.entries` | done | [store_more](../sdk/tests/store_more_tests.blood) |
| KeyValueStore.keys | - | `KeyValueStore.keys` | done | [store_more](../sdk/tests/store_more_tests.blood) |
| KeyValueStore.values | - | `KeyValueStore.values` | done | [store_more](../sdk/tests/store_more_tests.blood) |
| KeyValueStore.purge | KeyValueStore.purge | `KeyValueStore.purge` | done | [store_more](../sdk/tests/store_more_tests.blood) |
| KeyValueStore.getAutoSavedValue | - | `KeyValueStore.get_auto_saved_value` | done | [store_more](../sdk/tests/store_more_tests.blood) |
| Dataset.entries | - | `Dataset.entries` | done | [dataset_more](../sdk/tests/dataset_more_tests.blood) |
| Dataset.values | __aiter__ | `Dataset.values` | done | [dataset_more](../sdk/tests/dataset_more_tests.blood) |
| Dataset.map | - | `Dataset.map` | done | [dataset_more](../sdk/tests/dataset_more_tests.blood) |
| Dataset.reduce | - | `Dataset.reduce` | done | [dataset_more](../sdk/tests/dataset_more_tests.blood) |
| Dataset.export | Dataset.list_items | `Dataset.export` | done | [dataset_more](../sdk/tests/dataset_more_tests.blood) |
| Dataset.exportToCSV | export_to(csv) | `Dataset.export_to_csv` | done | [dataset_more](../sdk/tests/dataset_more_tests.blood) |
| Dataset.exportToJSON | export_to(json) | `Dataset.export_to_json` | done | [dataset_more](../sdk/tests/dataset_more_tests.blood) |
| Dataset.purge | Dataset.purge | `Dataset.purge` | done | [dataset_more](../sdk/tests/dataset_more_tests.blood) |
| addRequestsBatched | add_requests (batched) | `RequestQueue.add_requests_batched` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| checkReadiness | - | `RequestQueue.check_readiness` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| getHandledCount | get_handled_count | `RequestQueue.get_handled_count` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| getPendingCount | - | `RequestQueue.get_pending_count` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| getTotalCount | get_total_count | `RequestQueue.get_total_count` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| extendRequestProcessingTime | - | `RequestQueue.extend_request_processing_time` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| purge | purge | `RequestQueue.purge` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| setExpectedRequestProcessingTime | - | `RequestQueue.set_expected_request_processing_time` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| recordPacingSignal | - | `RequestQueue.record_pacing_signal` | done | [queue_more](../sdk/tests/queue_more_tests.blood) |
| Dataset.getData(options) | Dataset.get_data(options) | `Dataset.get_page` | done | [dataset_query](../sdk/tests/dataset_query_tests.blood) |
| Dataset.forEach(options) | Dataset.iterate_items(options) | `Dataset.iterate_query` | done | [dataset_query](../sdk/tests/dataset_query_tests.blood) |
| Dataset.export(options) | Dataset.list_items(options) | `Dataset.list_items` | done | [dataset_query](../sdk/tests/dataset_query_tests.blood) |
| Dataset.stats | - | `Dataset.stats` | done | [usage](../sdk/tests/usage_tests.blood) |
| KeyValueStore.stats | - | `KeyValueStore.stats` | done | [usage](../sdk/tests/usage_tests.blood) |
| RequestQueue.stats | - | `RequestQueue.stats` | done | [usage](../sdk/tests/usage_tests.blood) |
| aborting | aborting | `Actor.is_aborting` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| ACTOR_TEST_PAY_PER_EVENT | ACTOR_TEST_PAY_PER_EVENT | `Actor.init` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| eventChargeLimitReached | event_charge_limit_reached | `Actor.charge` | done | [charging](../sdk/tests/charging_tests.blood) |
| chargeableWithinLimit | chargeable_within_limit | `Actor.charge` | done | [charging](../sdk/tests/charging_tests.blood) |
| childRuns persistence | child_runs persistence | `Actor.child_save_pending` | done | [child](../sdk/tests/child_tests.blood) |
| PlatformEventManager reconnect | ApifyEventManager reconnect | `Actor.listen_events` | done | [event_stream](../sdk/tests/event_stream_tests.blood) |
| - | tiered_proxy_urls | `ProxyConfiguration.tiered` | done | [proxy](../sdk/tests/proxy_tests.blood) |
| - | new_proxy_info(proxy_tier) | `TieredProxy.new_proxy_info` | done | [proxy](../sdk/tests/proxy_tests.blood) |
| maxRetries (SDK reads) | max_retries (SDK reads) | `Actor.set_read_retries` | done | [loopback](../sdk/tests/loopback_tests.blood) |
| timeout inherit | timeout inherit | `Actor.start` | done | [child_options](../sdk/tests/child_options_tests.blood) |
| resurrect(options) | resurrect(options) | `Actor.resurrect` | done | [child_options](../sdk/tests/child_options_tests.blood) |
| abortWithParent (reuse) | abort_with_parent (reuse) | `Actor.start` | done | [child_options](../sdk/tests/child_options_tests.blood) |
| - | call(content_type) | `Actor.call` | done | [child_options](../sdk/tests/child_options_tests.blood) |
| - | start(content_type) | `Actor.start` | done | [child_options](../sdk/tests/child_options_tests.blood) |
| - | call_task(content_type) | `Actor.call_task` | done | [child_options](../sdk/tests/child_options_tests.blood) |
| - | start_task(content_type) | `Actor.start_task` | done | [child_options](../sdk/tests/child_options_tests.blood) |
| gracefulShutdown (auto-reboot control) | migrating (manual reboot) | `Actor.set_auto_reboot` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| migrating state | migrating state | `Actor.is_migrating` | done | [lifecycle](../sdk/tests/lifecycle_tests.blood) |
| metamorph(contentType) | metamorph(content_type) | `Actor.metamorph` | done | [run](../sdk/tests/run_tests.blood) |
| metamorphAfterSleepMillis | metamorph_after_sleep | `Actor.reboot` | done | [run](../sdk/tests/run_tests.blood) |
| PlatformEventManager close codes | ApifyEventManager close codes | `Actor.listen_events` | done | [event_stream](../sdk/tests/event_stream_tests.blood) |
| APIFY_ACTOR_PRICING_INFO / APIFY_CHARGED_ACTOR_EVENT_COUNTS | actor_pricing_info / charged_event_counts | `Actor.load_charging` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| Multi-tenant pricingInfos (startedAt <= now) | Multi-tenant pricing_infos (started_at <= now) | `Actor.load_charging` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| Multi-tenant chargeServerRequest (tiered and unknown events) | Multi-tenant _charge_server_request (tiered and unknown events) | `Actor.charge` | done | [charging_state](../sdk/tests/charging_state_tests.blood) |
| pushData default dataset limit reached | push_data default dataset limit reached | `Actor.push_data_with_charging` | done | [charging](../sdk/tests/charging_tests.blood) |
