import asyncio
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock, patch
import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)
from custom_components.plum_ecomax_id42.id42_controls import (
    LABELS,
    Id42Number,
    setup_controls,
    supported_parameter,
)
from homeassistant.exceptions import HomeAssistantError
from pyplumio.const import ProductType, FrameType
from pyplumio.devices.ecomax import EcoMAX
from pyplumio.parameters import ParameterValues
from pyplumio.parameters.ecomax import (
    EcomaxNumber,
    EcomaxServiceNumber,
    PARAMETER_TYPES,
)
from pyplumio.structures.product_info import ProductInfo
from pyplumio.structures.sensor_data import ConnectedModules
from pyplumio.structures.network_info import NetworkInfo


def setup():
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
    parameter = EcomaxNumber(
        device,
        PARAMETER_TYPES[ProductType.ECOMAX_P][0],
        values=ParameterValues(80, 25, 100),
        index=0,
    )
    device._data["airflow_power_100"] = parameter
    connection = SimpleNamespace(device=device, connected=asyncio.Event(), uid="test")
    connection.connected.set()
    return connection, parameter


def test_all_labels_are_existing_standard_numeric_definitions():
    descriptions = {d.name: d for d in PARAMETER_TYPES[ProductType.ECOMAX_P]}
    for key in LABELS:
        assert key in descriptions
        assert descriptions[key].unit_of_measurement is not None
    assert "feeder_calibration" not in LABELS
    assert "ecomax_control" not in LABELS


@pytest.mark.asyncio
async def test_controls_only_for_present_typed_parameters_and_no_transmission():
    connection, parameter = setup()
    unload = []
    add = Mock()
    setup_controls(
        connection, SimpleNamespace(async_on_unload=unload.append), add, set()
    )
    add.assert_called_once()
    assert add.call_args.args[0][0].entity_description.key == "airflow_power_100"
    assert connection.device._write_queue.empty()
    await connection.device.dispatch("airflow_power_100", parameter)
    add.assert_called_once()
    for callback in unload:
        callback()


@pytest.mark.asyncio
async def test_standard_write_validates_and_uses_library_confirmation():
    connection, parameter = setup()
    sensor = Id42Number(connection, "airflow_power_100", parameter)
    sensor._attr_available = True
    sensor.async_write_ha_state = Mock()
    sent = []

    def acknowledge(request):
        sent.append(request)
        parameter.update(ParameterValues(81, 25, 100))

    with patch.object(EcoMAX, "queue_send", side_effect=acknowledge):
        await sensor.async_set_native_value(81)
    assert len(sent) == 1
    assert sent[0].frame_type == FrameType.REQUEST_SET_ECOMAX_PARAMETER
    assert sensor.native_value == 81
    with patch.object(EcoMAX, "queue_send") as send:
        with pytest.raises(HomeAssistantError):
            await sensor.async_set_native_value(101)
        send.assert_not_called()


@pytest.mark.asyncio
async def test_unknown_service_parameters_wrong_firmware_and_other_model_blocked():
    connection, parameter = setup()
    service = EcomaxServiceNumber(
        connection.device, parameter.description, values=parameter.values, index=0
    )
    assert not supported_parameter("airflow_power_100", service)
    sensor = Id42Number(connection, "airflow_power_100", parameter)
    sensor._attr_available = True
    connection.device._data["modules"] = ConnectedModules(module_a="different")
    with patch.object(EcoMAX, "queue_send") as send:
        with pytest.raises(HomeAssistantError):
            await sensor.async_set_native_value(81)
        send.assert_not_called()
    add = Mock()
    setup_controls(connection, SimpleNamespace(async_on_unload=Mock()), add, set())
    add.assert_not_called()
    connection.device._data["product"] = SimpleNamespace(id=41, model="ecoMAX 850P2-C")
    setup_controls(connection, SimpleNamespace(async_on_unload=Mock()), add, set())
    add.assert_not_called()


@pytest.mark.asyncio
async def test_timeout_does_not_report_success_or_retry():
    connection, parameter = setup()
    entity = Id42Number(connection, "airflow_power_100", parameter)
    entity._attr_available = True
    entity.async_write_ha_state = Mock()
    with patch.object(EcomaxNumber, "set", new=AsyncMock(return_value=False)) as setter:
        with pytest.raises(HomeAssistantError):
            await entity.async_set_native_value(81)
        setter.assert_awaited_once_with(81, retries=0, timeout=8)
    entity.async_write_ha_state.assert_not_called()


@pytest.mark.asyncio
async def test_late_identity_and_parameters_register_once_and_unsubscribe():
    connection, parameter = setup()
    product = connection.device._data.pop("product")
    unload = []
    add = Mock()
    setup_controls(
        connection, SimpleNamespace(async_on_unload=unload.append), add, set()
    )
    add.assert_not_called()
    await connection.device.dispatch("product", product)
    add.assert_called_once()
    for callback in unload:
        callback()
    await connection.device.dispatch("airflow_power_100", parameter)
    add.assert_called_once()
    assert connection.device._write_queue.empty()


@pytest.mark.asyncio
async def test_nonfinite_values_and_disconnection_never_write():
    connection, parameter = setup()
    entity = Id42Number(connection, "airflow_power_100", parameter)
    entity._attr_available = True
    with patch.object(EcomaxNumber, "set", new=AsyncMock()) as setter:
        for value in [float("nan"), float("inf")]:
            with pytest.raises(HomeAssistantError):
                await entity.async_set_native_value(value)
        connection.connected.clear()
        with pytest.raises(HomeAssistantError):
            await entity.async_set_native_value(81)
        setter.assert_not_awaited()
