import asyncio
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
import sys

import pytest

CANONICAL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CANONICAL))
import custom_components

custom_components.__path__.append(str(CANONICAL / "custom_components"))
from custom_components.plum_ecomax_id42.fuel_profiles import FuelProfiles
from custom_components.plum_ecomax_id42.profile_entities import (
    FuelProfileSelect,
    FuelProfileName,
)
from homeassistant.exceptions import HomeAssistantError
from pyplumio.const import ProductType, FrameType
from pyplumio.devices.ecomax import EcoMAX
from pyplumio.parameters import ParameterValues
from pyplumio.parameters.ecomax import EcomaxNumber, PARAMETER_TYPES
from pyplumio.structures.network_info import NetworkInfo
from pyplumio.structures.product_info import ProductInfo
from pyplumio.structures.sensor_data import ConnectedModules


class MemoryStore:
    data = None

    async def async_load(self):
        return deepcopy(self.data)

    async def async_save(self, data):
        self.data = deepcopy(data)


def manager():
    device = EcoMAX(asyncio.Queue(), NetworkInfo())
    device._data["product"] = ProductInfo(
        type=ProductType.ECOMAX_P,
        id=42,
        model="ecoMAX 850P2-O",
        uid="test",
        logo=0,
        image=0,
    )
    device._data["modules"] = ConnectedModules(module_a="3.12.65.P1")
    for key, raw, low, high in [
        ("airflow_power_100", 80, 25, 100),
        ("boiler_power_100", 30, 1, 35),
        ("fuel_calorific_value", 50, 10, 80),
    ]:
        index, desc = next(
            (i, d)
            for i, d in enumerate(PARAMETER_TYPES[ProductType.ECOMAX_P])
            if d.name == key
        )
        device._data[key] = EcomaxNumber(
            device, desc, values=ParameterValues(raw, low, high), index=index
        )
    connection = SimpleNamespace(uid="test", device=device, connected=asyncio.Event())
    connection.connected.set()
    obj = FuelProfiles(connection, MemoryStore())
    obj.refresh = AsyncMock()
    return obj


def change_current(obj):
    for key, value in [
        ("airflow_power_100", 75),
        ("boiler_power_100", 25),
        ("fuel_calorific_value", 40),
    ]:
        param = obj.connection.device.get_nowait(key)
        param.update(
            ParameterValues(value, param.values.min_value, param.values.max_value)
        )


@pytest.mark.asyncio
async def test_five_names_save_and_restart_are_local_only():
    obj = manager()
    assert len(obj.slots) == 5 and all(not s["values"] for s in obj.slots)
    with patch.object(EcomaxNumber, "set", new=AsyncMock()) as setter:
        for i, name in enumerate(
            ["Pelet A1", "Pelet A2", "Owies", "Pestki", "Mieszanka"]
        ):
            await obj.rename(i, name)
        await obj.select(2)
        await obj.save_selected()
        setter.assert_not_awaited()
    assert len(obj.slots[2]["values"]) == 3
    assert obj.slots[2]["values"]["fuel_calorific_value"]["value"] == 5.0
    assert obj.slots[2]["values"]["fuel_calorific_value"]["step"] == 0.1
    restored = FuelProfiles(obj.connection, obj.store)
    await restored.load()
    assert restored.selected == 2 and restored.slots == obj.slots
    with pytest.raises(HomeAssistantError):
        await obj.select(5)
    with pytest.raises(HomeAssistantError):
        await obj.rename(0, "  ")
    assert obj.connection.device._write_queue.empty()


@pytest.mark.asyncio
async def test_apply_validates_all_before_any_write():
    obj = manager()
    await obj.save_selected()
    change_current(obj)
    obj.slots[0]["values"]["fuel_calorific_value"]["value"] = 500
    with patch.object(EcomaxNumber, "set", new=AsyncMock()) as setter:
        with pytest.raises(HomeAssistantError):
            await obj.apply_selected()
        setter.assert_not_awaited()
    assert obj.status == "apply_failed"


@pytest.mark.asyncio
async def test_changed_metadata_blocks_whole_profile():
    obj = manager()
    await obj.save_selected()
    change_current(obj)
    obj.slots[0]["values"]["fuel_calorific_value"]["unit"] = "wrong"
    with patch.object(EcomaxNumber, "set", new=AsyncMock()) as setter:
        with pytest.raises(HomeAssistantError):
            await obj.apply_selected()
        setter.assert_not_awaited()


@pytest.mark.asyncio
async def test_apply_confirms_in_order_skips_equal_and_stops_on_failure():
    obj = manager()
    await obj.save_selected()
    change_current(obj)
    calls = []

    async def confirmed(param, value, retries=0, timeout=8):
        calls.append(param.description.name)
        if len(calls) == 2:
            return False
        param.update(
            ParameterValues(
                param._pack_value(value), param.values.min_value, param.values.max_value
            )
        )
        return True

    with patch.object(EcomaxNumber, "set", new=confirmed):
        with pytest.raises(HomeAssistantError):
            await obj.apply_selected()
    assert len(calls) == 2 and obj.progress["completed"] == 1
    assert obj.status == "partial" and obj.last_applied is None
    assert obj.connection.device.get_nowait("fuel_calorific_value").value == 4.0


