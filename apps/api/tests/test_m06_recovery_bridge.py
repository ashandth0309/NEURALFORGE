import json
import os
import unittest
from unittest.mock import patch

from apps.api.recovery_bridge import (
    CLIENT_RIGHTS, RecoveryBridgeUnavailable, _read_exact, validate_reply,
    inspect_local_recovery,
)


def valid_report():
    return {"version": 1, "operation": "recovery.inspect", "success": True,
            "report": {"automatic_cleanup_allowed": False, "docker_contacted": False,
                       "read_only": True, "recovery_required": False,
                       "recovery_status": "none", "report_type": "m05_isolated_lab_recovery",
                       "safe_to_retry": False, "schema_version": 1, "unresolved_count": 0}}


def raw(value):
    return json.dumps(value).encode()


class RecoveryBridgeTests(unittest.TestCase):
    def test_valid_report(self):
        self.assertEqual(validate_reply(raw(valid_report())), valid_report())

    def test_does_not_grant_pipe_instance_creation(self):
        self.assertEqual(CLIENT_RIGHTS & 0x0004, 0)

    def test_bad_body_shapes(self):
        for value in (None, [], {}, {"version": 1}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_reply(raw(value))

    def test_oversize_or_empty(self):
        for value in (b"", b"x" * 65537, "not bytes"):
            with self.subTest(size=len(value)), self.assertRaises(ValueError):
                validate_reply(value)

    def test_duplicate_keys_rejected(self):
        value = raw(valid_report()).replace(b'"success": true', b'"success": true, "success": true')
        with self.assertRaises(ValueError):
            validate_reply(value)

    def test_invalid_json_constants(self):
        with self.assertRaises(ValueError):
            validate_reply(raw(valid_report()).replace(b'"unresolved_count": 0',
                                                       b'"unresolved_count": NaN'))

    def test_invariants_reject_unsafe_results(self):
        fields = {"automatic_cleanup_allowed": True, "docker_contacted": True,
                  "read_only": False, "safe_to_retry": True,
                  "unresolved_count": -1, "schema_version": True,
                  "recovery_required": 1, "report_type": "other"}
        for key, value in fields.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                doc = valid_report()
                doc["report"][key] = value
                validate_reply(raw(doc))

    def test_unknown_field_rejected(self):
        doc = valid_report()
        doc["unexpected"] = True
        with self.assertRaises(ValueError):
            validate_reply(raw(doc))

    def test_wrong_operation_and_failed_response(self):
        for key, value in (("version", True), ("operation", "docker.run"),
                           ("success", False)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                doc = valid_report()
                doc[key] = value
                validate_reply(raw(doc))

    def test_inconsistent_recovery_rejected(self):
        doc = valid_report()
        doc["report"]["unresolved_count"] = 2
        with self.assertRaises(ValueError):
            validate_reply(raw(doc))

    def test_bounded_short_read(self):
        with self.assertRaises(ValueError):
            _read_exact(None, 4, lambda _h, _n: (0, b""))

    def test_windows_only_fails_closed(self):
        if os.name != "nt":
            with self.assertRaises(RecoveryBridgeUnavailable):
                inspect_local_recovery()


if __name__ == '__main__':
    unittest.main()
