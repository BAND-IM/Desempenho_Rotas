/* Online das coberturas = só os clientes com pedido hoje ainda NÃO cobertos no mês (29/12/2026, decisão do Fernandes, a regra
   do Incentivo Q4). Os fronts de antes contavam todos os clientes com pedido. Para os antes x depois continuarem comparando
   só o que cada etapa mudou, o front ANTIGO (reconhecido pelo app.js sem a soNaoCobertos) recebe o online.json já sem os
   clientes cobertos: as caixas Online ficam iguais, e o Real + online (clientes distintos), os riscados das listas de quem
   falta, o volume e o QUALQUER não mudam. No fechamento o online fica como está (R-MES-08). */
'use strict';
const ehAppAntigo = app => !!app && !String(app).includes('function soNaoCobertos(');
function onlineSoNovos(texto, P){
  if(P.FECHAMENTO) return texto;
  const o = JSON.parse(String(texto));
  const tira = (cli, cob, fim) => { for(const r in cli || {}) for(const k in cli[r]){
    if(k === 'QUALQUER') continue;
    const ja = new Set(((cob || {})[r] || {})[k] || []);
    cli[r][k] = cli[r][k].filter(pv => !ja.has(pv));
    if(fim) fim(r, k, cli[r][k].length);
  } };
  tira(o.clientes, P.COBERTOS, (r, k, n) => { if(o.rotas && o.rotas[r]) o.rotas[r][k] = n; });
  if(o.itensCaderno) tira(o.itensCaderno.clientes, P.COBERTOS_CADERNO);
  return JSON.stringify(o);
}
module.exports = {ehAppAntigo, onlineSoNovos};
