from rest_framework import serializers

from .models import AgentRun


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
