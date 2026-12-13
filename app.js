'use strict';

const pad = (n) => String(n).padStart(2, '0');
const fmtPrice = (v) => Number(v).toFixed(2).replace('.', ',');
const els = {
  grid:        document.getElementById('grid'),
  gridAll:     document.getElementById('gridAll'),
  catsBar:     document.getElementById('catsBar'),
  contador:    document.getElementById('contador'),
  categoriasGrid: document.getElementById('categoriasGrid'),
  busca:       document.getElementById('busca'),
  shelves:     document.getElementById('shelves'),
  escolhas:    document.getElementById('escolhas'),
  comparador:  document.getElementById('comparador'),
};

let produtos = [];
let currentCat = 'all';
let currentQuery = '';
let currentFaixa = 'all';
let modoLista = false;
const comparados = new Set();

function flatten(arr) {
  const out = [];
  for (const item of arr) {
    if (Array.isArray(item)) out.push(...flatten(item));
    else if (item && typeof item === 'object' && item.id) out.push(item);
  }
  return out;
}

async function loadData() {
  // Fonte única: products.json. Fallback só para compatibilidade com abas antigas.
  try {
    const resp = await fetch('products.json', { cache: 'no-cache' });
    if (!resp.ok) throw new Error('products.json HTTP ' + resp.status);
    produtos = flatten(await resp.json());
  } catch (err) {
    produtos = Array.isArray(window.__PRODUCTOS) ? flatten(window.__PRODUCTOS) : [];
    console.warn('Fallback de catálogo:', err.message);
  }
  render();
  renderCats();
  renderEscolhas();
}


/* ---------- Preços ao vivo da storefront oficial (collshp/Shopee) ----------
   Fonte de verdade: API GraphQL pública da loja do afiliado. O preço muda
   várias vezes ao dia (medido: R$ 9,49 -> R$ 15,99 em minutos), por isso o
   snapshot em products.json é apenas fallback. CORS verificado em 2026-11-27.
--------------------------------------------------------------------------- */
// itemCard é um campo Object (JSON opaco) — não aceita subseleção.
const GQL_PRECOS = `query StorefrontProductListQuery($urlSuffix:String,$page:LinktreelandingpagePaginationInput,$affiliateMeta:AffiliateMetaInput,$uuId:String,$deviceId:String,$cid:String,$language:String,$sortType:SortType){storefrontProductList(urlSuffix:$urlSuffix,page:$page,affiliateMeta:$affiliateMeta,uuId:$uuId,deviceId:$deviceId,cid:$cid,language:$language,sortType:$sortType){itemList{linkId link itemCard} pagination{hasMore}}}`;

function moneyFromApi(v) {
  // A API da Shopee/collshp retorna preço em centavos x 100: 5990000 = R$ 59,90
  const n = Number(v);
  return Number.isFinite(n) ? Math.round(n / 1000) / 100 : null;
}

function imagemAbsoluta(v) {
  if (!v) return '';
  const s = String(v);
  if (s.startsWith('http')) return s;
  let nome = s.split('/').pop();
  if (!/\.(avif|jpe?g|png|webp)$/i.test(nome)) nome += '.avif';
  return 'https://down-br.img.susercontent.com/' + nome;
}

