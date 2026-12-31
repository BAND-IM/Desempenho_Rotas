/* =====================================================================
   A LISTA DE ITENS DE CADA MÊS (pedido do Fernandes, 31/12/2026): em janeiro mudam itens dos incentivos, dos indicadores
   e de performance; o mês atual mostra os pilares novos e o fechamento do mês passado, os dele.

   A planilha de segmentação que vale é a do MÊS DO PAYLOAD desenhado (MES_LABEL), nunca a do relógio: nos primeiros dias
   de janeiro o painel ainda está em dezembro (fechamento, R-MES-08) e segue com os itens de dezembro sozinho; quando o
   payload vira janeiro, a lista nova entra em todas as telas de uma vez; e o caderno do mês anterior, que é um payload de
   dezembro, continua com a de dezembro.

   caderno_planilha.js e caderno_planilha_cv.js são a lista de ATÉ a 1ª vigência daqui: NUNCA trocar o conteúdo deles por
   uma planilha nova. Para uma lista nova:
     1. um arquivo novo, como o caderno_planilha_202701.js, com as duas listas e a vigência (CAD_VIGENCIA_AAAAMM: desde,
        planilha, cv, grupos, promove e itensGc; o que cada campo faz está no fim daquele arquivo);
     2. o <script> dele no index.html ANTES deste;
     3. a vigência em CAD_VIGENCIAS, em ordem de mês;
     4. item novo de agrupador novo entra também no gerador (ITENS_CADERNO, sempre no fim da tabela).
   ===================================================================== */
const CAD_VIGENCIAS = Object.freeze(typeof CAD_VIGENCIA_202701 !== 'undefined' ? [CAD_VIGENCIA_202701] : []);

// 'Dezembro/26' -> '202612' ('' fora do formato)
function cadAnomes(P){
  const m = /^\s*([^/\s]+)\s*\/\s*(\d{2})\s*$/.exec((P && P.MES_LABEL) || '');
  const i = m ? ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'].indexOf(m[1].slice(0, 3).toLowerCase()) : -1;
  return i < 0 ? '' : `20${m[2]}${String(i + 1).padStart(2, '0')}`;
}
// a vigência do mês do payload (a última que já começou), ou null = a lista de caderno_planilha.js
function cadVigencia(P, lista = CAD_VIGENCIAS){
  const a = cadAnomes(P);
  return a ? lista.filter(v => v.desde <= a).sort((x, y) => x.desde < y.desde ? 1 : -1)[0] || null : null;
}

/* Os GRUPOS e os indicadores do mês (01/2027): o gerador manda os GROUPS de sempre e os itens novos na CADERNO_ITENS; aqui o
   payload recém-baixado (o do painel e o do mês anterior do Caderno) ganha os grupos da vigência e, nos itens de `promove`, o
   mesmo bloco que o gerador dá às coberturas do painel: meta e real da CADERNO_ITENS, compra do mês do COBERTOS_CADERNO e
   oportunidades = agenda de hoje menos quem já comprou. Assim as telas não sabem que o item veio de outra chave. Item sem
   meta e sem dado na rota = indisponível. Sem vigência com grupos (todo mês até dezembro/2026), nada é tocado. */
function cadAplicaVigencia(P){
  const v = cadVigencia(P);
  if(!v || !v.grupos || !P.GROUPS || P._vigencia === v.desde) return P;
  P._vigencia = v.desde;
  P.GROUPS = {VOLUME: P.GROUPS.VOLUME, ...v.grupos};
  P.COV_GRUPO = {VOLUME: P.GROUPS.VOLUME, ICS_GC: v.grupos.ICS_GC.filter(k => k !== 'VENDAZERO'), NOVOS_NEG: v.grupos.NOVOS_NEG};
  P.LABELS = {...P.LABELS, ...v.promove};
  const C = P.CADERNO_ITENS || {}, CC = P.COBERTOS_CADERNO || {};
  for(const k of Object.keys(v.promove || {})){
    const i = (C.IND_COB || []).indexOf(k);
    for(const gc in P.DATA) for(const sv in P.DATA[gc]) for(const r in P.DATA[gc][sv]){
      const x = i < 0 ? null : (((C.ROTAS || {})[r] || {}).c || [])[i], [meta, real] = x || [];
      const pct = x && meta ? Math.round(real / meta * 100) : null;
      P.DATA[gc][sv][r].indicators[k] = !x ? {meta: null, real: null, pct: null, onPace: false, gap: null, unavailable: true}
        : {meta, real, pct, onPace: pct != null && pct >= P.PACE_ONTEM_PCT,
          gap: Math.max(0, Math.ceil(meta * P.DIA_HOJE / P.TOTAL_DIAS_UTEIS) - real), unavailable: false};
      if(!x) continue;
      const pvs = (CC[r] || {})[k] || [], ja = new Set(pvs.map(String));
      if(P.COBERTOS){ P.COBERTOS[r] = P.COBERTOS[r] || {}; P.COBERTOS[r][k] = pvs; }
      if(P.OPORTUNIDADES_DIA && P.CLIENTES_HOJE){ P.OPORTUNIDADES_DIA[r] = P.OPORTUNIDADES_DIA[r] || {};
        P.OPORTUNIDADES_DIA[r][k] = (P.CLIENTES_HOJE[r] || []).filter(c => !ja.has(String(c[0]))).length; }
    }
  }
  return P;
}
// o online de hoje dos itens promovidos (itensCaderno.clientes) no lugar em que o painel lê o das coberturas
function cadAplicaVigenciaOnline(O, P){
  const v = P && cadVigencia(P), cli = O && O.itensCaderno && O.itensCaderno.clientes;
  if(!v || !v.promove || !cli || O._vigencia === v.desde) return O;
  O._vigencia = v.desde;
  for(const r in cli) for(const k of Object.keys(v.promove)) if(cli[r][k] && cli[r][k].length){
    (O.clientes[r] = O.clientes[r] || {})[k] = cli[r][k];
    (O.rotas[r] = O.rotas[r] || {})[k] = cli[r][k].length;
  }
  return O;
}
