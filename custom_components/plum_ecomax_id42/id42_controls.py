"""Expose existing named PyPlumIO parameters for ecoMAX 850P2-O only.

No new wire indices or service mappings. Unknown service indices are excluded.
"""

from __future__ import annotations
import asyncio
from dataclasses import dataclass
import logging
import math
from typing import Any

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import EntityCategory
from pyplumio.const import FrameType
from pyplumio.frames import Request
from pyplumio.parameters.ecomax import EcomaxNumber as PlumNumber, EcomaxServiceNumber
from .entity import EcomaxEntity, EcomaxEntityDescription
from .service_diagnostics import is_supported_product

_LOGGER = logging.getLogger(__name__)
VERIFIED_FIRMWARE = "3.12.65.P1"

# Names already defined by PyPlumIO's standard ECOMAX_P table, never service indices.
LABELS = {
    "airflow_power_100": ("Nadmuch przy 100% mocy", "Airflow at 100% power"),
    "airflow_power_50": ("Nadmuch przy 50% mocy", "Airflow at 50% power"),
    "airflow_power_30": ("Nadmuch przy 30% mocy", "Airflow at 30% power"),
    "boiler_power_100": ("Maksymalna moc palnika", "Maximum burner power"),
    "boiler_power_50": ("Pośrednia moc palnika", "Intermediate burner power"),
    "boiler_power_30": ("Minimalna moc palnika", "Minimum burner power"),
    "fuel_feeding_work_100": (
        "Czas podawania przy 100% mocy",
        "Feeding time at 100% power",
    ),
    "fuel_feeding_work_50": (
        "Czas podawania przy 50% mocy",
        "Feeding time at 50% power",
    ),
    "fuel_feeding_work_30": (
        "Czas podawania przy 30% mocy",
        "Feeding time at 30% power",
    ),
    "fuel_feeding_pause_100": (
        "Przerwa podawania przy 100% mocy",
        "Feeding pause at 100% power",
    ),
    "fuel_feeding_pause_50": (
        "Przerwa podawania przy 50% mocy",
        "Feeding pause at 50% power",
    ),
    "fuel_feeding_pause_30": (
        "Przerwa podawania przy 30% mocy",
        "Feeding pause at 30% power",
    ),
    "cycle_duration": ("Czas cyklu pracy", "Operating cycle duration"),
    "h2_hysteresis": ("Histereza H2", "H2 hysteresis"),
    "h1_hysteresis": ("Histereza H1", "H1 hysteresis"),
    "heating_hysteresis": ("Histereza kotła", "Boiler hysteresis"),
    "min_boiler_power": ("Dolna granica mocy kotła", "Boiler power lower limit"),
    "max_boiler_power": ("Górna granica mocy kotła", "Boiler power upper limit"),
    "min_fan_power": ("Minimalna moc wentylatora", "Minimum fan output"),
    "max_fan_power": ("Maksymalna moc wentylatora", "Maximum fan output"),
    "min_fan_boiler_power": (
        "Dolna granica nadmuchu kotła",
        "Boiler airflow lower limit",
    ),
    "max_fan_boiler_power": (
        "Górna granica nadmuchu kotła",
        "Boiler airflow upper limit",
    ),
    "fan_power_gain": ("Wzmocnienie nadmuchu", "Fan output gain"),
    "reduction_airflow_temp": (
        "Temperatura redukcji nadmuchu",
        "Airflow reduction temperature",
    ),
    "airflow_correction_100": ("Korekta nadmuchu 100%", "Airflow correction 100%"),
    "airflow_correction_50": ("Korekta nadmuchu 50%", "Airflow correction 50%"),
    "airflow_correction_30": ("Korekta nadmuchu 30%", "Airflow correction 30%"),
    "feeder_correction_100": ("Korekta podawania 100%", "Feeding correction 100%"),
    "feeder_correction_50": ("Korekta podawania 50%", "Feeding correction 50%"),
    "feeder_correction_30": ("Korekta podawania 30%", "Feeding correction 30%"),
    "kindling_airflow_power": ("Nadmuch rozpalania", "Ignition airflow"),
    "kindling_low_airflow_power": ("Mały nadmuch rozpalania", "Low ignition airflow"),
    "kindling_airflow_delay": (
        "Opóźnienie nadmuchu rozpalania",
        "Ignition airflow delay",
    ),
    "kindling_test_time": ("Czas testu rozpalania", "Ignition test duration"),
    "kindling_feeder_dose": ("Dawka paliwa rozpalania", "Ignition fuel dose"),
    "kindling_time": ("Czas rozpalania", "Ignition duration"),
    "warming_up_time": ("Czas rozgrzewania", "Warm-up duration"),
    "kindling_finish_exhaust_temp": (
        "Temperatura spalin kończąca rozpalanie",
        "Ignition finish exhaust temperature",
    ),
    "kindling_finish_threshold_temp": (
        "Temperatura progowa końca rozpalania",
        "Ignition finish threshold temperature",
    ),
    "kindling_fumes_delta_temp": (
        "Przyrost temperatury spalin rozpalania",
        "Ignition exhaust temperature delta",
    ),
    "kindling_delta_temp": (
        "Przyrost temperatury rozpalania",
        "Ignition temperature delta",
    ),
    "kindling_min_power_time": (
        "Czas minimalnej mocy rozpalania",
        "Ignition minimum power duration",
    ),
    "stabilization_time": ("Czas stabilizacji", "Stabilization duration"),
    "stabilization_airflow_power": ("Nadmuch stabilizacji", "Stabilization airflow"),
    "supervision_feeder_work": (
        "Czas podawania w nadzorze",
        "Supervision feeding duration",
    ),
    "supervision_feeder_dose": ("Dawka paliwa w nadzorze", "Supervision fuel dose"),
    "supervision_feeder_pause": (
        "Przerwa podawania w nadzorze",
        "Supervision feeding pause",
    ),
    "supervision_cycle_duration": ("Czas cyklu nadzoru", "Supervision cycle duration"),
    "supervision_airflow_power": ("Nadmuch nadzoru", "Supervision airflow"),
    "supervision_fan_pause": (
        "Przerwa wentylatora w nadzorze",
        "Supervision fan pause",
    ),
    "supervision_fan_work": ("Czas wentylatora w nadzorze", "Supervision fan duration"),
    "burning_off_max_time": (
        "Maksymalny czas wygaszania",
        "Maximum extinguishing duration",
    ),
    "burning_off_min_time": (
        "Minimalny czas wygaszania",
        "Minimum extinguishing duration",
    ),
    "burning_off_airflow_power": ("Nadmuch wygaszania", "Extinguishing airflow"),
    "start_burning_off": (
        "Próg rozpoczęcia wygaszania",
        "Extinguishing start threshold",
    ),
    "stop_burning_off": (
        "Próg zakończenia wygaszania",
        "Extinguishing finish threshold",
    ),
    "cleaning_airflow_power": ("Nadmuch czyszczenia", "Cleaning airflow"),
    "max_fuel_flow": (
        "Wydajność podajnika — maksymalny przepływ paliwa",
        "Maximum fuel feed rate",
    ),
    "fuel_detection_time": (
        "Czas wykrywania braku paliwa",
        "Fuel absence detection duration",
    ),
    "fuel_detection_exhaust_temp": (
        "Temperatura spalin wykrywania braku paliwa",
        "Fuel absence exhaust temperature",
    ),
}