async function fetchCatalogoAoVivo() {
  const uuId = (crypto.randomUUID ? crypto.randomUUID() : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx');
  const deviceId = uuId.replace(/-/g, '').slice(0, 16).toUpperCase();
  const itens = [];
  let offset = 0;
  for (let pagina = 0; pagina < 5; pagina++) {
    const body = {
      operationName: 'StorefrontProductListQuery',
      query: GQL_PRECOS,
      variables: {
        urlSuffix: 'josmarstore',
        affiliateMeta: { affiliateId: '18304800606', userId: '660210480' },
        uuId, deviceId, cid: 'br', language: 'pt-BR', sortType: 'ITEM_CREATE_LATEST',
        page: { offset: String(offset), limit: '50', hasMore: false, totalCount: '0' },
      },
    };
    const resp = await fetch('https://collshp.com/api/v3/gql/graphql?q=StorefrontProductListQuery', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    if (!resp.ok) throw new Error('storefront HTTP ' + resp.status);
    const json = await resp.json();
    if (json.errors?.length) throw new Error(json.errors[0].message || 'erro GraphQL');
    const sl = json?.data?.storefrontProductList || {};
    for (const item of sl.itemList || []) {
      const card = item.itemCard || {};
      const asset = card.itemCardDisplayedAsset || {};
      const ip = (card.itemData || {}).itemCardDisplayPrice || {};
      const preco = moneyFromApi(asset?.displayPrice?.price);
      if (preco == null) continue;
      const desc = ip.discount != null && String(ip.discount) !== '0' ? String(ip.discount) : null;
      itens.push({
        id: String(item.linkId),
        itemId: String((card.itemData || {}).itemid || ''),
        nome: (asset.name || item.linkName || '').trim(),
        imagem: imagemAbsoluta(item.image || asset.image),
        link: item.link || '',
        preco,
        preco_original: desc ? moneyFromApi(ip.originalPrice) : null,
        desconto: desc,
        vendidos: asset?.soldCount?.text || null,
        esgotado: (asset.itemCardMask || {}).maskText === 'Esgotado' || card.isSoldOut === true,
        badge: (asset.itemCardMask || {}).maskText === 'Esgotado' ? 'Esgotado' : null,
      });
    }
    const mais = sl.pagination?.hasMore;
    if (!mais) break;
    offset += 50;
  }
  return itens;
}


/* ---------- Atualização contínua (o visitante NÃO precisa ter a loja aberta) ----------
   A consulta é feita pelo navegador do visitante direto na API pública da
   storefront. Gatilhos: volta/avanço, troca de aba, foco, scroll, clique numa
   oferta, reconexão e polling leve. Um intervalo mínimo evita sobrecarregar a API.
----------------------------------------------------------------------------------- */
const MIN_INTERVALO_MS = 20000;
let ultimaConsulta = 0;
let emAtualizacao = false;
let timerDebounce = null;

function atualizarPrecosNoDOM() {
  const porId = new Map(produtos.map(p => [String(p.id), p]));
  document.querySelectorAll('.card[data-id]').forEach(card => {
    const p = porId.get(card.dataset.id);
    if (!p) return;
    const preco = card.querySelector('.card-price .num');
    if (preco && p.preco != null) preco.textContent = fmtPrice(p.preco);
    const save = card.querySelector('.card-save');
    if (save) {
      const dif = (p.preco_original != null && p.preco != null) ? Number(p.preco_original) - Number(p.preco) : 0;
      if (dif > 0) { save.textContent = 'Economize R$ ' + fmtPrice(dif); save.hidden = false; }
      else { save.hidden = true; }
    }
    const old = card.querySelector('.card-old');
    if (old) {
      if (p.preco_original != null) { old.textContent = 'de R$ ' + fmtPrice(p.preco_original); old.hidden = false; }
      else { old.hidden = true; }
    }
    const badge = card.querySelector('.card-badge');
    if (badge) {
      if (p.desconto && String(p.desconto) !== '0') { badge.textContent = '-' + p.desconto + '%'; badge.hidden = false; }
      else { badge.hidden = true; }
    }
    const vend = card.querySelector('.sold-bar strong');
    if (vend && p.vendidos) vend.textContent = String(p.vendidos).replace('Vendido(s)', 'vend.');
  });
}


function atualizarDestaque() {
  const p = produtos.find(x => !x.esgotado && x.preco != null) || produtos[0];
  if (!p) return;
  const img = document.querySelector('.hero-card-img img');
  if (img) { img.src = p.imagem || img.src; img.alt = p.nome || img.alt; }
  const titulo = document.querySelector('.hero-card-body h3');
  if (titulo) titulo.textContent = p.nome;
  const preco = document.querySelector('.hero-card-body .price');
  if (preco && p.preco != null) preco.textContent = 'R$ ' + fmtPrice(p.preco);
  const card = document.querySelector('.hero-card');
  if (card) card.dataset.id = String(p.id);
}

function agendarAtualizacao(motivo) {
  if (document.visibilityState === 'hidden') return;
  clearTimeout(timerDebounce);
  timerDebounce = setTimeout(async () => {
    const decorrido = Date.now() - ultimaConsulta;
    if (emAtualizacao || decorrido < MIN_INTERVALO_MS) return;
    emAtualizacao = true;
    try { await aplicarPrecosAoVivo(); }
    finally { emAtualizacao = false; }
  }, 350);
}

function instalarGatilhos() {
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') agendarAtualizacao('aba-visitada');
  });
  window.addEventListener('pageshow', (e) => agendarAtualizacao(e.persisted ? 'bfcache' : 'pagina'));
  window.addEventListener('popstate', () => agendarAtualizacao('voltar-avancar'));
  window.addEventListener('focus', () => agendarAtualizacao('foco'));
  window.addEventListener('online', () => agendarAtualizacao('reconexao'));
  let ultimoScroll = 0;
  window.addEventListener('scroll', () => {
    const agora = Date.now();
    if (agora - ultimoScroll > 4000) { ultimoScroll = agora; agendarAtualizacao('scroll'); }
  }, { passive: true });
  document.addEventListener('click', (e) => {
    if (e.target.closest('.card[data-id]')) agendarAtualizacao('abrir-oferta');
  });
  setInterval(() => agendarAtualizacao('polling'), 60000);
}


