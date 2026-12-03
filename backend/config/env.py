"""Small helpers that read settings from the environment (filled from backend/.env)."""
import os


def env_bool(name):
    """True only when the variable is exactly "True". Anything else, or nothing, is False."""
    return os.environ.get(name) == 'True'


def env_list(name, default=''):
    """A comma-separated variable as a list: "a.com, b.com" gives ["a.com", "b.com"]."""
    items = []
    for item in os.environ.get(name, default).split(','):
        # Skip the empty pieces, for example after a comma at the end.
        if item.strip():
            items.append(item.strip())
    return items
