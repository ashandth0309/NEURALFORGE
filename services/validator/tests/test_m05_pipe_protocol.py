"""Offline tests for the SID-based named-pipe application gate."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import Mock

MODULE_PATH = Path(__file__).resolve().parents[3] / 'tools' / 'm05_pipe_host.py'
# The worker module lives beside the host, so add tools to sys.path for imports.
import sys
sys.path.insert(0, str(MODULE_PATH.parent))
spec = importlib.util.spec_from_file_location('m05_pipe_host', MODULE_PATH)
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)
SID = 'S-1-5-21-111-222-333-1001'
PAYLOAD = b'{"version":1,"operation":"recovery.inspect"}'

class PipeProtocolTests(unittest.TestCase):
    def setUp(self):
        self.inspect = Mock(return_value={"read_only": True, "recovery_required": False})

    def apply(self, data=PAYLOAD, sid=SID):
        return json.loads(host.process_authorized_request(data, sid, SID, inspector=self.inspect))

    def test_valid_request_inspects_once(self):
        self.assertTrue(self.apply()['success'])
        self.inspect.assert_called_once_with(host.LAB)

    def test_wrong_sid_fails_before_storage(self):
        self.assertFalse(self.apply(sid='S-1-5-21-other')['success'])
        self.inspect.assert_not_called()

    def test_invalid_operation_fails_before_storage(self):
        self.assertFalse(self.apply(b'{"version":1,"operation":"docker.run"}')['success'])
        self.inspect.assert_not_called()

    def test_unknown_field_denied(self):
        self.assertFalse(self.apply(b'{"version":1,"operation":"recovery.inspect","path":"x"}')['success'])
        self.inspect.assert_not_called()

    def test_duplicate_json_key_denied(self):
        self.assertFalse(self.apply(b'{"version":1,"version":1,"operation":"recovery.inspect"}')['success'])
        self.inspect.assert_not_called()

    def test_bool_version_denied(self):
        self.assertFalse(self.apply(b'{"version":true,"operation":"recovery.inspect"}')['success'])
        self.inspect.assert_not_called()

    def test_oversized_payload_denied(self):
        self.assertFalse(self.apply(b'X' * (host.MAX_REQUEST + 1))['success'])
        self.inspect.assert_not_called()

    def test_storage_error_fails_closed(self):
        self.inspect.side_effect = OSError('sensitive location')
        result = self.apply()
        self.assertFalse(result['success'])
        self.assertNotIn('sensitive', json.dumps(result))

    def test_canonical_json_key_order_not_required(self):
        self.assertTrue(self.apply(b'{"operation":"recovery.inspect","version":1}')['success'])

    def test_nan_denied(self):
        self.assertFalse(self.apply(b'{"version":1,"operation":"recovery.inspect","x":NaN}')['success'])
        self.inspect.assert_not_called()

if __name__ == '__main__':
    unittest.main()
