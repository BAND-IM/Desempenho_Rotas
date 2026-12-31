/* =====================================================================
   ITENS A PARTIR DE JANEIRO DE 2027 (pedido do Fernandes, 31/12/2026): a lista da apresentação "Premia BAND 2027".
   Escrita À MÃO a partir da apresentação, no formato de caderno_planilha.js / caderno_planilha_cv.js; quem a faz valer é o
   caderno_vigencia.js, pelo mês do payload. A lista de 2026 continua nos dois arquivos de sempre e NÃO muda.

   - Programa 'ICS GC' = o quadro de indicadores da reunião comercial (Mista e AT/Segmentada). A Venda Zero (CPI / VDZ) não é
     linha daqui: ela continua pelo grupo ICS_GC, como sempre.
   - Encerrados na virada (decisão do Fernandes): Todos a Bordo, Desafio Q4, Plus e Campari Club.
   - AINDA SEM FONTE, entram depois (decisão do Fernandes): Missões Guiadas, Imperdoáveis e Positivação. Ao chegarem,
     acrescentar a linha aqui e, se for o caso, o item no gerador.
   - Os valores em R$ de cada pilar NÃO vêm para cá: o repositório e o site são públicos.
   - Segmento de cada unidade e rota: o mesmo da planilha de 2026 (a apresentação não muda a segmentação).
   - Foco (os 5 macros e Sabores TT): segue como estava; a apresentação não trata dele.
   ===================================================================== */
const [CAD_PLANILHA_202701, CAD_PLANILHA_CV_202701] = (() => {
  const V = 'VOLUME', C = 'COBERTURA', F = 'FATURAMENTO';
  const l = (item, tipo, fonte, chave) => ({item, tipo, fonte, chave: chave || item});
  const FOCO = [l('SABORES TT', V, 'itv'), l('REFRIGERANTES', V, 'ind', 'VOL REFRIGERANTES'), l('CERVEJAS', V, 'ind', 'VOL CERVEJAS'),
    l('STILL', V, 'ind', 'VOL STILL'), l('ÁGUA MINERAL', V, 'ind', 'VOL AGUA MINERAL'), l('DEST+ART+CND', V, 'ind', 'VOL DEST+ART+CND')];
  const ICS = {
    MISTA: [l('MONSTER', C, 'ind'), l('CERVEJAS 600ML RETORNÁVEL', C, 'ind', 'CERVEJAS 600ML RETORNAVEL'),
      l('CERVEJA TOTAL', C, 'ind', 'CERVEJAS'), l('SUCOS', V, 'itv')],
    SEGMENTADA: [l('MONSTER', V, 'itv'), l('CERVEJA PREMIUM', V, 'itv'), l('REFRI SABORES ZERO', V, 'itv'), l('POWERADE', V, 'itv'),
      l('SUCOS', V, 'itv'), l('MONSTER', C, 'ind')],
  };
  const B2B = [l('B2B', C, 'itc'), l('B2B', F, 'itf')];
  const PREMIA = {
    MISTA: B2B,
    SEGMENTADA: [l('ARTD KO', V, 'itv'), l('MONSTER', C, 'ind')],
    GERENTE_SEG: [l('MONSTER', V, 'itv'), l('MONSTER', C, 'ind')],
  };
  const NN = {
    MISTA: ['PERFETTI TT', 'DREHER', 'CAMPARI', 'ARTD KO', 'APEROL', 'FINI'].map(k => l(k, C, 'ind')),
    SEGMENTADA: [l('ARTD KO', V, 'itv'), l('CAMPARI', V, 'itv'), l('APEROL', C, 'ind'), l('SKYY', C, 'itc'), l('ARTD 3 SKUS', C, 'itc')],
    // o gerente tem a cobertura de ARTD KO; o consultor e o supervisor, a de ARTD 3 SKUs (confirmado em 31/12/2026)
    GERENTE_SEG: [l('ARTD KO', V, 'itv'), l('CAMPARI', V, 'itv'), l('APEROL', C, 'ind'), l('SKYY', C, 'itc'), l('ARTD KO', C, 'ind')],
  };
  const linhas = cargo => [['ICS GC', ICS], ['PREMIA BAND', PREMIA], ['NOVOS NEGÓCIOS', NN]].flatMap(([programa, T]) =>
    ['MISTA', 'SEGMENTADA'].flatMap(segmento =>
      ((cargo === 'GERENTE COMERCIAL' && segmento === 'SEGMENTADA' && T.GERENTE_SEG) || T[segmento])
        .map(x => ({programa, segmento, cargo, ...x}))));
  const versao = 'Premia BAND 2027 (apresentação de 31/12/2026), em vigor a partir de Janeiro/27';
  const de = (P, k) => (P && P[k]) || {};
  return [
    Object.freeze({versao, ordemProgramas: ['FOCO', 'ICS GC', 'PERFORMANCE', 'NOVOS NEGÓCIOS', 'PREMIA BAND'],
      escopos: de(typeof CAD_PLANILHA !== 'undefined' && CAD_PLANILHA, 'escopos'),
      itens: [...FOCO.map(x => ({programa: 'FOCO', segmento: 'TODOS', cargo: 'TODOS', ...x})), ...linhas('GERENTE COMERCIAL'), ...linhas('SUPERVISOR')]}),
    Object.freeze({versao, escoposRota: de(typeof CAD_PLANILHA_CV !== 'undefined' && CAD_PLANILHA_CV, 'escoposRota'), itens: linhas('CONSULTOR')}),
  ];
})();
/* O que a vigência traz além da lista (caderno_vigencia.js):
   grupos    os cards de cobertura do ICS GC e de Novos Negócios em todas as telas, no lugar dos GROUPS do payload (que são os
             de 2026); sem o INCENTIVO, a aba Todos a Bordo não existe no mês
   promove   itens de cobertura da CADERNO_ITENS que viram indicador do painel (card, cascata, Executiva, Resumo, Ritmo...)
   itensGc   a lista da GERÊNCIA AT, que nos incentivos difere da do consultor e do supervisor (o ITENS_GC_ABA do app.js) */
const CAD_VIGENCIA_202701 = Object.freeze({
  desde: '202701', planilha: CAD_PLANILHA_202701, cv: CAD_PLANILHA_CV_202701,
  grupos: {ICS_GC: ['MONSTER', 'CERVEJAS 600ML RETORNAVEL', 'CERVEJAS', 'VENDAZERO'],
    NOVOS_NEG: ['PERFETTI TT', 'DREHER', 'CAMPARI', 'ARTD KO', 'APEROL', 'FINI']},
  promove: {MONSTER: 'Monster', FINI: 'Fini'},
  itensGc: {AT: Object.fromEntries([['PREMIA', 'PREMIA BAND'], ['NOVOS_NEG', 'NOVOS NEGÓCIOS']].map(([aba, prog]) => [aba,
    CAD_PLANILHA_202701.itens.filter(x => x.programa === prog && x.segmento === 'SEGMENTADA' && x.cargo === 'GERENTE COMERCIAL')]))},
});
