"""Unit tests for deployer"""
import pytest
from deployer.app import app

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_health(client):
    """Test health endpoint"""
    resp = client.get('/health')
    assert resp.status_code == 200
    assert resp.json['status'] == 'healthy'

def test_api_health(client):
    """Test API health"""
    resp = client.get('/api/health')
    assert resp.status_code == 200

def test_benchmarks_list(client):
    """Test benchmarks list"""
    resp = client.get('/api/benchmarks')
    assert resp.status_code == 200
    data = resp.json
    assert 'benchmarks' in data

if __name__ == '__main__':
    pytest.main([__file__, '-v'])