def get_write_lock(connection: Any) -> asyncio.Lock:
    if not hasattr(connection, "_id42_write_lock"):
        connection._id42_write_lock = asyncio.Lock()
    return connection._id42_write_lock


def identity_valid(connection: Any) -> bool:
    product = connection.device.get_nowait("product", None)
    modules = connection.device.get_nowait("modules", None)
    return (
        is_supported_product(product)
        and getattr(modules, "module_a", None) == VERIFIED_FIRMWARE
    )


def supported_parameter(key: str, parameter: Any) -> bool:
    if (
        key not in (set(LABELS) | {"fuel_calorific_value"})
        or not isinstance(parameter, PlumNumber)
        or isinstance(parameter, EcomaxServiceNumber)
    ):
        return False
    if parameter.description.name != key or parameter.description.optimistic:
        return False
    if parameter.unit_of_measurement is None or parameter.description.step <= 0:
        return False
    low, high, value = parameter.min_value, parameter.max_value, parameter.value
    return (
        all(math.isfinite(x) for x in (low, high, value))
        and low < high
        and low <= value <= high
    )


@dataclass(frozen=True, kw_only=True)
class Id42NumberDescription(EcomaxEntityDescription, NumberEntityDescription):
    """Configuration control using a named standard parameter."""


class Id42Number(EcomaxEntity, NumberEntity):
    def __init__(self, connection: Any, key: str, parameter: PlumNumber):
        super().__init__(
            connection,
            Id42NumberDescription(
                key=key,
                translation_key=key,
                entity_category=EntityCategory.CONFIG,
                mode=NumberMode.BOX,
                native_step=parameter.description.step,
                native_unit_of_measurement=str(parameter.unit_of_measurement),
            ),
        )
        self.parameter = parameter
        self._write_lock = get_write_lock(connection)
        self._update_values(parameter)

    def _update_values(self, parameter: PlumNumber) -> None:
        self.parameter = parameter
        self._attr_native_value = parameter.value
        self._attr_native_min_value = parameter.min_value
        self._attr_native_max_value = parameter.max_value
        self._attr_native_step = parameter.description.step
        self._attr_native_unit_of_measurement = str(parameter.unit_of_measurement)
        self._attr_extra_state_attributes = {
            "mapping_source": "PyPlumIO standard parameter",
            "firmware_guard": VERIFIED_FIRMWARE,
        }

    @property
    def available(self) -> bool:
        return (
            super().available
            and identity_valid(self.connection)
            and supported_parameter(self.entity_description.key, self.parameter)
        )

    async def async_update(self, value: Any) -> None:
        if supported_parameter(self.entity_description.key, value):
            self._update_values(value)
            self._attr_available = True
        else:
            self._attr_available = False
        self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        if not self.available:
            raise HomeAssistantError("Parametr niedostępny")
        parameter = await async_set_named_value(
            self.connection, self.entity_description.key, value
        )
        self._update_values(parameter)
        self.async_write_ha_state()


