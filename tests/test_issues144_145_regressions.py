"""Regression tests for Freshbox 1.1 (#144) and Vento 0.3 (#145) optional rows."""

import unittest

from ecovent_test_helpers import Fan, packet_with_payload
from protocol_diagnostics import (
    hardware_profile_mismatch_state,
    reportable_hardware_profile_mismatch_param_ids,
)

ISSUE144_REJECTED_ROWS = frozenset({0x0018, 0x0068})
ISSUE144_FW = "0101010BE607"  # 1.1 2022-11-01

ISSUE145_REJECTED_ROWS = frozenset({0x0063})
ISSUE145_FW = "00030401E307"  # 0.3 2019-01-04
VENTO_PRESET_SPEED_ROWS = frozenset(
    {0x003A, 0x003B, 0x003C, 0x003D, 0x003E, 0x003F}
)


def _freshbox_fan(
    rejected=ISSUE144_REJECTED_ROWS,
    *,
    unit_type="0200",
    firmware=ISSUE144_FW,
):
    fan = Fan("192.0.2.1")
    fan.unit_type = unit_type
    if firmware is None:
        fan._firmware = None
    elif len(firmware) == 12 and all(ch in "0123456789ABCDEFabcdef" for ch in firmware):
        fan.firmware = firmware
    else:
        fan._firmware = firmware
    fan._unsupported_optional_poll_params = set(rejected)
    return fan


def _vento_fan(
    rejected=ISSUE145_REJECTED_ROWS,
    *,
    unit_type="0300",
    firmware=ISSUE145_FW,
):
    fan = Fan("192.0.2.1")
    fan.unit_type = unit_type
    if len(firmware) == 12 and all(ch in "0123456789ABCDEFabcdef" for ch in firmware):
        fan.firmware = firmware
    else:
        fan._firmware = firmware
    fan._unsupported_optional_poll_params = set(rejected)
    return fan


class Issue144Freshbox11Test(unittest.TestCase):
    def test_identity_decodes_to_freshbox_0200_fw_1_1(self):
        fan = _freshbox_fan(set())

        self.assertEqual(fan.profile_key, "freshbox")
        self.assertEqual(fan._unit_type_id, 0x0200)
        self.assertEqual(fan.firmware, "1.1 2022-11-01")

    def test_exact_rejected_rows_do_not_request_a_report_and_hide_entities(self):
        fan = _freshbox_fan()

        self.assertEqual(
            reportable_hardware_profile_mismatch_param_ids(fan), frozenset()
        )
        self.assertEqual(hardware_profile_mismatch_state(fan)[-1], frozenset())
        self.assertEqual(
            fan.unsupported_optional_poll_parameter_ids(), ISSUE144_REJECTED_ROWS
        )
        self.assertFalse(fan.supports_parameter("temperature_setpoint"))
        self.assertFalse(fan.supports_parameter("heater_state"))

    def test_answering_device_keeps_heater_controls_and_reports_no_mismatch(self):
        fan = _freshbox_fan(set())

        self.assertTrue(fan.supports_parameter("temperature_setpoint"))
        self.assertTrue(fan.supports_parameter("heater_state"))
        self.assertTrue(fan.parse_response(packet_with_payload([0x18, 22, 0x68, 1])))
        self.assertEqual(fan.temperature_setpoint, 22)
        self.assertEqual(fan.heater_state, "on")
        self.assertEqual(
            reportable_hardware_profile_mismatch_param_ids(fan), frozenset()
        )

    def test_extra_rejected_row_still_requests_a_report(self):
        for extra_id in (0x0081, 0x0083):
            with self.subTest(extra_id=hex(extra_id)):
                fan = _freshbox_fan(ISSUE144_REJECTED_ROWS | {extra_id})
                self.assertEqual(
                    reportable_hardware_profile_mismatch_param_ids(fan),
                    frozenset({extra_id}),
                )

    def test_unmapped_firmware_and_other_profile_still_request_a_report(self):
        for label, fan in (
            ("unmapped_fw", _freshbox_fan(firmware="1.2 2023-01-01")),
            ("none_fw", _freshbox_fan(firmware=None)),
            ("breezy_1100", _freshbox_fan({0x0068}, unit_type="1100")),
        ):
            with self.subTest(label=label):
                expected = frozenset({0x0068}) if label == "breezy_1100" else ISSUE144_REJECTED_ROWS
                self.assertEqual(
                    reportable_hardware_profile_mismatch_param_ids(fan),
                    expected,
                )


class Issue145Vento03Test(unittest.TestCase):
    def test_identity_decodes_to_vento_0300_fw_0_3(self):
        fan = _vento_fan(set())

        self.assertEqual(fan.profile_key, "vento")
        self.assertEqual(fan._unit_type_id, 0x0300)
        self.assertEqual(fan.firmware, "0.3 2019-01-04")

    def test_exact_rejected_row_does_not_request_a_report_and_hides_entity(self):
        fan = _vento_fan()

        self.assertEqual(
            reportable_hardware_profile_mismatch_param_ids(fan), frozenset()
        )
        self.assertEqual(hardware_profile_mismatch_state(fan)[-1], frozenset())
        self.assertEqual(
            fan.unsupported_optional_poll_parameter_ids(), ISSUE145_REJECTED_ROWS
        )
        self.assertFalse(fan.supports_parameter("filter_timer_setpoint"))

    def test_combined_family_speed_rows_and_filter_timer_request_no_report(self):
        fan = _vento_fan(VENTO_PRESET_SPEED_ROWS | ISSUE145_REJECTED_ROWS)

        self.assertEqual(
            reportable_hardware_profile_mismatch_param_ids(fan), frozenset()
        )

    def test_extra_rejected_row_still_requests_a_report(self):
        fan = _vento_fan(ISSUE145_REJECTED_ROWS | {0x0083})

        self.assertEqual(
            reportable_hardware_profile_mismatch_param_ids(fan),
            frozenset({0x0083}),
        )

    def test_unmapped_firmware_and_other_unit_type_still_request_a_report(self):
        for label, fan in (
            ("newer_fw", _vento_fan(firmware="0.9 2024-07-08")),
            ("other_unit_type", _vento_fan(unit_type="0500")),
        ):
            with self.subTest(label=label):
                self.assertEqual(
                    reportable_hardware_profile_mismatch_param_ids(fan),
                    ISSUE145_REJECTED_ROWS,
                )


if __name__ == "__main__":
    unittest.main()
