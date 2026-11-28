/* Calendário mensal simples, sem dependências.
 *
 *   criarCalendario(elemento, {
 *     selecionado: "2026-12-05",          // dia marcado (aaaa-mm-dd)
 *     hoje: "2026-11-28",
 *     marcas: {"2026-12-05": {n: 2, b: false}},  // bolinhas: n = agendamentos, b = bloqueio
 *     bloquearPassado: true,              // desabilita dias passados
 *     bloquearFimDeSemana: true,          // desabilita sábado e domingo
 *     aoEscolher: function (iso) { ... }
 *   });
 */
(function () {
  var MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
               "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
  var SEMANA = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];

  function iso(d) {
    var m = String(d.getMonth() + 1).padStart(2, "0");
    var dia = String(d.getDate()).padStart(2, "0");
    return d.getFullYear() + "-" + m + "-" + dia;
  }
  function deIso(texto) {
    var p = texto.split("-");
    return new Date(+p[0], +p[1] - 1, +p[2]);
  }

  window.criarCalendario = function (el, op) {
    op = op || {};
    var marcas = op.marcas || {};
    var hoje = op.hoje || iso(new Date());
    var selecionado = op.selecionado || null;
    var base = deIso(selecionado || hoje);
    var ano = base.getFullYear(), mes = base.getMonth();

    function desenhar() {
      var html = '<div class="cal-cabecalho">' +
        '<div class="cal-mes"><span class="icone-cal">📅</span>' + MESES[mes] + " " + ano + "</div>" +
        '<div class="cal-nav">' +
        '<button type="button" data-nav="-1" aria-label="Mês anterior">‹</button>' +
        '<button type="button" data-nav="1" aria-label="Próximo mês">›</button></div></div>' +
        '<div class="cal-grade">';
      SEMANA.forEach(function (s) { html += '<div class="cal-semana">' + s + "</div>"; });

      var primeiro = new Date(ano, mes, 1).getDay();
      var totalDias = new Date(ano, mes + 1, 0).getDate();
      for (var i = 0; i < primeiro; i++) html += "<div></div>";

      for (var d = 1; d <= totalDias; d++) {
        var data = new Date(ano, mes, d);
        var chave = iso(data);
        var fds = data.getDay() === 0 || data.getDay() === 6;
        var passado = chave < hoje;
        var classes = ["cal-dia"];
        if (fds) classes.push("fds");
        if (passado) classes.push("passado");
        if (chave === hoje) classes.push("hoje");
        if (chave === selecionado) classes.push("selecionado");
        var desabilitado = (op.bloquearPassado && passado) || (op.bloquearFimDeSemana && fds);
        var m = marcas[chave];
        var ponto = "";
        if (m && m.n) ponto = '<i class="ponto" title="' + m.n + ' agendamento(s)"></i>';
        else if (m && m.b) ponto = '<i class="ponto bloq" title="Aula bloqueada"></i>';
        html += '<button type="button" class="' + classes.join(" ") + '" data-dia="' + chave + '"' +
          (desabilitado ? " disabled" : "") + "><span>" + d + "</span>" + ponto + "</button>";
      }
      html += "</div>";
      el.innerHTML = html;
    }

    el.addEventListener("click", function (e) {
      var nav = e.target.closest("[data-nav]");
      if (nav) {
        mes += +nav.dataset.nav;
        if (mes < 0) { mes = 11; ano--; }
        if (mes > 11) { mes = 0; ano++; }
        desenhar();
        return;
      }
      var dia = e.target.closest("[data-dia]");
      if (dia && !dia.disabled) {
        selecionado = dia.dataset.dia;
        desenhar();
        if (op.aoEscolher) op.aoEscolher(selecionado);
      }
    });

    desenhar();
  };
})();
