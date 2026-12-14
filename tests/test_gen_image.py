# -*- coding: utf-8 -*-
# 离线测试：不联网、不读真实 config.json、只用假 key。规则依据见 docs/总纲.md 第 3、4、6 节。
import base64
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'scripts', 'gen_image.py')
spec = importlib.util.spec_from_file_location('gen_image', SCRIPT)
gi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gi)

FAKE_KEY = 'sk-test-not-a-real-key'
RAW = b'fake-image-bytes'
B64 = base64.b64encode(RAW).decode()
URI = 'data:image/png;base64,' + B64


def write_cfg(d, **over):
    cfg = {'base_url': 'https://relay.invalid/v1', 'api_key': FAKE_KEY, 'default_model': 'grok-imagine-image'}
    cfg.update(over)
    p = os.path.join(d, 'config.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(cfg, f)
    return p


def read(path):
    with open(path, 'rb') as f:
        return f.read()


class DetectRouteTest(unittest.TestCase):
    def test_chat_route_models(self):
        for m in ('gemini-3.1-flash-image', 'nano-banana-pro', 'Nano-Banana-3', 'GEMINI-x'):
            self.assertEqual(gi.detect_route(m), 'chat', m)

    def test_images_route_models(self):
        for m in ('grok-imagine-image', 'grok-imagine-image-2.0', 'dall-e-3', '', None):
            self.assertEqual(gi.detect_route(m), 'images', m)


class ExtractTest(unittest.TestCase):
    def test_data_uri_in_text(self):
        with tempfile.TemporaryDirectory() as d:
            saved = gi.extract_from_content('here ' + URI + ' done', d)
            self.assertEqual(len(saved), 1)
            self.assertEqual(read(saved[0]), RAW)
            self.assertTrue(saved[0].endswith('.png'))

    def test_jpeg_extension_normalized(self):
        with tempfile.TemporaryDirectory() as d:
            saved = gi.extract_from_content('data:image/jpeg;base64,' + B64, d)
            self.assertTrue(saved[0].endswith('.jpg'))

    def test_list_content_image_url(self):
        with tempfile.TemporaryDirectory() as d:
            parts = [{'type': 'text', 'text': 'x'}, {'type': 'image_url', 'image_url': {'url': URI}}]
            saved = gi.extract_from_content(parts, d)
            self.assertEqual(len(saved), 1)
            self.assertEqual(read(saved[0]), RAW)

    def test_no_image_returns_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(gi.extract_from_content('only text, no image', d), [])
            self.assertEqual(gi.extract_from_content(None, d), [])


class RunRouteTest(unittest.TestCase):
    def test_chat_route_n2_text_only(self):
        reply = {'choices': [{'message': {'content': URI}}]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gi, 'http_post', return_value=reply) as hp:
            saved = gi.run_chat_route('https://relay.invalid/v1', FAKE_KEY, 'gemini-x', 'p', 2, None, d)
            self.assertEqual(len(saved), 2)
            self.assertEqual(len(set(saved)), 2)
            self.assertEqual(hp.call_count, 2)
            url, payload, key = hp.call_args[0]
            self.assertTrue(url.endswith('/chat/completions'))
            self.assertEqual([p['type'] for p in payload['messages'][0]['content']], ['text'])

    def test_chat_route_with_source_image(self):
        reply = {'choices': [{'message': {'content': URI}}]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gi, 'http_post', return_value=reply) as hp:
            src = os.path.join(d, 'src.png')
            with open(src, 'wb') as f:
                f.write(RAW)
            gi.run_chat_route('https://relay.invalid/v1', FAKE_KEY, 'gemini-x', 'edit', 1, src, d)
            parts = hp.call_args[0][1]['messages'][0]['content']
            self.assertEqual([p['type'] for p in parts], ['text', 'image_url'])
            self.assertTrue(parts[1]['image_url']['url'].startswith('data:image/png;base64,'))

    def test_images_route_b64(self):
        reply = {'data': [{'b64_json': B64}]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gi, 'http_post', return_value=reply) as hp:
            saved = gi.run_images_route('https://relay.invalid/v1', FAKE_KEY, 'grok-imagine-image', 'p', '1024x1024', 1, None, d)
            self.assertEqual(read(saved[0]), RAW)
            self.assertTrue(hp.call_args[0][0].endswith('/images/generations'))


class MainTest(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['gen_image.py'] + argv), mock.patch('sys.stdout', out):
            with self.assertRaises(SystemExit) as cm:
                gi.main()
        return cm.exception.code, json.loads(out.getvalue())

    def test_config_missing(self):
        with tempfile.TemporaryDirectory() as d:
            code, res = self.run_main(['p', '--config', os.path.join(d, 'nope.json'), '--out', d])
            self.assertEqual(code, 1)
            self.assertEqual(res['error'], 'config_missing')

    def test_config_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            code, res = self.run_main(['p', '--config', write_cfg(d, api_key=''), '--out', d])
            self.assertEqual(code, 1)
            self.assertEqual(res['error'], 'config_incomplete')

    def test_source_image_missing(self):
        with tempfile.TemporaryDirectory() as d:
            code, res = self.run_main(['p', '--config', write_cfg(d), '--image', os.path.join(d, 'no.png'), '--out', d])
            self.assertEqual(code, 1)
            self.assertEqual(res['error'], 'image_missing')

    def test_http_error_reports_body_without_key(self):
        err = urllib.error.HTTPError('u', 401, 'x', {}, io.BytesIO(b'{"error":"bad token"}'))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gi, 'http_post', side_effect=err):
            code, res = self.run_main(['p', '--model', 'gemini-x', '--config', write_cfg(d), '--out', d])
            self.assertEqual(code, 1)
            self.assertEqual(res['error'], 'HTTP 401')
            self.assertIn('bad token', res['detail'])
            self.assertNotIn(FAKE_KEY, json.dumps(res))

    def test_no_image_in_reply_exits_nonzero(self):
        reply = {'choices': [{'message': {'content': 'sorry, no image'}}]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(gi, 'http_post', return_value=reply):
            code, res = self.run_main(['p', '--model', 'gemini-x', '--config', write_cfg(d), '--out', d])
            self.assertEqual(code, 1)
            self.assertEqual(res['saved'], [])


if __name__ == '__main__':
    unittest.main()
