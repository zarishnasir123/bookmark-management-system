from django.core.cache import cache


def too_many_tries(request, name, limit=10, seconds=60):
    """Count tries from this address. True once there are more than `limit` in `seconds`."""
    key = f'tries:{name}:{request.META.get("REMOTE_ADDR", "")}'
    cache.add(key, 0, timeout=seconds)  # starts the count only if it isn't there yet
    tries = cache.incr(key)
    return tries > limit
