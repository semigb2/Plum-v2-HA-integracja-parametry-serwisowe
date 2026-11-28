import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from custom_components.plum_ecomax_id42.service_diagnostics import (
    EcomaxServiceTableSensor,
    async_setup_service_diagnostics,
    is_supported_product,
)
from homeassistant.helpers.entity import EntityCategory
from pyplumio.const import ProductType
from pyplumio.devices.ecomax import EcoMAX
from pyplumio.parameters import ParameterValues
from pyplumio.structures.network_info import NetworkInfo
from pyplumio.structures.product_info import ProductInfo
from pyplumio.structures.ecomax_service_parameters import ATTR_ECOMAX_SERVICE_PARAMETERS


def product(model="ecoMAX 850P2-O", id=42):
    return ProductInfo(
        type=ProductType.ECOMAX_P, id=id, model=model, uid="test", logo=0, image=0
    )


class ProductTests(TestCase):
    def test_exact_model_and_id_gate(self):
        self.assertTrue(is_supported_product(product()))
        for p in [
            None,
            product(id=41),
            product(model="ecoMAX 850P2-C"),
            product(model="ecoMAX 860P4-NM TOUCH"),
        ]:
            self.assertFalse(is_supported_product(p))
            c = SimpleNamespace(device=SimpleNamespace(get_nowait=lambda *a: p))
            self.assertEqual(async_setup_service_diagnostics(c), [])

    def test_translations(self):
        base = ROOT / "custom_components/plum_ecomax_id42"
        for name in ["strings.json", "translations/en.json", "translations/pl.json"]:
            data = json.loads((base / name).read_text())
            self.assertTrue(data["entity"]["sensor"]["service_parameter_table"]["name"])


class ServiceEventTests(IsolatedAsyncioTestCase):
    async def test_cached_and_new_raw_events_without_transmission(self):
        queue = asyncio.Queue()
        device = EcoMAX(queue, network_info=NetworkInfo())
        await device.dispatch("product", product())
        params = [(0, ParameterValues(35, 1, 250)), (19, ParameterValues(0, 0, 1))]
        await device.dispatch(ATTR_ECOMAX_SERVICE_PARAMETERS, params)
        connection = SimpleNamespace(
            device=device, connected=asyncio.Event(), uid="test"
        )
        connection.connected.set()
        sensor = async_setup_service_diagnostics(connection)[0]
        sensor.async_write_ha_state = Mock()
        self.assertEqual(
            sensor.entity_description.entity_category, EntityCategory.DIAGNOSTIC
        )
        await sensor.async_added_to_hass()
        self.assertEqual(sensor.native_value, 2)
        self.assertEqual(
            sensor.extra_state_attributes["parameters"][0]["raw_value"], 35
        )
        self.assertEqual(sensor.unique_id, "test-ecomax_service_parameters")
        self.assertTrue(sensor.available)
        changed = [(0, ParameterValues(36, 1, 250))]
        await device.dispatch(ATTR_ECOMAX_SERVICE_PARAMETERS, changed)
        self.assertEqual(sensor.native_value, 1)
        self.assertEqual(
            sensor.extra_state_attributes["parameters"][0]["raw_value"], 36
        )
        connection.connected.clear()
        self.assertFalse(sensor.available)
        self.assertTrue(queue.empty(), "Read-only sensor queued a frame")
        sensor.add_to_platform_abort()
        calls = sensor.async_write_ha_state.call_count
        await device.dispatch(ATTR_ECOMAX_SERVICE_PARAMETERS, params)
        self.assertEqual(sensor.async_write_ha_state.call_count, calls)
        device.cancel_tasks()
        await device.wait_until_done()


class LateIdentificationTests(IsolatedAsyncioTestCase):
    async def test_registers_when_product_arrives_after_platform_setup(self):
        device = EcoMAX(asyncio.Queue(), network_info=NetworkInfo())
        connection = SimpleNamespace(device=device)
        unload = []
        entry = SimpleNamespace(async_on_unload=unload.append)
        add = Mock()
        self.assertEqual(async_setup_service_diagnostics(connection, entry, add), [])
        add.assert_not_called()
        await device.dispatch("product", product())
        add.assert_called_once()
        self.assertIsInstance(add.call_args.args[0][0], EcomaxServiceTableSensor)
        await device.dispatch("product", product())
        add.assert_called_once()
        for callback in unload:
            callback()

    async def test_unload_removes_pending_registration(self):
        device = EcoMAX(asyncio.Queue(), network_info=NetworkInfo())
        unload = []
        add = Mock()
        async_setup_service_diagnostics(
            SimpleNamespace(device=device),
            SimpleNamespace(async_on_unload=unload.append),
            add,
        )
        for callback in unload:
            callback()
        await device.dispatch("product", product())
        add.assert_not_called()

    async def test_late_other_model_is_skipped(self):
        device = EcoMAX(asyncio.Queue(), network_info=NetworkInfo())
        add = Mock()
        async_setup_service_diagnostics(
            SimpleNamespace(device=device), SimpleNamespace(async_on_unload=Mock()), add
        )
        await device.dispatch("product", product(model="ecoMAX 850P2-C"))
        add.assert_not_called()
