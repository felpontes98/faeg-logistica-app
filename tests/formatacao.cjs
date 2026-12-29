// Mesmo arquivo executado no Streamlit. A lista de documentos e contatos vem do pytest.
const assert = require("node:assert/strict");
const {texto, medida, exibir, decimal, dataBR} = require("../assets/formatacao.js");
const casos = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
for (const [campo, entrada, esperado] of casos.concat([
  ["UF", "sp", "SP"], ["UF", "s", "s"], ["Horário Manual (se Outros)", "1430", "14:30"],
  ["Horário Manual (se Outros)", "0800 às 1700", "08:00 às 17:00"],
  ["Horário Manual (se Outros)", "após 17h", "após 17h"],
  ["NF-E / CARGA", "000123456", "000123456"], ["Número CNH *", "00012345678", "00012345678"],
  ["RENAVAM", "00012345678", "00012345678"], ["REFERÊNCIA / COMPROVANTE", "abc1234", "abc1234"],
])) {
  assert.equal(texto(campo, entrada), esperado);
  assert.equal(texto(campo, esperado), esperado);
}
for (const [campo, bruto, visual] of [
  ["VALOR NEGOCIADO (R$)", "1500.00", "R$ 1.500,00"],
  ["RECEBIDO (R$) *", "0.05", "R$ 0,05"],
  ["% ADIANTAMENTO", "15.00", "15,00%"],
  ["QT VOLUMES", "1250", "1.250"],
  ["PESO INFORMADO (KG)", "1250.005", "1.250,005 kg"],
  ["VOLUME (M³)", "15.00", "15,00 m³"],
  ["Capacidade (KG)", "1500.50", "1.500,50 kg"],
  ["KM rota principal", "1250.10", "1.250,10 km"],
  ["Odômetro no posto (km)", "125000", "125.000 km"],
  ["MÉDIA DE REFERÊNCIA (KM/L)", "8.20", "8,20 km/L"],
  ["PREÇO DE REFERÊNCIA (R$/L)", "6.10", "R$ 6,10"],
  ["Preço por litro (R$)", "6.1234", "R$ 6,1234"],
  ["Litros", "1250.00", "1.250,00 L"],
  ["Quantidade", "12.50", "12,50"],
  ["Valor unitário (R$)", "100.50", "R$ 100,50"],
]) {
  const tipo = medida(campo);
  assert.equal(exibir(bruto, tipo), visual);
  assert.equal(decimal(visual, tipo), bruto);
}
assert.equal(medida("Ano"), null);
assert.equal(medida("Prazo Pgto (Dias)"), null);
assert.equal(exibir("", [2, "R$"]), "");
for (const [s, esperado] of [["1500", "1500"], ["15.50", "15.50"], ["0,01", "0.01"],
  ["1.500", "1500"], ["R$ 1.500,00", "1500.00"], ["R$ 0.125", null], ["12,345", null],
  ["R$ 5,00abc", null], ["1.23,10", null], ["-10", null], ["10%", null], ["1e3", null],
  ["1 2", null], ["999999999999999999", null]]) {
  assert.equal(decimal(s, [2, "R$"]), esperado);
}
assert.equal(decimal("1.234", [3, "kg"]), null);
assert.equal(decimal("1,234", [3, "kg"]), "1.234");
assert.equal(decimal("11,5", [0, "km"]), null);
assert.equal(dataBR("29122026"), "29/12/2026");
assert.equal(dataBR("29/02/2028"), "29/02/2028");
for (const s of ["29022026", "31/04/2026", "01/022026", "10126", "00012026"]) assert.equal(dataBR(s), null);
