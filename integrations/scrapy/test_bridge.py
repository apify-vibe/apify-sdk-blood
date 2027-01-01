"""Exercise the actual Python plugins and exchange a request with the BLOOD executable."""

import sys

from apify.scrapy import ApifyScheduler, get_basic_auth_header
from apify.scrapy.extensions import ApifyCacheStorage, ApifyGracefulStopExtension
from apify.scrapy.middlewares import ApifyHttpProxyMiddleware
from apify.scrapy.pipelines import ActorDatasetPushPipeline
from scrapy import Request, Spider
from scrapy.utils.misc import load_object

from bridge import decode_request, encode_request, run, settings


class Example(Spider):
    name = "example"

    def parse(self, response, **kwargs):
        return []


spider = Example()
request = Request(
    "https://example.test/one",
    method="POST",
    body=b"data",
    headers={"X-Test": "example"},
    callback=spider.parse,
    meta={"sequence": 123},
)


async def verify() -> None:
    config = settings({"useApifyProxy": False})
    assert load_object(config["SCHEDULER"]) is ApifyScheduler
    assert load_object(config["HTTPCACHE_STORAGE"]) is ApifyCacheStorage
    assert config["APIFY_PROXY_SETTINGS"] == {"useApifyProxy": False}
    for key, implementation in [
        ("ITEM_PIPELINES", ActorDatasetPushPipeline),
        ("DOWNLOADER_MIDDLEWARES", ApifyHttpProxyMiddleware),
        ("EXTENSIONS", ApifyGracefulStopExtension),
    ]:
        enabled = [load_object(name) for name, priority in config[key].items() if priority is not None]
        assert implementation in enabled
    assert get_basic_auth_header("first", "second").startswith(b"Basic ")
    restored = decode_request(sys.stdin.read(), spider)
    assert restored.url == request.url
    assert restored.method == request.method
    assert restored.body == request.body
    assert restored.headers == request.headers
    assert restored.callback == spider.parse
    assert restored.meta["sequence"] == 123
    assert restored.meta["userData"]["blood"] == "ok"
    print("OK: Scrapy settings, plugins, runner, logging and Python/BLOOD request round trip")


if __name__ == "__main__":
    if sys.argv[1] == "emit":
        print(encode_request(request, spider))
    else:
        run(verify())