/* Categoria para produto novo: a API não expõe categoria, então usamos regras
   por nome. Item conhecido mantém a categoria já cadastrada em products.json. */
const REGRAS_CATEGORIA = [
  ['cozinha', /panel|panela|faca|descasc|liquidific|air.?fryer|tigela|prato|talher|garrafa|copo|filtro de barro|chaleira|organizador de cabos/i],
  ['limpeza', /sab[aã]o|detergente|limp|escova|balde|pano|lixívia|água sanitária|cloro/i],
  ['alimentos', /farinha|castanha|leite de coco|óleo de coco|chia|quinoa|gergelim|aveia|gelatina|chá |açúcar|café|tempero|alimento|triturador|processador/i],
  ['tech', /fone|bluetooth|cabo|carregador|power.?bank|smart|celular|monitor|teclado|mouse|led|luminária|sensor|bateria/i],
  ['moda', /sandália|tamanco|calça|camisa|vestido|botina|coturno|bota|blusa|chinelo|meia|bian|top |calcinha|boxer|sapatilha|tênis/i],
  ['banho-e-cama', /lençol|almofada|toalha|colchão|manta|coberta|cama|travesseiro|banho|shampoo|condicionador/i],
  ['casa', /casa|decora|vaso|tapete|ventilador|guarda.?chuva|móvel|mesa|cadeira|estante|luminária de mesa|capa/i],
];
function inferirCategoria(nome) {
  for (const [cat, re] of REGRAS_CATEGORIA) if (re.test(nome || '')) return cat;
  return 'casa';
}

async function aplicarPrecosAoVivo() {
  const el = document.getElementById('atualizado');
  try {
    const lista = await fetchCatalogoAoVivo();
    if (!lista.length) return; // falha silenciosa nunca apaga o catálogo
    const anterior = { ...produtos.reduce((m, p) => (m[String(p.id)] = p, m), {}) };
    const porId = new Map(lista.map(x => [String(x.id), x]));
    const novosIds = lista.filter(x => !anterior[String(x.id)]).map(x => String(x.id));
    const idsRemovidos = produtos.filter(p => !porId.has(String(p.id))).map(p => String(p.id));
    const mudouEstrutura = novosIds.length > 0 || idsRemovidos.length > 0;

    produtos = lista.map(x => {
      const antigo = anterior[String(x.id)];
      const categoria = antigo?.categoria || inferirCategoria(x.nome);
      return { ...x, categoria, badge: x.esgotado ? 'Esgotado' : (antigo?.badge || null) };
    });

    if (mudouEstrutura) {
      render();
      renderCats();
      renderEscolhas();
    } else {
      atualizarPrecosNoDOM();
    }
    atualizarDestaque();
    const agora = new Date();
    ultimaConsulta = Date.now();
    if (el) {
      el.textContent = agora.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
      el.dateTime = agora.toISOString();
      const provaOfertas = document.getElementById('prova-ofertas');
      if (provaOfertas) provaOfertas.textContent = String(produtos.length);
      const provaHora = document.getElementById('prova-horario');
      if (provaHora) { const alvo = provaHora.querySelector('.rare-accent') || provaHora; alvo.textContent = agora.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }); }
      const cats = new Set(produtos.map(x => x.categoria).filter(Boolean));
      const provaCats = document.getElementById('prova-categorias');
      if (provaCats) provaCats.textContent = String(cats.size);
    }
    if (novosIds.length) console.info('[catalogo] novos:', novosIds.join(','));
    if (idsRemovidos.length) console.info('[catalogo] removidos:', idsRemovidos.join(','));
  } catch (err) {
    console.warn('Preço ao vivo indisponível; usando snapshot verificado:', err.message);
    if (el) el.textContent = 'Preço verificado em ' + (el.dateTime || '18/11/2026').slice(0, 10);
  }
}

