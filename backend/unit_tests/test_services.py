import io
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image

from app.core.config import settings
from app.services import email, embeddings, images
from conftest import FakeResponse


def test_names_and_account_type():
    assert email.format_user_name("Asha", "Rao") == "Asha Rao"
    assert email.format_user_name(None, "User") == "there"
    assert email.format_account_type(" Landlord ") == "Property Owner"
    assert email.format_account_type(None) == "Tenant"


@pytest.fixture
def posted(monkeypatch):
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs["json"])
        return FakeResponse({})
    monkeypatch.setattr(email.httpx, "post", post)
    monkeypatch.setattr(settings, "RESEND_API_KEY", "key")
    return sent


def test_send_with_template(posted, monkeypatch):
    monkeypatch.setattr(settings, "RESEND_FROM_EMAIL", "a@b.com")
    email._send_via_resend("t@x.com", template_id="tpl", variables={"A": 1}, subject="Hi")
    assert posted[0]["from"] == "a@b.com" and posted[0]["template"]["id"] == "tpl" and posted[0]["subject"] == "Hi"
    monkeypatch.setattr(settings, "RESEND_FROM_EMAIL", None)
    email._send_via_resend("t@x.com", template_id="tpl")
    assert "from" not in posted[1] and "subject" not in posted[1]


def test_send_without_template(posted):
    email._send_via_resend("t@x.com", text_body="text", html_body="<p>")
    assert posted[0]["text"] == "text" and posted[0]["html"] == "<p>"
    email._send_via_resend("t@x.com")
    assert "text" not in posted[1] and "html" not in posted[1]


def test_send_errors(monkeypatch):
    bad = httpx.HTTPStatusError("x", request=None, response=SimpleNamespace(status_code=500, text="no"))
    for error in (bad, ConnectionError("x")):
        monkeypatch.setattr(email.httpx, "post", lambda *a, error=error, **k: FakeResponse(error=error))
        with pytest.raises(email.EmailDeliveryError):
            email._send_via_resend("t@x.com")


def test_otp_emails_use_resend(posted, monkeypatch):
    email.send_password_reset_otp_email("t@x.com", "111111", 10)
    assert "111111" in posted[0]["text"]
    monkeypatch.setattr(settings, "RESEND_EMAIL_OTP_TEMPLATE_ID", "tpl")
    email.send_email_verification_otp_email("t@x.com", "222222", 10)
    assert posted[1]["template"]["variables"]["OTP"] == "222222"


def test_otp_email_without_key(monkeypatch, caplog):
    email.send_password_reset_otp_email("t@x.com", "333333", 10)
    assert "333333" in caplog.text
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with pytest.raises(email.EmailDeliveryError):
        email.send_password_reset_otp_email("t@x.com", "1", 10)


def test_account_emails(posted, monkeypatch, caplog):
    email.send_welcome_email("t@x.com", "Asha", "tenant")
    monkeypatch.setattr(settings, "RESEND_PASSWORD_CHANGED_TEMPLATE_ID", "tpl")
    email.send_password_changed_email("t@x.com", "Asha")
    assert len(posted) == 2 and "template" in posted[1]
    monkeypatch.setattr(settings, "RESEND_API_KEY", None)
    with caplog.at_level("INFO"):
        email.send_welcome_email("t@x.com", "Asha", None)
    assert "DEV WELCOME EMAIL" in caplog.text
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    email.send_welcome_email("t@x.com", "Asha", None)
    assert len(posted) == 2


def test_account_email_failure_is_swallowed(monkeypatch, caplog):
    monkeypatch.setattr(settings, "RESEND_API_KEY", "key")
    monkeypatch.setattr(email.httpx, "post", lambda *a, **k: FakeResponse(error=ConnectionError()))
    email.send_welcome_email("t@x.com", "Asha", "tenant")
    assert "email failed" in caplog.text


@pytest.mark.parametrize("rent,tier", [(12000, "affordable budget"), (22000, "mid-range"), (35000, "upper mid-range"), (35001, "premium luxury")])
def test_rent_tier(rent, tier):
    assert embeddings._rent_tier_label(rent) == tier


def test_embedding_text():
    full = SimpleNamespace(title="T", monthly_rent=10000, bedrooms=1, property_type="studio", furnishing_status=None,
                           locality=None, city=None, description=" nice ")
    text = embeddings.build_property_embedding_text(full, ["WiFi", " "])
    assert "Studio, unfurnished" in text and "Amenities: WiFi" in text and "Description: nice" in text
    bare = embeddings.build_property_embedding_text(SimpleNamespace(city="Surat"))
    assert "Location: Surat" in bare and "Amenities" not in bare and "Description" not in bare


def test_generate_embedding(fake_http, monkeypatch):
    assert embeddings.generate_embedding("  ") is None
    assert embeddings.generate_embedding("text") is None
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "key")
    status_error = httpx.HTTPStatusError("x", request=None, response=SimpleNamespace(status_code=429))
    fake_http(FakeResponse({"embedding": {"values": [1, 2]}}), FakeResponse({}), FakeResponse(error=status_error), ConnectionError())
    assert embeddings.generate_embedding("text") == [1.0, 2.0]
    assert [embeddings.generate_embedding("text") for _ in range(3)] == [None, None, None]


def test_cosine_similarity():
    assert embeddings.cosine_similarity([1, 0], [1, 0]) == pytest.approx(1.0)
    assert embeddings.cosine_similarity([1, 0], [-1, 0]) == 0.0
    assert embeddings.cosine_similarity([], [1]) == 0.0
    assert embeddings.cosine_similarity([0, 0], [1, 1]) == 0.0


def picture(mode="RGB", size=(50, 40), noise=False, **save):
    img = Image.effect_noise(size, 100).convert(mode) if noise else Image.new(mode, size)
    buf = io.BytesIO()
    img.save(buf, "PNG", **save)
    return buf.getvalue()


def test_compress_image():
    data, width, height = images.compress_image_to_webp(picture(size=(2000, 1000)))
    assert (width, height) == (1280, 640) and data[:4] == b"RIFF"
    assert images.compress_image_to_webp(picture("RGBA"))[1] == 50
    assert images.compress_image_to_webp(picture("P", transparency=0))[1] == 50
    assert images.compress_image_to_webp(picture("P"))[1] == 50
    assert images.compress_image_to_webp(picture(size=(1280, 1280), noise=True))[1] == 1280
    assert images.to_webp_data_uri(b"abc") == "data:image/webp;base64,YWJj"


def test_compress_image_errors(monkeypatch):
    for bad, message in ((b"", "empty"), (b"hello", "not a valid")):
        with pytest.raises(ValueError, match=message):
            images.compress_image_to_webp(bad)
    monkeypatch.setattr(images, "MAX_UPLOAD_BYTES", 3)
    with pytest.raises(ValueError, match="15 MB"):
        images.compress_image_to_webp(b"abcd")
