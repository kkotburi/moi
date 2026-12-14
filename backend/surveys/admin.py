from django.contrib import admin

from .models import SpendingType, SurveyAxis, SurveyQuestion, SurveyResult


@admin.register(SpendingType)
class SpendingTypeAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'summary')


class SurveyQuestionInline(admin.TabularInline):
    model = SurveyQuestion
    extra = 1


@admin.register(SurveyAxis)
class SurveyAxisAdmin(admin.ModelAdmin):
    list_display = ('order', 'name', 'left_letter', 'right_letter')
    inlines = [SurveyQuestionInline]


@admin.register(SurveyQuestion)
class SurveyQuestionAdmin(admin.ModelAdmin):
    list_display = ('order', 'axis', 'content', 'agree_letter')


@admin.register(SurveyResult)
class SurveyResultAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'spending_type', 'source')
    list_filter = ('source',)