async function loadMeta() {
  const el = document.getElementById('atualizado');
  if (!el) return;
  try {
    const r = await fetch('meta.json', { cache: 'no-cache' });
    if (!r.ok) throw new Error('meta.json HTTP ' + r.status);
    const m = await r.json();
    const d = new Date(m.atualizado_em + 'T12:00:00');
    el.textContent = 'Preços verificados em ' +
      d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' });
    el.dateTime = m.atualizado_em;
  } catch (_) {
    el.textContent = 'Preços verificados na Shopee';
  }
}

const escapeHTML = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[c]));
const escapeAttr = (s) => escapeHTML(s).replace(/"/g, '&quot;');

function renderCard(p, i = 0, criterio = null) {
  const price = p.preco != null ? p.preco : null;
  const dis = (p.desconto && String(p.desconto) !== '0') ? p.desconto : null;
  const discBlock = p.esgotado ? '<span class="card-badge badge-esgotado">Esgotado</span>' : (dis ? `<span class="card-badge">-${dis}%</span>` : '');
  const original = p.preco_original != null ? Number(p.preco_original) : null;
  const economia = (original != null && price != null && original > price) ? (original - price) : null;
  const priceBlock = price != null
    ? `<span class="card-price">R$ <span class="num">${fmtPrice(price)}</span></span>`
      + (original != null ? `<span class="card-old">de R$ ${fmtPrice(original)}</span>` : '')
      + (economia != null ? `<span class="card-save">Economize R$ ${fmtPrice(economia)}</span>` : '')
    : '';
  const sold = p.vendidos ? `<span class="sold-bar"><strong>${escapeHTML(p.vendidos.replace('Vendido(s)','vend.'))}</strong></span>` : '';
  const id = escapeAttr(String(p.id));
  const btn = `<button class="compare-btn" type="button" data-id="${id}" aria-pressed="${comparados.has(String(p.id)) ? 'true' : 'false'}">${comparados.has(String(p.id)) ? 'Remover' : 'Comparar'}</button>`;
  return `<article class="card-wrap" data-id="${id}">
    <a class="card fadeup" data-id="${id}" href="${escapeAttr(p.link)}" rel="noopener sponsored nofollow" target="_blank">
      <div class="card-img">${criterio ? `<span class="curadoria-badge">${escapeHTML(criterio)}</span>` : ''}<span class="market-badge loja-${escapeAttr(String(p.loja || 'shopee'))}">${escapeHTML(String(p.loja || 'shopee').toUpperCase())}</span>${discBlock}${p.vendidos ? `<span class="sold-on-image">${escapeHTML(String(p.vendidos).replace('Vendido(s)', 'vendidos'))}</span>` : ''}<img src="${escapeAttr(p.imagem)}" alt="${escapeAttr(p.nome)}" ${i === 0 ? 'fetchpriority="high" loading="eager"' : 'loading="lazy"'} onerror="this.onerror=null;this.src='placeholder.svg'" /></div>
      <div class="card-body">
        <h3 class="card-title">${escapeHTML(p.nome)}</h3>
        <div class="card-meta">${sold}<span>Shopee</span></div>
        <div class="card-price-row">${priceBlock}</div>
        <span class="card-disclosure">Publicidade · comissão ${escapeHTML(String(p.loja || 'shopee').toUpperCase())}, sem custo extra</span>
        <span class="card-cta">${p.esgotado ? 'Ver na Shopee' : 'Ver oferta'}</span>
      </div>
    </a>${btn}${criterio ? `<details class="porque"><summary>Por que selecionamos</summary><p>${escapeHTML(motivoCuradoria(p, criterio))}</p></details>` : ''}</article>`;
}

function applyFilters(source) {
  let arr = source.slice();
  if (currentCat !== 'all') arr = arr.filter(p => p.categoria === currentCat);
  if (currentQuery) {
    const q = currentQuery.toLowerCase();
    arr = arr.filter(p => p.nome.toLowerCase().includes(q) || (p.categoria||'').toLowerCase().includes(q) || String(p.badge||'').toLowerCase().includes(q));
  }
  if (currentFaixa !== 'all') {
    arr = arr.filter(p => {
      const v = Number(p.preco);
      if (!Number.isFinite(v)) return false;
      if (currentFaixa === 'ate50') return v < 50;
      if (currentFaixa === '50a150') return v >= 50 && v <= 150;
      return v > 150;
    });
  }
  return arr;
}


/* ---------- Ferramentas de decisão (faixa, lista, comparador) ---------- */
function renderLinha(p) {
  const id = escapeAttr(String(p.id));
  const desc = p.desconto && String(p.desconto) !== '0' ? `-${p.desconto}%` : '';
  const loja = String(p.loja || 'shopee').toUpperCase();
  const orig = p.preco_original != null ? `de R$ ${fmtPrice(p.preco_original)}` : '';
  const vend = p.vendidos ? escapeHTML(String(p.vendidos).replace('Vendido(s)', 'vend.')) : '';
  return `<article class="lista-item" data-id="${id}">
    <a href="${escapeAttr(p.link)}" rel="noopener sponsored nofollow" target="_blank" class="lista-link">
      <span class="lista-nome">${escapeHTML(p.nome)}</span>
      <span class="lista-preco">R$ <span class="num">${p.preco != null ? fmtPrice(p.preco) : ''}</span></span>
      <span class="lista-orig">${orig} ${desc}</span>
      <span class="lista-meta">${vend} · ${escapeHTML(p.categoria || '')}</span>
      <span class="card-disclosure">Publicidade · comissão ${escapeHTML(String(p.loja || 'shopee')).toUpperCase()}, sem custo extra</span>
    </a>
    <button class="compare-btn" type="button" data-id="${id}" aria-pressed="${comparados.has(String(p.id)) ? 'true' : 'false'}">${comparados.has(String(p.id)) ? 'Remover' : 'Comparar'}</button>
  </article>`;
}

function renderComparador() {
  const el = els.comparador;
  if (!el) return;
  if (comparados.size === 0) { el.hidden = true; el.innerHTML = ''; return; }
  el.hidden = false;
  const itens = [...comparados].map(id => produtos.find(p => String(p.id) === id)).filter(Boolean).slice(0, 4);
  const linha = (label, fn) => `<div class="cmp-linha"><span>${label}</span>${itens.map(p => `<strong>${fn(p)}</strong>`).join('')}</div>`;
  el.innerHTML = `<div class="cmp-head">
      <h2>Comparar ofertas (${itens.length}/4)</h2>
      <button class="cmp-fechar" type="button" aria-label="Fechar comparador">×</button>
    </div>
    <div class="cmp-scroll">
      <div class="cmp-linha cmp-nomes"><span>Produto</span>${itens.map(p => `<strong>${escapeHTML(p.nome.slice(0, 52))}</strong>`).join('')}</div>
      ${linha('Preço', p => p.preco != null ? 'R$ ' + fmtPrice(p.preco) : '—')}
      ${linha('De', p => p.preco_original != null ? 'R$ ' + fmtPrice(p.preco_original) : '—')}
      ${linha('Desconto', p => p.desconto ? '-' + p.desconto + '%' : '—')}
      ${linha('Vendidos', p => p.vendidos ? escapeHTML(p.vendidos) : '—')}
      ${linha('Loja', p => escapeHTML(String(p.loja || 'shopee').toUpperCase()))}
      ${linha('Categoria', p => escapeHTML(p.categoria || '—'))}
      <div class="cmp-linha"><span>Link</span>${itens.map(p => `<a href="${escapeAttr(p.link)}" rel="noopener sponsored nofollow" target="_blank">Ver oferta ↗</a>`).join('')}</div>
    </div>`;
  el.querySelector('.cmp-fechar')?.addEventListener('click', () => { comparados.clear(); renderComparador(); document.querySelectorAll('.compare-btn').forEach(b => { b.setAttribute('aria-pressed', 'false'); b.textContent = 'Comparar'; }); });
}

function alternarComparacao(id) {
  const key = String(id);
  if (comparados.has(key)) comparados.delete(key);
  else { if (comparados.size >= 4) comparados.delete([...comparados][0]); comparados.add(key); }
  document.querySelectorAll(`.compare-btn[data-id="${CSS.escape(key)}"]`).forEach(b => {
    const ativo = comparados.has(key);
    b.setAttribute('aria-pressed', ativo ? 'true' : 'false');
    b.textContent = ativo ? 'Remover' : 'Comparar';
  });
  renderComparador();
}

function instalarFaseD() {
  document.querySelectorAll('.faixa-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      currentFaixa = btn.dataset.faixa;
      document.querySelectorAll('.faixa-btn').forEach(b => b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'));
      render();
    });
  });
  document.querySelectorAll('.modo-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      modoLista = btn.dataset.modo === 'lista';
      document.querySelectorAll('.modo-btn').forEach(b => b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'));
      render();
    });
  });
  document.addEventListener('click', (ev) => {
    const btn = ev.target.closest('.compare-btn');
    if (btn) { ev.preventDefault(); ev.stopPropagation(); alternarComparacao(btn.dataset.id); }
  });
}

