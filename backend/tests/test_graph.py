import sys
from pathlib import Path

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.graph import GraphDocumentProvider, get_document_provider


def test_local_document_provider(monkeypatch):
    monkeypatch.setenv("GRAPH_MODE", "local")
    provider = get_document_provider()
    documents = provider.list_documents()
    assert len(documents) == 2
    assert all(document["source"] == "local" for document in documents)


def test_graph_provider_requires_configuration(monkeypatch):
    monkeypatch.delenv("GRAPH_TENANT_ID", raising=False)
    monkeypatch.delenv("GRAPH_CLIENT_ID", raising=False)
    monkeypatch.delenv("GRAPH_CLIENT_SECRET", raising=False)

    provider = GraphDocumentProvider()
    try:
        provider.list_documents()
    except HTTPException as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("Graph provider accepted missing configuration")
