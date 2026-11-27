from django.conf import settings
from django.db import models


class Aula(models.Model):
    """Cada uma das 7 aulas do dia, com seu horário."""
    numero = models.PositiveSmallIntegerField("Nº da aula", unique=True)
    hora_inicio = models.TimeField("Início")
    hora_fim = models.TimeField("Fim")

    class Meta:
        ordering = ["numero"]
        verbose_name = "Aula"
        verbose_name_plural = "Aulas"

    def __str__(self):
        return f"{self.numero}ª aula ({self.hora_inicio:%H:%M} - {self.hora_fim:%H:%M})"


class Recurso(models.Model):
    """O laboratório e cada equipamento (projetor, caixa de som...)."""

    class Tipo(models.TextChoices):
        LABORATORIO = "LAB", "Laboratório"
        PROJETOR = "PROJ", "Projetor"
        CAIXA_SOM = "SOM", "Caixa de som"
        QUADRA = "QUADRA", "Quadra"
        OUTRO = "OUTRO", "Outro"

    class Status(models.TextChoices):
        DISPONIVEL = "DISP", "Disponível"
        MANUTENCAO = "MANUT", "Em manutenção"
        DANIFICADO = "DANIF", "Danificado"

    nome = models.CharField("Nome", max_length=100)
    tipo = models.CharField("Tipo", max_length=10, choices=Tipo.choices)
    patrimonio = models.CharField("Nº do patrimônio", max_length=50, blank=True)
    status = models.CharField(
        "Status", max_length=10, choices=Status.choices, default=Status.DISPONIVEL
    )

    class Meta:
        ordering = ["tipo", "nome"]
        verbose_name = "Recurso"
        verbose_name_plural = "Recursos"

    def __str__(self):
        if self.patrimonio:
            return f"{self.nome} (#{self.patrimonio})"
        return self.nome


class Agendamento(models.Model):
    """Uma reserva feita por um funcionário para uma data e uma aula."""

    class Status(models.TextChoices):
        CONFIRMADO = "CONF", "Confirmado"
        REPROVADO = "REPR", "Reprovado"
        CANCELADO = "CANC", "Cancelado"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="agendamentos",
        verbose_name="Solicitante",
    )
    data = models.DateField("Data")
    aula = models.ForeignKey(Aula, on_delete=models.PROTECT, verbose_name="Aula")
    recursos = models.ManyToManyField(
        Recurso, related_name="agendamentos", verbose_name="Recursos"
    )

    # Campos pedagógicos (só obrigatórios quando o Laboratório for escolhido)
    serie_ano = models.CharField("Série/Ano", max_length=50, blank=True)
    disciplina = models.CharField("Disciplina", max_length=100, blank=True)
    tema = models.CharField("Tema/Conteúdo", max_length=200, blank=True)
    objetivo = models.TextField("Objetivo da aula", blank=True)

    status = models.CharField(
        "Status", max_length=10, choices=Status.choices, default=Status.CONFIRMADO
    )
    motivo_reprovacao = models.TextField("Motivo da reprovação", blank=True)
    criado_em = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        ordering = ["-data", "aula__numero"]
        verbose_name = "Agendamento"
        verbose_name_plural = "Agendamentos"

    def __str__(self):
        return f"{self.data:%d/%m/%Y} - {self.aula.numero}ª aula - {self.usuario}"


class Movimentacao(models.Model):
    """Check-out (retirada) e check-in (devolução), feitos pelo ADM."""
    agendamento = models.OneToOneField(
        Agendamento, on_delete=models.CASCADE, related_name="movimentacao"
    )
    retirada_em = models.DateTimeField("Retirada", null=True, blank=True)
    devolucao_em = models.DateTimeField("Devolução", null=True, blank=True)
    quantidade_alunos = models.PositiveSmallIntegerField(
        "Quantidade de alunos", null=True, blank=True
    )
    observacoes = models.TextField("Observações", blank=True)

    class Meta:
        verbose_name = "Movimentação"
        verbose_name_plural = "Movimentações"

    def __str__(self):
        return f"Movimentação de {self.agendamento}"


class Bloqueio(models.Model):
    """Aula bloqueada pelo ADM (manutenção, formatação, evento...)."""
    data = models.DateField("Data")
    aula = models.ForeignKey(Aula, on_delete=models.PROTECT, verbose_name="Aula")
    motivo = models.CharField("Motivo", max_length=200)

    class Meta:
        ordering = ["-data", "aula__numero"]
        verbose_name = "Bloqueio"
        verbose_name_plural = "Bloqueios"
        constraints = [
            models.UniqueConstraint(fields=["data", "aula"], name="bloqueio_unico")
        ]

    def __str__(self):
        return f"{self.data:%d/%m/%Y} - {self.aula.numero}ª aula: {self.motivo}"