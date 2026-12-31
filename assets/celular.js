// Camada de apresentação. Os únicos comandos de negócio são os da própria ficha.
(() => {
  "use strict";
  if (window.faegCelular) return;
  window.faegCelular = true;
  const estreita = matchMedia("(max-width: 740px)");
  const menu = ".st-key-menu_operacional_radio";
  const opcoes = new Map([
    ["Telefone", "tel"], ["Telefone / WhatsApp", "tel"], ["CEP", "numeric"],
    ["CPF *", "numeric"], ["Número CNH *", "numeric"], ["RENAVAM", "numeric"],
    ["E-mail", "email"], ["BUSCA GERAL", "search"]
  ]);
  const antigos = new Map();
  function ajustar(el, atributo, valor) {
    if (!el || el.getAttribute(atributo) === valor) return;
    if (!antigos.has(el)) antigos.set(el, new Map());
    const mapa = antigos.get(el);
    if (!mapa.has(atributo)) mapa.set(atributo, el.getAttribute(atributo));
    el.setAttribute(atributo, valor);
  }

  function preparar() {
    for (const el of antigos.keys()) if (!el.isConnected) antigos.delete(el);
    const abrir = document.querySelector('[data-testid="stExpandSidebarButton"]');
    ajustar(abrir, "aria-label", "Abrir menu de etapas");
    ajustar(document.querySelector('[data-testid="stSidebarCollapseButton"] button'), "aria-label", "Fechar menu de etapas");
    const ficha = document.querySelector('[class*="st-key-etapa_frete_"]');
    if (!ficha) return;
    const ordem = /st-key-etapa_frete_(\d+)\b/.exec(ficha.className);
    const cabecalho = ficha.querySelector(".tab-header-wrap");
    if (ordem && cabecalho) cabecalho.style.setProperty("--progresso", 100 * Number(ordem[1]) / 11 + "%");
    for (const el of ficha.querySelectorAll('input:not(:disabled)')) {
      const nome = el.getAttribute("aria-label");
      if (nome === "BUSCA GERAL") {
        ajustar(el, "placeholder", "Código, cliente, rota ou NF-e");
        ajustar(el, "title", "Busque por código, cliente, motorista, rota, ciclo ou NF-e");
      }
      if (el.type === "number") {
        const inteiro = /^(Ano|Prazo Pgto|QT VOLUMES|ODÔMETRO)/i.test(nome);
        ajustar(el, "inputmode", inteiro ? "numeric" : "decimal");
      } else if (opcoes.has(nome)) {
        ajustar(el, "inputmode", opcoes.get(nome));
      } else if (["Placa *", "UF", "CNPJ / CPF *", "CNPJ"].includes(nome)) {
        ajustar(el, "autocapitalize", "characters");
        ajustar(el, "spellcheck", "false");
      }
    }
  }

  // A seleção nativa já muda a etapa. Apenas recolher o menu após um toque.
  function escolher(e) {
    if (e.detail === 0 || !e.target.closest?.(menu + ' [data-testid="stRadioOption"], .st-key-inicio_faeg button')) return;
    requestAnimationFrame(() => {
      if (!estreita.matches) return;
      const fechar = document.querySelector('[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button');
      if (fechar?.offsetWidth && fechar.getBoundingClientRect().right > 0) fechar.click();
    });
  }
  function conexao() {
    const anterior = document.getElementById("faeg-sem-rede");
    if (navigator.onLine || !estreita.matches) {
      anterior?.remove();
    } else if (!anterior) {
      const aviso = document.createElement("div");
      aviso.id = "faeg-sem-rede";
      aviso.setAttribute("role", "alert");
      aviso.textContent = "Sem conexão. Aguarde e confira o último registro antes de salvar novamente.";
      document.body.append(aviso);
    }
  }

  let quadro;
  const observador = new MutationObserver(() => {
    if (!quadro) quadro = requestAnimationFrame(() => { quadro = null; preparar(); });
  });
  function ativar() {
    conexao();
    if (estreita.matches) {
      preparar();
      observador.observe(document.body, {childList: true, subtree: true});
      document.addEventListener("click", escolher, true);
    } else {
      observador.disconnect();
      cancelAnimationFrame(quadro);
      quadro = null;
      document.removeEventListener("click", escolher, true);
      for (const [el, mapa] of antigos) {
        for (const [k, v] of mapa) {
          if (v === null) el.removeAttribute(k);
          else el.setAttribute(k, v);
        }
      }
      antigos.clear();
      document.querySelector(".tab-header-wrap")?.style.removeProperty("--progresso");
    }
  }
  window.addEventListener("offline", conexao);
  window.addEventListener("online", conexao);
  estreita.addEventListener("change", ativar);
  ativar();
})();