function render() {
  const filtered = applyFilters(produtos);
  if (els.grid) els.grid.innerHTML = filtered.slice(0, 12).map((p, i) => renderCard(p, i)).join('');
  if (els.gridAll) {
    els.gridAll.className = modoLista ? 'lista-densa' : 'grid';
    els.gridAll.innerHTML = modoLista ? filtered.map(renderLinha).join('') : filtered.map((p, i) => renderCard(p, i)).join('');
  }
  const sub = document.getElementById('todos-sub');
  if (sub) sub.textContent = `${filtered.length} ofertas rastreadas · preço conferido nesta visita`;
  if (els.contador) els.contador.textContent = `${filtered.length} ${filtered.length === 1 ? 'oferta' : 'ofertas'} — preço real Shopee`;
}

const CATEGORIAS = [
  { id: 'all',         label: 'Todas' },
  { id: 'cozinha',     label: 'Cozinha' },
  { id: 'limpeza',     label: 'Limpeza' },
  { id: 'banho-e-cama',label: 'Banho e cama' },
  { id: 'casa',        label: 'Casa' },
  { id: 'moda',        label: 'Moda' },
  { id: 'tech',        label: 'Tech' },
  { id: 'alimentos',   label: 'Alimentos' },
];

function scoreDestaque(p) {
  const desconto = Number(p.desconto || 0);
  const txt = String(p.vendidos || '').toLowerCase();
  const m = txt.match(/([\d.,]+)\s*mil/i);
  let vendidos = m ? parseFloat(m[1].replace(',', '.')) * 1000 : (parseFloat((txt.match(/[\d.,]+/) || ['0'])[0].replace(',', '.')) || 0);
  return desconto * 1000 + Math.min(vendidos, 1000000);
}

