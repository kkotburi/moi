from rest_framework import serializers

from common.limits import MAX_AMOUNT

from .models import Simulation, SimulationItem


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

    class Meta:
        model = Simulation
        fields = ('id', 'title', 'start_on', 'end_on', 'items', 'created_at')
