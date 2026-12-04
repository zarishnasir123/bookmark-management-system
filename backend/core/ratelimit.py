from functools import lru_cache
from ipaddress import IPv6Address, ip_address

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import render
from django.utils.cache import add_never_cache_headers
from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from .api import json_error

INCREMENT_WITH_EXPIRY = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


class RateLimitUnavailable(Exception):
    pass


def parse_ip(value):
    try:
        address = ip_address(value)
    except ValueError:
        return None
    if isinstance(address, IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def client_ip(request):
    peer = parse_ip(request.META.get('REMOTE_ADDR', ''))
    if peer is None:
        return 'unknown'
    trusted = settings.RATE_LIMIT_TRUSTED_PROXIES
    if any(peer in network for network in trusted):
        forwarded = request.headers.get('X-Forwarded-For', '')
        for value in reversed(forwarded.split(',')):
            address = parse_ip(value.strip())
            if address is None:
                break
            if not any(address in network for network in trusted):
                return str(address)
    return str(peer)


@lru_cache(maxsize=1)
def redis_client(url):
    return Redis.from_url(
        url, socket_connect_timeout=1, socket_timeout=1, retry=Retry(NoBackoff(), 0),
    )


def count_local_attempt(key, seconds):
    while True:
        if cache.add(key, 1, timeout=seconds):
            return 1
        try:
            return cache.incr(key)
        except ValueError:
            # The local window expired between checking it and incrementing it.
            continue


def too_many_tries(request, name, limit=10, seconds=60):
    """Count tries from this address. True once there are more than `limit` in `seconds`."""
    key = f'{settings.RATE_LIMIT_KEY_PREFIX}:{name}:{client_ip(request)}'
    url = settings.RATE_LIMIT_REDIS_URL
    if not url:
        return count_local_attempt(key, seconds) > limit
    try:
        count = redis_client(url).eval(INCREMENT_WITH_EXPIRY, 1, key, seconds)
    except RedisError as exc:
        raise RateLimitUnavailable from exc
    return count > limit


class RateLimitErrorMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if not isinstance(exception, RateLimitUnavailable):
            return None
        message = 'This service is temporarily unavailable. Try again shortly.'
        if request.path_info.startswith('/api/'):
            response = json_error(message, 503)
        else:
            response = render(request, 'core/rate_limited.html', {
                'error': message, 'unavailable': True,
            }, status=503)
        response['Retry-After'] = '5'
        add_never_cache_headers(response)
        return response
