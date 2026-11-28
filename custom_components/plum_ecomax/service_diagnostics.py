"""Read-only service table diagnostics for an unmapped ecoMAX 850P2-O."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.helpers.entity import EntityCategory
from pyplumio.structures.ecomax_service_parameters import ATTR_ECOMAX_SERVICE_PARAMETERS
from pyplumio.structures.product_info import ATTR_PRODUCT

from .entity import EcomaxEntity, EcomaxEntityDescription

_LOGGER = logging.getLogger(__name__)


def is_supported_product(product: Any) -> bool:
    """Require both identifiers; never borrow another controller's mapping."""
    return (
        getattr(product, "id", None) == 42
        and getattr(product, "model", None) == "ecoMAX 850P2-O"
    )


def table_attributes(parameters: Any) -> dict[str, Any]:
    """Export only parameter triples, with no inferred units or names."""
    return {
        "product_id": 42,
        "mapping_status": "unidentified",
        "parameters": [
            {
                "index": index,
                "parameter_type": "service",
                "raw_value": values.value,
                "minimum": values.min_value,
                "maximum": values.max_value,
            }
            for index, values in parameters
        ],
    }


@dataclass(frozen=True, kw_only=True)
class ServiceTableDescription(EcomaxEntityDescription, SensorEntityDescription):
    """Description compatible with the integration's subscription mechanism."""


class EcomaxServiceTableSensor(EcomaxEntity, SensorEntity):
    """Observe the existing connection; open no additional TCP connection."""

    def __init__(self, connection: Any) -> None:
        super().__init__(
            connection,
            ServiceTableDescription(
                key=ATTR_ECOMAX_SERVICE_PARAMETERS,
                translation_key="service_parameter_table",
                entity_category=EntityCategory.DIAGNOSTIC,
                icon="mdi:table-search",
            ),
        )

    async def async_update(self, value: Any) -> None:
        self._attr_native_value = len(value)
        self._attr_extra_state_attributes = table_attributes(value)
        self.async_write_ha_state()


def async_setup_service_diagnostics(
    connection: Any,
    entry: Any = None,
    async_add_entities: Any = None,
) -> list[EcomaxServiceTableSensor]:
    """Register now or wait for identification arriving after platform setup."""
    product = connection.device.get_nowait(ATTR_PRODUCT, None)
    if product is not None:
        if is_supported_product(product):
            _LOGGER.info("ID42 diagnostics: registering service parameter table")
            return [EcomaxServiceTableSensor(connection)]
        _LOGGER.debug(
            "ID42 diagnostics: skipped model %s ID %s",
            getattr(product, "model", None),
            getattr(product, "id", None),
        )
        return []

    if entry is not None and async_add_entities is not None:

        async def identified(product: Any) -> None:
            if is_supported_product(product):
                _LOGGER.info("ID42 diagnostics: registering table after identification")
                async_add_entities([EcomaxServiceTableSensor(connection)])

        entry.async_on_unload(
            connection.device.subscribe_once(ATTR_PRODUCT, identified)
        )
        _LOGGER.info("ID42 diagnostics: waiting for controller identification")
    return []
