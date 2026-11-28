from django.contrib import admin

from .models import Agendamento, Aula, Bloqueio, Movimentacao, Recurso


@admin.register(Aula)
class AulaAdmin(admin.ModelAdmin):
    list_display = ["numero", "hora_inicio", "hora_fim"]


@admin.register(Recurso)
class RecursoAdmin(admin.ModelAdmin):
    list_display = ["nome", "tipo", "patrimonio", "status"]
    list_filter = ["tipo", "status"]
    list_editable = ["status"]


@admin.register(Agendamento)
class AgendamentoAdmin(admin.ModelAdmin):
    list_display = ["data", "aulas_reservadas", "solicitante", "lista_recursos", "status"]
    list_filter = ["status", "data", "aulas"]
    filter_horizontal = ["aulas", "recursos"]
    search_fields = ["solicitante", "disciplina", "tema"]
    date_hierarchy = "data"

    @admin.display(description="Aulas")
    def aulas_reservadas(self, obj):
        return obj.lista_aulas()

    @admin.display(description="Recursos")
    def lista_recursos(self, obj):
        return ", ".join(r.nome for r in obj.recursos.all())


admin.site.register(Movimentacao)


@admin.register(Bloqueio)
class BloqueioAdmin(admin.ModelAdmin):
    list_display = ["data", "aula", "motivo"]
