"""프로필 사진 (12/19 회의 프로필 6)

올린 사진은 그대로 두지 않고 Pillow로 다시 저장합니다.
- 가운데를 정사각형으로 잘라 256px JPEG로 줄임 (용량·화면 크기 통일)
- 다시 저장하면서 촬영 위치(GPS) 같은 EXIF 정보가 빠짐 (개인정보)
"""
import io
import uuid

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000  # 아주 큰 그림(압축 폭탄)을 열기 전에 막음
ALLOWED_FORMATS = {'JPEG', 'PNG', 'WEBP'}
SIZE = 256


class AvatarError(ValueError):
    pass


def make_avatar(upload):
    """올린 파일 → 저장할 정사각형 JPEG (ContentFile). 문제가 있으면 AvatarError"""
    if upload.size > MAX_UPLOAD_BYTES:
        raise AvatarError('사진은 5MB까지 올릴 수 있어요.')
    try:
        image = Image.open(upload)
        if image.format not in ALLOWED_FORMATS:
            raise AvatarError('JPG, PNG, WEBP 사진만 올릴 수 있어요.')
        if image.width * image.height > MAX_PIXELS:
            raise AvatarError('사진이 너무 커요. 더 작은 사진을 골라 주세요.')
        image = ImageOps.exif_transpose(image)  # 휴대폰 사진의 회전 정보를 반영한 뒤 버림
        image = ImageOps.fit(image.convert('RGB'), (SIZE, SIZE), Image.Resampling.LANCZOS)
    except AvatarError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise AvatarError('사진 파일을 읽을 수 없어요.')
    out = io.BytesIO()
    image.save(out, 'JPEG', quality=85)
    return ContentFile(out.getvalue(), name=f'{uuid.uuid4().hex}.jpg')


def avatar_url(user, request=None):
    if not user.avatar:
        return ''
    url = user.avatar.url
    return request.build_absolute_uri(url) if request else url


class AvatarView(APIView):
    """내 프로필 사진: PUT(파일 avatar, multipart)로 올리기·바꾸기, DELETE로 지우기"""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def put(self, request):
        upload = request.FILES.get('avatar')
        if not upload:
            return Response({'avatar': ['사진 파일을 골라 주세요.']}, status=status.HTTP_400_BAD_REQUEST)
        try:
            content = make_avatar(upload)
        except AvatarError as e:
            return Response({'avatar': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)
        user = request.user
        old = user.avatar.name
        user.avatar.save(content.name, content, save=False)
        user.save(update_fields=['avatar'])
        if old:
            user.avatar.storage.delete(old)
        return Response({'avatar': avatar_url(user, request)})

    def delete(self, request):
        user = request.user
        if user.avatar:
            user.avatar.delete(save=False)
            user.save(update_fields=['avatar'])
        return Response(status=status.HTTP_204_NO_CONTENT)
