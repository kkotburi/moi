from django.contrib import admin

from .models import Challenge, ChallengeComment, ChallengePost, Membership


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0


@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'category', 'creator', 'start_on', 'end_on', 'is_recruiting')
    list_filter = ('category', 'is_recruiting')
    inlines = [MembershipInline]


@admin.register(ChallengePost)
class ChallengePostAdmin(admin.ModelAdmin):
    list_display = ('id', 'challenge', 'author', 'title', 'relevance', 'created_at')
    list_filter = ('relevance',)


admin.site.register(ChallengeComment)