async def _read_back_parameter(
    connection: Any, parameter: PlumNumber, timeout: float = 10
):
    """Accept only an actual new standard-table row, not the optimistic cache."""
    future = asyncio.get_running_loop().create_future()

    armed = False

    async def received(actual):
        if (
            armed
            and isinstance(actual, PlumNumber)
            and actual.description.name == parameter.description.name
            and not future.done()
        ):
            future.set_result(actual.values)

    # PyPlumIO 0.7.11 transforms the table event into bool after decoding.
    # Named parameter events carry the fresh decoded ParameterValues reliably.
    unsubscribe = connection.device.subscribe(parameter.description.name, received)
    try:
        request = await Request.create(
            FrameType.REQUEST_ECOMAX_PARAMETERS, recipient=connection.device.address
        )
        armed = True
        connection.device.queue_send(request)
        values = await asyncio.wait_for(future, timeout)
        parameter.update(values)
        return values
    finally:
        unsubscribe()
        if not future.done():
            future.cancel()


async def write_parameter_verified(connection: Any, key: str, value: float):
    """Send one write. If its result is unclear, perform one read-back only."""
    parameter = connection.device.get_nowait(key, None)
    if (
        not connection.connected.is_set()
        or not identity_valid(connection)
        or not supported_parameter(key, parameter)
    ):
        raise HomeAssistantError(
            "Parametr niedostępny albo zmieniła się identyfikacja sterownika"
        )
    try:
        if not math.isfinite(value):
            raise ValueError("Wartość musi być skończona")
        parameter.validate(value)
    except ValueError as error:
        raise HomeAssistantError(str(error)) from error
    expected_raw = parameter._pack_value(value)
    previous = parameter.values
    observed = None

    async def changed(actual):
        nonlocal observed
        if isinstance(actual, PlumNumber):
            observed = actual.values

    unsubscribe = connection.device.subscribe(key, changed)
    try:
        try:
            confirmed = await parameter.set(value, retries=0, timeout=2)
        except TimeoutError:
            confirmed = False
        if (
            confirmed
            and previous.value != expected_raw
            and parameter.values.value == expected_raw
        ):
            return parameter
        _LOGGER.info("ID42: verifying %s by explicit read-back; no write retry", key)
        try:
            actual = await _read_back_parameter(connection, parameter)
        except TimeoutError as error:
            # PyPlumIO mutates its cache before sending. Do not retain a phantom
            # target, which would make a later identical write silently skip TX.
            raise HomeAssistantError(
                f"Brak odczytu zwrotnego dla {key}. Nastawa mogła zostać przyjęta; "
                "zapis nie był ponawiany. Wyświetlany jest ostatni potwierdzony odczyt."
            ) from error
        if not identity_valid(connection) or not supported_parameter(key, parameter):
            raise HomeAssistantError(
                "Po zapisie zmieniła się identyfikacja lub zakres parametru"
            )
        if actual.value != expected_raw:
            raise HomeAssistantError(
                f"Sterownik odczytał {parameter.value} zamiast {value} dla {key}. "
                "Zapis nie został potwierdzony i nie był ponawiany."
            )
        _LOGGER.info("ID42: %s confirmed by read-back", key)
        return parameter
    except asyncio.CancelledError:
        parameter.update(observed if observed is not None else previous)
        raise
    except Exception:
        parameter.update(observed if observed is not None else previous)
        await connection.device.dispatch(key, parameter)
        raise
    finally:
        unsubscribe()


async def async_set_named_value(connection: Any, key: str, value: float):
    async with get_write_lock(connection):
        return await write_parameter_verified(connection, key, value)


def setup_controls(
    connection: Any, entry: Any, async_add_entities: Any, existing_keys: set[str]
) -> None:
    """Create only controls backed by actual typed parameters; never transmit here."""
    product = connection.device.get_nowait("product", None)
    if product is not None and not is_supported_product(product):
        return
    if product is None:

        async def after_identity(product: Any) -> None:
            if is_supported_product(product):
                setup_controls(connection, entry, async_add_entities, existing_keys)

        entry.async_on_unload(
            connection.device.subscribe_once("product", after_identity)
        )
        return
    created = set()

    def add(key: str, parameter: Any) -> None:
        if (
            key in created
            or not identity_valid(connection)
            or not supported_parameter(key, parameter)
        ):
            return
        created.add(key)
        async_add_entities([Id42Number(connection, key, parameter)])
        _LOGGER.info("ID42 control registered: %s (standard PyPlumIO parameter)", key)

    for key in LABELS.keys() - existing_keys:

        async def observed(parameter: Any, name: str = key) -> None:
            add(name, parameter)

        entry.async_on_unload(connection.device.subscribe(key, observed))
        add(key, connection.device.get_nowait(key, None))

    async def identified(_value: Any) -> None:
        for key in LABELS.keys() - existing_keys:
            add(key, connection.device.get_nowait(key, None))

    for event in ("product", "modules"):
        entry.async_on_unload(connection.device.subscribe(event, identified))
