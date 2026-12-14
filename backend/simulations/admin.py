from django.contrib import admin

from .models import Simulation, SimulationItem


class SimulationItemInline(admin.TabularInline):
    model = SimulationItem
    extra = 0


@admin.register(Simulation)
class SimulationAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'title', 'start_on', 'end_on')
    inlines = [SimulationItemInline]
