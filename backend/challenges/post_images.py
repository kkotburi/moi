"""게시글 사진 (12/22): 올린 사진을 확인·축소해 저장하고, 수정할 때 더하거나 지웁니다.

- 사진 처리는 프로필 사진과 같음 (common/images.py: JPG·PNG·WEBP, 한 장 5MB, EXIF 제거)
- 긴 쪽이 1280px 보다 크면 줄여서 JPEG로 저장 (화면에서 크게 볼 때도 충분한 크기)
- 글 하나에 MAX_POST_IMAGES 장까지. AI 관련도 판단에는 사진을 보내지 않음 (비용·개인정보)
"""
from django.db.models import Max
from PIL import Image
from rest_framework.exceptions import ValidationError

from common.images import ImageError, file_url, open_image, to_jpeg
from common.limits import MAX_POST_IMAGES

from .models import ChallengePostImage

MAX_SIDE = 1280


def prepare(uploads, current=0):
    """올린 파일들 → 저장할 JPEG 목록. 장수를 넘거나 읽을 수 없는 사진이 있으면 하나도 저장하지 않고 400"""
    if current + len(uploads) > MAX_POST_IMAGES:
        raise ValidationError({'images': [f'사진은 글 하나에 {MAX_POST_IMAGES}장까지 올릴 수 있어요.']})
    contents = []
    for number, upload in enumerate(uploads, start=1):
        try:
            image = open_image(upload)
        except ImageError as e:
            message = f'{number}번째 사진: {e}' if len(uploads) > 1 else str(e)
            raise ValidationError({'images': [message]})
        image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
        contents.append(to_jpeg(image))
    return contents


def save(post, contents):
    """준비한 JPEG 들을 글 뒤쪽 순서로 붙임"""
    last = post.images.aggregate(last=Max('order'))['last']
    start = 0 if last is None else last + 1
    for offset, content in enumerate(contents):
        item = ChallengePostImage(post=post, order=start + offset)
        item.image.save(content.name, content, save=False)
        item.save()


def ids_to_remove(post, raw):
    """수정 요청의 remove_images (사진 id 목록) → 이 글의 사진 queryset. 이 글의 사진이 아니면 400"""
    try:
        ids = {int(value) for value in raw}
    except (TypeError, ValueError):
        raise ValidationError({'remove_images': ['지울 사진 번호가 올바르지 않아요.']})
    images = post.images.filter(id__in=ids)
    if len(images) != len(ids):
        raise ValidationError({'remove_images': ['이 글의 사진이 아니에요.']})
    return images


def serialize(images, request=None):
    return [{'id': item.id, 'url': file_url(item.image, request)} for item in images]