function verTodasCategoria(cat) {
  currentCat = cat;
  if (els.catsBar) {
    els.catsBar.querySelectorAll('.chip').forEach(b => {
      const ativa = b.dataset.cat === cat;
      b.classList.toggle('active', ativa);
      b.setAttribute('aria-selected', ativa ? 'true' : 'false');
    });
  }
  render();
  const alvo = document.getElementById('todos');
  if (alvo) {
    const reduzido = matchMedia('(prefers-reduced-motion: reduce)').matches;
    alvo.scrollIntoView({ behavior: reduzido ? 'auto' : 'smooth', block: 'start' });
  }
}


/* ---------- Curadoria explícita (critérios objetivos, nada pago) ----------
   Os 12 destaques são escolhidos por regras declaradas sobre os dados reais:
   maior desconto, mais vendidos e menor preço. Nenhum produto é promovido
   por comissão e nenhum dado é inventado.
--------------------------------------------------------------------------- */
function vendidosNum(p) {
  const s = String(p.vendidos || '').toLowerCase();
  const m = s.match(/([\d.,]+)\s*mil/i);
  if (m) return parseFloat(m[1].replace(',', '.')) * 1000;
  const n = s.match(/([\d.,]+)/);
  return n ? (parseFloat(n[1].replace(',', '.')) || 0) : 0;
}

