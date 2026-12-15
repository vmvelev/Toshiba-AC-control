import asyncio
import datetime
import unittest
from unittest.mock import MagicMock

from toshiba_ac_community.device import ToshibaAcDevice, ToshibaAcHeartbeat

# Same unit state as test_heartbeat_payload: indoor/outdoor temperatures are 23.
AC_STATE = "30421941816400101717fe0200001002000000"

# Real heartbeats of one indoor unit of a multi-split system (adapter FW 5.0.00),
# as hex strings like the cloud sends them.

# Heating, compressor running.
HBT_RUNNING = {
    "iTemp": "16",  # 22
    "oTemp": "00",  # 0
    "fcuTcTemp": "29",  # 41
    "fcuTcjTemp": "29",  # 41
    "fcuFanRpm": "50",  # 80 -> 800 rpm
    "cduTdTemp": "44",  # 68
    "cduTsTemp": "fd",  # -3
    "cduTeTemp": "fd",  # -3
    "cduCompHz": "6b",  # 107
    "cduFanRpm": "00",  # 0
    "cduPmvPulse": "00",  # 0
    "cduIac": "4a",  # 74
}

# Reports heating but does nothing: fan and compressor stopped.
HBT_STUCK = {
    "iTemp": "12",  # 18
    "oTemp": "01",  # 1
    "fcuTcTemp": "14",  # 20
    "fcuTcjTemp": "14",  # 20
    "fcuFanRpm": "00",  # 0
    "cduTdTemp": "1c",  # 28
    "cduTsTemp": "fd",  # -3
    "cduTeTemp": "f3",  # -13
    "cduCompHz": "00",  # 0
    "cduFanRpm": "00",  # 0
    "cduPmvPulse": "00",  # 0
    "cduIac": "00",  # 0
}

# Unit off, outdoor unit idle: outdoor values carry the "no data" sentinels.
HBT_OFF = {
    "iTemp": "15",  # 21
    "oTemp": "7f",  # 127
    "fcuTcTemp": "15",  # 21
    "fcuTcjTemp": "16",  # 22
    "fcuFanRpm": "00",  # 0
    "cduTdTemp": "7f",  # 127
    "cduTsTemp": "7f",  # 127
    "cduTeTemp": "7f",  # 127
    "cduCompHz": "fe",  # 254
    "cduFanRpm": "fe",  # 254
    "cduPmvPulse": "fe",  # 254
    "cduIac": "fe",  # 254
}


def _device() -> ToshibaAcDevice:
    return ToshibaAcDevice(
        "AC_TEST",
        "device_id",
        "ac_id",
        "ac_unique_id",
        AC_STATE,
        "1.0.0",
        "0000",
        "1",
        MagicMock(),
        MagicMock(),
    )


