"""올린 사진을 그대로 두지 않고 Pillow로 다시 저장합니다 (프로필 사진·게시판 사진 공통)

- JPG·PNG·WEBP만 받고, 한 장에 5MB, 4천만 화소까지 (아주 큰 그림·압축 폭탄을 열기 전에 막음)
- 휴대폰 사진의 회전 정보를 반영한 뒤, 다시 저장하면서 촬영 위치(GPS) 같은 EXIF 정보를 버림 (개인정보)
- 파일 이름은 무작위로 새로 정함
"""
import io
import uuid

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000
ALLOWED_FORMATS = {'JPEG', 'PNG', 'WEBP'}


class ImageError(ValueError):
    """사용자에게 그대로 보여 줄 수 있는 사진 문제"""


def open_image(upload):
    """올린 파일 → 회전을 반영한 RGB 그림. 문제가 있으면 ImageError"""
    if upload.size > MAX_UPLOAD_BYTES:
        raise ImageError('사진은 5MB까지 올릴 수 있어요.')
    try:
        image = Image.open(upload)
        if image.format not in ALLOWED_FORMATS:
            raise ImageError('JPG, PNG, WEBP 사진만 올릴 수 있어요.')
        if image.width * image.height > MAX_PIXELS:
            raise ImageError('사진이 너무 커요. 더 작은 사진을 골라 주세요.')
        return ImageOps.exif_transpose(image).convert('RGB')
    except ImageError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImageError('사진 파일을 읽을 수 없어요.')


def to_jpeg(image, quality=85):
    """그림 → 저장할 JPEG 파일 (EXIF 없음, 무작위 이름)"""
    out = io.BytesIO()
    image.save(out, 'JPEG', quality=quality)
    return ContentFile(out.getvalue(), name=f'{uuid.uuid4().hex}.jpg')


def file_url(field, request=None):
    """ImageField → 화면에서 쓸 주소 (없으면 '')"""
    if not field:
        return ''
    return request.build_absolute_uri(field.url) if request else field.url
