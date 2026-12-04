"""Provera otpremljenih slika (profil, staza, komentar, prelazak).

Upotreba u ruti:
    content_type, data = read_image_upload(request.files.get("image"))
    image = Image(content_type=content_type, data=data)
"""
from ..errors import ApiError

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB

# prvi bajtovi fajla otkrivaju pravi format, bez obzira na ime i zaglavlje koje šalje pregledač
SIGNATURES = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}


def detect_image_type(data: bytes) -> str | None:
    for signature, content_type in SIGNATURES.items():
        if data.startswith(signature):
            return content_type
    return None


def read_image_upload(file) -> tuple[str, bytes]:
    """Vraća (content_type, bajtovi) ili baca ApiError ako fajl nije JPG/PNG do 5 MB."""
    if file is None or not file.filename:
        raise ApiError(422, "image_missing", "Izaberite sliku.")

    data = file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ApiError(413, "image_too_large", "Slika može imati najviše 5 MB.")

    content_type = detect_image_type(data)
    if content_type is None:
        raise ApiError(415, "image_type", "Dozvoljene su samo JPG i PNG slike.")
    return content_type, data
