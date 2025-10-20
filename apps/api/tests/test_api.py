import pytest
import asyncio
from httpx import AsyncClient
from main import app

@pytest.fixture
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
async def client():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

@pytest.mark.asyncio
async def test_health_check(client):
    """Test health check endpoint"""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"

@pytest.mark.asyncio
async def test_version(client):
    """Test version endpoint"""
    response = await client.get("/version")
    assert response.status_code == 200
    data = response.json()
    assert "version" in data

@pytest.mark.asyncio
async def test_sources_list(client):
    """Test sources list endpoint"""
    response = await client.get("/api/v1/sources")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)

@pytest.mark.asyncio
async def test_documents_list(client):
    """Test documents list endpoint"""
    response = await client.get("/api/v1/documents")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)

@pytest.mark.asyncio
async def test_ingest_local_invalid_path(client):
    """Test ingest endpoint with invalid path"""
    response = await client.post("/api/v1/ingest/local", json={
        "path": "/nonexistent/path",
        "recursive": True,
        "tags": []
    })
    # Should return 500 or handle gracefully
    assert response.status_code in [400, 500]

@pytest.mark.asyncio
async def test_chat_query_empty(client):
    """Test chat query with empty query"""
    response = await client.post("/api/v1/chat/query", json={
        "query": "",
        "filters": {}
    })
    # Should handle empty query gracefully
    assert response.status_code in [200, 400]
