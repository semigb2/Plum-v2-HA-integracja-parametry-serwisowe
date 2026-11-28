"""Five user editable fuel profile names."""

from .profile_entities import FuelProfileName


async def async_setup_entry(hass, entry, async_add_entities):
    manager = entry.runtime_data.profiles
    if manager is not None:
        async_add_entities([FuelProfileName(manager, i) for i in range(5)])
