from django.contrib import admin
from .models import Aula, Recurso, Agendamento, Movimentacao, Bloqueio

admin.site.register(Aula)
admin.site.register(Recurso)
admin.site.register(Agendamento)
admin.site.register(Movimentacao)
admin.site.register(Bloqueio)