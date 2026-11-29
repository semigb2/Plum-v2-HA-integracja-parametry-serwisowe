"""Fuel profile buttons."""

from .profile_entities import FuelProfileButton


async def async_setup_entry(hass, entry, async_add_entities):
    manager = entry.runtime_data.profiles
    if manager is not None:
        async_add_entities(
            [FuelProfileButton(manager, "save"), FuelProfileButton(manager, "apply")]
        )
