"""Native HA controls for the five fuel profiles."""

from copy import deepcopy
from homeassistant.components.button import ButtonEntity
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.components.text import TextEntity, TextMode
from homeassistant.helpers.entity import Entity, EntityCategory, DeviceInfo

from .const import DOMAIN


class ProfileEntity(Entity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager, key, translation_key):
        self.manager = manager
        self._attr_unique_id = f"{manager.connection.uid}-fuel-profile-{key}"
        self._attr_translation_key = translation_key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, manager.connection.uid)}
        )

    async def async_added_to_hass(self):
        self.async_on_remove(
            self.manager.subscribe(self.async_schedule_update_ha_state)
        )

        async def connection_changed(_value):
            self.async_write_ha_state()

        self.async_on_remove(
            self.manager.connection.device.subscribe("connected", connection_changed)
        )
        self.async_on_remove(
            self.manager.connection.device.subscribe("modules", connection_changed)
        )
        self.async_on_remove(
            self.manager.connection.device.subscribe("product", connection_changed)
        )


class FuelProfileSelect(ProfileEntity, SelectEntity):
    _attr_icon = "mdi:format-list-bulleted"

    def __init__(self, manager):
        super().__init__(manager, "selected", "fuel_profile")

    @property
    def options(self):
        return [f"{i + 1}. {slot['name']}" for i, slot in enumerate(self.manager.slots)]

    @property
    def current_option(self):
        return self.options[self.manager.selected]

    async def async_select_option(self, option):
        await self.manager.select(self.options.index(option))


class FuelProfileName(ProfileEntity, TextEntity):
    _attr_native_min = 1
    _attr_native_max = 64
    _attr_mode = TextMode.TEXT
    _attr_icon = "mdi:rename-box"

    def __init__(self, manager, slot):
        super().__init__(manager, f"name-{slot + 1}", "fuel_profile_name")
        self.slot = slot
        self._attr_translation_placeholders = {"number": str(slot + 1)}

    @property
    def native_value(self):
        return self.manager.slots[self.slot]["name"]

    async def async_set_value(self, value):
        await self.manager.rename(self.slot, value)


class FuelProfileButton(ProfileEntity, ButtonEntity):
    def __init__(self, manager, operation):
        super().__init__(manager, operation, f"{operation}_fuel_profile")
        self.operation = operation
        self._attr_icon = "mdi:content-save" if operation == "save" else "mdi:download"

    @property
    def available(self):
        try:
            self.manager.identity()
        except Exception:
            return False
        return not self.manager.lock.locked()

    async def async_press(self):
        if self.operation == "save":
            await self.manager.save_selected()
        else:
            await self.manager.apply_selected()


class FuelProfileStatus(ProfileEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [
        "empty",
        "ready",
        "saving",
        "saved",
        "applying",
        "applied",
        "save_failed",
        "apply_failed",
        "partial",
    ]
    _attr_icon = "mdi:clipboard-list"

    def __init__(self, manager):
        super().__init__(manager, "status", "fuel_profile_status")

    @property
    def native_value(self):
        return self.manager.status

    @property
    def extra_state_attributes(self):
        return {
            "selected_slot": self.manager.selected + 1,
            "selected_name": self.manager.slots[self.manager.selected]["name"],
            "saved_parameter_count": len(
                self.manager.slots[self.manager.selected]["values"]
            ),
            "saved_parameters": deepcopy(
                self.manager.slots[self.manager.selected]["values"]
            ),
            "profiles": [
                {
                    "slot": i + 1,
                    "name": s["name"],
                    "saved_at": s["saved_at"],
                    "parameter_count": len(s["values"]),
                }
                for i, s in enumerate(self.manager.slots)
            ],
            "last_applied": self.manager.last_applied,
            **self.manager.progress,
        }