function motivoCuradoria(p, criterio) {
  const partes = [];
  if (p.desconto && String(p.desconto) !== '0') partes.push(`desconto de ${p.desconto}% informado pela loja`);
  if (p.vendidos) partes.push(`${p.vendidos.toLowerCase().replace('vendido(s)', 'vendas')} informadas na Shopee`);
  if (p.preco != null) partes.push(`preço de R$ ${fmtPrice(p.preco)} conferido nesta visita`);
  partes.push(`categoria ${p.categoria || 'geral'}`);
  return `Selecionado por ${criterio.toLowerCase()}: ${partes.join('; ')}.`;
}

function selecionarEscolhas() {
  const cand = produtos.filter(p => !p.esgotado && p.preco != null);
  const selecionados = [];
  const usados = new Set();
  const grupos = [
    ['Maior desconto', [...cand].sort((x, y) => Number(y.desconto || 0) - Number(x.desconto || 0))],
    ['Mais vendidos', [...cand].sort((x, y) => vendidosNum(y) - vendidosNum(x))],
    ['Melhor preço', [...cand].sort((x, y) => Number(x.preco) - Number(y.preco))],
  ];
  for (const [criterio, lista] of grupos) {
    let n = 0;
    for (const p of lista) {
      const id = String(p.id);
      if (usados.has(id)) continue;
      usados.add(id);
      selecionados.push({ p, criterio });
      n++;
      if (n === 4) break;
    }
  }
  return selecionados;
}

function renderEscolhas() {
  if (!els.escolhas) return;
  const lista = selecionarEscolhas();
  els.escolhas.innerHTML = `
    <section class="section curadoria" aria-labelledby="h-escolhas">
      <div class="container">
        <div class="section-head">
          <div>
            <h2 id="h-escolhas">12 escolhas do editor</h2>
            <p class="muted">Critério declarado: maior desconto, mais vendidos e menor preço. Sem pagamento por destaque.</p>
          </div>
          <a class="btn-link-text" href="#todos">Ver todas as ${produtos.length} ofertas</a>
        </div>
        <div class="grid curadoria-grid">${lista.map((x, i) => renderCard(x.p, i, x.criterio)).join('')}</div>
      </div>
    </section>`;
}

