"""Five user-named, persistent fuel setting snapshots; no factory fuel recipes."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import math
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from pyplumio.const import FrameType
from pyplumio.frames import Request

from .const import DOMAIN
from .id42_controls import LABELS, identity_valid, supported_parameter, get_write_lock

PROFILE_KEYS = frozenset(LABELS) | {"fuel_calorific_value"}
PROFILE_COUNT = 5


def metadata(parameter: Any) -> dict[str, Any]:
    return {
        "unit": str(parameter.unit_of_measurement),
        "step": parameter.description.step,
        "minimum": parameter.min_value,
        "maximum": parameter.max_value,
    }


class FuelProfiles:
    def __init__(self, connection: Any, store: Any):
        self.connection = connection
        self.store = store
        self.selected = 0
        self.slots = [
            {"name": f"Profil {i + 1}", "values": {}, "saved_at": None}
            for i in range(PROFILE_COUNT)
        ]
        self.last_applied = None
        self.status = "empty"
        self.progress = {"completed": 0, "total": 0}
        self.listeners = set()
        self.lock = asyncio.Lock()

    async def load(self) -> None:
        data = await self.store.async_load()
        if data is None:
            return
        if not isinstance(data, dict) or data.get("uid") != self.connection.uid:
            raise HomeAssistantError(
                "Profile należą do innego sterownika lub plik jest niepoprawny"
            )
        slots = data.get("slots")
        if not isinstance(slots, list) or len(slots) != PROFILE_COUNT:
            raise HomeAssistantError("Plik musi zawierać dokładnie pięć profili")
        for slot in slots:
            if (
                not isinstance(slot, dict)
                or not isinstance(slot.get("name"), str)
                or not 1 <= len(slot["name"]) <= 64
                or not isinstance(slot.get("values"), dict)
                or not set(slot["values"]) <= PROFILE_KEYS
            ):
                raise HomeAssistantError("Niepoprawny profil paliwa")
        self.slots = deepcopy(slots)
        self.selected = data.get("selected", 0)
        if type(self.selected) is not int or not 0 <= self.selected < PROFILE_COUNT:
            self.selected = 0
        self.last_applied = data.get("last_applied")
        self.status = "ready" if any(s["values"] for s in slots) else "empty"

    async def persist(self) -> None:
        await self.store.async_save(
            {
                "uid": self.connection.uid,
                "slots": deepcopy(self.slots),
                "selected": self.selected,
                "last_applied": self.last_applied,
            }
        )

    def subscribe(self, listener):
        self.listeners.add(listener)
        return lambda: self.listeners.discard(listener)

    def notify(self):
        for listener in tuple(self.listeners):
            listener()

    def identity(self):
        if (
            not identity_valid(self.connection)
            or not self.connection.connected.is_set()
            or self.connection.device.get_nowait("product").uid != self.connection.uid
        ):
            raise HomeAssistantError(
                "Brak połączenia albo niezgodny model/firmware kotła"
            )

    async def refresh(self):
        """Wait for a new standard parameter table, never accept just cached data."""
        self.identity()
        future = asyncio.get_running_loop().create_future()

        async def received(_value):
            if not future.done():
                future.set_result(None)

        unsubscribe = self.connection.device.subscribe("ecomax_parameters", received)
        try:
            self.connection.device.queue_send(
                await Request.create(
                    FrameType.REQUEST_ECOMAX_PARAMETERS,
                    recipient=self.connection.device.address,
                )
            )
            await asyncio.wait_for(future, 12)
        finally:
            unsubscribe()
            if not future.done():
                future.cancel()

    async def rename(self, slot: int, name: str):
        if type(slot) is not int or not 0 <= slot < PROFILE_COUNT:
            raise HomeAssistantError("Niepoprawny numer profilu")
        name = name.strip()
        if not name or len(name) > 64:
            raise HomeAssistantError("Nazwa musi mieć od 1 do 64 znaków")
        async with self.lock:
            previous = self.slots[slot]["name"]
            self.slots[slot]["name"] = name
            try:
                await self.persist()
            except BaseException:
                self.slots[slot]["name"] = previous
                raise
            self.notify()

    async def select(self, slot: int):
        if type(slot) is not int or not 0 <= slot < PROFILE_COUNT:
            raise HomeAssistantError("Niepoprawny numer profilu")
        async with self.lock:
            previous = self.selected
            self.selected = slot
            try:
                await self.persist()
            except BaseException:
                self.selected = previous
                raise
            self.status = "ready" if self.slots[slot]["values"] else "empty"
            self.progress = {"completed": 0, "total": 0}
            self.notify()

    async def save_selected(self):
        """Only read settings; overwrite the chosen local snapshot."""
        async with self.lock, get_write_lock(self.connection):
            try:
                self.progress = {"completed": 0, "total": 0}
                self.status = "saving"
                self.notify()
                await self.refresh()
                self.identity()
                values = {}
                for key in sorted(PROFILE_KEYS):
                    parameter = self.connection.device.get_nowait(key, None)
                    if supported_parameter(key, parameter):
                        values[key] = {"value": parameter.value, **metadata(parameter)}
                if not values:
                    raise HomeAssistantError(
                        "Sterownik nie udostępnił rozpoznanych nastaw do zapisania"
                    )
                slot = self.selected
                previous = deepcopy(self.slots[slot])
                self.slots[slot].update(
                    values=values, saved_at=datetime.now(timezone.utc).isoformat()
                )
                try:
                    await self.persist()
                except BaseException:
                    self.slots[slot] = previous
                    raise
                self.status = "saved"
            except Exception as error:
                self.status = "save_failed"
                self.notify()
                if isinstance(error, HomeAssistantError):
                    raise
                raise HomeAssistantError(
                    f"Nie zapisano profilu: {type(error).__name__}"
                ) from error
            self.notify()

    def plan(self, slot):
        values = self.slots[slot]["values"]
        if not values:
            raise HomeAssistantError(
                "Profil jest pusty — najpierw zapisz bieżące nastawy"
            )
        plan = []
        for key, saved in sorted(values.items()):
            parameter = self.connection.device.get_nowait(key, None)
            if key not in PROFILE_KEYS or not supported_parameter(key, parameter):
                raise HomeAssistantError(
                    f"Parametr niedostępny: {key}. Nie zmieniono nastaw."
                )
            if not isinstance(saved, dict) or any(
                saved.get(k) != v for k, v in metadata(parameter).items()
            ):
                raise HomeAssistantError(
                    f"Zmieniony zakres, jednostka lub krok: {key}. Zapisz profil ponownie."
                )
            value = saved.get("value")
            if type(value) not in (int, float) or not math.isfinite(value):
                raise HomeAssistantError(f"Niepoprawna wartość profilu: {key}")
            try:
                parameter.validate(value)
            except ValueError as error:
                raise HomeAssistantError(
                    f"Niepoprawna nastawa profilu: {key}: {error}"
                ) from error
            if parameter.value != value:
                plan.append((key, value))
        return plan

    async def apply_selected(self):
        """Validate all fields first; sequential confirmed writes, stop on first failure."""
        async with self.lock, get_write_lock(self.connection):
            slot = self.selected
            completed = 0
            current_key = None
            self.notify()
            self.progress = {"completed": 0, "total": 0}
            try:
                await self.refresh()
                self.identity()
                plan = self.plan(slot)
                self.progress["total"] = len(plan)
                self.status = "applying"
                self.notify()
                for key, value in plan:
                    self.identity()
                    current_key = key
                    # Revalidate the entire snapshot to catch metadata changes mid-apply.
                    self.plan(slot)
                    parameter = self.connection.device.get_nowait(key, None)
                    if parameter.value == value:
                        continue
                    if not await parameter.set(value, retries=0, timeout=8):
                        raise HomeAssistantError(f"Brak potwierdzenia nastawy: {key}")
                    completed += 1
                    self.progress["completed"] = completed
                    self.notify()
                self.last_applied = {
                    "slot": slot,
                    "name": self.slots[slot]["name"],
                    "at": datetime.now(timezone.utc).isoformat(),
                }
                self.status = "applied"
                await self.persist()
            except BaseException as error:
                self.status = (
                    "partial"
                    if completed or current_key is not None
                    else "apply_failed"
                )
                self.progress["failed_parameter"] = current_key
                self.notify()
                if isinstance(error, asyncio.CancelledError):
                    raise
                raise HomeAssistantError(
                    f"Przerwano profil: potwierdzono {completed} zmian. "
                    "Pozostałe pominięto; ostatnia próba mogła zostać przyjęta. "
                    f"{error}"
                ) from error
            self.notify()


async def async_setup_profiles(hass, entry):
    manager = FuelProfiles(
        entry.runtime_data.connection,
        Store(hass, 1, f"{DOMAIN}.fuel_profiles.{entry.entry_id}"),
    )
    await manager.load()
    return manager
