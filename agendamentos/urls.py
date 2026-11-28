from django.urls import path

from . import painel, views

urlpatterns = [
    path("", views.agenda, name="agenda"),
    path("novo/", views.novo_agendamento, name="novo_agendamento"),

    # Painel do ADM
    path("painel/", painel.painel, name="painel"),
    path("painel/<int:pk>/retirada/", painel.registrar_retirada, name="registrar_retirada"),
    path("painel/<int:pk>/devolucao/", painel.registrar_devolucao, name="registrar_devolucao"),
    path("painel/<int:pk>/reprovar/", painel.reprovar, name="reprovar"),
    path("painel/<int:pk>/cancelar/", painel.cancelar, name="cancelar"),
    path("painel/bloquear/", painel.bloquear, name="bloquear"),
    path("painel/bloqueio/<int:pk>/remover/", painel.desbloquear, name="desbloquear"),
]
