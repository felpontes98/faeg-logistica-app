// Somente a preferência de cores deste navegador. Não dispara um rerun nem envia formulários.
(() => {
  "use strict";
  const root = document.documentElement;
  const key = "faeg.aparencia.v1";
  const sistema = matchMedia("(prefers-color-scheme: dark)");
  const opcoes = ["claro", "escuro", "auto"];
  const botoes = ".faeg-aparencia button[data-cor]";
  const controle = window.faegAparencia;
  if (controle) {
    controle.atualizar();
    return;
  }
  let escolha = "claro";
  try {
    const salvo = localStorage.getItem(key);
    if (opcoes.includes(salvo)) escolha = salvo;
  } catch { /* A escolha ainda funciona com armazenamento desabilitado. */ }

  function atualizar() {
    const modo = escolha === "auto" ? (sistema.matches ? "escuro" : "claro") : escolha;
    if (root.dataset.faegTema !== modo) root.dataset.faegTema = modo;
    document.querySelectorAll(botoes).forEach(b => {
      b.setAttribute("aria-pressed", String(b.dataset.cor === escolha));
    });
  }
  window.faegAparencia = { atualizar };
  document.addEventListener("click", event => {
    const b = event.target.closest(botoes);
    if (!b || !opcoes.includes(b.dataset.cor)) return;
    escolha = b.dataset.cor;
    try { localStorage.setItem(key, escolha); } catch { /* Preferência na aba. */ }
    atualizar();
  });
  sistema.addEventListener("change", atualizar);
  // O Streamlit substitui os botões ao passar da entrada para a barra lateral.
  new MutationObserver(changes => {
    for (const change of changes) {
      for (const node of change.addedNodes) {
        if (node.nodeType === 1 && (node.matches(botoes) || node.querySelector(botoes))) {
          atualizar();
          return;
        }
      }
    }
  }).observe(document.body, {childList:true, subtree:true});
  atualizar();
})();
