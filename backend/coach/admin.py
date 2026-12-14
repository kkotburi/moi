from django.contrib import admin

from .models import Embedding


@admin.register(Embedding)
class EmbeddingAdmin(admin.ModelAdmin):
    list_display = ('source_type', 'source_id', 'model', 'updated_at')
    list_filter = ('source_type', 'model')
    exclude = ('vector',)
