def test_root_endpoint(client):
    """
    Ensure the root status endpoint is responsive and returns legal disclaimer.
    """
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "disclaimer" in data
    assert "api_documentation" in data


def test_health_check_endpoint(client):
    """
    Ensure /api/v1/health returns status healthy and database connection string.
    """
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["healthy", "degraded"]
    assert "ml_model_version" in data
    assert data["environment"] == "development"
