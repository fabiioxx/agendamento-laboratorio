from django.contrib.auth import views as auth_views
from django.urls import path

from . import painel, views
from .forms import LoginADMForm

urlpatterns = [
    path("", views.agenda, name="agenda"),
    path("novo/", views.novo_agendamento, name="novo_agendamento"),

    # Login / saída do ADM
    path("entrar/", auth_views.LoginView.as_view(
        template_name="agendamentos/login.html",
        authentication_form=LoginADMForm,
        redirect_authenticated_user=True,
    ), name="entrar"),
    path("sair/", auth_views.LogoutView.as_view(next_page="agenda"), name="sair"),

    # Painel do ADM
    path("painel/", painel.painel, name="painel"),
    path("painel/<int:pk>/retirada/", painel.registrar_retirada, name="registrar_retirada"),
    path("painel/<int:pk>/devolucao/", painel.registrar_devolucao, name="registrar_devolucao"),
    path("painel/<int:pk>/reprovar/", painel.reprovar, name="reprovar"),
    path("painel/<int:pk>/cancelar/", painel.cancelar, name="cancelar"),
    path("painel/<int:pk>/apagar/", painel.apagar, name="apagar"),
    path("painel/bloquear/", painel.bloquear, name="bloquear"),
    path("painel/bloqueio/<int:pk>/remover/", painel.desbloquear, name="desbloquear"),

    # Equipamentos
    path("painel/equipamentos/", painel.equipamentos, name="equipamentos"),
    path("painel/equipamentos/novo/", painel.recurso_novo, name="recurso_novo"),
    path("painel/equipamentos/<int:pk>/editar/", painel.recurso_editar, name="recurso_editar"),
    path("painel/equipamentos/<int:pk>/status/", painel.recurso_status, name="recurso_status"),
]
