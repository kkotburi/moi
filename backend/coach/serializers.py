from rest_framework import serializers

from .models import AgentRun


class TurnSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=['user', 'assistant'])
    content = serializers.CharField(max_length=2000, trim_whitespace=True)


class AskSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=500, trim_whitespace=True)
    history = TurnSerializer(many=True, required=False, default=list)

    def validate_history(self, value):
        if len(value) > 20:
            raise serializers.ValidationError('대화가 너무 길어요. 새 대화를 시작해 주세요.')
        return value


class AgentRunSerializer(serializers.ModelSerializer):
    step_count = serializers.SerializerMethodField()

    class Meta:
        model = AgentRun
        fields = ('id', 'kind', 'status', 'input', 'step_count', 'usage', 'created_at')

    def get_step_count(self, obj):
        return len(obj.steps)


class AgentRunDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentRun
        fields = ('id', 'kind', 'status', 'input', 'steps', 'output', 'usage', 'created_at')
