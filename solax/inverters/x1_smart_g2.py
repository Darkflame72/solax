import voluptuous as vol

from solax.inverters.x1_g4_series import X1G4Series
from solax.units import Units
from solax.utils import div10


class X1SmartG2(X1G4Series):
    """X1-SMART-G2 (type 26) using the Gen4 local API data layout."""

    _schema = vol.Schema(
        {
            vol.Required("type", "type"): vol.All(int, 26),
            vol.Required("sn"): str,
            vol.Required("ver"): str,
            vol.Required("data"): vol.Schema(
                vol.All([vol.Coerce(float)], vol.Length(min=100, max=100))
            ),
            vol.Required("information"): vol.Schema(
                vol.All(vol.Length(min=10, max=10))
            ),
        },
        extra=vol.REMOVE_EXTRA,
    )

    @classmethod
    def response_decoder(cls):
        return {
            **super().response_decoder(),
            "PV3 Voltage": (6, Units.V, div10),
            "PV3 Power": (15, Units.W),
        }
