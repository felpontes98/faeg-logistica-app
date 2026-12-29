// Os controles e a gravação continuam sob responsabilidade do Streamlit.
// Não depender de IDs gerados pelo React nem atribuir HTML vindo do formulário.
(() => {
  "use strict";
  function texto(campo, original) {
    const s = original.trim();
    if (campo === "Telefone" || campo === "Telefone / WhatsApp" || campo === "Contato / Portaria") {
      const n = s.replace(/[\s().-]/g, "");
      const pais = n.startsWith("+55") || /^55\d{10,11}$/.test(n);
      const local = pais ? n.replace(/^\+?55/, "") : n;
      if (/^[1-9]\d(?:9\d{8}|[2-5]\d{7})$/.test(local))
        return (pais ? "+55 " : "") + "(" + local.slice(0, 2) + ") " + local.slice(2, -4) + "-" + local.slice(-4);
    }
    if (["CPF *", "CNPJ / CPF *", "CNPJ"].includes(campo)) {
      const id = s.replace(/[.\s/-]/g, "");
      if (campo !== "CNPJ" && /^\d{11}$/.test(id))
        return id.replace(/^(\d{3})(\d{3})(\d{3})(\d{2})$/, "$1.$2.$3-$4");
      if (campo !== "CPF *" && /^[a-zA-Z0-9]{12}\d{2}$/.test(id))
        return id.toUpperCase().replace(/^(.{2})(.{3})(.{3})(.{4})(.{2})$/, "$1.$2.$3/$4-$5");
    }
    if (campo === "Placa *") {
      const p = s.replace(/[\s-]/g, "");
      if (/^[A-Za-z]{3}\d{4}$/.test(p)) return p.slice(0, 3).toUpperCase() + "-" + p.slice(3);
      if (/^[A-Za-z]{3}\d[A-Za-z]\d{2}$/.test(p)) return p.toUpperCase();
    }
    if (campo === "CEP" && /^\d{8}$/.test(s)) return s.slice(0, 5) + "-" + s.slice(5);
    if (campo === "UF" && /^[a-z]{2}$/i.test(s)) return s.toUpperCase();
    if (campo === "Horário Manual (se Outros)") {
      const h = "([01]\\d|2[0-3]):?([0-5]\\d)";
      if (new RegExp("^" + h + "(?:\\s*(?:às|a|-|–)\\s*" + h + ")?$", "i").test(s))
        return s.replace(/(\d{2})(\d{2})/g, "$1:$2");
    }
    return original;
  }

  // [casas decimais, unidade]. Não arredondar o conteúdo do controle para exibir a máscara.
  function medida(rotulo) {
    const nome = rotulo.toUpperCase();
    if (nome === "PREÇO POR LITRO (R$)") return [4, "R$"];
    if (nome.includes("(R$")) return [2, "R$"];
    if (nome.startsWith("%")) return [2, "%"];
    if (nome.includes("(KG)")) return [nome.startsWith("PESO") ? 3 : 2, "kg"];
    if (nome.includes("(M³)")) return [2, "m³"];
    if (nome.includes("(KM/L)")) return [2, "km/L"];
    if (nome.startsWith("KM ")) return [2, "km"];
    if (nome.startsWith("ODÔMETRO")) return [0, "km"];
    if (nome === "LITROS") return [2, "L"];
    if (nome === "QUANTIDADE") return [2, ""];
    if (nome === "QT VOLUMES") return [0, ""];
    return null; // Ano, prazos e identificadores não recebem separador de milhar.
  }

  const formatos = new Map();
  function exibir(valor, [casas, unidade]) {
    const n = Number(valor);
    if (!valor || !Number.isFinite(n)) return "";
    if (!formatos.has(casas)) formatos.set(casas, new Intl.NumberFormat("pt-BR", {
      minimumFractionDigits: casas, maximumFractionDigits: casas
    }));
    const numero = formatos.get(casas).format(n);
    if (unidade === "R$") return "R$ " + numero;
    return numero + (unidade && unidade !== "%" ? " " : "") + unidade;
  }

  // Aceita colagem da apresentação brasileira ou de decimal puro. Nunca aplicar
  // fator 100 nem transformar uma fração de litro em milhares por suposição.
  function decimal(valor, [casas, unidade]) {
    let s = valor.trim();
    if (unidade === "R$") s = s.replace(/^R\$\s*/i, "");
    else if (unidade && s.toLowerCase().endsWith(unidade.toLowerCase()))
      s = s.slice(0, -unidade.length).trim();
    const grupo = /^\d{1,3}(?:\.\d{3})+(?:,\d+)?$/.test(s);
    if (grupo && !s.includes(",") && s.split(".").length === 2 && (casas >= 3 || s.startsWith("0"))) return null;
    if (grupo) s = s.replace(/\./g, "");
    if (!/^\d+(?:[.,]\d+)?$/.test(s)) return null;
    const [inteira, fracao = ""] = s.replace(",", ".").split(".");
    if (fracao.length > casas || !Number.isSafeInteger(Number(inteira + fracao))) return null;
    return fracao ? inteira + "." + fracao : inteira;
  }

  function dataBR(valor) {
    const m = /^(\d\d)(\/?)(\d\d)\2(\d{4})$/.exec(valor.trim());
    if (!m) return null;
    const [, d, , mes, ano] = m;
    const data = new Date(Date.UTC(+ano, +mes - 1, +d));
    if (data.getUTCDate() !== +d || data.getUTCMonth() !== +mes - 1 || data.getUTCFullYear() !== +ano) return null;
    return d + "/" + mes + "/" + ano;
  }

  if (typeof document === "undefined") {
    module.exports = {texto, medida, exibir, decimal, dataBR};
    return;
  }
  if (window.faegFormatacao) return;
  window.faegFormatacao = true;
  const etapa = '[class*="st-key-etapa_frete_"]';
  const numerico = 'input[data-testid="stNumberInputField"]';
  const textual = 'input[data-testid="stTextInputField"]';
  const rotulo = el => el.getAttribute("aria-label") || "";
  const definir = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;

  function editar(el, valor) {
    if (el.value === valor) return;
    definir.call(el, valor);
    el.dispatchEvent(new Event("input", {bubbles: true}));
  }

  function concluir(evento) {
    const el = evento.target;
    if (!el.matches?.(textual) || el.disabled || el.readOnly || !el.closest(etapa)) return;
    editar(el, texto(rotulo(el), el.value));
  }
  document.addEventListener("blur", concluir, true);
  document.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.isComposing) concluir(e);
  }, true);

  function aviso(el, mensagem) {
    const caixa = el.closest('[data-testid="stNumberInput"], [data-testid="stDateInput"], [data-testid="stTimeInput"]');
    if (!caixa) return;
    caixa.querySelector(".faeg-aviso-colagem")?.remove();
    const alerta = document.createElement("small");
    alerta.className = "faeg-aviso-colagem";
    alerta.setAttribute("role", "alert");
    alerta.textContent = mensagem;
    caixa.append(alerta);
    setTimeout(() => alerta.remove(), 8000);
  }

  document.addEventListener("input", e => {
    e.target.closest?.('[data-testid="stNumberInput"], [data-testid="stDateInput"], [data-testid="stTimeInput"]')
      ?.querySelector(".faeg-aviso-colagem")?.remove();
  }, true);

  document.addEventListener("paste", e => {
    const el = e.target;
    if (!el.closest?.(etapa) || el.disabled || el.readOnly || !e.clipboardData) return;
    const raw = e.clipboardData.getData("text/plain");
    const s = raw.trim();
    if (!s) return;
    if (el.matches(numerico)) {
      const tipo = medida(rotulo(el));
      if (!tipo) return;
      e.preventDefault();
      const valor = decimal(s, tipo);
      if (valor === null || (el.min && +valor < +el.min) || (el.max && +valor > +el.max)) {
        aviso(el, tipo[0] ? "Valor mantido. Cole o número sem milhar e use vírgula para os decimais. Confira os limites."
                          : "Valor mantido. Confira os limites e cole apenas números inteiros.");
        return;
      }
      editar(el, valor);
      return;
    }
    // O componente segmentado entende a data com barras e a hora compacta.
    // Encaminhar a data ao próprio widget, mantendo callbacks e calendário.
    if (!el.matches('[role="spinbutton"][contenteditable="true"]')) return;
    const data = el.closest('[data-testid="stDateInput"]');
    const hora = el.closest('[data-testid="stTimeInput"]');
    if (!data && !hora) return;
    const pronta = data ? dataBR(s) : /^(?:[01]\d|2[0-3]):?[0-5]\d$/.test(s) && s;
    if (pronta === raw) return;
    e.preventDefault();
    e.stopPropagation();
    if (!pronta) {
      aviso(el, data ? "Data mantida. Confira dia, mês e ano com quatro dígitos."
                     : "Hora mantida. Use o formato de 00:00 a 23:59.");
      return;
    }
    const dados = new DataTransfer();
    dados.setData("text/plain", pronta);
    el.dispatchEvent(new ClipboardEvent("paste", {clipboardData: dados, bubbles: true, cancelable: true}));
  }, true);

  // Um único campo, inclusive para leitores de tela. A legenda pt-BR sai
  // durante a edição. O React conserva o valor numérico, o foco e os botões.
  function atualizar() {
    for (const el of document.querySelectorAll(etapa + " " + numerico)) {
      const caixa = el.closest('[data-testid="stNumberInputContainer"]');
      const tipo = medida(rotulo(el));
      if (!caixa || !tipo) continue;
      const valor = exibir(el.value, tipo);
      if (!valor) caixa.removeAttribute("data-faeg-valor");
      else if (caixa.dataset.faegValor !== valor) caixa.dataset.faegValor = valor;
    }
  }
  let quadro;
  function agendar() {
    if (!quadro) quadro = requestAnimationFrame(() => { quadro = null; atualizar(); });
  }
  const observar = new MutationObserver(agendar);
  observar.observe(document.body, {childList: true, subtree: true, attributes: true, attributeFilter: ["value"]});
  document.addEventListener("input", agendar, true);
  document.addEventListener("focusout", agendar, true);
  agendar();
})();
