import voluptuous as vol

from solax.inverters.x1_g4_series import _X1G4Base
from solax.units import Units
from solax.utils import div10, to_signed


class X1SmartG2(_X1G4Base):
    """X1-SMART-G2 (type 26) using the Gen4 local API data layout.

    The inherited AC, MPPT1/2, and energy indexes have been checked against
    this inverter's SolaX Cloud live data and daily inverter report. MPPT3
    voltage and power use the additional type-26 indexes. Cloud confirms an
    MPPT3 current value, but its local API index is not yet identified.
    """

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
            # Type 26 stores grid power as a signed 16-bit value at index 72.
            # Index 73 is not its high word; the sample response has 5384 W
            # at 72 and zero at 73 while exporting.
            "Exported Power": (72, Units.W, to_signed),
            "PV3 Voltage": (6, Units.V, div10),
            "PV3 Power": (15, Units.W),
            "Total PV Power": (((13, 14, 15), cls._sum_values), Units.W),
            "Run Mode": (10, Units.NONE, cls._decode_run_mode),
            "Rated Power": (22, Units.W),
            "Inverter Temperature": (24, Units.C),
            "Power Factor": (84, Units.PERCENT),
        }

    @classmethod
    def sensor_map(cls):
        sensors = super().sensor_map()
        # Home Assistant uses the index as the entity ID suffix. Reserve 100
        # for the derived total, outside the 0-99 data slots (PV1 owns 13).
        _, measurement = sensors["Total PV Power"]
        sensors["Total PV Power"] = (100, measurement)
        return sensors

    @classmethod
    def _decode_run_mode(cls, run_mode):
        return {
            0: "Wait",
            1: "Check",
            2: "Normal",
            3: "Fault",
            4: "Permanent Fault",
            5: "Update",
        }.get(run_mode)

    @staticmethod
    def _sum_values(*values):
        return sum(values)
