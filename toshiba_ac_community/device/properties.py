# Copyright 2022 Kamil Sroka

# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at

#     http://www.apache.org/licenses/LICENSE-2.0

# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


import typing as t
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto


@dataclass
class ToshibaAcDeviceEnergyConsumption:
    energy_wh: float
    since: datetime


# Heartbeat values the unit uses for "no data" in unsigned fields, e.g. while
# the outdoor unit is idle. Temperatures are signed bytes and are decoded like
# iTemp/oTemp, see _heartbeat_value.
HEARTBEAT_NO_DATA_UNSIGNED = (254, 255)


def _heartbeat_value(hb_data: t.Mapping[str, int], key: str) -> t.Optional[int]:
    value = hb_data.get(key)
    if value is None:
        return None
    if "Temp" in key:
        # Same encoding as iTemp/oTemp: 126 means -1 °C; 127, -128 and 0xff
        # (-1 as a signed byte) mean "no data". Imported here because fcu_state
        # imports this module.
        from toshiba_ac_community.device.fcu_state import ToshibaAcFcuState

        return ToshibaAcFcuState.AcTemperature.from_raw(value)
    return None if value in HEARTBEAT_NO_DATA_UNSIGNED else value


# fcuFanRpm appears to be the indoor fan speed in tens of rpm. This is inferred,
# not documented: wall units read 51-52 on Quiet and 105 on High, while such fans
# typically run at roughly 500-1,100 rpm. The raw value stays in .raw.
HEARTBEAT_FAN_RPM_SCALE = 10


def _fan_rpm(value: t.Optional[int]) -> t.Optional[int]:
    return None if value is None else value * HEARTBEAT_FAN_RPM_SCALE


@dataclass(frozen=True)
class ToshibaAcHeartbeat:
    """Latest decoded CMD_HEARTBEAT of one indoor unit.

    The cloud sends one heartbeat per indoor unit roughly every 15 minutes.
    Fields are None when the key was missing, malformed or reported "no data".
    The meaning of the values is reverse engineered: compressor_current is the
    raw cduIac value and its unit is unknown; indoor_fan_rpm is fcuFanRpm * 10,
    a scale inferred from observed values (see HEARTBEAT_FAN_RPM_SCALE).
    """

    received_at: datetime
    indoor_fan_rpm: t.Optional[int] = None
    indoor_coil_temperature: t.Optional[int] = None
    compressor_frequency: t.Optional[int] = None
    compressor_current: t.Optional[int] = None
    discharge_temperature: t.Optional[int] = None
    # Every decoded key of the heartbeat, sentinels included, e.g.
    # {"iTemp": 22, "fcuFanRpm": 80, "cduCompHz": 107, ...}.
    raw: t.Mapping[str, int] = field(default_factory=dict, hash=False)

    @classmethod
    def from_hbt_data(cls, hb_data: t.Mapping[str, int], received_at: datetime) -> "ToshibaAcHeartbeat":
        return cls(
            received_at=received_at,
            indoor_fan_rpm=_fan_rpm(_heartbeat_value(hb_data, "fcuFanRpm")),
            indoor_coil_temperature=_heartbeat_value(hb_data, "fcuTcTemp"),
            compressor_frequency=_heartbeat_value(hb_data, "cduCompHz"),
            compressor_current=_heartbeat_value(hb_data, "cduIac"),
            discharge_temperature=_heartbeat_value(hb_data, "cduTdTemp"),
            raw=dict(hb_data),
        )


class ToshibaAcStatus(Enum):
    ON = auto()
    OFF = auto()
    NONE = None


class ToshibaAcMode(Enum):
    AUTO = auto()
    COOL = auto()
    HEAT = auto()
    DRY = auto()
    FAN = auto()
    NONE = None


class ToshibaAcFanMode(Enum):
    AUTO = auto()
    QUIET = auto()
    LOW = auto()
    MEDIUM_LOW = auto()
    MEDIUM = auto()
    MEDIUM_HIGH = auto()
    HIGH = auto()
    NONE = None


class ToshibaAcSwingMode(Enum):
    OFF = auto()
    SWING_VERTICAL = auto()
    SWING_HORIZONTAL = auto()
    SWING_VERTICAL_AND_HORIZONTAL = auto()
    FIXED_1 = auto()
    FIXED_2 = auto()
    FIXED_3 = auto()
    FIXED_4 = auto()
    FIXED_5 = auto()
    HADA = auto()
    NONE = None


class ToshibaAcVerticalSwingMode(Enum):
    FIXED_1 = auto()
    FIXED_2 = auto()
    FIXED_3 = auto()
    FIXED_4 = auto()
    FIXED_5 = auto()
    SWING = auto()
    NONE = None


class ToshibaAcHorizontalSwingMode(Enum):
    FIXED_1 = auto()
    FIXED_2 = auto()
    FIXED_3 = auto()
    FIXED_4 = auto()
    FIXED_5 = auto()
    SWING = auto()
    NONE = None


class ToshibaAcPowerSelection(Enum):
    POWER_50 = auto()
    POWER_75 = auto()
    POWER_100 = auto()
    NONE = None


class ToshibaAcMeritB(Enum):
    FIREPLACE_1 = auto()
    FIREPLACE_2 = auto()
    OFF = auto()
    NONE = None


class ToshibaAcMeritA(Enum):
    HIGH_POWER = auto()
    CDU_SILENT_1 = auto()
    ECO = auto()
    HEATING_8C = auto()
    SLEEP_CARE = auto()
    FLOOR = auto()
    COMFORT = auto()
    CDU_SILENT_2 = auto()
    OFF = auto()
    NONE = None


class ToshibaAcAirPureIon(Enum):
    OFF = auto()
    ON = auto()
    NONE = None


class ToshibaAcSelfCleaning(Enum):
    ON = auto()
    OFF = auto()
    NONE = None


class ToshibaAcWirelessLed(Enum):
    ON = auto()
    OFF = auto()
    NONE = None
