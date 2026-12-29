// Contrato de redimensionamento em memória. Nenhuma dependência externa.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const eventos = {};
const media = { matches: false, addEventListener: (k, fn) => eventos[k] = fn };
const tela = { addEventListener: (k, fn) => eventos[k] = fn };
const atributos = new Map([["aria-label", "Telefone / WhatsApp"], ["inputmode", "text"]]);
const campo = {
  value: "(11) 90000-0000", isConnected: true,
  getAttribute: k => atributos.get(k) ?? null,
  setAttribute: (k, v) => atributos.set(k, v),
  removeAttribute: k => atributos.delete(k)
};
const cabecalho = { style: {
  setProperty(k, v) { this[k] = v; },
  removeProperty(k) { delete this[k]; }
} };
const ficha = { className: "st-key-etapa_frete_11",
  querySelector: () => cabecalho, querySelectorAll: () => [campo] };
let alerta, clique;
const document = {
  querySelector: s => s.includes("st-key-etapa") ? ficha : s === ".tab-header-wrap" ? cabecalho : null,
  body: { append(el) { alerta = el; } },
  createElement: () => ({ setAttribute() {}, remove() { alerta = undefined; } }),
  getElementById: () => alerta,
  addEventListener(k, fn) { assert.equal(k, "click"); clique = fn; },
  removeEventListener(k, fn) { if (clique === fn) clique = undefined; }
};
const navigator = { onLine: true };
const contexto = { window: tela, document, navigator, matchMedia: () => media,
  cancelAnimationFrame() {}, MutationObserver: class { observe() {} disconnect() {} } };
const js = fs.readFileSync("assets/celular.js", "utf8");
vm.runInNewContext(js, contexto);
assert.equal(atributos.get("inputmode"), "text");
assert.equal(clique, undefined);
media.matches = true;
eventos.change();
assert.equal(atributos.get("inputmode"), "tel");
assert.equal(cabecalho.style["--progresso"], "100%");
assert.equal(typeof clique, "function");
navigator.onLine = false;
eventos.offline();
assert.match(alerta.textContent, /Sem conexão/);
navigator.onLine = true;
eventos.online();
assert.equal(alerta, undefined);
media.matches = false;
eventos.change();
assert.equal(campo.value, "(11) 90000-0000");
assert.equal(atributos.get("inputmode"), "text");
assert.equal(cabecalho.style["--progresso"], undefined);
assert.equal(clique, undefined);
