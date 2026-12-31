/* =====================================================================
   A LISTA DE ITENS DE CADA MÊS (pedido do Fernandes, 31/12/2026): em janeiro mudam itens dos incentivos, dos indicadores
   e de performance; o mês atual mostra os pilares novos e o fechamento do mês passado, os dele.

   A planilha de segmentação que vale é a do MÊS DO PAYLOAD desenhado (MES_LABEL), nunca a do relógio: nos primeiros dias
   de janeiro o painel ainda está em dezembro (fechamento, R-MES-08) e segue com os itens de dezembro sozinho; quando o
   payload vira janeiro, a lista nova entra em todas as telas de uma vez; e o caderno do mês anterior, que é um payload de
   dezembro, continua com a de dezembro.

   caderno_planilha.js e caderno_planilha_cv.js são a lista de ATÉ a 1ª vigência daqui: NUNCA trocar o conteúdo deles por
   uma planilha nova. Para uma lista nova:
     1. gerar os dois arquivos da planilha nova com outro nome e outras constantes, por exemplo
        caderno_planilha_202701.js (CAD_PLANILHA_202701) e caderno_planilha_cv_202701.js (CAD_PLANILHA_CV_202701);
     2. pôr os dois <script> no index.html ANTES deste;
     3. acrescentar a linha em CAD_VIGENCIAS, em ordem de mês:
        {desde: '202701', planilha: CAD_PLANILHA_202701, cv: CAD_PLANILHA_CV_202701, itensGc: {}}
        (itensGc = os itens próprios de uma gerência nos incentivos, no formato do ITENS_GC_ABA do app.js; o do app.js
        vale só para a lista de hoje);
     4. item novo de agrupador novo entra também no gerador (ITENS_CADERNO, sempre no fim da tabela).
   ===================================================================== */
const CAD_VIGENCIAS = Object.freeze([]);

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
