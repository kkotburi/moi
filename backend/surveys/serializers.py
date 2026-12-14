from rest_framework import serializers

from .models import SpendingType, SurveyAxis, SurveyQuestion, SurveyResult


class SpendingTypeBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = SpendingType
        fields = ('id', 'code', 'name')


class SpendingTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = SpendingType
        fields = ('id', 'code', 'name', 'summary', 'description')


class SurveyAxisSerializer(serializers.ModelSerializer):
    class Meta:
        model = SurveyAxis
        fields = ('id', 'order', 'name', 'left_letter', 'left_label', 'right_letter', 'right_label')


class SurveyQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SurveyQuestion
        fields = ('id', 'order', 'axis', 'content')


class SurveyResultSerializer(serializers.ModelSerializer):
    spending_type = SpendingTypeSerializer(read_only=True)
    source_display = serializers.CharField(source='get_source_display', read_only=True)

    class Meta:
        model = SurveyResult
        fields = (
            'id', 'spending_type', 'source', 'source_display', 'axis_scores', 'reason',
            'period_start', 'period_end', 'created_at',
        )


class QuizSubmitSerializer(serializers.Serializer):
    answers = serializers.DictField(child=serializers.IntegerField())


class LedgerAnalysisSerializer(serializers.Serializer):
    start = serializers.DateField()
    end = serializers.DateField()
