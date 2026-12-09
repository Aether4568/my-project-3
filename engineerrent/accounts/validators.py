import os
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


def validate_uploaded_image(uploaded_file):
    """Validate uploaded image extension, size, and binary image integrity."""
    if not uploaded_file:
        return uploaded_file

    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f"Unsupported image format '{ext}'. Allowed formats: {', '.join(settings.ALLOWED_IMAGE_EXTENSIONS)}."
        )

    if uploaded_file.size > settings.MAX_UPLOAD_IMAGE_SIZE_BYTES:
        raise ValidationError(
            f"Image file size must not exceed {settings.MAX_UPLOAD_IMAGE_SIZE_MB} MB."
        )

    try:
        uploaded_file.seek(0)
        data = uploaded_file.read()
        img = Image.open(BytesIO(data))
        img.verify()
        uploaded_file.seek(0)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError('Uploaded file is not a valid image.') from exc

    return uploaded_file
