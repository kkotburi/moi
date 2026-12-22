"""프로필 사진 (12/19 회의 프로필 6)

올린 사진은 그대로 두지 않고 다시 저장합니다 (common/images.py: 형식·용량 확인, EXIF 제거).
가운데를 정사각형으로 잘라 256px JPEG로 줄여서 용량·화면 크기를 맞춥니다.
"""
from PIL import Image, ImageOps
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.images import ImageError, file_url, open_image, to_jpeg

SIZE = 256
AvatarError = ImageError  # 예전 이름


def make_avatar(upload):
    """올린 파일 → 저장할 정사각형 JPEG (ContentFile). 문제가 있으면 ImageError"""
    image = open_image(upload)
    return to_jpeg(ImageOps.fit(image, (SIZE, SIZE), Image.Resampling.LANCZOS))


def avatar_url(user, request=None):
    return file_url(user.avatar, request)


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
