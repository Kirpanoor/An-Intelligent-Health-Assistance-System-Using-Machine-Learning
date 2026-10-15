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
    Generates a synthetic high-contrast, sharp lesion photograph.
    """
    img = Image.new("RGB", (250, 250), color=(220, 175, 140))
    draw = ImageDraw.Draw(img)
    for i in range(10, 240, 15):
        draw.line([(i, 0), (i, 250)], fill=(60, 30, 20), width=2)
        draw.line([(0, i), (250, i)], fill=(60, 30, 20), width=2)
    draw.ellipse([60, 60, 190, 190], fill=(110, 55, 45), outline=(40, 20, 15), width=4)
    
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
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
