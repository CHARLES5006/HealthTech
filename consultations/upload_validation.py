import os

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


MAX_UPLOAD_SIZE = 10 * 1024 * 1024
ATTACHMENT_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.webp'}
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp'}


def validate_upload(file_obj, allowed_extensions, max_size=MAX_UPLOAD_SIZE):
    if not file_obj:
        return file_obj

    if file_obj.size > max_size:
        raise ValidationError('File size cannot exceed 10MB.')

    extension = os.path.splitext(file_obj.name)[1].lower()
    if extension not in allowed_extensions:
        raise ValidationError('Unsupported file format.')

    content_type = getattr(file_obj, 'content_type', '') or ''
    if extension == '.pdf':
        file_obj.seek(0)
        header = file_obj.read(5)
        file_obj.seek(0)
        if header != b'%PDF-':
            raise ValidationError('The uploaded file is not a valid PDF.')
    elif content_type and not content_type.startswith('image/'):
        raise ValidationError('The uploaded file content does not match an image.')
    elif extension in IMAGE_EXTENSIONS:
        try:
            file_obj.seek(0)
            Image.open(file_obj).verify()
        except (UnidentifiedImageError, OSError):
            raise ValidationError('The uploaded file is not a valid image.')
        finally:
            file_obj.seek(0)

    return file_obj


def validate_attachment_upload(file_obj):
    return validate_upload(file_obj, ATTACHMENT_EXTENSIONS)


def validate_image_upload(file_obj):
    return validate_upload(file_obj, IMAGE_EXTENSIONS)
