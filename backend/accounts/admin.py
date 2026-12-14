from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'nickname', 'email', 'spending_type', 'is_staff')
    fieldsets = UserAdmin.fieldsets + (
        ('모이', {'fields': ('nickname', 'bio', 'spending_type', 'followings')}),
    )
