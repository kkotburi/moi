from rest_framework import permissions


class IsAuthorOrReadOnly(permissions.BasePermission):
    """읽기는 누구나, 수정·삭제는 글쓴이(author 또는 creator)만."""

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        owner = getattr(obj, 'author', None) or getattr(obj, 'creator', None)
        return owner == request.user