@pytest.mark.asyncio
async def test_success_and_no_automatic_apply_on_restore():
    obj = manager()
    await obj.save_selected()
    change_current(obj)
    calls = []

    async def confirmed(param, value, retries=0, timeout=8):
        calls.append(param.description.name)
        param.update(
            ParameterValues(
                param._pack_value(value), param.values.min_value, param.values.max_value
            )
        )
        return True

    with patch.object(EcomaxNumber, "set", new=confirmed):
        await obj.apply_selected()
        assert len(calls) == 3 and obj.status == "applied"
        await obj.apply_selected()
        assert len(calls) == 3  # Equal values are never sent again.
        restored = FuelProfiles(obj.connection, obj.store)
        await restored.load()
        assert len(calls) == 3 and restored.last_applied["slot"] == 0


@pytest.mark.asyncio
async def test_empty_profile_and_other_controller_cannot_write():
    obj = manager()
    with patch.object(EcomaxNumber, "set", new=AsyncMock()) as setter:
        with pytest.raises(HomeAssistantError):
            await obj.apply_selected()
        await obj.save_selected()
        p = obj.connection.device.get_nowait("product")
        obj.connection.device._data["product"] = ProductInfo(
            type=p.type, id=p.id, model=p.model, uid="other", logo=0, image=0
        )
        with pytest.raises(HomeAssistantError):
            await obj.apply_selected()
        setter.assert_not_awaited()


@pytest.mark.asyncio
async def test_native_select_names_and_buttons_do_not_apply_on_selection():
    obj = manager()
    select = FuelProfileSelect(obj)
    name = FuelProfileName(obj, 1)
    await name.async_set_value("Owies")
    assert select.options[1] == "2. Owies"
    await select.async_select_option("2. Owies")
    assert select.current_option == "2. Owies"
    obj.refresh.assert_not_awaited()
    assert obj.connection.device._write_queue.empty()


@pytest.mark.asyncio
async def test_refresh_uses_only_standard_parameter_read():
    obj = manager()
    requested = []

    async def fresh():
        await obj.connection.device.dispatch("ecomax_parameters", [])

    def queue(request):
        requested.append(request)
        obj.connection.device.create_task(fresh())

    with patch.object(EcoMAX, "queue_send", side_effect=queue):
        await FuelProfiles.refresh(obj)
    assert (
        len(requested) == 1
        and requested[0].frame_type == FrameType.REQUEST_ECOMAX_PARAMETERS
    )


@pytest.mark.asyncio
async def test_failed_storage_does_not_overwrite_existing_snapshot():
    obj = manager()
    await obj.save_selected()
    previous = deepcopy(obj.slots)
    change_current(obj)
    with patch.object(
        obj.store, "async_save", new=AsyncMock(side_effect=OSError("disk"))
    ):
        with pytest.raises(HomeAssistantError):
            await obj.save_selected()
        assert obj.slots == previous
        with pytest.raises(OSError):
            await obj.rename(0, "Other name")
        assert obj.slots == previous


@pytest.mark.asyncio
async def test_no_writes_when_fresh_read_fails():
    obj = manager()
    await obj.save_selected()
    change_current(obj)
    obj.refresh = AsyncMock(side_effect=TimeoutError())
    with patch.object(EcomaxNumber, "set", new=AsyncMock()) as setter:
        with pytest.raises(HomeAssistantError):
            await obj.apply_selected()
        setter.assert_not_awaited()


@pytest.mark.asyncio
async def test_profile_and_manual_control_use_same_write_lock():
    from custom_components.plum_ecomax_id42.id42_controls import Id42Number
    from unittest.mock import Mock

    obj = manager()
    await obj.save_selected()
    change_current(obj)
    started = asyncio.Event()
    release = asyncio.Event()
    calls = []

    async def confirmed(param, value, retries=0, timeout=8):
        calls.append((param.description.name, value))
        if len(calls) == 1:
            started.set()
            await release.wait()
        param.update(
            ParameterValues(
                param._pack_value(value), param.values.min_value, param.values.max_value
            )
        )
        return True

    entity = Id42Number(
        obj.connection,
        "airflow_power_100",
        obj.connection.device.get_nowait("airflow_power_100"),
    )
    entity._attr_available = True
    entity.async_write_ha_state = Mock()
    with patch.object(EcomaxNumber, "set", new=confirmed):
        apply = asyncio.create_task(obj.apply_selected())
        await asyncio.wait_for(started.wait(), 1)
        manual = asyncio.create_task(entity.async_set_native_value(77))
        await asyncio.sleep(0)
        assert len(calls) == 1
        release.set()
        await asyncio.gather(apply, manual)
    assert len(calls) == 4 and calls[-1] == ("airflow_power_100", 77)


@pytest.mark.asyncio
async def test_native_platforms_create_five_names_and_two_buttons():
    from custom_components.plum_ecomax_id42 import button, text

    obj = manager()
    entry = SimpleNamespace(runtime_data=SimpleNamespace(profiles=obj))
    names = []
    buttons = []
    await text.async_setup_entry(None, entry, names.extend)
    await button.async_setup_entry(None, entry, buttons.extend)
    assert len(names) == 5 and len(buttons) == 2
    assert len({e.unique_id for e in names + buttons}) == 7
