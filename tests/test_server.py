import json
import subprocess
import time
import urllib.error
import urllib.request


def request(method: str, url: str, payload: dict | None = None) -> tuple[int, dict | list | None]:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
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


def test_run_basic_flow() -> None:
    process = subprocess.Popen(['python', 'app/main.py'])
    try:
        time.sleep(0.6)

        status, health = request('GET', 'http://127.0.0.1:8000/health')
        assert status == 200
        assert health == {'ok': True}

        status, ingest = request(
            'POST',
            'http://127.0.0.1:8000/api/notes/ingest',
            {
                'content_type': 'text',
                'raw_content': 'Retail media and creator content are converging in 2025.',
                'source_title': 'Trend note',
            },
        )
        assert status == 202
        note_id = ingest['id']

        status, detail = request('GET', f'http://127.0.0.1:8000/api/notes/{note_id}')
        assert status == 200
        assert detail['source_title'] == 'Trend note'

        status, confirmed = request(
            'POST',
            f'http://127.0.0.1:8000/api/notes/{note_id}/confirm-themes',
            {'themes': [{'name': 'Retail Media', 'confidence': 0.94}]},
        )
        assert status == 200
        assert confirmed['themes'][0]['name'] == 'Retail Media'

        status, shared = request('POST', f'http://127.0.0.1:8000/api/notes/{note_id}/share')
        assert status == 200
        assert shared['is_shared'] is True

        status, results = request('GET', 'http://127.0.0.1:8000/api/search?q=retail')
        assert status == 200
        assert len(results) >= 1
    finally:
        process.terminate()
        process.wait(timeout=2)
