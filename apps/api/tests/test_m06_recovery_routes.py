import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.recovery_bridge import RecoveryBridgeUnavailable
from apps.api.recovery_routes import get_inspector
from apps.api.tests.test_m06_recovery_bridge import valid_report


class RecoveryRouteTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides.clear()
        self.client = TestClient(app, client=("127.0.0.1", 54321))
        self.path = "/internal/lab/recovery"
        self.headers = {"X-Demo-User": "demo-user"}

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()

    def test_disabled_by_default(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(self.client.get(self.path, headers=self.headers).status_code, 404)

    def test_rejects_remote_peer(self):
        with patch("apps.api.recovery_routes.is_enabled", return_value=True):
            with TestClient(app, client=("192.0.2.123", 9999)) as remote:
                self.assertEqual(remote.get(self.path, headers=self.headers).status_code, 403)

    def test_denies_missing_demo_user(self):
        with patch("apps.api.recovery_routes.is_enabled", return_value=True):
            self.assertEqual(self.client.get(self.path).status_code, 403)

    def test_denies_other_demo_user(self):
        with patch("apps.api.recovery_routes.is_enabled", return_value=True):
            self.assertEqual(self.client.get(self.path, headers={"X-Demo-User":"other"}).status_code, 403)

    def test_authorized_dev_response(self):
        app.dependency_overrides[get_inspector] = lambda: lambda: valid_report()
        with patch("apps.api.recovery_routes.is_enabled", return_value=True):
            response = self.client.get(self.path, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), valid_report())

    def test_inspection_failure_returns_generic_503(self):
        def fail():
            raise RecoveryBridgeUnavailable("secret_runtime_path")
        app.dependency_overrides[get_inspector] = lambda: fail
        with patch("apps.api.recovery_routes.is_enabled", return_value=True):
            response = self.client.get(self.path, headers=self.headers)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret_runtime_path", response.text)

    def test_no_inspection_before_authorization(self):
        calls = []
        app.dependency_overrides[get_inspector] = lambda: lambda: calls.append(1)
        with patch("apps.api.recovery_routes.is_enabled", return_value=True):
            self.client.get(self.path, headers={"X-Demo-User":"bad"})
        self.assertEqual(calls, [])


if __name__ == '__main__':
    unittest.main()
