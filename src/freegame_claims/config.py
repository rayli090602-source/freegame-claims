"""Read the CLI's non-secret TOML settings."""

import tomllib
from pathlib import Path

from .stores import STORES


class ConfigError(Exception):
    """Configuration could not be loaded or did not match the schema."""


def enabled_stores(path: Path | None) -> tuple[str, ...]:
    """Return enabled store IDs in display order. Omitted flags default to true."""
    if path is None:
        return tuple(STORES)

    try:
        with path.open("rb") as file:
            document = tomllib.load(file)
    except OSError as exc:
        raise ConfigError("Could not read the configuration file.") from exc
    except (tomllib.TOMLDecodeError, UnicodeError) as exc:
        raise ConfigError("Configuration must be valid UTF-8 TOML.") from exc

    if document.keys() - {"stores"}:
        raise ConfigError("The only supported configuration table is [stores].")

    stores = document.get("stores", {})
    if not isinstance(stores, dict) or stores.keys() - STORES.keys():
        raise ConfigError("The [stores] table accepts only epic and steam.")

    if any(not isinstance(value, bool) for value in stores.values()):
        raise ConfigError("Store flags must be true or false.")

    selected = tuple(store_id for store_id in STORES if stores.get(store_id, True))
    if not selected:
        raise ConfigError("Enable at least one store.")
    return selected
