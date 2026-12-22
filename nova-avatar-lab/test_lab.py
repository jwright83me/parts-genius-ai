"""Offline checks for the lab's room token and secret boundaries."""
import ast
import base64
import hashlib
import hmac
import json
from pathlib import Path
import time
import unittest

SOURCE = Path(__file__).with_name('server.py')
tree = ast.parse(SOURCE.read_text())
helper_module = ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef)
                                and n.name in ('b64url', 'room_token')], type_ignores=[])
exec(compile(helper_module, str(SOURCE), 'exec'))


class LabTests(unittest.TestCase):
    def test_viewer_cannot_publish(self):
        token = room_token('test-key', 'test-secret', 'test-room', 'viewer', False)
        header, payload, signature = token.split('.')
        claims = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        self.assertEqual(claims['video']['room'], 'test-room')
        self.assertTrue(claims['video']['canSubscribe'])
        self.assertFalse(claims['video']['canPublish'])
        self.assertLessEqual(claims['exp'], int(time.time()) + 300)
        expected = b64url(hmac.new(b'test-secret', (header + '.' + payload).encode(), hashlib.sha256).digest())
        self.assertEqual(signature, expected)

    def test_avatar_cannot_subscribe(self):
        payload = room_token('k', 's', 'r', 'avatar', True).split('.')[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        self.assertTrue(claims['video']['canPublish'])
        self.assertFalse(claims['video']['canSubscribe'])


if __name__ == '__main__':
    unittest.main()