class HeartbeatDiagnosticsTest(unittest.TestCase):
    """The latest heartbeat is kept and announced, not only iTemp/oTemp."""

    def setUp(self) -> None:
        self.device = _device()
        self.state_changed_calls = 0
        self.heartbeat_calls = 0

        def _on_state_changed(_: ToshibaAcDevice) -> None:
            self.state_changed_calls += 1

        def _on_heartbeat(_: ToshibaAcDevice) -> None:
            self.heartbeat_calls += 1

        self.device.on_state_changed_callback.add(_on_state_changed)
        self.device.on_heartbeat_callback.add(_on_heartbeat)

    def _heartbeat(self, payload: dict[str, str]) -> None:
        asyncio.run(self.device.handle_cmd_heartbeat(payload))

    def test_no_heartbeat_yet(self) -> None:
        self.assertIsNone(self.device.ac_heartbeat)

    def test_running_unit_is_decoded(self) -> None:
        before = datetime.datetime.now(datetime.timezone.utc)
        self._heartbeat(HBT_RUNNING)
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertEqual(hbt.indoor_fan_rpm, 800)
        self.assertEqual(hbt.indoor_coil_temperature, 41)
        self.assertEqual(hbt.compressor_frequency, 107)
        self.assertEqual(hbt.compressor_current, 74)
        self.assertEqual(hbt.discharge_temperature, 68)
        self.assertGreaterEqual(hbt.received_at, before)
        self.assertIsNotNone(hbt.received_at.tzinfo)

    def test_raw_values_are_kept(self) -> None:
        self._heartbeat(HBT_RUNNING)
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertEqual(hbt.raw["cduTsTemp"], -3)
        self.assertEqual(hbt.raw["fcuTcjTemp"], 41)
        # The fan speed is scaled to rpm, the raw mapping keeps the reported value.
        self.assertEqual(hbt.raw["fcuFanRpm"], 80)
        self.assertEqual(set(hbt.raw), set(HBT_RUNNING))

    def test_stuck_unit_reports_zeros(self) -> None:
        # Zero is a real reading here, not "no data".
        self._heartbeat(HBT_STUCK)
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertEqual(hbt.indoor_fan_rpm, 0)
        self.assertEqual(hbt.indoor_coil_temperature, 20)
        self.assertEqual(hbt.compressor_frequency, 0)
        self.assertEqual(hbt.compressor_current, 0)
        self.assertEqual(hbt.discharge_temperature, 28)

    def test_sentinels_become_none(self) -> None:
        self._heartbeat(HBT_OFF)
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertEqual(hbt.indoor_fan_rpm, 0)
        self.assertEqual(hbt.indoor_coil_temperature, 21)
        self.assertIsNone(hbt.compressor_frequency)
        self.assertIsNone(hbt.compressor_current)
        self.assertIsNone(hbt.discharge_temperature)
        # The raw mapping keeps the sentinels as received.
        self.assertEqual(hbt.raw["cduCompHz"], 254)
        self.assertEqual(hbt.raw["cduTdTemp"], 127)

    def test_other_sentinels_become_none(self) -> None:
        self._heartbeat({"cduCompHz": "ff", "cduTdTemp": "80", "fcuTcTemp": "7f"})
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertIsNone(hbt.compressor_frequency)
        self.assertIsNone(hbt.discharge_temperature)
        self.assertIsNone(hbt.indoor_coil_temperature)

    def test_temperatures_use_the_ac_temperature_encoding(self) -> None:
        # Like iTemp/oTemp: raw 126 means -1 °C (seen in cduTsTemp/cduTeTemp
        # while the compressor runs at 0 °C outside) and 0xff means no data.
        self._heartbeat({"cduTdTemp": "7e", "fcuTcTemp": "ff", "cduTsTemp": "7e"})
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertEqual(hbt.discharge_temperature, -1)
        self.assertIsNone(hbt.indoor_coil_temperature)
        # The raw mapping keeps the values as received.
        self.assertEqual(hbt.raw["cduTsTemp"], 126)
        self.assertEqual(hbt.raw["fcuTcTemp"], -1)

    def test_near_sentinel_unsigned_values_are_reported_as_is(self) -> None:
        # Only 254/255 mean "no data" in unsigned fields.
        self._heartbeat({"cduCompHz": "fd", "fcuFanRpm": "fd"})
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertEqual(hbt.compressor_frequency, 253)
        self.assertEqual(hbt.indoor_fan_rpm, 2530)

    def test_malformed_value_only_drops_that_field(self) -> None:
        payload = dict(HBT_RUNNING, cduCompHz="", cduIac="zz", fcuFanRpm="0102")
        self._heartbeat(payload)
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertIsNone(hbt.compressor_frequency)
        self.assertIsNone(hbt.compressor_current)
        self.assertIsNone(hbt.indoor_fan_rpm)
        self.assertEqual(hbt.discharge_temperature, 68)
        self.assertNotIn("cduCompHz", hbt.raw)

    def test_missing_keys_are_none(self) -> None:
        self._heartbeat({"iTemp": "16", "oTemp": "00"})
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertIsNone(hbt.indoor_fan_rpm)
        self.assertIsNone(hbt.compressor_frequency)

    def test_fully_malformed_payload_keeps_previous_heartbeat(self) -> None:
        self._heartbeat(HBT_RUNNING)
        previous = self.device.ac_heartbeat
        self._heartbeat({"Power": ""})
        self.assertIs(self.device.ac_heartbeat, previous)
        self.assertEqual(self.heartbeat_calls, 1)

    def test_latest_heartbeat_replaces_previous(self) -> None:
        self._heartbeat(HBT_RUNNING)
        self._heartbeat(HBT_STUCK)
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        self.assertEqual(hbt.compressor_frequency, 0)

    def test_heartbeat_callback_fires_on_every_heartbeat(self) -> None:
        self._heartbeat(HBT_RUNNING)
        self._heartbeat(HBT_RUNNING)
        self.assertEqual(self.heartbeat_calls, 2)

    def test_state_callback_still_fires_only_on_temperature_change(self) -> None:
        self._heartbeat(HBT_RUNNING)
        self._heartbeat(HBT_RUNNING)
        self._heartbeat(dict(HBT_RUNNING, cduCompHz="10"))
        self.assertEqual(self.state_changed_calls, 1)
        self.assertEqual(self.heartbeat_calls, 3)

    def test_async_heartbeat_callback(self) -> None:
        seen: list[ToshibaAcHeartbeat] = []

        async def _on_heartbeat(device: ToshibaAcDevice) -> None:
            assert device.ac_heartbeat is not None
            seen.append(device.ac_heartbeat)

        self.device.on_heartbeat_callback.add(_on_heartbeat)
        self._heartbeat(HBT_STUCK)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].compressor_frequency, 0)

    def test_heartbeat_is_frozen_and_hashable(self) -> None:
        self._heartbeat(HBT_RUNNING)
        hbt = self.device.ac_heartbeat
        assert hbt is not None
        with self.assertRaises(AttributeError):
            hbt.compressor_frequency = 1  # type: ignore[misc]
        hash(hbt)


if __name__ == "__main__":
    unittest.main()
