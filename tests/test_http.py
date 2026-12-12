from unittest.mock import Mock

import pytest
import requests

from r7_collector.core import Client, SourceError


def response(status, body=b'ok'):
    result = requests.Response()
    result.status_code = status
    result._content = body
    result.url = 'https://example.org'
    return result


def test_403_not_retried_and_evidence_retained(tmp_path):
    client = Client(tmp_path, delay=0)
    client.session.get = Mock(return_value=response(403))
    with pytest.raises(SourceError, match='403'):
        client.get('https://example.org')
    assert client.session.get.call_count == 1
    assert client.evidence[0]['status'] == 403


def test_retry_503_then_success(tmp_path, monkeypatch):
    monkeypatch.setattr('r7_collector.core.time.sleep', lambda _: None)
    client = Client(tmp_path, delay=0)
    client.session.get = Mock(side_effect=[response(503), response(200)])
    assert client.get('https://example.org').content == b'ok'
    assert len(client.evidence) == 2


def test_ssl_validation_never_disabled(tmp_path):
    client = Client(tmp_path, delay=0)
    client.session.get = Mock(side_effect=requests.exceptions.SSLError('expired'))
    with pytest.raises(SourceError, match='SSLError'):
        client.get('https://example.org')
    assert 'verify' not in client.session.get.call_args.kwargs
