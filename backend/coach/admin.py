from django.contrib import admin

from .models import AgentRun, Embedding


@admin.register(Embedding)
class EmbeddingAdmin(admin.ModelAdmin):
    list_display = ('source_type', 'source_id', 'model', 'updated_at')
    list_filter = ('source_type', 'model')
    exclude = ('vector',)


@admin.register(AgentRun)
class AgentRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'kind', 'status', 'created_at')
    list_filter = ('kind', 'status')
