import unittest

from toshiba_ac_community.device.features import ToshibaAcFeatures
from toshiba_ac_community.device.properties import ToshibaAcMeritA, ToshibaAcSwingMode


class EnergyReportModelTest(unittest.TestCase):
    def test_model_5_with_energy_bit(self) -> None:
        # Real ducted heat pump (model 5, BMS-IWF0010UCP-E, fw 5.0.00):
        # energy readings match the official app (integration discussion #51).
        features = ToshibaAcFeatures.from_merit_string_and_model("0023", "5")
        self.assertTrue(features.ac_energy_report)

    def test_model_5_without_energy_bit(self) -> None:
        features = ToshibaAcFeatures.from_merit_string_and_model("0022", "5")
        self.assertFalse(features.ac_energy_report)

    def test_model_3_unchanged(self) -> None:
        self.assertTrue(ToshibaAcFeatures.from_merit_string_and_model("6c03", "3").ac_energy_report)
        self.assertFalse(ToshibaAcFeatures.from_merit_string_and_model("7c02", "3").ac_energy_report)

    def test_model_2_unchanged(self) -> None:
        features = ToshibaAcFeatures.from_merit_string_and_model("2c01", "2")
        self.assertFalse(features.ac_energy_report)

    def test_model_5_gains_nothing_else_from_model_3(self) -> None:
        features = ToshibaAcFeatures.from_merit_string_and_model("0023", "5")
        self.assertNotIn(ToshibaAcSwingMode.FIXED_1, features.ac_swing_mode)
        self.assertNotIn(ToshibaAcMeritA.HIGH_POWER, features.ac_merit_a)


if __name__ == "__main__":
    unittest.main()
