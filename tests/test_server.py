import json
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import threading
import unittest
import urllib.error
import urllib.request

from app.main import APIServer, MAX_JSON_BODY_BYTES, NOTES


UNSET = object()


def request(
    method: str,
    url: str,
    payload: object = UNSET,
    raw_body: bytes | None = None,
) -> tuple[int, dict | list | None]:
    data = raw_body
    headers = {}
    if payload is not UNSET:
        data = json.dumps(payload).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    elif raw_body is not None:
        headers['Content-Type'] = 'application/json'

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            body = response.read().decode('utf-8')
            if not body:
                return response.status, None
            return response.status, json.loads(body)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode('utf-8')
        return exc.code, json.loads(body) if body else None


class APIServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), APIServer)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        host, port = cls.server.server_address
        cls.host = host
        cls.port = port
        cls.base_url = f'http://{host}:{port}'

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self) -> None:
        NOTES.clear()

    def ingest_note(self) -> str:
        status, payload = request(
            'POST',
            f'{self.base_url}/api/notes/ingest',
            {
                'content_type': 'text',
                'raw_content': 'Retail media and creator content are converging in 2025.',
                'source_title': 'Trend note',
            },
        )
        self.assertEqual(status, 202)
        return payload['id']

    def test_run_basic_flow(self) -> None:
        status, health = request('GET', f'{self.base_url}/health')
        assert status == 200
        assert health == {'ok': True}

        note_id = self.ingest_note()

        status, detail = request('GET', f'{self.base_url}/api/notes/{note_id}')
        assert status == 200
        assert detail['source_title'] == 'Trend note'

        status, confirmed = request(
            'POST',
            f'{self.base_url}/api/notes/{note_id}/confirm-themes',
            {'themes': [{'name': 'Retail Media', 'confidence': 0.94}]},
        )
        assert status == 200
        assert confirmed['themes'][0]['name'] == 'Retail Media'

        status, shared = request('POST', f'{self.base_url}/api/notes/{note_id}/share')
        assert status == 200
        assert shared['is_shared'] is True

        status, results = request('GET', f'{self.base_url}/api/search?q=retail')
        assert status == 200
        assert len(results) >= 1

    def test_malformed_json_returns_400_and_server_remains_healthy(self) -> None:
        status, payload = request(
            'POST',
            f'{self.base_url}/api/notes/ingest',
            raw_body=b'{"content_type":',
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload, {'detail': 'Malformed JSON body'})
        self.assertEqual(len(NOTES), 0)
        self.assertEqual(request('GET', f'{self.base_url}/health'), (200, {'ok': True}))

    def test_malformed_patch_returns_400_without_mutating_note(self) -> None:
        note_id = self.ingest_note()

        status, payload = request(
            'PATCH',
            f'{self.base_url}/api/notes/{note_id}',
            raw_body=b'not-json',
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload, {'detail': 'Malformed JSON body'})
        self.assertEqual(NOTES[note_id].summary, 'Auto-summary: Retail media and creator content are converging in 2025.')

    def test_oversized_json_returns_413(self) -> None:
        connection = HTTPConnection(self.host, self.port, timeout=5)
        connection.putrequest('POST', '/api/notes/ingest')
        connection.putheader('Content-Type', 'application/json')
        connection.putheader('Content-Length', str(MAX_JSON_BODY_BYTES + 1))
        connection.endheaders()
        response = connection.getresponse()
        payload = json.loads(response.read().decode('utf-8'))
        connection.close()

        self.assertEqual(response.status, 413)
        self.assertEqual(payload, {'detail': f'JSON body cannot exceed {MAX_JSON_BODY_BYTES} bytes'})
        self.assertEqual(len(NOTES), 0)

    def test_invalid_theme_items_return_400_without_mutating_themes(self) -> None:
        note_id = self.ingest_note()
        invalid_payloads = [
            {'themes': [{}]},
            {'themes': ['Retail Media']},
            {'themes': [{'name': 'Retail Media', 'confidence': 2}]},
        ]

        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                status, response = request(
                    'POST',
                    f'{self.base_url}/api/notes/{note_id}/confirm-themes',
                    payload,
                )
                self.assertEqual(status, 400)
                self.assertIn('detail', response)
                self.assertEqual(NOTES[note_id].themes, [])

    def test_batch_reuses_ingest_validation_and_is_atomic(self) -> None:
        status, payload = request(
            'POST',
            f'{self.base_url}/api/notes/ingest/batch',
            {
                'items': [
                    {'content_type': 'text', 'raw_content': 'Valid note'},
                    {'content_type': 'bad', 'raw_content': 'Invalid note'},
                ]
            },
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload, {'detail': 'body.items[1].content_type is invalid'})
        self.assertEqual(len(NOTES), 0)

    def test_valid_batch_creates_all_notes(self) -> None:
        status, payload = request(
            'POST',
            f'{self.base_url}/api/notes/ingest/batch',
            {
                'items': [
                    {'content_type': 'text', 'raw_content': 'First note'},
                    {'content_type': 'url', 'raw_content': 'https://example.com'},
                ]
            },
        )

        self.assertEqual(status, 202)
        self.assertEqual(len(payload), 2)
        self.assertEqual(len(NOTES), 2)