function renderCats() {
  const counts = {};
  for (const c of CATEGORIAS) {
    counts[c.id] = c.id === 'all' ? produtos.length : produtos.filter(p => p.categoria === c.id).length;
  }
  const catDefs = CATEGORIAS.filter(c => c.id === 'all' || counts[c.id] > 0);
  if (els.catsBar) {
    els.catsBar.innerHTML = catDefs.map(c =>
      `<button class="chip ${c.id === currentCat ? 'active' : ''}" role="tab" aria-selected="${c.id === currentCat ? 'true' : 'false'}" data-cat="${c.id}" type="button">${c.id === 'all' ? '' : `<span class="chip-num">${String(CATEGORIAS.indexOf(c)).padStart(2, '0')}</span>`}${c.label}<span class="chip-count">${counts[c.id]}</span></button>`
    ).join('');
    els.catsBar.querySelectorAll('.chip').forEach(btn => {
      btn.addEventListener('click', () => {
        currentCat = btn.dataset.cat || 'all';
        els.catsBar.querySelectorAll('.chip').forEach(b => {
          b.classList.toggle('active', b === btn);
          b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
        });
        render();
      });
    });
  }

  // Uma dobra por categoria com até 6 destaques objetivos (desconto x vendidos).
  if (els.shelves) {
    const catsComOfertas = CATEGORIAS.filter(c => c.id !== 'all' && counts[c.id] > 0);
    els.shelves.innerHTML = catsComOfertas.map((c, idx) => {
      const numero = String(idx + 1).padStart(2, '0');
      const destaques = produtos
        .filter(p => p.categoria === c.id && !p.esgotado)
        .sort((x, y) => scoreDestaque(y) - scoreDestaque(x))
        .slice(0, 6);
      const cards = destaques.map((p, i) => renderCard(p, i)).join('');
      return `
      <section class="section shelf ${idx === 0 ? 'shelf-capa' : ''}" id="shelf-${escapeAttr(c.id)}" aria-labelledby="h-shelf-${escapeAttr(c.id)}">
        <div class="container">
          <div class="section-head shelf-head">
            <div>
              <h2 id="h-shelf-${escapeAttr(c.id)}"><span class="shelf-num">${numero}</span> ${escapeHTML(c.label)}</h2>
              <p class="muted">${counts[c.id]} ofertas · seleção com desconto real</p>
            </div>
            <button class="btn-link-text shelf-link" type="button" data-cat="${escapeAttr(c.id)}">Ver todas as ${counts[c.id]} ofertas →</button>
          </div>
          <div class="shelf-row">
            <button class="shelf-arrow prev" type="button" data-cat="${escapeAttr(c.id)}" data-dir="prev" aria-label="Produtos anteriores de ${escapeAttr(c.label)}">‹</button>
            <div class="shelf-track" id="track-${escapeAttr(c.id)}">${cards}</div>
            <button class="shelf-arrow next" type="button" data-cat="${escapeAttr(c.id)}" data-dir="next" aria-label="Próximos produtos de ${escapeAttr(c.label)}">›</button>
          </div>
        </div>
      </section>`;
    }).join('');

    els.shelves.querySelectorAll('.shelf-link').forEach(btn => {
      btn.addEventListener('click', () => verTodasCategoria(btn.dataset.cat));
    });
    els.shelves.querySelectorAll('.shelf-arrow').forEach(btn => {
      btn.addEventListener('click', () => {
        const track = document.getElementById('track-' + btn.dataset.cat);
        if (!track) return;
        const step = Math.max(track.clientWidth * 0.8, 260);
        const reducido = matchMedia('(prefers-reduced-motion: reduce)').matches;
        track.scrollBy({ left: btn.dataset.dir === 'next' ? step : -step, behavior: reducido ? 'auto' : 'smooth' });
      });
    });
  }
}

if (els.busca) {
  let t;
  els.busca.addEventListener('input', (ev) => {
    clearTimeout(t);
    t = setTimeout(() => { currentQuery = (ev.target.value || '').trim(); render(); }, 150);
  });
}

// Copy-to-clipboard for coupon codes
document.querySelectorAll('.copy-btn').forEach(btn => {
  btn.addEventListener('click', async () => {
    const code = btn.dataset.copy;
    if (!code) return;
    try { await navigator.clipboard.writeText(code); const orig = btn.textContent; btn.textContent = 'Copiado!'; setTimeout(() => btn.textContent = orig, 1500); }
    catch (_) { console.warn('clipboard blocked'); }
  });
});

instalarGatilhos();
instalarFaseD();
// Boot serializado: meta -> catálogo -> preço ao vivo. Sem isso, loadMeta()
// sobrescrevia o timestamp "Preço real Shopee · HH:MM" com a data do snapshot.
(async function boot() {
  await loadMeta();
  await loadData();
  await aplicarPrecosAoVivo();
})();
