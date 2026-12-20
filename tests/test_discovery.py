import asyncio

import pytest

import solax
from solax import InverterResponse
from solax.discovery import REGISTRY, DiscoveryError
from solax.inverter import InverterError
from solax.inverters import X1Boost, X1G4Series, X1SmartG2


class DelayedX1Boost(X1Boost):
    async def get_data(self) -> InverterResponse:
        await asyncio.sleep(10)
        return await super().get_data()


class DelayedFailedX1Boost(X1Boost):
    async def make_request(self) -> InverterResponse:
        await asyncio.sleep(5)
        raise InverterError


@pytest.mark.parametrize(
    ("grid_power", "following_register", "expected"),
    [
        (46205, 0, -19331),
        (0, 6811, 0),
        # 0xFFFF (-1 W) is the no-export/import-only marker.
        (0xFFFF, 0x1234, -1),
        (3500, 0xFFFF, 3500),
    ],
)
def test_smart_g2_exported_power_register(
    low_word, high_word, expected
):
    inverter = X1SmartG2.build_all_variants("localhost", 80)[0]
    data = [0] * 100
    data[72] = grid_power
    data[73] = following_register
    decoded = inverter.response_parser.map_response(data)
    assert decoded["Exported Power"] == expected


def test_smart_g2_exported_power_matches_captured_response():
    from tests.samples.responses import X1_SMART_G2_RESPONSE

    inverter = X1SmartG2.build_all_variants("localhost", 80)[0]
    decoded = inverter.response_parser.map_response(X1_SMART_G2_RESPONSE["Data"])
    assert decoded["Exported Power"] == 5384


def test_smart_g2_sensor_ids():
    sensors = X1SmartG2.sensor_map()
    assert sensors["PV1 Power"][0] == 13
    assert sensors["Total PV Power"][0] == 100
    assert len({idx for idx, _ in sensors.values()}) == len(sensors)


@pytest.mark.parametrize("model", [X1G4Series, X1SmartG2])
def test_unique_gen4_model_match(model):
    """Home Assistant saves the first registered isinstance match."""
    inverter = model.build_all_variants("localhost", 80)[0]
    assert {cls for cls in REGISTRY if isinstance(inverter, cls)} == {model}


@pytest.mark.asyncio
async def test_discovery(inverters_fixture):
    conn, inverter_class, _ = inverters_fixture
    inverters = await solax.discover(*conn, return_when=asyncio.ALL_COMPLETED)
    assert inverter_class in {type(inverter) for inverter in inverters}

    for inverter in inverters:
        if isinstance(inverter, inverter_class):
            data = await inverter.get_data()
            assert "X" * 7 in (data.inverter_serial_number or "X" * 7)
            assert data.serial_number == data.dongle_serial_number


@pytest.mark.asyncio
async def test_real_time_api(inverters_fixture):
    conn, inverter_class, _ = inverters_fixture

    if inverter_class is not X1Boost:
        pytest.skip()

    rt_api = await solax.real_time_api(*conn)
    assert rt_api.inverter.__class__ is inverter_class


@pytest.mark.asyncio
async def test_discovery_cancelled_error_while_staggering(
    inverters_fixture,
):
    conn, inverter_class, _ = inverters_fixture

    if inverter_class is not X1Boost:
        pytest.skip()

    task = asyncio.create_task(
        solax.discover(*conn, return_when=asyncio.FIRST_EXCEPTION)
    )
    await asyncio.sleep(1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_discovery_cancelled_error_after_staggering(
    inverters_fixture,
):
    conn, inverter_class, _ = inverters_fixture

    if inverter_class is not X1Boost:
        pytest.skip()

    inverters = set(REGISTRY)
    inverters.add(DelayedX1Boost)

    task = asyncio.create_task(
        solax.discover(*conn, inverters=inverters, return_when=asyncio.FIRST_EXCEPTION)
    )
    await asyncio.sleep(7)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_discovery_first_completed_after_staggering(
    inverters_fixture,
):
    conn, inverter_class, _ = inverters_fixture

    if inverter_class is not X1Boost:
        pytest.skip()

    inverter = await solax.discover(
        *conn, inverters=[DelayedX1Boost], return_when=asyncio.FIRST_COMPLETED
    )
    assert inverter.__class__ is DelayedX1Boost


@pytest.mark.asyncio
async def test_discovery_not_first_completed_after_staggering(
    inverters_fixture,
):
    conn, inverter_class, _ = inverters_fixture

    if inverter_class is not X1Boost:
        pytest.skip()

    inverters = await solax.discover(
        *conn,
        inverters=[DelayedX1Boost, DelayedFailedX1Boost],
        return_when=asyncio.FIRST_EXCEPTION
    )
    assert DelayedX1Boost in {type(inverter) for inverter in inverters}


@pytest.mark.asyncio
async def test_discovery_no_host():
    with pytest.raises(DiscoveryError):
        await solax.real_time_api("localhost", 2)


@pytest.mark.asyncio
async def test_discovery_no_host_with_pwd():
    with pytest.raises(DiscoveryError):
        await solax.real_time_api("localhost", 2, "pwd")


@pytest.mark.asyncio
async def test_discovery_unknown_webserver(simple_http_fixture):
    with pytest.raises(DiscoveryError):
        await solax.real_time_api(*simple_http_fixture)


@pytest.mark.asyncio
async def test_discovery_empty_inverter_class_iterable():
    with pytest.raises(DiscoveryError):
        await solax.discover("localhost", 2, inverters=[])
