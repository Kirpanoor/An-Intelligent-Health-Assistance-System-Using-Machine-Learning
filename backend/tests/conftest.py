import io
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture(scope="module")
def client():
    """
    TestClient fixture for executing API tests.
    """
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sharp_image_bytes() -> bytes:
    """
    Generates a synthetic high-contrast, sharp image to pass blur checks.
    """
    img = Image.new("RGB", (250, 250), color=(240, 240, 240))
    draw = ImageDraw.Draw(img)
    # Draw high contrast geometric features to generate high Laplacian variance
    for i in range(10, 240, 20):
        draw.line([(i, 0), (i, 250)], fill=(20, 20, 20), width=3)
        draw.line([(0, i), (250, i)], fill=(20, 20, 20), width=3)
    draw.ellipse([60, 60, 190, 190], fill=(180, 50, 50), outline=(0, 0, 0), width=4)
    
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture
def blurry_image_bytes() -> bytes:
    """
    Generates a flat, blurred image to test quality rejection.
    """
    img = Image.new("RGB", (200, 200), color=(128, 128, 128))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()
