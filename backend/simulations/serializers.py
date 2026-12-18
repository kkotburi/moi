from rest_framework import serializers

from common.limits import MAX_AMOUNT

from .models import Simulation, SimulationItem
from .services import total_saving


class ItemInputSerializer(serializers.Serializer):
    category = serializers.IntegerField(allow_null=True, required=False, default=None)
    target_amount = serializers.IntegerField(min_value=0, max_value=MAX_AMOUNT)


class SimulationInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=50, required=False)
    start = serializers.DateField()
    end = serializers.DateField()
    items = ItemInputSerializer(many=True)


class SimulationItemSerializer(serializers.ModelSerializer):
    category_name = serializers.SerializerMethodField()
    saving = serializers.IntegerField(read_only=True)

    class Meta:
        model = SimulationItem
        fields = ('id', 'category', 'category_name', 'past_amount', 'target_amount', 'saving')

    def get_category_name(self, obj):
        return obj.category.name if obj.category else '전체'


class SimulationSerializer(serializers.ModelSerializer):
    items = SimulationItemSerializer(many=True, read_only=True)
    period_saving = serializers.SerializerMethodField()  # 저장 당시 기간의 총 절약액 (음수면 지출 증가)

    class Meta:
        model = Simulation
        fields = ('id', 'title', 'start_on', 'end_on', 'items', 'period_saving', 'created_at')

    def get_period_saving(self, obj):
        return total_saving([{'category': i.category_id, 'saving': i.saving} for i in obj.items.all()])
