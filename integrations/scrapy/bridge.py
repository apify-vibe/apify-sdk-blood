"""Pass trusted Scrapy requests between a Python spider and a BLOOD Actor."""

from apify import Request
from apify.scrapy import (
    apply_apify_settings,
    initialize_logging,
    run_scrapy_actor,
    to_apify_request,
    to_scrapy_request,
)
from scrapy import Request as ScrapyRequest
from scrapy import Spider
from scrapy.settings import Settings


def encode_request(request: ScrapyRequest, spider: Spider) -> str:
    converted = to_apify_request(request, spider)
    if converted is None:
        raise ValueError("Scrapy request cannot be serialized")
    return converted.model_dump_json(by_alias=True, exclude_none=True)


def decode_request(text: str, spider: Spider) -> ScrapyRequest:
    """Only decode records from your own spider. Scrapy can import custom request classes."""
    return to_scrapy_request(Request.model_validate_json(text), spider)


def settings(proxy_config: dict | None = None) -> Settings:
    return apply_apify_settings(settings=Settings(), proxy_config=proxy_config)


def run(work) -> None:
    initialize_logging()
    run_scrapy_actor(work)
