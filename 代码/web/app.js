/* Pixiv 漫画采集 · 前端逻辑
 * 与 server.py 的约定:
 *   GET  /api/config
 *   POST /api/connect
 *   POST /api/preview
 *   POST /api/download  → job_id
 *   GET  /api/jobs/{id}
 *   POST /api/jobs/{id}/cancel
 *   POST /api/open-output
 */

(() => {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const els = {
    accountState: $('#accountState'),
    settingsBtn: $('#settingsBtn'),
    appearanceBtn: $('#appearanceBtn'),
    appearancePop: $('#appearancePop'),
    appearanceBody: $('#appearanceBody'),
    appearanceReset: $('#appearanceReset'),
    presetName: $('#presetName'),
    presetSaveBtn: $('#presetSaveBtn'),
    presetList: $('#presetList'),
    presetHint: $('#presetHint'),
    appSettings: $('#appSettings'),
    appSettingsClose: $('#appSettingsClose'),
    menuPrefsBrowse: $('#menuPrefsBrowse'),
    menuPrefsMain: $('#menuPrefsMain'),
    appBg: $('#appBg'),
    bgPop: $('#bgPop'),
    bgPick: $('#bgPick'),
    bgFile: $('#bgFile'),
    bgClear: $('#bgClear'),
    bgBlur: $('#bgBlur'),
    bgBlurVal: $('#bgBlurVal'),
    glassBlur: $('#glassBlur'),
    glassBlurVal: $('#glassBlurVal'),
    maskBlur: $('#maskBlur'),
    maskBlurVal: $('#maskBlurVal'),
    fontBtn: $('#fontBtn'),
    fontMenu: $('#fontMenu'),
    fontLabel: $('#fontLabel'),
    cardAlpha: $('#cardAlpha'),
    cardAlphaVal: $('#cardAlphaVal'),
    btnAlpha: $('#btnAlpha'),
    btnAlphaVal: $('#btnAlphaVal'),
    bgState: $('#bgState'),
    shell: $('.shell'),
    railCollapse: $('#railCollapse'),
    railExpand: $('#railExpand'),
    accountPopHint: $('#accountPopHint'),
    keySource: $('#keySource'),
    tokenInput: $('#tokenInput'),
    toggleToken: $('#toggleToken'),
    rememberKey: $('#rememberKey'),
    connectBtn: $('#connectBtn'),
    connectNote: $('#connectNote'),
    extractKeyBtn: $('#extractKeyBtn'),
    autoLoginBtn: $('#autoLoginBtn'),
    depSummary: $('#depSummary'),
    installDepsBtn: $('#installDepsBtn'),
    recheckDepsBtn: $('#recheckDepsBtn'),
    depStatusText: $('#depStatusText'),
    depLog: $('#depLog'),
    autoLoginHint: $('#autoLoginHint'),
    inspectLocalBtn: $('#inspectLocalBtn'),
    inputDialog: $('#inputDialog'),
    inputClose: $('#inputClose'),
    inputRescan: $('#inputRescan'),
    inputOpen: $('#inputOpen'),
    inputPickTemp: $('#inputPickTemp'),
    inputTempFile: $('#inputTempFile'),
    inputStatus: $('#inputStatus'),
    inputFilters: $('#inputFilters'),
    inputSearch: $('#inputSearch'),
    inputList: $('#inputList'),
    inputDetail: $('#inputDetail'),
    inputRootPath: $('#inputRootPath'),
    singleIdInput: $('#singleIdInput'),
    singleExtractBtn: $('#singleExtractBtn'),
    singleNote: $('#singleNote'),
    singleRawRow: $('#singleRawRow'),
    singleRawBtn: $('#singleRawBtn'),
    rawDialog: $('#rawDialog'),
    rawDialogTitle: $('#rawDialogTitle'),
    rawDialogClose: $('#rawDialogClose'),
    rawDialogHint: $('#rawDialogHint'),
    rawJson: $('#rawJson'),
    rawCopyBtn: $('#rawCopyBtn'),
    residueDialog: $('#residueDialog'),
    residueDialogClose: $('#residueDialogClose'),
    residueHint: $('#residueHint'),
    residueExposure: $('#residueExposure'),
    residueKeys: $('#residueKeys'),
    residueEvidence: $('#residueEvidence'),
    residueDetails: $('#residueDetails'),
    residueDetailsSummary: $('#residueDetailsSummary'),
    residueFields: $('#residueFields'),
    residueCopyBtn: $('#residueCopyBtn'),
    residuePixivLink: $('#residuePixivLink'),
    autoLoginStatus: $('#autoLoginStatus'),
    libraryBtn: $('#libraryBtn'),
    libraryDialog: $('#libraryDialog'),
    libraryClose: $('#libraryClose'),
    libSearch: $('#libSearch'),
    libSource: $('#libSource'),
    libType: $('#libType'),
    libR18: $('#libR18'),
    libHit: $('#libHit'),
    libTagBox: $('#libTagBox'),
    libTagSummary: $('#libTagSummary'),
    libTagMenu: $('#libTagMenu'),
    libAuthor: $('#libAuthor'),
    libSession: $('#libSession'),
    libSort: $('#libSort'),
    libGroup: $('#libGroup'),
    libRefresh: $('#libRefresh'),
    libSelectAll: $('#libSelectAll'),
    libDeleteSelected: $('#libDeleteSelected'),
    libSummary: $('#libSummary'),
    libStats: $('#libStats'),
    libGroups: $('#libGroups'),
    libEmpty: $('#libEmpty'),
    libMore: $('#libMore'),
    libViewer: $('#libViewer'),
    libViewerTitle: $('#libViewerTitle'),
    libViewerMeta: $('#libViewerMeta'),
    libViewerLeftBody: $('#libViewerLeftBody'),
    libViewerMetadata: $('#libViewerMetadata'),
    libViewerMetaState: $('#libViewerMetaState'),
    libViewerImg: $('#libViewerImg'),
    libViewerPrev: $('#libViewerPrev'),
    libViewerNext: $('#libViewerNext'),
    libViewerThumbs: $('#libViewerThumbs'),
    libViewerClose: $('#libViewerClose'),
    libViewerFolder: $('#libViewerFolder'),
    libViewerPixiv: $('#libViewerPixiv'),
    libViewerDelete: $('#libViewerDelete'),
    libViewerCounter: $('#libViewerCounter'),
    libViewerTags: $('#libViewerTags'),
    keyDialog: $('#keyDialog'),
    keyDialogClose: $('#keyDialogClose'),
    extractOpenBtn: $('#extractOpenBtn'),
    extractPasteBtn: $('#extractPasteBtn'),
    extractLoginLink: $('#extractLoginLink'),
    extractCode: $('#extractCode'),
    extractStatus: $('#extractStatus'),
    extractFinishBtn: $('#extractFinishBtn'),
    keySourceList: $('#keySourceList'),
    refreshSourcesBtn: $('#refreshSourcesBtn'),
    tabWorks: $('#tabWorks'),
    tabRelated: $('#tabRelated'),
    tabAuthor: $('#tabAuthor'),
    panelAuthor: $('#panelAuthor'),
    authorInput: $('#authorInput'),
    tabBrowse: $('#tabBrowse'),
    browseWindow: $('#browseWindow'),
    browseSources: $('#browseSources'),
    browseStatus: $('#browseStatus'),
    browseFeed: $('#browseFeed'),
    browseTagRow: $('#browseTagRow'),
    browseMoreBtn: $('#browseMoreBtn'),
    browsePager: $('#browsePager'),
    browseModeSelect: $('#browseModeSelect'),
    browsePageSizeSelect: $('#browsePageSizeSelect'),
    browseFootHint: $('#browseFootHint'),
    browseCloseBtn: $('#browseCloseBtn'),
    browseRefreshBtn: $('#browseRefreshBtn'),
    browseRankingMode: $('#browseRankingMode'),
    browseFilters: $('#browseFilters'),
    browseOnlyNew: $('#browseOnlyNew'),
    browseOnlyAi: $('#browseOnlyAi'),
    browseR18: $('#browseR18'),
    excludeR18G: $('#excludeR18G'),
    browseScanBtn: $('#browseScanBtn'),
    browseClearScan: $('#browseClearScan'),
    browseBlockedBtn: $('#browseBlockedBtn'),
    mainScanBtn: $('#mainScanBtn'),
    refreshResultsBtn: $('#refreshResultsBtn'),
    browseScanStatus: $('#browseScanStatus'),
    browseTopBtn: $('#browseTopBtn'),
    browseSentinel: $('#browseSentinel'),
    browseMenu: $('#browseMenu'),
    browseDetail: $('#browseDetail'),
    browseJob: $('#browseJob'),
    browseJobText: $('#browseJobText'),
    browseJobBar: $('#browseJobBar'),
    browseJobStop: $('#browseJobStop'),
    browseAutoScan: $('#browseAutoScan'),
    bdBookmark: $('#bdBookmark'),
    bdFollow: $('#bdFollow'),
    bdTitle: $('#bdTitle'),
    bdThumb: $('#bdThumb'),
    bdThumbBtn: $('#bdThumbBtn'),
    bdMeta: $('#bdMeta'),
    bdVerdict: $('#bdVerdict'),
    bdTags: $('#bdTags'),
    bdView: $('#bdView'),
    bdDownload: $('#bdDownload'),
    bdPick: $('#bdPick'),
    bdCopyTags: $('#bdCopyTags'),
    bdClose: $('#bdClose'),
    browseViewer: $('#browseViewer'),    bvTitle: $('#bvTitle'),
    bvMeta: $('#bvMeta'),
    bvImg: $('#bvImg'),
    bvPrev: $('#bvPrev'),
    bvNext: $('#bvNext'),
    bvThumbs: $('#bvThumbs'),
    bvTags: $('#bvTags'),
    bvAuthor: $('#bvAuthor'),
    bvSelect: $('#bvSelect'),
    bvClose: $('#bvClose'),
    stopAllBtn: $('#stopAllBtn'),
    idActionSwitch: $('#idActionSwitch'),
    idActionSimilar: $('#idActionSimilar'),
    idActionExact: $('#idActionExact'),
    similarTagOptions: $('#similarTagOptions'),
    relatedOptions: $('#relatedOptions'),
    relatedBatch: $('#relatedBatch'),
    relatedStartBtn: $('#relatedStartBtn'),
    relatedNextBtn: $('#relatedNextBtn'),
    relatedNextTop: $('#relatedNextTop'),
    panelWorks: $('#panelWorks'),
    panelTag: $('#panelTag'),
    panelSimilar: $('#panelSimilar'),
    tagInput: $('#tagInput'),
    tagChips: $('#tagChips'),
    clearTagsBtn: $('#clearTagsBtn'),
    tagHistoryWrap: $('#tagHistoryWrap'),
    tagHistory: $('#tagHistory'),
    tagHistoryClear: $('#tagHistoryClear'),
    saveTagsBtn: $('#saveTagsBtn'),
    idInput: $('#idInput'),
    idChips: $('#idChips'),
    idHistoryWrap: $('#idHistoryWrap'),
    idHistory: $('#idHistory'),
    idHistoryClear: $('#idHistoryClear'),
    saveIdsBtn: $('#saveIdsBtn'),
    idNote: $('#idNote'),
    includeRelated: $('#includeRelated'),
    seedTagLimit: $('#seedTagLimit'),
    r18Seg: $('#r18Seg'),
    filterToggle: $('#filterToggle'),
    filterBody: $('#filterBody'),
    sortSelect: $('#sortSelect'),
    limitSelect: $('#limitSelect'),
    pagesSelect: $('#pagesSelect'),
    bookmarkInput: $('#bookmarkInput'),
    concurrencyInput: $('#concurrencyInput'),
    concurrencyOut: $('#concurrencyOut'),
    skipExisting: $('#skipExisting'),
    scanBtn: $('#scanBtn'),
    scanState: $('#scanState'),
    resultSummary: $('#resultSummary'),
    wsTitle: $('#wsTitle'),
    seedNote: $('#seedNote'),
    selectAllWrap: $('#selectAllWrap'),
    selectAll: $('#selectAll'),
    selectAllLabel: $('#selectAllLabel'),
    saveSearchBtn: $('#saveSearchBtn'),
    savedRow: $('#savedRow'),
    savedChips: $('#savedChips'),
    seedPreview: $('#seedPreview'),
    seedGrid: $('#seedGrid'),
    seedPreviewState: $('#seedPreviewState'),
    aiScanToggle: $('#aiScanToggle'),
    aiScanStatus: $('#aiScanStatus'),
    aiScanStopBtn: $('#aiScanStopBtn'),
    scanMetrics: $('#scanMetrics'),
    scanBatchValue: $('#scanBatchValue'),
    scanDownloadValue: $('#scanDownloadValue'),
    scanHitValue: $('#scanHitValue'),
    scanProgressValue: $('#scanProgressValue'),
    scanFolderRow: $('#scanFolderRow'),
    openScanFolderBtn: $('#openScanFolderBtn'),
    scanSessionHint: $('#scanSessionHint'),
    scanPanel: $('#scanPanel'),
    scanPanelSummary: $('#scanPanelSummary'),
    scanBackBtn: $('#scanBackBtn'),
    scanConfirm: $('#scanConfirm'),
    scanConfirmGrid: $('#scanConfirmGrid'),
    scanConfirmSummary: $('#scanConfirmSummary'),
    scanConfirmStart: $('#scanConfirmStart'),
    scanConfirmCancel: $('#scanConfirmCancel'),
    scanConfirmClose: $('#scanConfirmClose'),
    scanBarFill: $('#scanBarFill'),
    scanProgressText: $('#scanProgressText'),
    scanSpeedText: $('#scanSpeedText'),
    scanHits: $('#scanHits'),
    scanHitsEmpty: $('#scanHitsEmpty'),
    scanHitHint: $('#scanHitHint'),
    scanLogWrap: $('#scanLogWrap'),
    scanLog: $('#scanLog'),
    scanBatchSelect: $('#scanBatchSelect'),
    scanHistoryBtn: $('#scanHistoryBtn'),
    networkBtn: $('#networkBtn'),
    settingsDialog: $('#settingsDialog'),
    settingsClose: $('#settingsClose'),
    proxyMode: $('#proxyMode'),
    proxyUrl: $('#proxyUrl'),
    runSpeedtestBtn: $('#runSpeedtestBtn'),
    speedtestStatus: $('#speedtestStatus'),
    speedResults: $('#speedResults'),
    downloadTimeout: $('#downloadTimeout'),
    downloadLimit: $('#downloadLimit'),
    apiInterval: $('#apiInterval'),
    defaultBatch: $('#defaultBatch'),
    maxBatches: $('#maxBatches'),
    maxDisk: $('#maxDisk'),
    notifyHits: $('#notifyHits'),
    saveSettingsBtn: $('#saveSettingsBtn'),
    settingsStatus: $('#settingsStatus'),
    historyDialog: $('#historyDialog'),
    historyClose: $('#historyClose'),
    historySessions: $('#historySessions'),
    historyDetail: $('#historyDetail'),
    historyBackBtn: $('#historyBackBtn'),
    historySummary: $('#historySummary'),
    historySearch: $('#historySearch'),
    historyLevel: $('#historyLevel'),
    historyExportCsv: $('#historyExportCsv'),
    historyExportJson: $('#historyExportJson'),
    historyOpenFolder: $('#historyOpenFolder'),
    historyHits: $('#historyHits'),
    historyEmpty: $('#historyEmpty'),
    historyMore: $('#historyMore'),
    historyCount: $('#historyCount'),
    cardMenu: $('#cardMenu'),
    retryFailedBtn: $('#retryFailedBtn'),
    emptyState: $('#emptyState'),
    filterEmpty: $('#filterEmpty'),
    gridPager: $('#gridPager'),
    pageModeSelect: $('#pageModeSelect'),
    pageSizeSelect: $('#pageSizeSelect'),
    topCancelBtn: $('#topCancelBtn'),
    topRetryBtn: $('#topRetryBtn'),
    grid: $('#grid'),
    dock: $('#dock'),
    speedValue: $('#speedValue'),
    speedPages: $('#speedPages'),
    speedWorks: $('#speedWorks'),
    speedEta: $('#speedEta'),
    spark: $('#spark'),
    sparkNote: $('#sparkNote'),
    barFill: $('#barFill'),
    pageCounter: $('#pageCounter'),
    byteCounter: $('#byteCounter'),
    downloadTopBtn: $('#downloadTopBtn'),
    topProgress: $('#topProgress'),
    topSpeed: $('#topSpeed'),
    topMeta: $('#topMeta'),
    topProgressFill: $('#topProgressFill'),
    onlyAiToggle: $('#onlyAiToggle'),
    cancelBtn: $('#cancelBtn'),
    openOutputBtn: $('#openOutputBtn'),
    openOutputTop: $('#openOutputTop'),
    currentList: $('#currentList'),
    logWrap: $('#logWrap'),
    jobLog: $('#jobLog'),
    toast: $('#toast'),
  };

  const WORK_TYPES = new Set(['manga', 'illust', 'all']);
  const SORTS = new Set(['date', 'popular']);
  const SAVED_KEY = 'pixiv-collector-saved-searches';
  // 与后端 api_download 的上限保持一致
  const DOWNLOAD_LIMIT = 500;
  const GENERIC_TAGS = new Set([
    'イラスト', 'オリジナル', '漫画', 'マンガ', '插画', '原创', '原创插画',
    'r-18', 'r18', 'r-18g', 'r18g', '女の子', '男の子', '女の子一人', '男の子一人',
    'ai生成', 'ai', 'aiイラスト', 'ai-generated', '健全', '全年齢', 'pixiv',
    'ファンボックス', 'fanbox', '落書き', 'らくがき', 'キャラクター', 'アニメ',
    'クリスタ', 'clip studio', 'sai', 'photoshop', 'procreate', 'アナログ', 'デジタル',
  ]);

  const state = {
    connected: false,
    user: null,
    mode: 'tag',
    relatedSession: null,
    relatedBatchNo: 0,
    relatedExhausted: false,
    relatedBusy: false,
    nextBusy: false,
    tagCursor: '',
    itemsMode: 'tag',
    library: {
      items: [],
      total: 0,
      offset: 0,
      limit: 60,
      loading: false,
      pending: false,
    pendingReset: false,
      viewer: null,
      page: 0,
      timer: null,
      selected: new Set(),
      tags: new Set(),
      detail: null,
    },
    tags: [],
    ids: [],
    savedTags: [],
    savedIds: [],
    items: [],
    picked: new Map(),
    scanning: false,
    job: null,
    jobId: null,
    pollTimer: null,
    pollFailures: 0,
    outputDir: '',
    sparkPoints: [],
    toastTimer: null,
    saved: [],
    blockedAuthorIds: new Set(),
    blockedAuthorNames: new Map(),
    mainVerdicts: new Map(),
    mainScanning: false,
    mainScanAuto: false,
    mainScanFailed: new Set(),
    mainScanTimer: null,
    appearancePresets: [],
    presetLimit: 3,
    onlyAi: false,
    topProgressTimer: null,
    pageMode: 'scroll',
    pageSize: 20,
    gridPage: 1,
    ui: { blur: 4, glassBlur: 4, maskBlur: 2, cardAlpha: 0.59, btnAlpha: 0.59, font: 'default', hasBg: false, bgUrl: '', defaultPresetPending: false },
    resultSummaryText: '还没有结果',
    extractSession: null,
    extractUrl: '',
    extractCreatedAt: 0,
    autoLoginSession: null,
    autoLoginTimer: null,
    apiToken: '',
    hasKeyFile: false,
    settings: null,
    menuItem: null,
    history: {
      session: null,
      offset: 0,
      total: 0,
      items: [],
      query: '',
      level: '',
      expanded: new Set(),
      details: new Map(),
      timer: null,
    },
    seedCache: new Map(),
    seedErrors: new Map(),
    trendingTags: [],
    browseViewer: null,
    idAction: 'similar',   // similar = 找相似；exact = 只取这些 ID
    autoLoginTimer: null,
    seedTimer: null,
    seedError: '',
    seedFetchSeq: 0,
    singleId: 0,           // 单作品提取成功后的作品 ID，「查看原数据」用
    residuePayload: null,  // 当前弹出的数据残留原始对象，「复制 JSON」用
    scan: {
      id: null,
      timer: null,
      snapshot: null,
      view: false,
      starting: false,
      lastHits: 0,
      lastHitKey: '',
      expanded: new Set(),
      hitDetails: new Map(),
      pendingConfig: null,
      pendingItems: [],
      pendingIds: [],
    },
  };

  /* ── 基础工具 ───────────────────────────────────── */

  const R18_MODES = new Set(['no', 'yes', 'only']);

  function r18Mode() {
    const el = document.querySelector('input[name="r18Mode"]:checked');
    return el && R18_MODES.has(el.value) ? el.value : 'no';
  }

  function setR18Mode(mode) {
    const safe = R18_MODES.has(mode) ? mode : 'no';
    const el = document.querySelector(`input[name="r18Mode"][value="${safe}"]`);
    if (el) el.checked = true;
  }

  function excludeR18GEnabled() {
    return els.excludeR18G ? els.excludeR18G.checked : true;
  }

  /** 三态转成后端参数：不含 / 包含 / 仅 R-18，并带上 R-18G 排除 */
  function blockedAuthorPayload() {
    return { blocked_author_ids: Array.from(state.blockedAuthorIds) };
  }

  function r18Payload() {
    const mode = r18Mode();
    return {
      r18: mode !== 'no',
      r18_only: mode === 'only',
      exclude_r18g: excludeR18GEnabled(),
    };
  }

  function loadSettings() {
    let saved = {};
    try {
      saved = JSON.parse(localStorage.getItem('pixiv-collector-settings') || '{}') || {};
    } catch { saved = {}; }
    // 兼容老版本：以前只存了布尔 r18
    setR18Mode(saved.r18Mode || (saved.r18 === true ? 'yes' : 'no'));
    if (els.excludeR18G) els.excludeR18G.checked = saved.excludeR18G !== false;
    state.onlyAi = saved.onlyAi === true;
    if (els.onlyAiToggle) els.onlyAiToggle.checked = state.onlyAi;
    state.mainScanAuto = saved.mainScanAuto === true;
    updateMainScanLabel();
    state.pageMode = saved.pageMode === 'page' ? 'page' : 'scroll';
    const sizes = [10, 20, 30, 50];
    state.pageSize = sizes.includes(Number(saved.pageSize)) ? Number(saved.pageSize) : 20;
    if (els.pageModeSelect) els.pageModeSelect.value = state.pageMode;
    if (els.pageSizeSelect) {
      els.pageSizeSelect.value = String(state.pageSize);
      els.pageSizeSelect.hidden = state.pageMode !== 'page';
    }
    state.gridPage = 1;
    if (WORK_TYPES.has(saved.workType)) {
      const radio = document.querySelector(`input[name="workType"][value="${saved.workType}"]`);
      if (radio) radio.checked = true;
    }
    if (SORTS.has(saved.sort)) els.sortSelect.value = saved.sort;
    ['limit', 'pages', 'bookmark'].forEach((key) => {
      const map = { limit: els.limitSelect, pages: els.pagesSelect, bookmark: els.bookmarkInput };
      const el = map[key];
      if (saved[key] !== undefined && el) {
        if (key === 'bookmark') el.value = String(saved[key]);
        else if (Array.from(el.options).some((o) => o.value === String(saved[key]))) el.value = String(saved[key]);
      }
    });
    if (Number.isInteger(saved.concurrency) && saved.concurrency >= 1 && saved.concurrency <= 8) {
      els.concurrencyInput.value = String(saved.concurrency);
    }
    if (typeof saved.includeRelated === 'boolean') els.includeRelated.checked = saved.includeRelated;
    if (saved.seedTagLimit && Array.from(els.seedTagLimit.options).some((o) => o.value === String(saved.seedTagLimit))) {
      els.seedTagLimit.value = String(saved.seedTagLimit);
    }
    if (typeof saved.skipExisting === 'boolean') els.skipExisting.checked = saved.skipExisting;
    if (saved.relatedBatch && Array.from(els.relatedBatch.options).some((o) => o.value === String(saved.relatedBatch))) {
      els.relatedBatch.value = String(saved.relatedBatch);
    }
    if (Array.isArray(saved.tags)) state.tags = saved.tags.filter((t) => typeof t === 'string').slice(0, 20);
    if (typeof saved.mode === 'string' && (saved.mode === 'tag' || saved.mode === 'similar' || saved.mode === 'related' || saved.mode === 'user')) setMode(saved.mode, false);
    renderTags();
    syncConcurrency();
  }

  function saveSettings() {
    try {
      localStorage.setItem('pixiv-collector-settings', JSON.stringify({
        r18Mode: r18Mode(),
        r18: r18Mode() !== 'no',
        excludeR18G: excludeR18GEnabled(),
        workType: document.querySelector('input[name="workType"]:checked')?.value || 'manga',
        sort: els.sortSelect.value,
        limit: els.limitSelect.value,
        pages: els.pagesSelect.value,
        bookmark: els.bookmarkInput.value,
        concurrency: Number(els.concurrencyInput.value),
        includeRelated: els.includeRelated.checked,
        seedTagLimit: els.seedTagLimit.value,
        skipExisting: els.skipExisting.checked,
        onlyAi: Boolean(els.onlyAiToggle && els.onlyAiToggle.checked),
        mainScanAuto: Boolean(state.mainScanAuto),
        pageMode: state.pageMode,
        pageSize: state.pageSize,
        tags: state.tags,
        mode: state.mode,
        relatedBatch: els.relatedBatch.value,
      }));
    } catch { /* 隐私模式忽略 */ }
  }

  const SAVED_TAGS_KEY = 'pixiv-collector-saved-tags-v2';
  const SAVED_IDS_KEY = 'pixiv-collector-saved-ids-v2';

  function readSaved(key) {
    try {
      const value = JSON.parse(localStorage.getItem(key) || '[]');
      return Array.isArray(value) ? value : [];
    } catch {
      return [];
    }
  }

  function writeSaved(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch { /* 隐私模式忽略 */ }
  }

  function loadSavedInputs() {
    state.savedTags = readSaved(SAVED_TAGS_KEY)
      .filter((entry) => Array.isArray(entry))
      .map((entry) => entry.map((tag) => String(tag || '').trim()).filter(Boolean).slice(0, 20))
      .filter((entry) => entry.length)
      .slice(0, 12);
    state.savedIds = readSaved(SAVED_IDS_KEY)
      .filter((entry) => Array.isArray(entry))
      .map((entry) => entry.map(Number).filter((id) => Number.isSafeInteger(id) && id > 0).slice(0, 10))
      .filter((entry) => entry.length)
      .slice(0, 12);
    renderSavedTags();
    renderSavedIds();
  }

  function saveInputTags() {
    let tags = parseTagText(els.tagInput.value);
    if (!tags.length) tags = [...state.tags];
    tags = [...new Set(tags.map((tag) => String(tag).trim()).filter(Boolean))].slice(0, 20);
    if (!tags.length) {
      showToast('标签输入框是空的', 'error');
      els.tagInput.focus();
      return;
    }
    const key = tags.map((tag) => tag.toLowerCase()).sort().join('|');
    state.savedTags = state.savedTags.filter(
      (entry) => entry.map((tag) => tag.toLowerCase()).sort().join('|') !== key,
    );
    state.savedTags.unshift(tags);
    state.savedTags = state.savedTags.slice(0, 12);
    writeSaved(SAVED_TAGS_KEY, state.savedTags);
    renderSavedTags();
    showToast(`已保存标签串（${tags.length} 个标签）`);
  }

  function saveInputIds() {
    let ids = parseIds(els.idInput.value);
    if (!ids.length) ids = [...state.ids];
    ids = [...new Set(ids)].slice(0, 10);
    if (!ids.length) {
      showToast('作品 ID 输入框是空的', 'error');
      els.idInput.focus();
      return;
    }
    const key = ids.slice().sort((a, b) => a - b).join(',');
    state.savedIds = state.savedIds.filter(
      (entry) => entry.slice().sort((a, b) => a - b).join(',') !== key,
    );
    state.savedIds.unshift(ids);
    state.savedIds = state.savedIds.slice(0, 12);
    writeSaved(SAVED_IDS_KEY, state.savedIds);
    renderSavedIds();
    showToast(`已保存 ${ids.length} 个作品 ID`);
  }

  function makeSavedRemove(handler) {
    const button = document.createElement('button');
    button.type = 'button';
    button.setAttribute('aria-label', '删除这条保存记录');
    button.textContent = '×';
    button.addEventListener('click', (ev) => {
      ev.stopPropagation();
      handler();
    });
    return button;
  }

  function renderSavedTags() {
    els.tagHistory.textContent = '';
    state.savedTags.forEach((entry) => {
      const chip = document.createElement('span');
      chip.className = 'history-chip';
      const label = document.createElement('span');
      label.textContent = entry.join(' + ');
      label.title = entry.join(', ');
      label.addEventListener('click', () => {
        state.tags = [...entry];
        els.tagInput.value = '';
        renderTags();
        saveSettings();
        showToast(`已载入标签串：${entry.join(' + ')}`);
      });
      chip.append(label, makeSavedRemove(() => {
        const key = entry.map((tag) => tag.toLowerCase()).sort().join('|');
        state.savedTags = state.savedTags.filter(
          (item) => item.map((tag) => tag.toLowerCase()).sort().join('|') !== key,
        );
        writeSaved(SAVED_TAGS_KEY, state.savedTags);
        renderSavedTags();
      }));
      els.tagHistory.appendChild(chip);
    });
    els.tagHistoryWrap.hidden = state.savedTags.length === 0;
  }

  function renderSavedIds() {
    els.idHistory.textContent = '';
    state.savedIds.forEach((entry) => {
      const chip = document.createElement('span');
      chip.className = 'history-chip';
      const label = document.createElement('span');
      label.textContent = entry.length === 1
        ? String(entry[0])
        : `${entry.length} 个 · ${entry.slice(0, 3).join(' / ')}${entry.length > 3 ? ' …' : ''}`;
      label.title = entry.join(', ');
      label.addEventListener('click', () => {
        els.idInput.value = entry.join('\n');
        renderIdChips();
      });
      chip.append(label, makeSavedRemove(() => {
        const key = entry.slice().sort((a, b) => a - b).join(',');
        state.savedIds = state.savedIds.filter(
          (item) => item.slice().sort((a, b) => a - b).join(',') !== key,
        );
        writeSaved(SAVED_IDS_KEY, state.savedIds);
        renderSavedIds();
      }));
      els.idHistory.appendChild(chip);
    });
    els.idHistoryWrap.hidden = state.savedIds.length === 0;
  }

  function clearSavedTags() {
    if (!state.savedTags.length) return;
    state.savedTags = [];
    writeSaved(SAVED_TAGS_KEY, []);
    renderSavedTags();
  }

  function clearSavedIds() {
    if (!state.savedIds.length) return;
    state.savedIds = [];
    writeSaved(SAVED_IDS_KEY, []);
    renderSavedIds();
  }

  function getWorkType() {
    return document.querySelector('input[name="workType"]:checked')?.value || 'manga';
  }

  function showToast(text, tone = 'info') {
    els.toast.textContent = text;
    els.toast.dataset.tone = tone;
    els.toast.hidden = false;
    clearTimeout(state.toastTimer);
    // 长消息和错误停留更久，点一下可提前关掉；重置动画让连续提示看得出是新的一条
    const hold = Math.min(9000, (tone === 'error' ? 4500 : 2600) + String(text).length * 60);
    els.toast.onclick = () => { els.toast.hidden = true; };
    els.toast.getAnimations?.().forEach((a) => { a.cancel(); a.play(); });
    state.toastTimer = setTimeout(() => { els.toast.hidden = true; }, hold);
  }

  // 页面内确认框：默认焦点在“取消”，危险操作写明动词
  function askConfirm(message, okLabel) {
    return new Promise((resolve) => {
      const box = document.createElement('dialog');
      box.className = 'confirm';
      box.innerHTML = '<p></p><div><button type="button" class="btn btn-outline" value="">取消</button><button type="button" class="btn btn-primary" value="ok"></button></div>';
      box.querySelector('p').textContent = message;
      box.querySelector('[value="ok"]').textContent = okLabel;
      box.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (b) box.close(b.value);
      });
      // Esc 只关确认框，不要连带关掉背后的窗口
      box.addEventListener('keydown', (e) => { if (e.key === 'Escape') e.stopPropagation(); });
      box.addEventListener('close', () => { box.remove(); resolve(box.returnValue === 'ok'); });
      document.body.append(box);
      box.showModal();
      box.querySelector('button').focus();
    });
  }

  function setScanState(text, tone = '') {
    els.scanState.textContent = text;
    if (tone) els.scanState.dataset.tone = tone;
    else delete els.scanState.dataset.tone;
  }

  function syncConcurrency() {
    els.concurrencyOut.textContent = els.concurrencyInput.value;
  }

  async function api(path, options = {}, retried = false) {
    const init = { method: 'GET', headers: {}, ...options };
    if (state.apiToken) init.headers['X-API-Token'] = state.apiToken;
    if (init.body && typeof init.body !== 'string') {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(init.body);
    }
    let res;
    try {
      res = await fetch(path, init);
    } catch (err) {
      throw new Error('无法连接本地服务，请确认 server.py 正在运行');
    }
    const text = await res.text();
    let data = null;
    try { data = text ? JSON.parse(text) : {}; } catch {
      throw new Error(`服务返回了非 JSON 内容（HTTP ${res.status}）`);
    }
    if (!res.ok || data.ok === false) {
      const message = data.error || `请求失败（HTTP ${res.status}）`;
      // 服务重启后 api_token 会重新生成，页面手里的那把就作废了。
      // 重新取一次引导信息再重试，别让用户面对"图能看、点什么都失败"。
      if (!retried && res.status === 403 && String(message).includes('API Token')) {
        try {
          const cfg = await fetch('/api/config').then((r) => r.json());
          if (cfg && cfg.api_token) {
            state.apiToken = cfg.api_token;
            return api(path, options, true);
          }
        } catch (err) { /* 取不到就按原错误抛 */ }
      }
      throw new Error(message);
    }
    return data;
  }

  function humanBytes(bytes) {
    const n = Number(bytes) || 0;
    if (n < 1024) return `${Math.round(n)} B`;
    const units = ['KB', 'MB', 'GB', 'TB'];
    let v = n / 1024;
    let i = 0;
    while (v >= 1024 && i < units.length - 1) { v /= 1024; i += 1; }
    return `${v.toFixed(v >= 100 ? 0 : v >= 10 ? 1 : 2)} ${units[i]}`;
  }

  function formatEta(seconds) {
    const s = Number(seconds);
    if (!Number.isFinite(s) || s < 0) return '剩余时间未知';
    if (s < 60) return `剩余约 ${Math.ceil(s)} 秒`;
    const m = Math.floor(s / 60);
    const rest = Math.round(s % 60);
    if (m < 60) return `剩余约 ${m} 分 ${rest} 秒`;
    return `剩余约 ${Math.floor(m / 60)} 时 ${m % 60} 分`;
  }

  function formatCount(n) {
    const v = Number(n) || 0;
    if (v >= 10000) return `${(v / 10000).toFixed(1)} 万`;
    return String(v);
  }

  /* ── 账号连接 ───────────────────────────────────── */

  function renderAccount() {
    const displayName = state.connected && state.user
      ? (state.user.name || state.user.account || '已连接')
      : '未连接';
    if (els.accountState) {
      els.accountState.textContent = state.connected ? `已连接 ${displayName}` : '未连接';
      els.accountState.dataset.tone = state.connected ? 'ok' : '';
    }
    if (state.connected && state.user) {
      els.connectNote.textContent = `已连接 ${displayName}。密钥只留在本机内存中。`;
      els.connectNote.dataset.tone = 'ok';
      els.connectBtn.textContent = '重新连接';
      if (els.accountPopHint) {
        els.accountPopHint.textContent = '启动时已用保存的密钥自动连接，不用手动点连接；要换账号再点「重新连接」。';
      }
      setScanState('账号已就绪，可以开始扫描。');
    } else {
      els.connectNote.textContent = '密钥仅保存在本机，不会上传到任何第三方。';
      delete els.connectNote.dataset.tone;
      els.connectBtn.textContent = '连接账号';
      if (els.accountPopHint) {
        els.accountPopHint.textContent = '有密钥文件时启动会自动连接；没有的话在这里填 token，或点下面「提取通行密钥」。';
      }
    }
    updateDownloadButton();
  }

  const SETTINGS_TAB_BY_SECTION = {
    settingsAccount: 'account',
    settingsMenus: 'menus',
  };

  function showSettingsTab(name, persist = true) {
    const tabs = document.querySelectorAll('#appSettings [data-settings-tab]');
    const panels = document.querySelectorAll('#appSettings [data-settings-panel]');
    if (!tabs.length) return;
    const safe = ['account', 'menus', 'interaction', 'mcp'].includes(name) ? name : 'account';
    tabs.forEach((tab) => {
      const on = tab.dataset.settingsTab === safe;
      tab.classList.toggle('is-active', on);
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    panels.forEach((panel) => {
      panel.hidden = panel.dataset.settingsPanel !== safe;
    });
    if (persist) {
      try {
        localStorage.setItem('pixiv-settings-tab', safe);
      } catch { /* 隐私模式忽略 */ }
    }
  }

  /* ── 外观面板（字体 / 背景 / 预设） ─────────────── */

  function openAppearance(open) {
    if (!els.appearancePop || !els.appearanceBtn) return;
    els.appearancePop.hidden = !open;
    els.appearanceBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) loadAppearancePresets();
  }

  function resetAppearanceDefaults() {
    state.ui.blur = DEFAULT_UI_STYLE.blur;
    state.ui.glassBlur = DEFAULT_UI_STYLE.glassBlur;
    state.ui.maskBlur = DEFAULT_UI_STYLE.maskBlur;
    state.ui.cardAlpha = DEFAULT_UI_STYLE.cardAlpha;
    state.ui.btnAlpha = DEFAULT_UI_STYLE.btnAlpha;
    state.ui.font = DEFAULT_UI_STYLE.font;
    applyUiAppearance();
    saveUiAppearance();
    showToast('外观参数已恢复默认（雾的设置；背景图保留）');
  }

  function appearanceSettingsSnapshot() {
    return {
      blur: state.ui.blur,
      glassBlur: state.ui.glassBlur,
      maskBlur: state.ui.maskBlur,
      cardAlpha: state.ui.cardAlpha,
      btnAlpha: state.ui.btnAlpha,
      font: state.ui.font || 'default',
    };
  }

  function renderAppearancePresets() {
    if (!els.presetList) return;
    els.presetList.textContent = '';
    const presets = state.appearancePresets || [];
    if (!presets.length) {
      const empty = document.createElement('p');
      empty.className = 'preset-empty';
      empty.textContent = '还没有预设。调好外观和背景后点「保存当前」。';
      els.presetList.appendChild(empty);
    }
    presets.forEach((preset) => {
      const row = document.createElement('div');
      row.className = 'preset-item';
      const name = document.createElement('span');
      name.className = 'preset-name';
      name.textContent = preset.name || '未命名';
      name.title = preset.hasBg ? '包含背景图' : '只有参数，不含背景图';
      if (preset.builtin) {
        const badge = document.createElement('em');
        badge.className = 'preset-badge';
        badge.textContent = '内置';
        name.append(' ', badge);
      }
      const applyBtn = document.createElement('button');
      applyBtn.type = 'button';
      applyBtn.className = 'btn btn-outline btn-sm';
      applyBtn.textContent = '应用';
      applyBtn.addEventListener('click', () => applyAppearancePreset(preset.id));
      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'btn btn-quiet btn-sm';
      delBtn.textContent = '删除';
      delBtn.addEventListener('click', () => deleteAppearancePreset(preset.id));
      row.append(name, applyBtn);
      if (!preset.builtin) row.append(delBtn);
      els.presetList.appendChild(row);
    });
    if (els.presetSaveBtn) {
      els.presetSaveBtn.disabled = presets.filter((p) => !p.builtin).length >= (state.presetLimit || 3);
    }
    if (els.presetHint) {
      els.presetHint.textContent = `内置 ${presets.filter((p) => p.builtin).length} 个 + 自存最多 ${state.presetLimit || 3} 个`;
    }
  }

  async function loadAppearancePresets() {
    try {
      const data = await api('/api/ui/presets');
      state.appearancePresets = Array.isArray(data.presets) ? data.presets : [];
      state.presetLimit = Number(data.limit) || 3;
      renderAppearancePresets();
    } catch (err) {
      showToast(`读取外观预设失败：${err.message}`, 'error');
    }
  }

  async function saveAppearancePreset() {
    const name = (els.presetName && els.presetName.value ? els.presetName.value : '').trim();
    try {
      const data = await api('/api/ui/presets/save', {
        method: 'POST',
        body: { name, settings: appearanceSettingsSnapshot() },
      });
      state.appearancePresets = Array.isArray(data.presets) ? data.presets : [];
      renderAppearancePresets();
      if (els.presetName) els.presetName.value = '';
      showToast('外观预设已保存（含当前背景图）');
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  async function applyAppearancePreset(presetId) {
    try {
      const data = await api('/api/ui/presets/apply', {
        method: 'POST',
        body: { id: presetId },
      });
      applyAppearanceSettings(data.settings || {});
      applyUiAppearance();
      saveUiAppearance();
      await probeBackground();
      showToast('已应用外观预设');
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  function applyAppearanceSettings(settings) {
    if (Number.isFinite(settings.blur)) state.ui.blur = clampNumber(settings.blur, 0, 24);
    if (Number.isFinite(settings.glassBlur)) state.ui.glassBlur = clampNumber(settings.glassBlur, 0, 24);
    if (Number.isFinite(settings.maskBlur)) state.ui.maskBlur = clampNumber(settings.maskBlur, 0, 24);
    if (Number.isFinite(settings.cardAlpha)) state.ui.cardAlpha = clampNumber(settings.cardAlpha, 0, 1);
    if (Number.isFinite(settings.btnAlpha)) state.ui.btnAlpha = clampNumber(settings.btnAlpha, 0, 1);
    if (settings.font === 'kuaile' || settings.font === 'default') state.ui.font = settings.font;
  }

  async function useDefaultUiPresetIfPending() {
    if (!state.ui.defaultPresetPending) return;
    state.ui.defaultPresetPending = false;
    try {
      const data = await api('/api/ui/presets');
      const presets = Array.isArray(data.presets) ? data.presets : [];
      const preset = presets.find((p) => p.builtin && p.id === data.defaultId) || presets.find((p) => p.builtin);
      if (!preset) return;
      applyAppearanceSettings(preset.settings || {});
      applyUiAppearance();
      // 本机还没有背景图时，把内置预设的背景一起装上；已有背景则保留原背景，只套用参数。
      let hasBg = false;
      try {
        const resp = await fetch('/api/ui/background', {
          cache: 'no-store',
          headers: { 'X-API-Token': state.apiToken || '' },
        });
        hasBg = resp.ok;
      } catch { /* 按没有背景处理 */ }
      if (!hasBg && preset.hasBg) {
        const applied = await api('/api/ui/presets/apply', { method: 'POST', body: { id: preset.id } });
        applyAppearanceSettings(applied.settings || preset.settings || {});
        applyUiAppearance();
      }
      saveUiAppearance();
    } catch { /* 默认预设失败不影响启动 */ }
  }

  async function deleteAppearancePreset(presetId) {
    if (!(await askConfirm('删除这个外观预设？', '删除'))) return;
    try {
      const data = await api('/api/ui/presets/delete', {
        method: 'POST',
        body: { id: presetId },
      });
      state.appearancePresets = Array.isArray(data.presets) ? data.presets : [];
      renderAppearancePresets();
      showToast('预设已删除');
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  function bindAppearancePanel() {
    if (!els.appearanceBtn || !els.appearancePop) return;
    els.appearanceBtn.addEventListener('click', (event) => {
      event.stopPropagation();
      openAppearance(els.appearancePop.hidden);
    });
    document.addEventListener('click', (event) => {
      if (!els.appearancePop || els.appearancePop.hidden) return;
      if (event.target && event.target.closest && event.target.closest('#appearanceWrap')) return;
      openAppearance(false);
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && els.appearancePop && !els.appearancePop.hidden) {
        openAppearance(false);
      }
    });
    if (els.appearanceReset) els.appearanceReset.addEventListener('click', resetAppearanceDefaults);
    if (els.presetSaveBtn) els.presetSaveBtn.addEventListener('click', saveAppearancePreset);
    if (els.presetName) {
      els.presetName.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') {
          event.preventDefault();
          saveAppearancePreset();
        }
      });
    }
  }

  function setupAppearancePanel() {
    const section = document.getElementById('settingsAppearance');
    if (section && els.appearanceBody) {
      section.removeAttribute('hidden');
      section.removeAttribute('data-settings-panel');
      section.classList.remove('key-dialog-section');
      const heading = section.querySelector('h3');
      if (heading) heading.remove();
      els.appearanceBody.appendChild(section);
    }
    bindAppearancePanel();
    loadAppearancePresets();
  }

  function openAppSettings(sectionId) {
    if (!els.appSettings) return;
    if (!els.appSettings.open) els.appSettings.showModal();
    let tab = SETTINGS_TAB_BY_SECTION[sectionId] || '';
    if (!tab) {
      try {
        tab = localStorage.getItem('pixiv-settings-tab') || 'account';
      } catch { tab = 'account'; }
    }
    showSettingsTab(tab, false);
    if (sectionId && els.connectNote && els.connectNote.dataset.tone === 'error') {
      els.connectNote.scrollIntoView({ block: 'nearest' });
    }
  }

  function bindAppSettings() {
    if (els.settingsBtn) {
      els.settingsBtn.addEventListener('click', () => openAppSettings());
    }
    if (els.appSettingsClose && els.appSettings) {
      els.appSettingsClose.addEventListener('click', () => els.appSettings.close());
    }
    if (els.appSettings) {
      // 点弹窗外的遮罩关闭
      els.appSettings.addEventListener('click', (event) => {
        if (event.target === els.appSettings) els.appSettings.close();
      });
      els.appSettings.querySelectorAll('[data-settings-tab]').forEach((tab) => {
        tab.addEventListener('click', () => showSettingsTab(tab.dataset.settingsTab));
      });
    }
  }

  function bindMcpSettings() {
    const box = document.getElementById('settingsMcp');
    if (!box) return;
    const enabled = document.getElementById('mcpEnabled');
    const status = document.getElementById('mcpState');
    const urlInput = document.getElementById('mcpUrl');
    const tokenInput = document.getElementById('mcpToken');
    const preview = document.getElementById('mcpPreview');
    const rotate = document.getElementById('mcpRotate');
    const httpConfig = () => JSON.stringify({
      mcpServers: { 'pixiv-local': { type: 'http', url: info.url, headers: { Authorization: `Bearer ${info.token}` } } },
    }, null, 2);
    const stdioConfig = () => JSON.stringify({
      mcpServers: { 'pixiv-local': { command: 'python', args: [info.bridge, '--url', info.url, '--token', info.token] } },
    }, null, 2);
    let info = null;
    const render = (data) => {
      info = data;
      enabled.checked = Boolean(data.enabled);
      status.textContent = data.enabled ? '已开启 · 等待 AI 连接' : '已关闭';
      urlInput.value = data.url || '';
      tokenInput.value = data.token || '';
      preview.textContent = httpConfig();
    };
    const load = async () => {
      try { render(await api('/api/mcp/info')); }
      catch (err) { status.textContent = `读取失败：${err.message}`; }
    };
    const copy = async (text, okMessage) => {
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        showToast(okMessage);
      } catch {
        showToast('复制失败，请手动选中文本框复制', 'error');
      }
    };
    enabled.addEventListener('change', async () => {
      enabled.disabled = true;
      try {
        const data = await api('/api/mcp/enabled', { method: 'POST', body: { enabled: enabled.checked } });
        render(data);
        showToast(data.enabled ? 'MCP 已开启，可以复制配置给 AI 了' : 'MCP 已关闭');
      } catch (err) {
        enabled.checked = !enabled.checked;
        showToast(err.message, 'error');
      } finally { enabled.disabled = false; }
    });
    rotate.addEventListener('click', async () => {
      if (!confirm('重新生成后旧 Token 会立即失效，AI 客户端里的旧配置也会连不上。继续吗？')) return;
      rotate.disabled = true;
      try {
        render(await api('/api/mcp/rotate', { method: 'POST', body: {} }));
        showToast('Token 已更新，请重新复制配置给 AI');
      } catch (err) { showToast(err.message, 'error'); }
      finally { rotate.disabled = false; }
    });
    document.getElementById('mcpCopyUrl').addEventListener('click', () => copy(info?.url, 'MCP 地址已复制'));
    document.getElementById('mcpCopyUrlToken').addEventListener('click', () => copy(info?.url_with_token, '含 Token 的 MCP 地址已复制'));
    document.getElementById('mcpCopyToken').addEventListener('click', () => copy(info?.token, 'MCP Token 已复制'));
    document.getElementById('mcpCopyHttp').addEventListener('click', () => copy(info && httpConfig(), 'HTTP 配置已复制'));
    document.getElementById('mcpCopyStdio').addEventListener('click', () => copy(info && stdioConfig(), 'stdio 配置已复制'));
    document.querySelector('[data-settings-tab="mcp"]')?.addEventListener('click', load);
    load();
  }

  /* ── 左栏：分组切换 + 折叠 ─────────────────────── */

  function setFilterCollapsed(collapsed, persist = true) {
    if (els.filterBody) els.filterBody.hidden = collapsed;
    if (els.filterToggle) els.filterToggle.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
    if (persist) {
      try {
        localStorage.setItem('pixiv-filter-collapsed', collapsed ? '1' : '0');
      } catch { /* 隐私模式忽略 */ }
    }
  }

  function bindFilterCollapse() {
    if (!els.filterToggle || !els.filterBody) return;
    els.filterToggle.addEventListener('click', () => {
      setFilterCollapsed(!els.filterBody.hidden);
    });
    let saved = '0';
    try {
      saved = localStorage.getItem('pixiv-filter-collapsed') || '0';
    } catch { saved = '0'; }
    setFilterCollapsed(saved === '1', false);
  }

  function setRailTab(name, persist = true) {
    const tabs = document.querySelectorAll('.rail-tab');
    const panels = document.querySelectorAll('[data-rail-panel]');
    if (!tabs.length) return;
    if (name === 'scan') name = 'grab'; // 旧版记住的页签已删除
    tabs.forEach((tab) => {
      const on = tab.dataset.rail === name;
      tab.classList.toggle('is-active', on);
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    panels.forEach((panel) => {
      panel.hidden = panel.dataset.railPanel !== name;
    });
    // 筛选条件由 enhance.js 放到顶栏「筛选」浮层，切左栏标签时不再搬动它。
    if (persist) {
      try {
        localStorage.setItem('pixiv-rail-tab', name);
      } catch { /* 隐私模式忽略 */ }
    }
  }

  function setRailCollapsed(collapsed, persist = true) {
    if (els.shell) els.shell.classList.toggle('is-rail-collapsed', collapsed);
    if (els.railExpand) els.railExpand.hidden = !collapsed;
    if (persist) {
      try {
        localStorage.setItem('pixiv-rail-collapsed', collapsed ? '1' : '0');
      } catch { /* 隐私模式忽略 */ }
    }
  }

  function bindRailNav() {
    document.querySelectorAll('.rail-tab').forEach((tab) => {
      tab.addEventListener('click', () => setRailTab(tab.dataset.rail));
    });
    if (els.railCollapse) {
      els.railCollapse.addEventListener('click', () => setRailCollapsed(true));
    }
    if (els.railExpand) {
      els.railExpand.addEventListener('click', () => setRailCollapsed(false));
    }
    let savedTab = 'grab';
    let savedCollapsed = '0';
    try {
      savedTab = localStorage.getItem('pixiv-rail-tab') || 'grab';
      savedCollapsed = localStorage.getItem('pixiv-rail-collapsed') || '0';
    } catch { savedTab = 'grab'; savedCollapsed = '0'; }
    if (!document.querySelector(`.rail-tab[data-rail="${savedTab}"]`)) savedTab = 'grab';
    setRailTab(savedTab, false);
    setRailCollapsed(savedCollapsed === '1', false);
  }

  /* ── 背景图与界面透明度 ─────────────────────────── */

  const UI_STYLE_KEY = 'pixiv-ui-appearance';
  const DEFAULT_UI_STYLE = { blur: 4, glassBlur: 4, maskBlur: 2, cardAlpha: 0.59, btnAlpha: 0.59, font: 'default' };

  function clampNumber(value, min, max) {
    return Math.min(max, Math.max(min, value));
  }

  function applyUiAppearance() {
    state.ui.btnAlpha = state.ui.cardAlpha;
    const ui = state.ui;
    const root = document.documentElement;
    root.style.setProperty('--ui-bg-blur', `${ui.blur}px`);
    root.style.setProperty('--ui-glass-blur', `${ui.glassBlur || 0}px`);
    root.style.setProperty('--ui-mask-blur', `${ui.maskBlur || 0}px`);
    root.style.setProperty('--ui-card-alpha', String(ui.cardAlpha));
    root.style.setProperty('--ui-button-alpha', String(ui.btnAlpha));
    document.body.classList.toggle('ui-cards', ui.cardAlpha < 0.999);
    document.body.classList.toggle('ui-buttons', ui.btnAlpha < 0.999);
    document.body.classList.toggle('font-kuaile', ui.font === 'kuaile');
    if (els.bgBlur) els.bgBlur.value = String(ui.blur);
    if (els.bgBlurVal) els.bgBlurVal.textContent = String(ui.blur);
    if (els.glassBlur) els.glassBlur.value = String(ui.glassBlur || 0);
    if (els.glassBlurVal) els.glassBlurVal.textContent = String(ui.glassBlur || 0);
    if (els.maskBlur) els.maskBlur.value = String(ui.maskBlur || 0);
    if (els.maskBlurVal) els.maskBlurVal.textContent = String(ui.maskBlur || 0);
    const fontName = ui.font === 'kuaile' ? '可爱体' : '默认字体';
    if (els.fontLabel) els.fontLabel.textContent = fontName;
    if (els.fontMenu) {
      els.fontMenu.querySelectorAll('button').forEach((btn) => {
        btn.classList.toggle('is-active', btn.dataset.font === (ui.font || 'default'));
      });
    }
    const cardPct = Math.round(ui.cardAlpha * 100);
    const btnPct = Math.round(ui.btnAlpha * 100);
    if (els.cardAlpha) els.cardAlpha.value = String(cardPct);
    if (els.cardAlphaVal) els.cardAlphaVal.textContent = String(cardPct);
    if (els.btnAlpha) els.btnAlpha.value = String(btnPct);
    if (els.btnAlphaVal) els.btnAlphaVal.textContent = String(btnPct);
  }

  function saveUiAppearance() {
    try {
      localStorage.setItem(UI_STYLE_KEY, JSON.stringify({
        blur: state.ui.blur,
        glassBlur: state.ui.glassBlur || 0,
        maskBlur: state.ui.maskBlur || 0,
        cardAlpha: state.ui.cardAlpha,
        btnAlpha: state.ui.btnAlpha,
        font: state.ui.font || 'default',
      }));
    } catch { /* 隐私模式忽略 */ }
  }

  function loadUiAppearance() {
    let hasSaved = false;
    try {
      const raw = localStorage.getItem(UI_STYLE_KEY);
      hasSaved = raw !== null;
      const saved = JSON.parse(raw || '{}') || {};
      if (Number.isFinite(saved.blur)) state.ui.blur = clampNumber(saved.blur, 0, 24);
      if (Number.isFinite(saved.glassBlur)) state.ui.glassBlur = clampNumber(saved.glassBlur, 0, 24);
      if (Number.isFinite(saved.maskBlur)) state.ui.maskBlur = clampNumber(saved.maskBlur, 0, 24);
      if (Number.isFinite(saved.cardAlpha)) state.ui.cardAlpha = clampNumber(saved.cardAlpha, 0, 1);
      if (Number.isFinite(saved.btnAlpha)) state.ui.btnAlpha = clampNumber(saved.btnAlpha, 0, 1);
      if (saved.font === 'kuaile' || saved.font === 'default') state.ui.font = saved.font;
    } catch { /* 忽略坏数据 */ }
    state.ui.defaultPresetPending = !hasSaved;
    if (!hasSaved) Object.assign(state.ui, DEFAULT_UI_STYLE);
    applyUiAppearance();
  }

  function applyBackgroundImage(url) {
    if (!els.appBg) return;
    if (state.ui.bgUrl && state.ui.bgUrl !== url && state.ui.bgUrl.startsWith('blob:')) {
      URL.revokeObjectURL(state.ui.bgUrl);
    }
    state.ui.bgUrl = url || '';
    if (url) {
      els.appBg.style.setProperty('--ui-bg-image', `url("${url}")`);
      els.appBg.hidden = false;
      document.body.classList.add('ui-bg');
      state.ui.hasBg = true;
      if (els.bgState) els.bgState.textContent = '已设置';
      if (els.bgClear) els.bgClear.disabled = false;
    } else {
      els.appBg.hidden = true;
      els.appBg.style.removeProperty('--ui-bg-image');
      document.body.classList.remove('ui-bg');
      state.ui.hasBg = false;
      if (els.bgState) els.bgState.textContent = '未设置';
      if (els.bgClear) els.bgClear.disabled = true;
    }
    applyUiAppearance();
  }

  async function probeBackground() {
    try {
      const resp = await fetch('/api/ui/background', {
        method: 'GET',
        cache: 'no-store',
        headers: { 'X-API-Token': state.apiToken || '' },
      });
      if (!resp.ok) {
        applyBackgroundImage('');
        return;
      }
      const blob = await resp.blob();
      applyBackgroundImage(URL.createObjectURL(blob));
    } catch {
      applyBackgroundImage('');
    }
  }

  async function uploadBackground(file) {
    if (!file) return;
    if (!/^image\/(png|jpeg|webp|gif)$/i.test(file.type || '')) {
      showToast('只支持 PNG / JPG / WEBP / GIF 图片', 'error');
      return;
    }
    if (file.size > 16 * 1024 * 1024) {
      showToast('图片太大（上限 16MB）', 'error');
      return;
    }
    const original = els.bgPick ? els.bgPick.textContent : '';
    if (els.bgPick) {
      els.bgPick.disabled = true;
      els.bgPick.textContent = '上传中…';
    }
    try {
      const resp = await fetch('/api/ui/background', {
        method: 'POST',
        headers: {
          'X-API-Token': state.apiToken || '',
          'Content-Type': 'application/octet-stream',
          'X-File-Name': encodeURIComponent(file.name || 'background'),
        },
        body: file,
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || !data.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      applyBackgroundImage(URL.createObjectURL(file));
      saveUiAppearance();
      showToast('背景图已更新');
    } catch (err) {
      showToast(`背景图设置失败：${err.message}`, 'error');
    } finally {
      if (els.bgPick) {
        els.bgPick.disabled = false;
        els.bgPick.textContent = original || '选择本地图片';
      }
    }
  }

  async function clearBackground() {
    try {
      await api('/api/ui/background/clear', { method: 'POST', body: {} });
      applyBackgroundImage('');
      saveUiAppearance();
      showToast('背景已清除');
    } catch (err) {
      showToast(`清除失败：${err.message}`, 'error');
    }
  }

  function bindBgPanel() {
    if (els.bgPick && els.bgFile) {
      els.bgPick.addEventListener('click', () => els.bgFile.click());
      els.bgFile.addEventListener('change', () => {
        const file = els.bgFile.files && els.bgFile.files[0];
        els.bgFile.value = '';
        uploadBackground(file);
      });
    }
    if (els.bgClear) els.bgClear.addEventListener('click', clearBackground);
    if (els.bgBlur) {
      els.bgBlur.addEventListener('input', () => {
        state.ui.blur = clampNumber(Number(els.bgBlur.value) || 0, 0, 24);
        applyUiAppearance();
        saveUiAppearance();
      });
    }
    if (els.glassBlur) {
      els.glassBlur.addEventListener('input', () => {
        state.ui.glassBlur = clampNumber(Number(els.glassBlur.value) || 0, 0, 24);
        applyUiAppearance();
        saveUiAppearance();
      });
    }
    if (els.maskBlur) {
      els.maskBlur.addEventListener('input', () => {
        state.ui.maskBlur = clampNumber(Number(els.maskBlur.value) || 0, 0, 24);
        applyUiAppearance();
        saveUiAppearance();
      });
    }
    if (els.fontBtn && els.fontMenu) {
      const setFontMenu = (open) => {
        els.fontMenu.hidden = !open;
        els.fontBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      };
      els.fontBtn.addEventListener('click', (event) => {
        event.stopPropagation();
        setFontMenu(els.fontMenu.hidden);
      });
      document.addEventListener('click', (event) => {
        if (els.fontMenu.hidden) return;
        if (event.target && event.target.closest && event.target.closest('#fontWrap')) return;
        setFontMenu(false);
      });
      document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && !els.fontMenu.hidden) setFontMenu(false);
      });
      els.fontMenu.querySelectorAll('button').forEach((btn) => {
        btn.addEventListener('click', () => {
          state.ui.font = btn.dataset.font || 'default';
          applyUiAppearance();
          saveUiAppearance();
          setFontMenu(false);
        });
      });
    }
    if (els.cardAlpha) {
      els.cardAlpha.addEventListener('input', () => {
        const raw = Number(els.cardAlpha.value);
        state.ui.cardAlpha = clampNumber(Number.isFinite(raw) ? raw / 100 : 1, 0, 1);
        state.ui.btnAlpha = state.ui.cardAlpha; // 面板和按钮合用一根“透明度”滑杆
        applyUiAppearance();
        saveUiAppearance();
      });
    }
    if (els.btnAlpha) {
      els.btnAlpha.addEventListener('input', () => {
        const raw = Number(els.btnAlpha.value);
        state.ui.btnAlpha = clampNumber(Number.isFinite(raw) ? raw / 100 : 1, 0, 1);
        applyUiAppearance();
        saveUiAppearance();
      });
    }
  }
  async function connect() {
    const token = els.tokenInput.value.trim();
    if (!token && !state.hasKeyFile) {
      els.connectNote.textContent = '请先填入 refresh_token。';
      els.connectNote.dataset.tone = 'error';
      els.tokenInput.focus();
      return;
    }
    els.connectBtn.disabled = true;
    const oldText = els.connectBtn.textContent;
    els.connectBtn.textContent = '连接中';
    els.connectNote.textContent = '正在验证通行密钥…';
    delete els.connectNote.dataset.tone;
    try {
      const data = await api('/api/connect', {
        method: 'POST',
        body: { refresh_token: token, remember: els.rememberKey.checked },
      });
      state.connected = true;
      state.user = data.user || null;
      renderAccount();
      showToast(data.message || '连接成功');
    } catch (err) {
      state.connected = false;
      state.user = null;
      renderAccount();
      els.connectNote.textContent = err.message;
      els.connectNote.dataset.tone = 'error';
      if (els.accountState) {
        els.accountState.textContent = '连接失败';
        els.accountState.dataset.tone = 'error';
      }
      showToast(err.message, 'error');
    } finally {
      els.connectBtn.disabled = false;
      els.connectBtn.textContent = state.connected ? '重新连接' : oldText;
      updateDownloadButton();
    }
  }

  /* ── 通行密钥提取 ───────────────────────────────── */

  function setExtractStatus(text, tone = '') {
    els.extractStatus.textContent = text;
    if (tone) els.extractStatus.dataset.tone = tone;
    else delete els.extractStatus.dataset.tone;
  }

  function setAutoLoginStatus(text, tone = '') {
    els.autoLoginStatus.textContent = text;
    if (tone) els.autoLoginStatus.dataset.tone = tone;
    else delete els.autoLoginStatus.dataset.tone;
  }

  function stopAutoPolling(cancel = false) {
    if (state.autoLoginTimer) {
      clearInterval(state.autoLoginTimer);
      state.autoLoginTimer = null;
    }
    const session = state.autoLoginSession;
    state.autoLoginSession = null;
    if (cancel && session) {
      api('/api/token/extract/auto/cancel', {
        method: 'POST',
        body: { session_id: session },
      }).catch(() => {});
    }
  }

  async function pollAutoLogin() {
    const session = state.autoLoginSession;
    if (!session) return;
    try {
      const data = await api(`/api/token/extract/auto/status?session_id=${encodeURIComponent(session)}`);
      if (state.autoLoginSession !== session) return;
      if (data.state === 'running') return;
      if (state.autoLoginTimer) {
        clearInterval(state.autoLoginTimer);
        state.autoLoginTimer = null;
      }
      state.autoLoginSession = null;
      if (data.state === 'done' && data.refresh_token) {
        els.tokenInput.value = data.refresh_token;
        els.keySource.textContent = '一键登录提取的密钥';
        els.keySource.title = '';
        els.autoLoginBtn.disabled = false;
        els.autoLoginBtn.textContent = '打开登录窗口';
        setAutoLoginStatus(data.message || '已提取通行密钥', 'ok');
        closeExtractDialog();
        showToast(data.message || '通行密钥已提取');
        await connect();
        return;
      }
      els.autoLoginBtn.disabled = false;
      els.autoLoginBtn.textContent = '重新打开登录窗口';
      setAutoLoginStatus(data.error || '登录没有完成，请重试', 'error');
    } catch (err) {
      stopAutoPolling(false);
      els.autoLoginBtn.disabled = false;
      els.autoLoginBtn.textContent = '打开登录窗口';
      setAutoLoginStatus(err.message, 'error');
    }
  }

  async function startAutoLogin() {
    stopAutoPolling(true);
    els.autoLoginBtn.disabled = true;
    els.autoLoginBtn.textContent = '正在打开…';
    setAutoLoginStatus('正在启动内置登录窗口…');
    try {
      const data = await api('/api/token/extract/auto/start', { method: 'POST', body: {} });
      state.autoLoginSession = data.session_id;
      els.autoLoginBtn.textContent = '登录窗口已打开';
      setAutoLoginStatus('登录窗口已打开；完成登录后会自动提取，不用按 F12。');
      state.autoLoginTimer = setInterval(pollAutoLogin, 1000);
      pollAutoLogin();
    } catch (err) {
      els.autoLoginBtn.disabled = false;
      els.autoLoginBtn.textContent = '打开登录窗口';
      setAutoLoginStatus(err.message || '无法打开内置登录窗口', 'error');
    }
  }

  async function startExtractSession(openInBrowser) {
    try {
      const data = await api('/api/token/extract/start', { method: 'POST', body: {} });
      state.extractSession = data.session_id;
      state.extractUrl = data.login_url;
      state.extractCreatedAt = Date.now();
      els.extractLoginLink.href = data.login_url;
      els.extractLoginLink.hidden = false;
      if (openInBrowser) {
        const win = window.open(data.login_url, '_blank');
        if (win) win.opener = null;
      }
      return true;
    } catch (err) {
      setExtractStatus(err.message, 'error');
      return false;
    }
  }

  /* ── 单作品提取 ─────────────────────────────────── */

  function singleIdFromInput() {
    const raw = (els.singleIdInput && els.singleIdInput.value ? els.singleIdInput.value : '').trim();
    const matches = raw.match(/\d{5,12}/g) || [];
    return { raw, ids: matches.map(Number), count: matches.length };
  }

  async function extractSingleWork() {
    const { raw, ids, count } = singleIdFromInput();
    if (!raw) {
      els.singleNote.textContent = '先填一个作品 ID，例如 152804742。';
      els.singleNote.dataset.tone = 'error';
      els.singleIdInput.focus();
      return;
    }
    if (count !== 1) {
      els.singleNote.textContent = count > 1
        ? `这里只能填一个作品 ID（识别到 ${count} 个）。要批量请用「按作品找相似 → 只取这些」。`
        : '没识别出作品 ID，请输入纯数字（5 到 12 位）。';
      els.singleNote.dataset.tone = 'error';
      return;
    }
    const workId = ids[0];
    els.singleExtractBtn.disabled = true;
    state.singleId = 0;
    if (els.singleRawRow) els.singleRawRow.hidden = true;
    els.singleNote.dataset.tone = '';
    els.singleNote.textContent = `正在提取作品 ${workId}…`;
    try {
      const data = await api('/api/preview', {
        method: 'POST',
        body: {
          mode: 'ids',
          ids: [workId],
          skip_existing: false,
          ...r18Payload(),
          ...blockedAuthorPayload(),
          work_type: getWorkType(),
          min_bookmarks: Math.max(0, Number(els.bookmarkInput.value) || 0),
        },
      });
      const items = Array.isArray(data.items) ? data.items : [];
      const errors = Array.isArray(data.errors) ? data.errors : [];
      const filtered = Array.isArray(data.filtered) ? data.filtered : [];
      if (!items.length) {
        if (filtered.some((entry) => Number(entry.id) === workId)) {
          els.singleNote.textContent = `作品 ${workId} 不符合当前筛选（R-18 / R-18G / 拉黑作者 / 类型 / 收藏数），可在左栏调整筛选后再试。`;
          els.singleNote.dataset.tone = 'error';
          return;
        }
        const reason = errors.length ? errors[0].message : '没有取到';
        els.singleNote.textContent = `作品 ${workId} 没有取到：${reason}`;
        els.singleNote.dataset.tone = 'error';
        return;
      }
      const item = items[0];
      state.items = items;
      state.itemsMode = 'ids';
      state.picked = new Map([[item.id, true]]);
      state.tagCursor = '';
      state.relatedExhausted = true;
      renderGrid();
      els.emptyState.hidden = true;
      els.grid.hidden = false;
      els.selectAllWrap.hidden = false;
      const summary = `已提取作品 ${item.id}《${(item.title || '').slice(0, 24)}》，${item.page_count} 页。`
        + '大图已打开，可翻页查看；选中后点「下载所选」保存。';
      state.resultSummaryText = summary;
      els.resultSummary.textContent = summary;
      syncSelectAll();
      updateDownloadButton();
      updateNextButton();
      els.singleNote.textContent = `已提取 ${workId}（${item.page_count} 页）。`;
      state.singleId = workId;
      els.singleRawRow.hidden = false;
      openBrowseViewer(item);
    } catch (err) {
      els.singleNote.textContent = err.message;
      els.singleNote.dataset.tone = 'error';
      showToast(err.message, 'error');
    } finally {
      els.singleExtractBtn.disabled = false;
    }
  }

  function bindSingleExtract() {
    if (!els.singleExtractBtn) return;
    els.singleExtractBtn.addEventListener('click', extractSingleWork);
    els.singleIdInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        extractSingleWork();
      }
    });
  }

  /* ── 数据查看弹窗（作品原数据 / 数据残留共用）────── */

  function closeRawDialog() {
    if (!els.rawDialog) return;
    if (typeof els.rawDialog.close === 'function') els.rawDialog.close();
    else els.rawDialog.removeAttribute('open');
  }

  function fillJsonDialog(title, hint, text) {
    if (els.rawDialogTitle) els.rawDialogTitle.textContent = title;
    if (els.rawDialogHint) els.rawDialogHint.textContent = hint || '';
    if (els.rawJson) els.rawJson.textContent = text || '';
  }

  function openJsonDialog(title, hint, text) {
    if (!els.rawDialog) return;
    fillJsonDialog(title, hint, text);
    if (typeof els.rawDialog.showModal === 'function') {
      if (!els.rawDialog.open) els.rawDialog.showModal();
    } else {
      els.rawDialog.setAttribute('open', '');
    }
  }

  async function showSingleRawData() {
    const workId = state.singleId || 0;
    if (!workId) {
      showToast('先提取一个作品，再看原数据', 'error');
      return;
    }
    const hint = `作品 ${workId}：Pixiv /v1/illust/detail 原样返回，可直接复制。`;
    openJsonDialog('作品原数据', hint, '正在读取…');
    els.singleRawBtn.disabled = true;
    try {
      const data = await api(`/api/illust/${workId}/raw`);
      const raw = data && data.data ? data.data : data;
      fillJsonDialog('作品原数据', hint, JSON.stringify(raw, null, 2));
    } catch (err) {
      closeRawDialog();
      els.singleNote.textContent = `读取原数据失败：${err.message}`;
      els.singleNote.dataset.tone = 'error';
      showToast(err.message, 'error');
    } finally {
      els.singleRawBtn.disabled = false;
    }
  }

  function showResidueData(item, verdict) {
    if (!item) return;
    if (!verdict || !verdict.ok) {
      showToast('先扫描第一页残留，再看完整数据', 'error');
      return;
    }
    const detail = verdict.detail || {};
    const fields = detail.fields || {};
    const fieldKeys = Object.keys(fields);
    const markers = (Array.isArray(detail.markers) && detail.markers.length
      ? detail.markers
      : verdict.markers) || [];
    const evidence = detail.evidence || verdict.evidence || '';
    const exposure = detail.exposure || {};

    els.residueHint.textContent = `作品 ${item.id}《${(item.title || '').slice(0, 40)}》`
      + ` · 第一页 · ${Number(item.page_count) || 1} 页`
      + (verdict.partial ? ' · 正在补全完整数据…' : '');
    els.residueExposure.textContent = '';
    if (exposure.summary) {
      els.residueExposure.dataset.level = exposure.level || '';
      els.residueExposure.textContent = `暴露情况（${exposure.level || '?'}）：${exposure.summary}`;
    } else {
      delete els.residueExposure.dataset.level;
      els.residueExposure.textContent = verdict.ai
        ? `第一页检出残留：${markers.join('、') || '生成参数'}`
        : '第一页没有发现残留元数据';
    }

    const cleaned = Array.from(new Set(fieldKeys.map((key) => String(key).replace(
      /^\d+_p\d+\.(?:jpg|jpeg|png|webp|gif):/i,
      '',
    ))));
    els.residueKeys.textContent = '';
    const keyLabel = document.createElement('strong');
    keyLabel.textContent = '命中字段 ';
    const keyText = cleaned.length
      ? `${cleaned.slice(0, 3).join('、')}${cleaned.length > 3 ? ` 等 ${cleaned.length} 个字段` : ''}`
      : (verdict.ai ? (markers.join('、') || '已检测到元数据') : '没有命中字段');
    els.residueKeys.append(keyLabel, document.createTextNode(keyText));

    els.residueEvidence.hidden = !evidence;
    els.residueEvidence.textContent = evidence;
    els.residueDetailsSummary.textContent = `展开暴露的数据（${fieldKeys.length} 个字段）`;
    els.residueFields.textContent = '';
    renderHitExposure(els.residueFields, { fields });
    els.residueDetails.open = fieldKeys.length > 0;
    els.residuePixivLink.href = `https://www.pixiv.net/artworks/${item.id}`;

    state.residuePayload = {
      id: item.id,
      title: item.title || '',
      author: (item.author && item.author.name) || '',
      scan: {
        ai: Boolean(verdict.ai),
        bytes: verdict.bytes,
        damaged: Boolean(verdict.damaged),
        field_count: verdict.field_count,
        partial: Boolean(verdict.partial),
        markers,
        evidence,
        detail,
      },
    };
    if (els.residueDialog) {
      if (typeof els.residueDialog.showModal === 'function') {
        if (!els.residueDialog.open) els.residueDialog.showModal();
      } else {
        els.residueDialog.setAttribute('open', '');
      }
    }
    if (verdict.partial && !verdict._enriching) {
      verdict._enriching = true;
      api('/api/browse/scan', {
        method: 'POST',
        body: { ids: [item.id], quick: false },
      }).then((data) => {
        const fresh = (data.results || {})[String(item.id)];
        if (!fresh || !fresh.ok) throw new Error('完整数据读取失败');
        Object.assign(verdict, fresh);
        verdict._enriching = false;
        if (els.residueDialog && els.residueDialog.open) showResidueData(item, verdict);
      }).catch((err) => {
        verdict._enriching = false;
        showToast(`完整数据读取失败：${err.message}`, 'error');
      });
    }
  }

  function bindResidueDialog() {
    if (!els.residueDialog) return;
    const close = () => {
      if (typeof els.residueDialog.close === 'function') els.residueDialog.close();
      else els.residueDialog.removeAttribute('open');
    };
    els.residueDialogClose.addEventListener('click', close);
    els.residueDialog.addEventListener('click', (ev) => {
      if (ev.target === els.residueDialog) close();
    });
    els.residueCopyBtn.addEventListener('click', async () => {
      if (!state.residuePayload) return;
      try {
        await navigator.clipboard.writeText(JSON.stringify(state.residuePayload, null, 2));
        showToast('数据残留已复制');
      } catch {
        showToast('复制失败，浏览器不允许访问剪贴板', 'error');
      }
    });
  }

  function bindResidueBadge(badge, item, verdict, focusable = true) {
    badge.classList.add('is-clickable');
    badge.title = verdict.ai
      ? '点击查看完整数据残留'
      : '点击查看元数据明细';
    badge.addEventListener('click', (ev) => {
      ev.stopPropagation();
      showResidueData(item, verdict);
    });
    if (!focusable) return;
    badge.setAttribute('role', 'button');
    badge.tabIndex = 0;
    badge.addEventListener('keydown', (ev) => {
      if (ev.key !== 'Enter' && ev.key !== ' ') return;
      ev.preventDefault();
      ev.stopPropagation();
      showResidueData(item, verdict);
    });
  }

  function bindRawDialog() {
    if (!els.rawDialog || !els.singleRawBtn) return;
    els.singleRawBtn.addEventListener('click', showSingleRawData);
    els.rawDialogClose.addEventListener('click', closeRawDialog);
    els.rawDialog.addEventListener('click', (ev) => {
      if (ev.target === els.rawDialog) closeRawDialog();
    });
    els.rawCopyBtn.addEventListener('click', async () => {
      const text = els.rawJson.textContent || '';
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        showToast('原数据已复制');
      } catch {
        showToast('复制失败，浏览器不允许访问剪贴板', 'error');
      }
    });
  }

  /* ── 组件检查 / 自动安装 ─────────────────────────── */

  async function loadCapabilities() {
    if (!els.depSummary) return;
    els.depSummary.textContent = '正在检查运行环境…';
    try {
      const cap = await api('/api/capabilities');
      state.capabilities = cap;
      state.autoLoginReady = Boolean(cap.auto_login_ready);
      const items = Array.isArray(cap.items) ? cap.items : [];
      const missing = items.filter((item) => !item.installed);
      const broken = items.filter((item) => item.installed && item.needs);
      if (!missing.length && !broken.length) {
        els.depSummary.textContent = `运行环境正常（Python ${cap.python}）：一键登录、缩略图、动图转 gif、隐写深扫都能用。`;
        els.installDepsBtn.hidden = true;
      } else {
        const lines = [];
        missing.forEach((item) => {
          lines.push(`${item.name} 未安装${item.needs ? `（还需要 ${item.needs}）` : ''}：${item.why}`);
        });
        broken.forEach((item) => lines.push(`${item.name} 已装，但缺少 ${item.needs}`));
        els.depSummary.textContent = lines.join('；')
          + (cap.pip ? '。可以点右边按钮自动装。' : '。当前环境没有 pip，需要手动安装。');
        els.installDepsBtn.hidden = !cap.pip || !missing.length;
      }
      els.autoLoginBtn.disabled = !cap.auto_login_ready || Boolean(state.autoLoginSession);
      els.autoLoginBtn.textContent = cap.auto_login_ready ? '打开登录窗口' : '缺组件，用不了';
      els.autoLoginHint.textContent = cap.auto_login_ready
        ? '会打开程序内置的 Pixiv 登录窗口。登录完成（含验证码 / 2FA）后会自动抓取授权码并提取通行密钥，不需要按 F12，也不用手动复制。'
        : '当前环境用不了一键登录（缺组件）。可以先点上面「一键安装缺少的组件」，装完它会自动变可用；或者直接用手动提取。';
    } catch (err) {
      els.depSummary.textContent = `环境检查失败：${err.message}`;
    }
  }

  async function installMissingDeps() {
    if (!els.installDepsBtn) return;
    const cap = state.capabilities || {};
    const items = Array.isArray(cap.items) ? cap.items : [];
    const target = items.find((item) => !item.installed)
      || items.find((item) => item.installed && item.needs);
    if (!target) return;
    els.installDepsBtn.disabled = true;
    els.depLog.hidden = false;
    els.depLog.textContent = `正在安装 ${target.name}…\n`;
    els.depStatusText.textContent = '';
    delete els.depStatusText.dataset.tone;
    try {
      const started = await api('/api/deps/install', { method: 'POST', body: { package: target.key } });
      if (started.already) {
        els.depStatusText.textContent = '已经装好了';
        await loadCapabilities();
        return;
      }
      pollDepTask(started.task_id, 0);
    } catch (err) {
      els.depStatusText.textContent = err.message;
      els.depStatusText.dataset.tone = 'error';
      els.installDepsBtn.disabled = false;
    }
  }

  function pollDepTask(taskId, attempt) {
    setTimeout(async () => {
      try {
        const data = await api(`/api/deps/status/${encodeURIComponent(taskId)}`);
        if (Array.isArray(data.log) && data.log.length) {
          els.depLog.textContent = data.log.join('\n');
          els.depLog.scrollTop = els.depLog.scrollHeight;
        }
        if (data.state === 'running' && attempt < 80) {
          pollDepTask(taskId, attempt + 1);
          return;
        }
        if (data.state === 'done' && data.installed) {
          els.depStatusText.textContent = '安装完成，可以用了';
          els.depStatusText.dataset.tone = 'ok';
          await loadCapabilities();
        } else {
          els.depStatusText.textContent = '安装没成功，可以按 README 手动装';
          els.depStatusText.dataset.tone = 'error';
        }
        els.installDepsBtn.disabled = false;
      } catch (err) {
        if (attempt < 80) pollDepTask(taskId, attempt + 1);
        else els.installDepsBtn.disabled = false;
      }
    }, attempt === 0 ? 800 : 1500);
  }

  /* ── 输入文件夹：扫描本地图片，标出 AI 痕迹 ───────── */

  function inputState() {
    if (!state.input) {
      state.input = { items: [], filter: 'all', query: '', selected: '', busy: false, root: '' };
    }
    return state.input;
  }

  function openInputDialog() {
    if (!els.inputDialog) return;
    if (typeof els.inputDialog.showModal === 'function') els.inputDialog.showModal();
    else els.inputDialog.setAttribute('open', '');
    loadInputScan(false);
  }

  function closeInputDialog() {
    if (!els.inputDialog) return;
    try {
      els.inputDialog.close();
    } catch {
      els.inputDialog.removeAttribute('open');
    }
  }

  async function uploadLocalImage(file) {
    const response = await fetch('/api/inspect/local', {
      method: 'POST',
      headers: {
        'X-API-Token': state.apiToken || '',
        'X-File-Name': encodeURIComponent(file.name || 'image'),
        'Content-Type': 'application/octet-stream',
      },
      body: file,
    });
    const text = await response.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      throw new Error(`服务返回了非 JSON 内容（HTTP ${response.status}）`);
    }
    if (!response.ok || data.ok === false) {
      throw new Error(data.error || `请求失败（HTTP ${response.status}）`);
    }
    return data;
  }

  async function loadInputScan(force) {
    const st = inputState();
    if (st.busy) return;
    st.busy = true;
    if (els.inputStatus) {
      els.inputStatus.textContent = force ? '正在重新扫描…' : '正在扫描…';
      delete els.inputStatus.dataset.tone;
    }
    try {
      const data = await api(`/api/input/scan${force ? '?force=1' : ''}`);
      st.items = Array.isArray(data.items) ? data.items : [];
      st.root = data.root || '';
      st.meta = {
        count: Number(data.count) || 0,
        ai: Number(data.ai_count) || 0,
        failed: Number(data.failed_count) || 0,
        ms: Number(data.elapsed_ms) || 0,
        truncated: Boolean(data.truncated),
      };
      if (els.inputRootPath) {
        els.inputRootPath.textContent = st.root ? `扫描目录：${st.root}` : '';
      }
      renderInputFilters();
      renderInputList();
      if (els.inputStatus) {
        const parts = [`${st.meta.count} 张`];
        parts.push(st.meta.ai ? `${st.meta.ai} 张有 AI 痕迹` : '没有 AI 痕迹');
        if (st.meta.failed) parts.push(`${st.meta.failed} 张读不了`);
        const msText = st.meta.ms >= 1 ? `${st.meta.ms} ms` : '<1 ms（缓存）';
        els.inputStatus.textContent = `${parts.join(' · ')}（${msText}）`
          + (st.meta.truncated ? ' · 只扫了前 400 张' : '');
      }
    } catch (err) {
      if (els.inputStatus) {
        els.inputStatus.textContent = `扫描失败：${err.message}`;
        els.inputStatus.dataset.tone = 'error';
      }
      showToast(err.message, 'error');
    } finally {
      st.busy = false;
    }
  }

  function inputCounts() {
    const st = inputState();
    const counts = { all: st.items.length, ai: 0, clean: 0, failed: 0 };
    st.items.forEach((item) => {
      if (!item.ok) counts.failed += 1;
      else if (item.has_ai) counts.ai += 1;
      else counts.clean += 1;
    });
    return counts;
  }

  function renderInputFilters() {
    if (!els.inputFilters) return;
    const counts = inputCounts();
    els.inputFilters.querySelectorAll('button[data-filter]').forEach((button) => {
      const key = button.dataset.filter;
      button.classList.toggle('is-active', key === inputState().filter);
      const badge = button.querySelector('b');
      if (badge) badge.textContent = String(counts[key] ?? 0);
    });
  }

  function inputVisibleItems() {
    const st = inputState();
    const query = st.query.trim().toLowerCase();
    return st.items.filter((item) => {
      if (st.filter === 'ai' && !(item.ok && item.has_ai)) return false;
      if (st.filter === 'clean' && !(item.ok && !item.has_ai)) return false;
      if (st.filter === 'failed' && item.ok) return false;
      if (query
        && !(item.name || '').toLowerCase().includes(query)
        && !(item.rel || '').toLowerCase().includes(query)) return false;
      return true;
    });
  }

  function renderInputList() {
    if (!els.inputList) return;
    const items = inputVisibleItems();
    els.inputList.textContent = '';
    if (!items.length) {
      const empty = document.createElement('p');
      empty.className = 'hint input-empty';
      empty.textContent = inputState().items.length
        ? '没有符合筛选条件的图片'
        : '输入文件夹里还没有图片。把 png / jpg / webp 放进「输入」文件夹，再点「重新扫描」。';
      els.inputList.appendChild(empty);
      return;
    }
    const frag = document.createDocumentFragment();
    items.forEach((item) => frag.appendChild(inputRow(item)));
    els.inputList.appendChild(frag);
  }

  function inputRow(item) {
    const st = inputState();
    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'input-row';
    if (st.selected === item.rel) row.classList.add('is-selected');
    row.dataset.rel = item.rel;

    const thumb = document.createElement('span');
    thumb.className = 'input-thumb';
    if (item.thumb && item.ok) {
      const img = document.createElement('img');
      img.loading = 'lazy';
      img.alt = '';
      img.src = item.thumb;
      img.addEventListener('error', () => img.removeAttribute('src'));
      thumb.appendChild(img);
    } else {
      thumb.textContent = '?';
    }

    const main = document.createElement('span');
    main.className = 'input-row-main';
    const name = document.createElement('span');
    name.className = 'input-row-name';
    name.textContent = item.name || item.rel;
    const meta = document.createElement('span');
    meta.className = 'input-row-meta';
    const bits = [item.format || '未知格式'];
    if (item.size) bits.push(humanBytes(item.size));
    if (item.field_count) bits.push(`${item.field_count} 个字段`);
    if (item.dir) bits.push(item.dir);
    meta.textContent = bits.join(' · ');
    main.append(name, meta);

    const verdict = document.createElement('span');
    verdict.className = 'input-verdict';
    if (!item.ok) {
      verdict.classList.add('is-bad');
      verdict.textContent = '读不了';
    } else if (item.has_ai) {
      verdict.classList.add('is-ai');
      verdict.textContent = 'AI';
    } else {
      verdict.textContent = '无';
    }

    row.append(thumb, main, verdict);
    row.addEventListener('click', () => selectInputItem(item));
    return row;
  }

  async function selectInputItem(item) {
    inputState().selected = item.rel;
    renderInputList();
    if (!els.inputDetail) return;
    els.inputDetail.textContent = '';
    const loading = document.createElement('p');
    loading.className = 'hint';
    loading.textContent = '正在深扫（含 LSB 隐写）…';
    els.inputDetail.appendChild(loading);
    try {
      const data = await api(`/api/input/detail?p=${encodeURIComponent(item.rel)}`);
      renderInputDetail(data, item);
    } catch (err) {
      els.inputDetail.textContent = '';
      const line = document.createElement('p');
      line.className = 'hint';
      line.textContent = `读取失败：${err.message}`;
      els.inputDetail.appendChild(line);
    }
  }

  function detailLine(parent, label, value) {
    if (value === undefined || value === null || value === '') return;
    const p = document.createElement('p');
    p.className = 'input-detail-line';
    const strong = document.createElement('b');
    strong.textContent = `${label}：`;
    p.append(strong, document.createTextNode(String(value)));
    parent.appendChild(p);
  }

  function renderInputDetail(data, item) {
    if (!els.inputDetail) return;
    els.inputDetail.textContent = '';
    const head = document.createElement('div');
    head.className = 'input-detail-head';
    const title = document.createElement('h3');
    title.textContent = data.filename || item.name || item.rel;
    const chip = document.createElement('span');
    chip.className = 'input-verdict';
    if (!data.ok) {
      chip.classList.add('is-bad');
      chip.textContent = '读不了';
    } else if (data.has_ai_markers) {
      chip.classList.add('is-ai');
      chip.textContent = '检出 AI 痕迹';
    } else if (data.has_metadata) {
      chip.textContent = '有元数据，无 AI 痕迹';
    } else {
      chip.textContent = '无元数据';
    }
    head.append(title, chip);
    els.inputDetail.appendChild(head);

    const metaRow = document.createElement('p');
    metaRow.className = 'input-detail-meta';
    metaRow.textContent = [
      data.format || '未知格式',
      data.bytes || data.size ? humanBytes(data.bytes || data.size) : '',
      data.elapsed_ms ? `${data.elapsed_ms} ms` : '',
      data.damaged ? '文件损坏' : '',
    ].filter(Boolean).join(' · ');
    els.inputDetail.appendChild(metaRow);

    if (data.error) detailLine(els.inputDetail, '错误', data.error);
    detailLine(els.inputDetail, '证据', data.evidence || '（没有找到可读的证据文本）');

    const markers = Array.isArray(data.generation_markers) ? data.generation_markers : [];
    if (markers.length) {
      const wrap = document.createElement('div');
      wrap.className = 'input-detail-tags';
      markers.forEach((marker) => {
        const tag = document.createElement('span');
        tag.textContent = marker;
        wrap.appendChild(tag);
      });
      els.inputDetail.appendChild(wrap);
    }

    const fields = data.fields && typeof data.fields === 'object' ? data.fields : {};
    const keys = Object.keys(fields);
    if (keys.length) {
      const box = document.createElement('details');
      box.className = 'input-fields';
      box.open = keys.length <= 6;
      const summary = document.createElement('summary');
      summary.textContent = `全部字段（${keys.length}）`;
      box.appendChild(summary);
      keys.forEach((key) => {
        const value = fields[key];
        const line = document.createElement('p');
        const k = document.createElement('b');
        k.textContent = `${key}：`;
        const v = document.createElement('span');
        v.textContent = typeof value === 'string' ? value : JSON.stringify(value);
        line.append(k, v);
        box.appendChild(line);
      });
      els.inputDetail.appendChild(box);
    }

    const notes = Array.isArray(data.notes) ? data.notes : [];
    if (notes.length) {
      const box = document.createElement('details');
      box.className = 'input-notes';
      const summary = document.createElement('summary');
      summary.textContent = `解析提示（${notes.length}）`;
      box.appendChild(summary);
      notes.forEach((note) => {
        const line = document.createElement('p');
        line.textContent = note;
        box.appendChild(line);
      });
      els.inputDetail.appendChild(box);
    }

    const actions = document.createElement('div');
    actions.className = 'input-detail-actions';
    const openBtn = document.createElement('a');
    openBtn.className = 'btn btn-outline btn-sm';
    openBtn.textContent = '看原图';
    openBtn.href = data.file || item.file || '#';
    openBtn.target = '_blank';
    openBtn.rel = 'noopener noreferrer';
    const copyBtn = document.createElement('button');
    copyBtn.type = 'button';
    copyBtn.className = 'btn btn-quiet btn-sm';
    copyBtn.textContent = '复制 JSON';
    copyBtn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(JSON.stringify(data, null, 2));
        showToast('完整数据已复制');
      } catch {
        showToast('复制失败，浏览器不允许访问剪贴板', 'error');
      }
    });
    actions.append(openBtn, copyBtn);
    els.inputDetail.appendChild(actions);
  }

  async function inspectTempFile(file) {
    if (!file) return;
    inputState().selected = '';
    renderInputList();
    els.inputDetail.textContent = '';
    const loading = document.createElement('p');
    loading.className = 'hint';
    loading.textContent = `正在检查临时文件 ${file.name}…`;
    els.inputDetail.appendChild(loading);
    try {
      const data = await uploadLocalImage(file);
      renderInputDetail(data, { name: file.name, rel: file.name, file: '' });
      detailLine(els.inputDetail, '说明', '临时检查，没有写进输入文件夹');
    } catch (err) {
      els.inputDetail.textContent = '';
      const line = document.createElement('p');
      line.className = 'hint';
      line.textContent = `检查失败：${err.message}`;
      els.inputDetail.appendChild(line);
    }
  }

  function bindInputFolder() {
    if (!els.inputDialog) return;
    els.inspectLocalBtn.addEventListener('click', openInputDialog);
    els.inputClose.addEventListener('click', closeInputDialog);
    els.inputRescan.addEventListener('click', () => loadInputScan(true));
    els.inputOpen.addEventListener('click', async () => {
      try {
        await api('/api/open-output', { method: 'POST', body: { kind: 'input' } });
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
    els.inputPickTemp.addEventListener('click', () => els.inputTempFile.click());
    els.inputTempFile.addEventListener('change', () => {
      inspectTempFile(els.inputTempFile.files && els.inputTempFile.files[0]);
      els.inputTempFile.value = '';
    });
    els.inputFilters.addEventListener('click', (ev) => {
      const button = ev.target.closest('button[data-filter]');
      if (!button) return;
      inputState().filter = button.dataset.filter;
      renderInputFilters();
      renderInputList();
    });
    els.inputSearch.addEventListener('input', () => {
      inputState().query = els.inputSearch.value || '';
      renderInputList();
    });
    els.inputDialog.addEventListener('click', (ev) => {
      if (ev.target === els.inputDialog) closeInputDialog();
    });
  }

  function openExtractDialog() {
    els.extractStatus.textContent = '';
    els.extractCode.value = '';
    els.extractLoginLink.hidden = true;
    if (!state.autoLoginSession) {
      els.autoLoginBtn.disabled = false;
      els.autoLoginBtn.textContent = '打开登录窗口';
      setAutoLoginStatus('');
    } else {
      els.autoLoginBtn.disabled = true;
      els.autoLoginBtn.textContent = '登录窗口已打开';
    }
    if (typeof els.keyDialog.showModal === 'function') els.keyDialog.showModal();
    else els.keyDialog.setAttribute('open', '');
    loadCapabilities();
    refreshTokenSources();
    const fresh = state.extractSession && Date.now() - state.extractCreatedAt < 15 * 60 * 1000;
    if (fresh) {
      els.extractLoginLink.href = state.extractUrl;
      els.extractLoginLink.hidden = false;
    } else {
      state.extractSession = null;
      startExtractSession(false);
    }
  }

  function closeExtractDialog() {
    stopAutoPolling(true);
    try {
      els.keyDialog.close();
    } catch {
      els.keyDialog.removeAttribute('open');
    }
  }

  async function openPixivLogin() {
    setExtractStatus('正在生成授权链接…');
    if (!state.extractSession) {
      const ok = await startExtractSession(false);
      if (!ok) return;
    }
    const win = window.open(state.extractUrl, '_blank');
    if (win) win.opener = null;
    if (!win) {
      setExtractStatus('浏览器拦截了新窗口，请点「手动打开授权链接」。', 'error');
    } else {
      setExtractStatus('已打开登录页；登录后把回调 URL 或 code 粘贴到下面。');
    }
  }

  async function pasteExtractCode() {
    try {
      const text = await navigator.clipboard.readText();
      if (!text) {
        showToast('剪贴板是空的');
        return;
      }
      els.extractCode.value = text.trim();
      setExtractStatus('已从剪贴板读取，点「提取通行密钥」。');
    } catch {
      showToast('浏览器不允许读取剪贴板，请手动粘贴', 'error');
      els.extractCode.focus();
    }
  }

  async function finishExtract() {
    const code = els.extractCode.value.trim();
    if (!code) {
      setExtractStatus('请先粘贴授权码或回调 URL', 'error');
      els.extractCode.focus();
      return;
    }
    if (!state.extractSession) {
      const ok = await startExtractSession(false);
      if (!ok) return;
    }
    els.extractFinishBtn.disabled = true;
    setExtractStatus('正在向 Pixiv 换取通行密钥…');
    try {
      const data = await api('/api/token/extract/finish', {
        method: 'POST',
        body: { session_id: state.extractSession, code },
      });
      state.extractSession = null;
      els.tokenInput.value = data.refresh_token || '';
      els.extractCode.value = '';
      els.keySource.textContent = '已提取的密钥';
      els.keySource.title = '';
      closeExtractDialog();
      showToast(data.message || '通行密钥已提取');
      await connect();
    } catch (err) {
      state.extractSession = null;
      setExtractStatus(`${err.message} 已生成新的授权链接，请重新登录后再试。`, 'error');
      startExtractSession(false);
    } finally {
      els.extractFinishBtn.disabled = false;
    }
  }

  async function refreshTokenSources() {
    els.keySourceList.textContent = '扫描中…';
    try {
      const data = await api('/api/token/sources');
      renderTokenSources(Array.isArray(data.items) ? data.items : []);
    } catch (err) {
      els.keySourceList.textContent = `扫描失败：${err.message}`;
    }
  }

  function renderTokenSources(items) {
    els.keySourceList.textContent = '';
    if (!items.length) {
      const empty = document.createElement('p');
      empty.className = 'key-source-empty';
      empty.textContent = '没有找到可导入的密钥缓存；可以先用上面的登录页提取。';
      els.keySourceList.appendChild(empty);
      return;
    }
    items.forEach((item) => {
      const row = document.createElement('div');
      row.className = 'key-source';
      const meta = document.createElement('div');
      meta.className = 'key-source-meta';
      const title = document.createElement('span');
      title.className = 'key-source-title';
      const kind = item.kind || '密钥文件';
      title.textContent = `${kind}${item.account ? ` · ${item.account}` : ''} · ${item.masked || '…'}`;
      const path = document.createElement('span');
      path.className = 'key-source-path';
      path.textContent = item.source || '';
      path.title = item.source || '';
      meta.append(title, path);
      const use = document.createElement('button');
      use.type = 'button';
      use.className = 'btn btn-outline btn-sm';
      use.textContent = '使用';
      use.addEventListener('click', () => useImportedToken(item));
      row.append(meta, use);
      els.keySourceList.appendChild(row);
    });
  }

  function useImportedToken(item) {
    if (!item || !item.refresh_token) return;
    els.tokenInput.value = item.refresh_token;
    els.keySource.textContent = '已导入的密钥';
    els.keySource.title = item.source || '';
    closeExtractDialog();
    showToast(`已导入 ${item.kind || '本机'} 的通行密钥，正在连接…`);
    connect();
  }

  /* ── 历史扫描 ─────────────────────────────────── */

  function closeHistoryDialog() {
    try {
      els.historyDialog.close();
    } catch {
      els.historyDialog.removeAttribute('open');
    }
    els.historyDetail.hidden = true;
    els.historySessions.hidden = false;
    els.historyHits.textContent = '';
    els.historyEmpty.hidden = false;
    state.history.session = null;
    state.history.items = [];
    state.history.details.clear();
    state.history.expanded.clear();
  }

  async function openHistoryDialog() {
    if (typeof els.historyDialog.showModal === 'function') els.historyDialog.showModal();
    else els.historyDialog.setAttribute('open', '');
    els.historyDetail.hidden = true;
    els.historySessions.hidden = false;
    els.historySearch.value = '';
    els.historyLevel.value = '';
    await loadHistorySessions();
  }

  async function loadHistorySessions() {
    els.historySessions.textContent = '读取中…';
    try {
      const data = await api('/api/scan/history');
      renderHistorySessions(data.sessions || []);
    } catch (err) {
      els.historySessions.textContent = `读取失败：${err.message}`;
    }
  }

  function renderHistorySessions(sessions) {
    els.historySessions.textContent = '';
    if (!sessions.length) {
      const empty = document.createElement('p');
      empty.className = 'key-source-empty';
      empty.textContent = '还没有历史扫描记录。';
      els.historySessions.appendChild(empty);
      return;
    }
    sessions.forEach((session) => {
      const row = document.createElement('div');
      row.className = 'history-session';
      const meta = document.createElement('div');
      meta.className = 'history-session-meta';
      const title = document.createElement('span');
      title.className = 'history-session-title';
      const stats = session.stats || {};
      title.textContent = `${session.started_at || session.session} · 命中 ${stats.hits || 0} / 下载 ${stats.downloaded || 0}`;
      const sub = document.createElement('span');
      sub.className = 'history-session-sub';
      const modeLabel = session.mode === 'similar' ? '按作品找相似'
        : session.mode === 'related' ? '按相关推荐' : '按标签搜索';
      sub.textContent = `${session.session} · ${modeLabel} · 每批 ${session.batch_size || '?'} 个 · ${session.state || ''}`;
      meta.append(title, sub);
      const actions = document.createElement('div');
      actions.className = 'key-dialog-actions';
      const view = document.createElement('button');
      view.type = 'button';
      view.className = 'btn btn-outline btn-sm';
      view.textContent = '查看命中';
      view.addEventListener('click', () => openHistorySession(session));
      const folder = document.createElement('button');
      folder.type = 'button';
      folder.className = 'btn btn-quiet btn-sm';
      folder.textContent = '打开文件夹';
      folder.addEventListener('click', () => openScanSubdir(`AI元数据扫描/${session.session}`));
      actions.append(view, folder);
      row.append(meta, actions);
      els.historySessions.appendChild(row);
    });
  }

  function openHistorySession(session) {
    state.history.session = session.session;
    state.history.items = [];
    state.history.offset = 0;
    state.history.total = 0;
    state.history.expanded.clear();
    state.history.details.clear();
    els.historySessions.hidden = true;
    els.historyDetail.hidden = false;
    els.historySearch.value = '';
    els.historyLevel.value = '';
    const stats = session.stats || {};
    els.historySummary.textContent = `${session.started_at || session.session} · 命中 ${stats.hits || 0} 个 · 检查 ${stats.inspected || 0} 个`;
    loadHistoryHits(true);
  }

  function showHistoryList() {
    els.historyDetail.hidden = true;
    els.historySessions.hidden = false;
    state.history.session = null;
    loadHistorySessions();
  }

  async function loadHistoryHits(reset) {
    const session = state.history.session;
    if (!session) return;
    // 切会话时旧请求可能后到；用序号把过期响应丢掉，别把 A 的命中画到 B 名下
    const seq = (state.history.seq = Number(state.history.seq || 0) + 1);
    if (reset) {
      state.history.offset = 0;
      state.history.items = [];
      state.history.expanded.clear();
      state.history.details.clear();
    }
    state.history.query = els.historySearch.value.trim();
    state.history.level = els.historyLevel.value;
    const params = new URLSearchParams({
      offset: String(state.history.offset),
      limit: '20',
      q: state.history.query,
      level: state.history.level,
    });
    els.historyMore.disabled = true;
    try {
      const data = await api(`/api/scan/history/${encodeURIComponent(session)}/hits?${params.toString()}`);
      if (seq !== state.history.seq) return;
      state.history.total = data.total || 0;
      const items = data.items || [];
      state.history.items = reset ? items : state.history.items.concat(items);
      state.history.offset = state.history.items.length;
      els.historySummary.textContent = `${data.report?.started_at || session} · 命中 ${data.total || 0} 个` +
        ` · 检查 ${data.report?.stats?.inspected || 0} 个`;
      renderHistoryHits();
    } catch (err) {
      showToast(`读取历史命中失败：${err.message}`, 'error');
    } finally {
      els.historyMore.disabled = false;
    }
  }

  function renderHistoryHits() {
    const items = state.history.items;
    els.historyHits.textContent = '';
    items.forEach((hit) => {
      const card = document.createElement('article');
      card.className = 'scan-hit';
      const thumb = document.createElement('a');
      thumb.className = 'scan-hit-thumb';
      thumb.href = `https://www.pixiv.net/artworks/${hit.id}`;
      thumb.target = '_blank';
      thumb.rel = 'noopener noreferrer';
      if (hit.thumb_url) {
        const img = document.createElement('img');
        img.loading = 'lazy';
        img.alt = '';
        img.src = hit.thumb_url;
        thumb.appendChild(img);
      }
      const body = document.createElement('div');
      body.className = 'scan-hit-body';
      const title = document.createElement('a');
      title.className = 'scan-hit-title';
      title.href = `https://www.pixiv.net/artworks/${hit.id}`;
      title.target = '_blank';
      title.rel = 'noopener noreferrer';
      title.textContent = hit.title || `作品 ${hit.id}`;
      const meta = document.createElement('p');
      meta.className = 'scan-hit-meta';
      const author = document.createElement('span');
      author.textContent = hit.author?.name || '未知作者';
      const batch = document.createElement('span');
      batch.textContent = `第 ${hit.batch || '?'} 批`;
      const exposure = document.createElement('span');
      exposure.textContent = `暴露 ${hit.exposure?.level || '?'}`;
      meta.append(author, batch, exposure);
      const summary = document.createElement('p');
      summary.className = 'scan-hit-exposure';
      summary.textContent = hit.exposure?.summary || '';
      const details = document.createElement('details');
      details.className = 'scan-exposure';
      const detailSummary = document.createElement('summary');
      const fieldCount = Number(hit.field_count) || (hit.field_keys || []).length;
      detailSummary.textContent = `展开暴露的数据（${fieldCount} 个字段）`;
      const detailBody = document.createElement('div');
      detailBody.className = 'exposure-body';
      detailBody.textContent = '展开后加载…';
      details.append(detailSummary, detailBody);
      details.addEventListener('toggle', () => {
        if (details.open) {
          state.history.expanded.add(hit.id);
          loadHistoryHitDetail(hit.id, detailBody);
        } else {
          state.history.expanded.delete(hit.id);
        }
      });
      const actions = document.createElement('div');
      actions.className = 'scan-hit-actions';
      const detail = document.createElement('a');
      detail.href = `https://www.pixiv.net/artworks/${hit.id}`;
      detail.target = '_blank';
      detail.rel = 'noopener noreferrer';
      detail.textContent = '详细页';
      const folder = document.createElement('button');
      folder.type = 'button';
      folder.textContent = '打开作品文件夹';
      folder.addEventListener('click', () => openScanSubdir(hit.dir));
      actions.append(detail, folder);
      body.append(title, meta, summary, details, actions);
      card.append(thumb, body);
      els.historyHits.appendChild(card);
      if (state.history.expanded.has(hit.id)) {
        details.open = true;
        loadHistoryHitDetail(hit.id, detailBody);
      }
    });
    els.historyEmpty.hidden = items.length > 0;
    if (!items.length) {
      els.historyEmpty.textContent = state.history.query || state.history.level
        ? '没有匹配的命中作品。'
        : '这个会话没有命中作品。';
    }
    els.historyMore.hidden = state.history.items.length >= state.history.total;
    els.historyCount.textContent = state.history.total
      ? `已显示 ${state.history.items.length} / ${state.history.total}`
      : '';
  }

  async function loadHistoryHitDetail(hitId, container) {
    const cached = state.history.details.get(hitId);
    if (cached) {
      renderHitExposure(container, cached);
      return;
    }
    if (container.dataset.loading === '1') return;
    container.dataset.loading = '1';
    container.textContent = '读取中…';
    const session = state.history.session;
    if (!session) return;
    try {
      const data = await api(`/api/scan/history/${encodeURIComponent(session)}/hit/${hitId}`);
      state.history.details.set(hitId, data.hit);
      renderHitExposure(container, data.hit);
    } catch (err) {
      container.textContent = `读取失败：${err.message}`;
    } finally {
      container.dataset.loading = '0';
    }
  }

  async function exportHistory(format) {
    const session = state.history.session;
    if (!session) return;
    try {
      const data = await api(`/api/scan/history/${encodeURIComponent(session)}/export?format=${format}`);
      const blob = new Blob([data.content || ''], { type: data.content_type || 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = data.filename || `scan-hits.${format}`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    } catch (err) {
      showToast(`导出失败：${err.message}`, 'error');
    }
  }

  function openHistoryFolder() {
    const session = state.history.session;
    if (session) openScanSubdir(`AI元数据扫描/${session}`);
  }

  /* ── 下载库 ─────────────────────────────────────── */

  function librarySourceLabel(source) {
    return { download: '普通下载', scan: 'AI 扫描', hit: '命中隔离' }[source] || source;
  }

  function libraryGroupTitle(item, group) {
    if (group === 'author') return item.author?.name || '未知作者';
    if (group === 'tag') return item.tags?.[0] || '未分类';
    if (group === 'month') return (item.downloaded_at || '').slice(0, 7) || '未知月份';
    if (group === 'source') return librarySourceLabel(item.source);
    if (group === 'hit') return item.hit ? '元数据命中' : '未命中';
    if (group === 'type') return item.type === 'manga' ? '漫画' : '插画';
    return '全部作品';
  }

  function populateLibrarySelect(select, values, placeholder) {
    if (!select) return;
    const current = select.value;
    select.textContent = '';
    const empty = document.createElement('option');
    empty.value = '';
    empty.textContent = placeholder;
    select.appendChild(empty);
    values.forEach((entry) => {
      const name = typeof entry === 'string' ? entry : entry.name;
      const count = typeof entry === 'string' ? null : entry.count;
      if (!name) return;
      const option = document.createElement('option');
      option.value = name;
      option.textContent = count != null ? `${name}（${count}）` : name;
      select.appendChild(option);
    });
    if (Array.from(select.options).some((option) => option.value === current)) {
      select.value = current;
    }
  }

  function renderLibraryFacets(facets) {
    const tags = facets?.tags || [];
    const authors = facets?.authors || [];
    const sessions = Object.keys(facets?.sessions || {});
    els.libTagMenu.textContent = '';
    if (!tags.length) {
      const empty = document.createElement('p');
      empty.className = 'hint';
      empty.textContent = '还没有标签';
      els.libTagMenu.appendChild(empty);
    }
    tags.forEach((entry) => {
      const label = document.createElement('label');
      label.className = 'lib-tag-option';
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.value = entry.name;
      checkbox.checked = state.library.tags.has(entry.name);
      checkbox.addEventListener('change', () => {
        if (checkbox.checked) state.library.tags.add(entry.name);
        else state.library.tags.delete(entry.name);
        updateLibraryTagSummary();
        loadLibrary(true);
      });
      const name = document.createElement('span');
      name.textContent = entry.name;
      const count = document.createElement('span');
      count.textContent = String(entry.count ?? '');
      label.append(checkbox, name, count);
      els.libTagMenu.appendChild(label);
    });
    updateLibraryTagSummary();
    populateLibrarySelect(els.libAuthor, authors, '全部作者');
    populateLibrarySelect(els.libSession, sessions, '全部会话');
  }

  function updateLibraryTagSummary() {
    const count = state.library.tags.size;
    els.libTagSummary.textContent = count ? `已选 ${count} 个标签` : '全部标签';
  }

  function libraryQueryParams(force = false) {
    const params = new URLSearchParams();
    const values = {
      q: els.libSearch.value.trim(),
      source: els.libSource.value,
      type: els.libType.value,
      r18: els.libR18.value,
      hit: els.libHit.value,
      author: els.libAuthor.value,
      session: els.libSession.value,
      sort: els.libSort.value,
      offset: String(state.library.offset),
      limit: String(state.library.limit),
    };
    Object.entries(values).forEach(([key, value]) => {
      if (value && value !== 'all') params.set(key, value);
    });
    state.library.tags.forEach((tag) => params.append('tag', tag));
    if (force) params.set('refresh', '1');
    return params;
  }

  async function loadLibrary(reset = false, force = false) {
    if (state.library.loading) {
      // 记住"这次是续页还是重置"：只存一个布尔的话，点「加载更多」会被当成重置，
      // 已加载的几页和勾选都会没掉
      state.library.pending = true;
      state.library.pendingReset = Boolean(reset);
      return;
    }
    state.library.loading = true;
    if (reset) {
      state.library.offset = 0;
      state.library.selected.clear();
    }
    els.libSummary.textContent = '读取中…';
    els.libMore.disabled = true;
    try {
      const data = await api(`/api/library?${libraryQueryParams(force).toString()}`);
      const incoming = Array.isArray(data.items) ? data.items : [];
      if (reset) {
        state.library.items = incoming;
      } else {
        const existing = new Set(state.library.items.map((item) => `${item.dir}:${item.id}`));
        state.library.items = state.library.items.concat(
          incoming.filter((item) => !existing.has(`${item.dir}:${item.id}`)),
        );
      }
      state.library.total = Number(data.total) || 0;
      state.library.offset = state.library.items.length;
      state.library.facets = data.facets || {};
      renderLibraryFacets(data.facets || {});
      renderLibrary();
    } catch (err) {
      els.libSummary.textContent = `读取失败：${err.message}`;
    } finally {
      state.library.loading = false;
      els.libMore.disabled = false;
      if (state.library.pending) {
        const wasReset = state.library.pendingReset;
        state.library.pending = false;
        state.library.pendingReset = false;
        loadLibrary(wasReset);
      }
    }
  }

  function renderLibrary() {
    const items = state.library.items;
    const total = state.library.total;
    // facets 是全量聚合，items 只是当前已加载的那一页。
    // 之前用 items 统计却和"共 N 个作品"并排显示，首屏会把 3 个命中当成全库命中。
    const facets = state.library.facets || {};
    const sources = facets.sources || {};
    const fromFacets = Object.keys(sources).length > 0;
    const hits = fromFacets
      ? Number((facets.hit || {}).yes) || 0
      : items.filter((item) => item.hit).length;
    const downloaded = fromFacets
      ? Number(sources.download) || 0
      : items.filter((item) => item.source === 'download').length;
    const scanned = fromFacets
      ? Number(sources.scan) || 0
      : items.filter((item) => item.source === 'scan').length;
    const bytes = items.reduce((sum, item) => sum + (Number(item.bytes) || 0), 0);
    els.libSummary.textContent = total
      ? `共 ${total} 个作品 · 已加载 ${items.length} 个`
      : '没有找到作品';
    els.libStats.textContent = (total || items.length)
      ? `数据残留 ${hits}` +
        (items.length ? ` · 已加载 ${humanBytes(bytes)}` : '')
      : '';
    els.libGroups.textContent = '';

    if (!items.length) {
      els.libEmpty.hidden = false;
      els.libEmpty.textContent = total === 0 && !els.libSearch.value.trim()
        ? '下载库里还没有作品，先去抓取并下载一些吧。'
        : '没有符合当前筛选条件的作品。';
      els.libMore.hidden = true;
      updateLibrarySelectionUI();
      return;
    }
    els.libEmpty.hidden = true;

    const groupMode = els.libGroup.value;
    const groups = new Map();
    items.forEach((item) => {
      const key = groupMode === 'none' ? '全部作品' : libraryGroupTitle(item, groupMode);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(item);
    });

    groups.forEach((groupItems, title) => {
      const section = document.createElement('section');
      section.className = 'library-group';
      const heading = document.createElement('h3');
      heading.className = 'library-group-title';
      heading.textContent = title;
      const count = document.createElement('span');
      count.className = 'hint';
      count.textContent = `${groupItems.length} 个`;
      heading.appendChild(count);
      const grid = document.createElement('div');
      grid.className = 'library-grid';
      groupItems.forEach((item) => grid.appendChild(createLibraryCard(item)));
      section.append(heading, grid);
      els.libGroups.appendChild(section);
    });
    els.libMore.hidden = items.length >= total;
    updateLibrarySelectionUI();
  }

  function updateLibrarySelectionUI() {
    const count = state.library.selected.size;
    els.libDeleteSelected.textContent = `删除选中 (${count})`;
    els.libDeleteSelected.disabled = count === 0;
    const allSelected = state.library.items.length > 0
      && state.library.items.every((item) => state.library.selected.has(item.dir));
    els.libSelectAll.textContent = allSelected ? '取消全选' : '全选';
  }

  function toggleLibrarySelection(dir, selected) {
    if (selected) state.library.selected.add(dir);
    else state.library.selected.delete(dir);
    updateLibrarySelectionUI();
    const card = Array.from(els.libGroups.querySelectorAll('.library-card')).find(
      (element) => element.dataset.dir === dir,
    );
    if (card) {
      card.classList.toggle('is-selected', selected);
      const box = card.querySelector('.library-card-select');
      if (box) box.checked = selected;
    }
  }

  async function deleteLibraryDirs(dirs) {
    if (!dirs.length) return false;
    try {
      const data = await api('/api/library/delete', { method: 'POST', body: { dirs } });
      const deleted = data.deleted || [];
      if (data.errors && data.errors.length) {
        showToast(`已删除 ${deleted.length} 个，${data.errors.length} 个失败`, 'error');
      } else {
        showToast(`已删除 ${deleted.length} 个作品`);
      }
      state.library.selected.clear();
      closeLibraryViewer();
      await loadLibrary(true, true);
      return true;
    } catch (err) {
      showToast(err.message, 'error');
      return false;
    }
  }

  async function deleteSelectedLibrary() {
    const dirs = Array.from(state.library.selected);
    if (!dirs.length) return;
    if (!(await askConfirm(`确定永久删除选中的 ${dirs.length} 个作品吗？\n\n会删除对应的作品文件夹和里面的图片，不能恢复。`, '永久删除'))) {
      return;
    }
    await deleteLibraryDirs(dirs);
  }

  async function deleteCurrentLibraryItem() {
    const item = state.library.viewer;
    if (!item) return;
    if (!(await askConfirm(`确定永久删除「${item.title}」吗？\n\n会删除整个作品文件夹和里面的图片，不能恢复。`, '永久删除'))) {
      return;
    }
    await deleteLibraryDirs([item.dir]);
  }

  function selectAllLibrary() {
    const items = state.library.items;
    const allSelected = items.length > 0 && items.every((item) => state.library.selected.has(item.dir));
    if (allSelected) state.library.selected.clear();
    else items.forEach((item) => state.library.selected.add(item.dir));
    renderLibrary();
  }

  function createLibraryCard(item) {
    const card = document.createElement('article');
    card.className = 'library-card' + (state.library.selected.has(item.dir) ? ' is-selected' : '');
    if (item.hit) card.classList.add('has-residue');
    card.dataset.dir = item.dir;
    card.tabIndex = 0;
    card.setAttribute('role', 'button');
    card.setAttribute('aria-label', `查看 ${item.title}`);
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.className = 'library-card-select';
    check.checked = state.library.selected.has(item.dir);
    check.setAttribute('aria-label', `选择 ${item.title}`);
    check.addEventListener('click', (ev) => ev.stopPropagation());
    check.addEventListener('change', (ev) => {
      ev.stopPropagation();
      toggleLibrarySelection(item.dir, check.checked);
    });
    const cover = document.createElement('div');
    cover.className = 'library-card-cover';
    const img = document.createElement('img');
    img.loading = 'lazy';
    img.alt = '';
    img.src = item.cover || '';
    cover.appendChild(img);

    const badges = document.createElement('div');
    badges.className = 'library-card-badges';
    const source = document.createElement('span');
    source.className = 'library-badge';
    source.textContent = librarySourceLabel(item.source);
    badges.appendChild(source);
    if (item.hit) {
      const hit = document.createElement('span');
      hit.className = 'library-badge is-hit';
      hit.textContent = '有数据残留';
      badges.appendChild(hit);
    }
    if (item.x_restrict > 0) {
      const r18 = document.createElement('span');
      r18.className = 'library-badge is-r18';
      r18.textContent = 'R-18';
      badges.appendChild(r18);
    }
    cover.appendChild(badges);
    cover.appendChild(check);

    const body = document.createElement('div');
    body.className = 'library-card-body';
    const title = document.createElement('div');
    title.className = 'library-card-title';
    title.textContent = item.title || `作品 ${item.id}`;
    const sub = document.createElement('div');
    sub.className = 'library-card-sub';
    sub.textContent = `${item.author?.name || '未知作者'} · ${item.page_count || item.images.length} 页`;
    const tags = document.createElement('div');
    tags.className = 'library-card-tags';
    (item.tags || []).slice(0, 3).forEach((tag) => {
      const chip = document.createElement('span');
      chip.textContent = tag;
      tags.appendChild(chip);
    });
    body.append(title, sub, tags);
    card.append(cover, body);
    card.addEventListener('click', () => openLibraryViewer(item));
    card.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        openLibraryViewer(item);
      }
    });
    return card;
  }

  function openLibraryViewer(item) {
    if (!item || !Array.isArray(item.images) || !item.images.length) return;
    state.library.viewer = item;
    dispatchEvent(new CustomEvent('vx-work', { detail: { box: 'libViewer', id: item.id, author: item.author } }));
    state.library.detail = null;
    state.library.page = 0;
    els.libViewer.hidden = false;
    els.libViewerTitle.textContent = item.title || `作品 ${item.id}`;
    els.libViewerMeta.textContent = `${item.author?.name || '未知作者'} · ${librarySourceLabel(item.source)} · ${item.images.length} 页`;
    els.libViewerTags.textContent = (item.tags || []).slice(0, 8).join(' · ');
    renderLibraryViewerLeft(item, null);
    els.libViewerMetaState.textContent = '读取中…';
    els.libViewerMetadata.textContent = '正在读取这张作品的元数据…';
    renderLibraryViewerThumbs();
    showLibraryPage(0);
    loadLibraryDetail(item);
  }

  function closeLibraryViewer() {
    els.libViewer.hidden = true;
    els.libViewerImg.removeAttribute('src');
    els.libViewerThumbs.textContent = '';
    els.libViewerLeftBody.textContent = '';
    els.libViewerMetadata.textContent = '';
    els.libViewerMetaState.textContent = '';
    state.library.viewer = null;
    state.library.detail = null;
  }

  function appendLibraryKv(container, label, value) {
    if (value === undefined || value === null || value === '') return;
    const wrap = document.createElement('div');
    wrap.className = 'kv';
    const name = document.createElement('span');
    name.className = 'kv-label';
    name.textContent = label;
    const text = document.createElement('span');
    text.className = 'kv-value';
    text.textContent = String(value);
    wrap.append(name, text);
    container.appendChild(wrap);
  }

  function renderLibraryViewerLeft(item, detail) {
    const body = els.libViewerLeftBody;
    body.textContent = '';
    appendLibraryKv(body, '作品 ID', item.id);
    appendLibraryKv(body, '作者', item.author?.name || '未知作者');
    appendLibraryKv(body, '类型', item.type === 'manga' ? '漫画' : '插画');
    appendLibraryKv(body, '页数', `${item.images.length} 页${item.declared_page_count ? ` / 原作品 ${item.declared_page_count} 页` : ''}`);
    appendLibraryKv(body, '收藏', item.bookmarks);
    appendLibraryKv(body, '来源', librarySourceLabel(item.source));
    appendLibraryKv(body, '下载时间', item.downloaded_at || '未知');
    appendLibraryKv(body, '文件大小', humanBytes(item.bytes));
    appendLibraryKv(body, 'R-18', item.x_restrict > 0 ? '是' : '否');
    if (item.exposure && (item.exposure.level || item.exposure.summary)) {
      appendLibraryKv(body, '元数据暴露', `${item.exposure.level || ''} ${item.exposure.summary || ''}`.trim());
    }
    if (item.tags && item.tags.length) {
      const tagWrap = document.createElement('div');
      tagWrap.className = 'kv';
      const label = document.createElement('span');
      label.className = 'kv-label';
      label.textContent = '标签';
      const chips = document.createElement('div');
      chips.className = 'chip-row';
      item.tags.slice(0, 30).forEach((tag) => {
        const chip = document.createElement('span');
        chip.textContent = tag;
        chips.appendChild(chip);
      });
      tagWrap.append(label, chips);
      body.appendChild(tagWrap);
    }
    if (detail && detail.info) {
      appendLibraryKv(body, '作品标题', detail.info.title || '');
      appendLibraryKv(body, '目录', detail.dir || item.dir);
    }
  }

  function libraryMetaValue(value) {
    if (value === null || value === undefined) return '';
    if (typeof value === 'object') return JSON.stringify(value, null, 2);
    return String(value);
  }

  function appendLibraryField(container, key, value) {
    const wrap = document.createElement('div');
    wrap.className = 'library-meta-field';
    const head = document.createElement('div');
    head.className = 'library-meta-key';
    const label = document.createElement('span');
    label.textContent = key;
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.textContent = '复制';
    copy.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(libraryMetaValue(value));
        showToast('已复制字段内容');
      } catch {
        showToast('剪贴板不可用', 'error');
      }
    });
    head.append(label, copy);
    const pre = document.createElement('pre');
    pre.className = 'library-meta-value';
    pre.textContent = libraryMetaValue(value);
    wrap.append(head, pre);
    container.appendChild(wrap);
  }

  function renderLibraryMetadata(metadata) {
    const body = els.libViewerMetadata;
    body.textContent = '';
    if (!metadata) {
      els.libViewerMetaState.textContent = '没有扫描记录';
      const empty = document.createElement('p');
      empty.className = 'library-meta-empty';
      empty.textContent = '这个作品没有 metadata_scan.json。普通下载的作品默认没有元数据扫描记录。';
      body.appendChild(empty);
      return;
    }
    const fields = metadata.fields && typeof metadata.fields === 'object' ? metadata.fields : {};
    const files = Array.isArray(metadata.files) ? metadata.files : [];
    const fieldCount = Object.keys(fields).length;
    els.libViewerMetaState.textContent = metadata.has_metadata
      ? `命中 · ${fieldCount} 个字段`
      : '未命中残留元数据';
    if (!metadata.has_metadata && !fieldCount && !files.length) {
      const empty = document.createElement('p');
      empty.className = 'library-meta-empty';
      empty.textContent = '这张作品没有检测到残留的生成参数或隐写元数据。';
      body.appendChild(empty);
      return;
    }
    if (Array.isArray(metadata.markers) && metadata.markers.length) {
      const title = document.createElement('div');
      title.className = 'library-meta-section-title';
      title.textContent = '识别标记';
      body.appendChild(title);
      const chips = document.createElement('div');
      chips.className = 'chip-row';
      metadata.markers.forEach((marker) => {
        const chip = document.createElement('span');
        chip.textContent = String(marker);
        chips.appendChild(chip);
      });
      body.appendChild(chips);
    }
    if (metadata.evidence) {
      const title = document.createElement('div');
      title.className = 'library-meta-section-title';
      title.textContent = '证据摘要';
      body.appendChild(title);
      appendLibraryField(body, 'evidence', metadata.evidence);
    }
    if (fieldCount) {
      const title = document.createElement('div');
      title.className = 'library-meta-section-title';
      title.textContent = '全部字段';
      body.appendChild(title);
      Object.entries(fields).forEach(([key, value]) => appendLibraryField(body, key, value));
    }
    if (files.length) {
      const title = document.createElement('div');
      title.className = 'library-meta-section-title';
      title.textContent = '逐文件结果';
      body.appendChild(title);
      files.forEach((file, index) => {
        const label = `文件 ${index + 1}：${file.file || ''}`;
        appendLibraryField(body, label, {
          format: file.format,
          has_metadata: file.has_metadata,
          markers: file.markers,
          fields: file.fields,
          evidence: file.evidence,
          error: file.error,
        });
      });
    }
    if (metadata.checked_at) {
      const title = document.createElement('div');
      title.className = 'library-meta-section-title';
      title.textContent = '扫描时间';
      body.appendChild(title);
      const time = document.createElement('p');
      time.className = 'library-meta-empty';
      time.textContent = String(metadata.checked_at);
      body.appendChild(time);
    }
  }

  async function loadLibraryDetail(item) {
    const dir = item.dir;
    try {
      const data = await api(`/api/library/detail?dir=${encodeURIComponent(dir)}`);
      if (!state.library.viewer || state.library.viewer.dir !== dir) return;
      state.library.detail = data;
      renderLibraryViewerLeft(item, data);
      renderLibraryMetadata(data.metadata);
    } catch (err) {
      if (!state.library.viewer || state.library.viewer.dir !== dir) return;
      els.libViewerMetaState.textContent = '读取失败';
      els.libViewerMetadata.textContent = err.message;
    }
  }

  function renderLibraryViewerThumbs() {
    const item = state.library.viewer;
    if (!item) return;
    els.libViewerThumbs.textContent = '';
    item.images.forEach((image, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.setAttribute('aria-label', `第 ${index + 1} 页`);
      const img = document.createElement('img');
      img.loading = 'lazy';
      img.alt = '';
      img.src = image.thumb || image.url;
      button.appendChild(img);
      button.addEventListener('click', () => showLibraryPage(index));
      els.libViewerThumbs.appendChild(button);
    });
  }

  function showLibraryPage(index) {
    const item = state.library.viewer;
    if (!item) return;
    const page = Math.max(0, Math.min(index, item.images.length - 1));
    state.library.page = page;
    els.libViewerImg.src = item.images[page].url;
    els.libViewerCounter.textContent = `${page + 1} / ${item.images.length}`;
    els.libViewerPrev.disabled = page <= 0;
    els.libViewerNext.disabled = page >= item.images.length - 1;
    Array.from(els.libViewerThumbs.children).forEach((button, i) => {
      button.classList.toggle('is-active', i === page);
    });
    const active = els.libViewerThumbs.children[page];
    if (active && active.scrollIntoView) {
      active.scrollIntoView({ block: 'nearest', inline: 'center' });
    }
  }

  function openLibraryFolder() {
    const item = state.library.viewer;
    if (!item) return;
    api('/api/open-output', { method: 'POST', body: { subdir: item.dir } }).catch((err) => {
      showToast(err.message, 'error');
    });
  }

  function openLibraryPixiv() {
    const item = state.library.viewer;
    if (!item) return;
    window.open(`https://www.pixiv.net/artworks/${item.id}`, '_blank');
  }

  function openLibraryDialog() {
    closeLibraryViewer();
    if (typeof els.libraryDialog.showModal === 'function') els.libraryDialog.showModal();
    else els.libraryDialog.setAttribute('open', '');
    loadLibrary(true, true);
    els.libSearch.focus();
  }

  function closeLibraryDialog() {
    closeLibraryViewer();
    clearTimeout(state.library.timer);
    // 先播收起动画再真正关闭
    const box = els.libraryDialog;
    if (!box.open || box.classList.contains('is-closing')) return;
    box.classList.add('is-closing');
    setTimeout(() => {
      box.classList.remove('is-closing');
      try {
        box.close();
      } catch {
        box.removeAttribute('open');
      }
    }, 160);
  }

  /* ── 网络与设置 ─────────────────────────────────── */

  function formatSpeed(bps) {
    const value = Number(bps) || 0;
    if (value <= 0) return '0 B/s';
    if (value >= 1024 * 1024) return `${(value / (1024 * 1024)).toFixed(2)} MB/s`;
    if (value >= 1024) return `${(value / 1024).toFixed(1)} KB/s`;
    return `${Math.round(value)} B/s`;
  }

  function setSettingsStatus(text, tone = '') {
    els.settingsStatus.textContent = text;
    if (tone) els.settingsStatus.dataset.tone = tone;
    else delete els.settingsStatus.dataset.tone;
  }

  function applySettingsToUi(settings) {
    if (!settings) return;
    state.settings = settings;
    if (els.scanBatchSelect) {
      const batch = String(settings.scan_batch_size || 10);
      if (Array.from(els.scanBatchSelect.options).some((option) => option.value === batch)) {
        els.scanBatchSelect.value = batch;
      }
    }
  }

  function populateSettingsForm(settings) {
    const s = settings || state.settings || {};
    els.proxyMode.value = s.proxy_mode || 'system';
    els.proxyUrl.value = s.proxy_url || '';
    els.downloadTimeout.value = String(s.download_timeout || 25);
    els.downloadLimit.value = String(s.download_limit_kbps || 0);
    els.apiInterval.value = String(s.api_min_interval ?? 0.35);
    els.defaultBatch.value = String(s.scan_batch_size || 10);
    els.maxBatches.value = String(s.scan_max_batches || 0);
    els.maxDisk.value = String(s.scan_max_disk_gb || 0);
    els.notifyHits.checked = s.notify_hits !== false;
    syncProxyInputState();
  }

  function syncProxyInputState() {
    els.proxyUrl.disabled = els.proxyMode.value !== 'custom';
  }

  async function openSettingsDialog() {
    clearSpeedResults();
    setSettingsStatus('');
    if (typeof els.settingsDialog.showModal === 'function') els.settingsDialog.showModal();
    else els.settingsDialog.setAttribute('open', '');
    try {
      const data = await api('/api/settings');
      populateSettingsForm(data.settings);
      if (data.settings) applySettingsToUi(data.settings);
    } catch (err) {
      setSettingsStatus(err.message, 'error');
    }
  }

  function closeSettingsDialog() {
    try {
      els.settingsDialog.close();
    } catch {
      els.settingsDialog.removeAttribute('open');
    }
  }

  async function saveSettingsFromForm() {
    setSettingsStatus('正在保存…');
    const payload = {
      proxy_mode: els.proxyMode.value,
      proxy_url: els.proxyUrl.value.trim(),
      download_timeout: Number(els.downloadTimeout.value) || 25,
      download_limit_kbps: Math.max(0, Number(els.downloadLimit.value) || 0),
      api_min_interval: Number(els.apiInterval.value) || 0,
      scan_batch_size: Number(els.defaultBatch.value) || 10,
      scan_max_batches: Number(els.maxBatches.value) || 0,
      scan_max_disk_gb: Number(els.maxDisk.value) || 0,
      notify_hits: els.notifyHits.checked,
    };
    try {
      const data = await api('/api/settings', { method: 'POST', body: payload });
      applySettingsToUi(data.settings);
      populateSettingsForm(data.settings);
      setSettingsStatus('设置已保存', 'ok');
      showToast('设置已保存');
    } catch (err) {
      setSettingsStatus(err.message, 'error');
    }
  }

  function clearSpeedResults() {
    els.speedResults.hidden = true;
    els.speedResults.textContent = '';
    els.speedtestStatus.textContent = '';
    delete els.speedtestStatus.dataset.tone;
  }

  function renderSpeedResults(data) {
    els.speedResults.hidden = false;
    els.speedResults.textContent = '';
    const entries = [
      ['direct', '直连', data.results && data.results.direct],
      ['current', '当前线路', data.results && data.results.current],
    ];
    entries.forEach(([key, label, result]) => {
      const card = document.createElement('div');
      card.className = 'speed-card';
      if (!result || (!result.ok && result.error)) card.classList.add('is-error');
      const title = document.createElement('h4');
      title.textContent = label;
      const big = document.createElement('div');
      big.className = 'speed-big';
      big.textContent = result && result.ok ? formatSpeed(result.speed_bps) : '失败';
      const lines = document.createElement('div');
      lines.className = 'speed-line';
      if (result) {
        const latency = result.latency_ms != null ? `${result.latency_ms} ms` : '—';
        lines.textContent = `延迟 ${latency} · 首字节 ${result.first_byte_ms != null ? `${result.first_byte_ms} ms` : '—'}`;
        if (result.ok && result.bytes) {
          lines.textContent += ` · 采样 ${(result.bytes / 1024).toFixed(0)} KB`;
        }
      }
      card.append(title, big, lines);
      if (result && result.error) {
        const error = document.createElement('p');
        error.className = 'speed-err';
        error.textContent = result.error;
        card.appendChild(error);
      }
      els.speedResults.appendChild(card);
    });
    els.speedtestStatus.textContent = `目标：${data.target || 'Pixiv'}`;
    delete els.speedtestStatus.dataset.tone;
  }

  async function runSpeedtest() {
    els.runSpeedtestBtn.disabled = true;
    els.speedtestStatus.textContent = '测试中，直连可能较慢…';
    clearSpeedResults();
    try {
      const data = await api('/api/network/speedtest', {
        method: 'POST',
        body: {
          proxy_mode: els.proxyMode.value,
          proxy_url: els.proxyUrl.value.trim(),
        },
      });
      renderSpeedResults(data);
    } catch (err) {
      els.speedtestStatus.textContent = err.message;
      els.speedtestStatus.dataset.tone = 'error';
    } finally {
      els.runSpeedtestBtn.disabled = false;
    }
  }

  function maybeRequestNotificationPermission() {
    if (!state.settings || state.settings.notify_hits === false) return;
    if (!('Notification' in window)) return;
    if (Notification.permission === 'default') {
      Notification.requestPermission().catch(() => {});
    }
  }

  function notifyHit(title) {
    if (!state.settings || state.settings.notify_hits === false) return;
    if (!('Notification' in window) || Notification.permission !== 'granted') return;
    try {
      new Notification('AI 元数据命中', { body: title || '发现带残留元数据的作品' });
    } catch { /* 忽略 */ }
  }

  /* ── 方向切换 ───────────────────────────────────── */

  function preferredWorksMode() {
    return state.ids.length ? 'similar' : 'tag';
  }

  function syncWorksModeFromIds() {
    if (state.mode !== 'tag' && state.mode !== 'similar') return;
    const wanted = preferredWorksMode();
    if (wanted !== state.mode) setMode(wanted, false);
  }

  function setMode(mode, persist = true) {
    if (mode !== 'tag' && mode !== 'similar' && mode !== 'related' && mode !== 'user') return;
    state.mode = mode;
    const isWorks = mode === 'tag' || mode === 'similar';
    const isRelated = mode === 'related';
    const isUser = mode === 'user';
    els.tabWorks.classList.toggle('is-active', isWorks);
    els.tabRelated.classList.toggle('is-active', isRelated);
    els.tabAuthor.classList.toggle('is-active', isUser);
    els.tabWorks.setAttribute('aria-selected', String(isWorks));
    els.tabRelated.setAttribute('aria-selected', String(isRelated));
    els.tabAuthor.setAttribute('aria-selected', String(isUser));
    els.panelWorks.hidden = isUser;
    els.panelTag.hidden = isRelated;
    els.panelSimilar.hidden = isUser;
    els.panelAuthor.hidden = !isUser;
    els.similarTagOptions.hidden = isRelated || mode === 'tag';
    els.relatedOptions.hidden = !isRelated;
    els.scanBtn.hidden = isRelated;
    els.relatedStartBtn.hidden = !isRelated;
    if (els.idActionSwitch) els.idActionSwitch.hidden = isRelated;
    syncScanLabel();
    updateNextButton();
    if (els.idNote) {
      els.idNote.textContent = isRelated
        ? '从种子作品的相关推荐开始，一层层往下找；每次「下一批」继续抓没出现过的作品。'
        : '可选：从 2 到 10 个作品里提取画风标签。填了 ID 会同时用作品标签和上面的手动标签找相似；不填就是按标签搜索。';
    }
    if (isTagOrSimilar(mode)) {
      els.seedNote.hidden = true;
      els.seedNote.textContent = '';
    }
    updateCardHints();
    if (isUser) {
      els.seedNote.hidden = true;
      els.seedNote.textContent = '';
    } else if (mode === 'tag') {
      renderSeedPreview();
    } else {
      scheduleSeedPreview();
    }
    updateSaveButton();
    if (persist) saveSettings();
  }

  function isTagOrSimilar(mode) {
    return mode === 'tag' || mode === 'similar';
  }

  function bindTabs() {
    const tabs = [els.tabWorks, els.tabRelated, els.tabAuthor];
    const modes = ['works', 'related', 'user'];
    tabs.forEach((tab, index) => {
      tab.addEventListener('click', () => {
        if (modes[index] === 'works') setMode(preferredWorksMode());
        else setMode(modes[index]);
      });
      tab.addEventListener('keydown', (ev) => {
        if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight') return;
        ev.preventDefault();
        const next = tabs[(index + (ev.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
        next.focus();
        next.click();
      });
    });
    // 「逛逛」不是标签页，点了直接开独立窗口
    if (els.tabBrowse) els.tabBrowse.addEventListener('click', openBrowseWindow);
  }

  /* ── 标签输入 ───────────────────────────────────── */

  function parseTagText(text) {
    return String(text)
      .split(/[,，、\n]+/)
      .map((t) => t.trim())
      .filter(Boolean);
  }

  function addTags(raw) {
    const incoming = Array.isArray(raw) ? raw : parseTagText(raw);
    let count = 0;
    incoming.forEach((tag) => {
      const clean = String(tag).trim().slice(0, 60);
      if (!clean) return;
      if (state.tags.some((t) => t.toLowerCase() === clean.toLowerCase())) return;
      if (state.tags.length >= 20) return;
      state.tags.push(clean);
      count += 1;
    });
    if (count > 0) {
      renderTags();
      saveSettings();
    }
    return count;
  }

  function removeTag(tag) {
    state.tags = state.tags.filter((t) => t !== tag);
    renderTags();
    saveSettings();
  }

  function renderTags() {
    els.tagChips.textContent = '';
    state.tags.forEach((tag) => {
      const chip = document.createElement('span');
      chip.className = 'chip';
      const label = document.createElement('span');
      label.textContent = tag;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.setAttribute('aria-label', `移除标签 ${tag}`);
      btn.textContent = '×';
      btn.addEventListener('click', () => removeTag(tag));
      chip.append(label, btn);
      els.tagChips.appendChild(chip);
    });
    updateSaveButton();
  }

  function bindTagInput() {
    // 从逛逛复制来的一串标签（空格 / 逗号 / 顿号 / 换行分隔）一次拆成多个
    els.tagInput.addEventListener('paste', (event) => {
      const clipboard = event.clipboardData || window.clipboardData;
      const text = clipboard ? clipboard.getData('text') : '';
      if (!text) return;
      const parts = text.split(/[\s,，、;；\n\r]+/).map((part) => part.trim()).filter(Boolean);
      if (parts.length <= 1) return;
      event.preventDefault();
      const added = addTags(parts);
      els.tagInput.value = '';
      if (added) {
        els.tagInput.focus();
        showToast(`已从粘贴内容拆出 ${parts.length} 个标签`);
      }
    });
    els.tagInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' || ev.key === ',' || ev.key === '，') {
        ev.preventDefault();
        const value = els.tagInput.value.trim();
        if (value) addTags(value);
        els.tagInput.value = '';
      } else if (ev.key === 'Backspace' && !els.tagInput.value && state.tags.length) {
        removeTag(state.tags[state.tags.length - 1]);
      }
    });
    els.tagInput.addEventListener('blur', () => {
      const value = els.tagInput.value.trim();
      if (value) {
        addTags(value);
        els.tagInput.value = '';
      }
    });
    els.tagInput.addEventListener('paste', (ev) => {
      const text = ev.clipboardData?.getData('text');
      if (!text) return;
      ev.preventDefault();
      const parts = parseTagText(text);
      if (parts.length > 1) {
        addTags(parts);
        els.tagInput.value = '';
      } else {
        els.tagInput.value = text.trim();
      }
    });
  }

  /* ── 作品 ID 输入 ───────────────────────────────── */

  function parseIds(text) {
    const seen = new Set();
    const ids = [];
    (String(text).match(/\d{5,12}/g) || []).forEach((raw) => {
      const id = Number(raw);
      if (!Number.isSafeInteger(id) || id <= 0 || seen.has(id)) return;
      seen.add(id);
      ids.push(id);
    });
    return ids.slice(0, 10);
  }

  function renderIdChips() {
    state.ids = parseIds(els.idInput.value);
    els.idChips.textContent = '';
    state.ids.forEach((id) => {
      const chip = document.createElement('span');
      chip.className = 'chip';
      const label = document.createElement('span');
      label.textContent = String(id);
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.setAttribute('aria-label', `移除作品 ${id}`);
      btn.textContent = '×';
      btn.addEventListener('click', () => {
        const rest = state.ids.filter((x) => x !== id);
        els.idInput.value = rest.join('\n');
        renderIdChips();
      });
      chip.append(label, btn);
      els.idChips.appendChild(chip);
    });
    const n = state.ids.length;
    if (state.idAction === 'exact') {
      // 只取模式：不要提示"提取画风标签"，那会让人以为还在找相似
      els.idNote.textContent = n
        ? `已识别 ${n} 个作品，将直接取这几个本身，不去找相似。`
        : '只按这些 ID 取作品本身，不去找相似；取到后直接勾选下载。最多 10 个。';
      delete els.idNote.dataset.tone;
    } else if (!n) {
      els.idNote.textContent = '填 2 到 10 个作品，按它们共同的画风找相似。';
      delete els.idNote.dataset.tone;
    } else if (n === 1) {
      els.idNote.textContent = '已识别 1 个作品，建议再补几个，画风标签会更准。';
      delete els.idNote.dataset.tone;
    } else if (n >= 10) {
      els.idNote.textContent = '已识别 10 个作品（上限），多余的 ID 被忽略。';
      els.idNote.dataset.tone = 'warn';
    } else {
      els.idNote.textContent = `已识别 ${n} 个作品，将提取共同画风标签并排序相似作品。`;
      delete els.idNote.dataset.tone;
    }
    if (state.mode === 'related') {
      els.idNote.textContent = n
        ? `已识别 ${n} 个种子作品，将沿相关推荐一层层往下找；每次「下一批」不重复。`
        : '从种子作品的相关推荐开始，一层层往下找；每次「下一批」继续抓没出现过的作品。';
      delete els.idNote.dataset.tone;
    }
    updateSaveButton();
    scheduleSeedPreview();
  }

  /* ── 搜索池 / 保存搜索 ─────────────────────────── */

  function tagsFromItem(item) {
    const raw = (state.mode === 'similar' && Array.isArray(item.match_tags) && item.match_tags.length)
      ? item.match_tags
      : (Array.isArray(item.tags) ? item.tags : []);
    const seen = new Set();
    const result = [];
    raw.forEach((tag) => {
      const name = (typeof tag === 'string' ? tag : (tag && tag.name) || '').trim();
      if (!name) return;
      const low = name.toLowerCase();
      if (GENERIC_TAGS.has(low) || seen.has(low)) return;
      seen.add(low);
      result.push(name);
    });
    if (!result.length) {
      raw.forEach((tag) => {
        const name = (typeof tag === 'string' ? tag : (tag && tag.name) || '').trim();
        const low = name.toLowerCase();
        if (name && !seen.has(low)) {
          seen.add(low);
          result.push(name);
        }
      });
    }
    return result.slice(0, 8);
  }

  const STYLE_TAG_KEYWORDS = [
    '画風', '塗り', '水彩', '厚塗り', '線画', 'アニメ調', 'セル', 'ちび',
    'デフォルメ', 'タッチ', '彩色', 'モノクロ', '油絵', '筆', '質感', '陰影',
    '光', '構図', '背景', 'アニメ', '漫画', 'イラスト',
  ];

  function isStyleTagName(name) {
    const low = String(name || '').toLowerCase();
    return STYLE_TAG_KEYWORDS.some((keyword) => low.includes(String(keyword).toLowerCase()));
  }

  function addTagsFromWork(item, onlyStyle = false) {
    let list = tagsFromItem(item);
    if (onlyStyle) list = list.filter(isStyleTagName);
    if (!list.length) {
      showToast(onlyStyle ? '这个作品没有可加入的画风标签' : '这个作品没有可加入的标签', 'error');
      return;
    }
    const added = addTags(list);
    if (!added) {
      showToast('这些标签已经在搜索池里了');
      return;
    }
    setMode('tag');
    showToast(`已把 ${added} 个标签加入搜索池`);
  }

  function rightClickHint() {
    return '右键打开操作菜单';
  }

  function updateCardHints() {
    const hint = rightClickHint();
    $$('.card .thumb-wrap', els.grid).forEach((el) => {
      el.title = `左键点图片选中或取消，${hint}`;
    });
  }

  function closeCardMenu() {
    els.cardMenu.hidden = true;
    els.cardMenu.textContent = '';
    state.menuItem = null;
  }

  function addCardMenuItem(label, handler, primary = false) {
    const button = document.createElement('button');
    button.type = 'button';
    button.setAttribute('role', 'menuitem');
    button.textContent = label;
    if (primary) button.style.color = 'var(--accent)';
    button.addEventListener('click', () => {
      closeCardMenu();
      handler();
    });
    els.cardMenu.appendChild(button);
  }

  function openCardMenu(item, x, y) {
    state.menuItem = item;
    els.cardMenu.textContent = '';
    let count = 0;
    const add = (id, label, run, accent) => {
      if (!menuPrefEnabled('main', id)) return;
      addCardMenuItem(label, run, accent);
      count += 1;
    };
    if (state.mode === 'similar' || state.mode === 'related') {
      add('seed', '把作品加入种子列表', () => addSeedFromWork(item), true);
      add('tagsStyle', '只加画风标签到标签池', () => addTagsFromWork(item, true));
      add('tagsAll', '加入全部标签到标签池', () => addTagsFromWork(item, false));
    } else {
      add('tagsStyle', '只加画风标签到标签池', () => addTagsFromWork(item, true), true);
      add('tagsAll', '加入全部标签到标签池', () => addTagsFromWork(item, false));
      add('seed', '把作品加入种子列表', () => addSeedFromWork(item));
    }
    add('bookmarkPublic', '收藏到 P 站（公开）', () => browseBookmark(item, 'public'));
    add('bookmarkPrivate', '收藏（私密）', () => browseBookmark(item, 'private'));
    add('follow', '关注该作者', () => browseFollow(item.author));
    add('block', isAuthorBlocked(item.author && item.author.id)
      ? '取消拉黑该作者'
      : '拉黑该作者（不再显示他的作品）', () => toggleBlockAuthor(item.author));
    add('copyTags', '复制标签', () => browseCopyTags(item));
    if (count) {
      const divider = document.createElement('hr');
      els.cardMenu.appendChild(divider);
    }
    add('pixiv', '在 Pixiv 打开详细页', () => {
      window.open(`https://www.pixiv.net/artworks/${item.id}`, '_blank');
    });
    add('copyLink', '复制作品链接', () => {
      browseCopyText(`https://www.pixiv.net/artworks/${item.id}`, '作品链接已复制');
    });
    add('copyId', '复制作品 ID', async () => {
      try {
        await navigator.clipboard.writeText(String(item.id));
        showToast(`已复制 ID ${item.id}`);
      } catch {
        showToast('剪贴板不可用', 'error');
      }
    });
    if (!count) {
      showToast('右键菜单被全部关掉了，可以在「设置 → 右键菜单」里打开');
      return;
    }
    els.cardMenu.hidden = false;
    const rect = els.cardMenu.getBoundingClientRect();
    const left = Math.max(8, Math.min(x, window.innerWidth - rect.width - 8));
    const top = Math.max(8, Math.min(y, window.innerHeight - rect.height - 8));
    els.cardMenu.style.left = `${left}px`;
    els.cardMenu.style.top = `${top}px`;
  }

  function addSeedFromWork(item) {
    const id = Number(item.id);
    if (!id) return;
    if (state.ids.includes(id)) {
      showToast('这个作品已经在种子列表里了');
      return;
    }
    if (state.ids.length >= 10) {
      showToast('种子作品最多 10 个', 'error');
      return;
    }
    if (state.mode !== 'similar' && state.mode !== 'related') setMode('similar');
    state.relatedSession = null;
    state.relatedExhausted = false;
    els.relatedNextBtn.hidden = true;
    els.idInput.value = [...state.ids, id].join('\n');
    renderIdChips();
    showToast(`已把作品 ${id} 加入种子列表`);
  }

  /* ── 种子作品预览 ───────────────────────────────── */

  function scheduleSeedPreview() {
    clearTimeout(state.seedTimer);
    state.seedError = '';
    renderSeedPreview();
    if (state.mode !== 'similar' || !state.ids.length) return;
    state.seedTimer = setTimeout(fetchSeedDetails, 650);
  }

  async function fetchSeedDetails() {
    if (state.mode !== 'similar') return;
    const missing = state.ids.filter((id) => !state.seedCache.has(id));
    if (!missing.length) {
      renderSeedPreview();
      return;
    }
    const seq = ++state.seedFetchSeq;
    try {
      const data = await api('/api/lookup', { method: 'POST', body: { ids: missing } });
      if (seq !== state.seedFetchSeq) return;
      (data.items || []).forEach((item) => state.seedCache.set(item.id, item));
      (data.errors || []).forEach((err) => {
        state.seedCache.set(err.id, null);
        // 后端会说清是"作品已删除"还是"R-18 未开启"或接口报错，别只显示"读取失败"
        if (err.message) state.seedErrors.set(err.id, err.message);
      });
      state.seedError = '';
    } catch (err) {
      if (seq !== state.seedFetchSeq) return;
      state.seedError = err.message;
    }
    renderSeedPreview();
  }

  function renderSeedPreview() {
    const show = state.mode === 'similar' && state.ids.length > 0;
    els.seedPreview.hidden = !show;
    if (!show) {
      els.seedGrid.textContent = '';
      return;
    }
    els.seedGrid.textContent = '';
    let missing = 0;
    let failed = 0;
    state.ids.forEach((id) => {
      const cached = state.seedCache.get(id);
      let node;
      if (cached) {
        node = document.createElement('a');
        node.className = 'seed-thumb';
        node.href = `https://www.pixiv.net/artworks/${id}`;
        node.target = '_blank';
        node.rel = 'noopener noreferrer';
        node.title = `${cached.title || id}（${Number(cached.page_count) || 1} 页）`;
        const img = document.createElement('img');
        img.loading = 'lazy';
        img.alt = '';
        img.src = cached.thumb_url;
        const pages = document.createElement('span');
        pages.className = 'seed-pages';
        pages.textContent = `${Number(cached.page_count) || 1} 页`;
        node.append(img, pages);
      } else {
        missing += cached === undefined ? 1 : 0;
        failed += cached === null ? 1 : 0;
        node = document.createElement('div');
        node.className = `seed-thumb ${cached === null ? 'is-error' : 'is-loading'}`;
        node.textContent = cached === null ? '读取失败' : '…';
        const reason = state.seedErrors.get(id);
        node.title = cached === null
          ? `作品 ${id} 读取失败${reason ? `：${reason}` : ''}`
          : `作品 ${id} 读取中`;
      }
      els.seedGrid.appendChild(node);
    });
    if (missing > 0) {
      els.seedPreviewState.textContent = state.seedError || '读取中…';
    } else if (failed > 0) {
      els.seedPreviewState.textContent = `${failed} 个读取失败`;
    } else {
      els.seedPreviewState.textContent = '';
    }
  }

  function captureSearch() {
    return {
      mode: state.mode,
      tags: [...state.tags],
      ids: [...state.ids],
      r18Mode: r18Mode(),
      excludeR18G: excludeR18GEnabled(),
      workType: getWorkType(),
      sort: els.sortSelect.value,
      limit: Number(els.limitSelect.value),
      bookmark: Math.max(0, Number(els.bookmarkInput.value) || 0),
      includeRelated: els.includeRelated.checked,
      seedTagLimit: Number(els.seedTagLimit.value),
    };
  }

  function searchName(cfg) {
    return cfg.mode === 'tag' ? cfg.tags.join(' + ') : `ID ${cfg.ids.join(', ')}`;
  }

  function searchSignature(cfg) {
    return JSON.stringify({
      m: cfg.mode, t: cfg.tags, i: cfg.ids, r: cfg.r18, w: cfg.workType,
      s: cfg.sort, l: cfg.limit, b: cfg.bookmark, ir: cfg.includeRelated, st: cfg.seedTagLimit,
    });
  }

  function trimText(text, max) {
    const value = String(text || '');
    return value.length > max ? `${value.slice(0, max)}…` : value;
  }

  function loadSavedSearches() {
    try {
      const raw = JSON.parse(localStorage.getItem(SAVED_KEY) || '[]');
      state.saved = Array.isArray(raw)
        ? raw.filter((entry) => entry && Array.isArray(entry.tags) && Array.isArray(entry.ids)).slice(0, 12)
        : [];
    } catch {
      state.saved = [];
    }
    renderSavedSearches();
  }

  function persistSavedSearches() {
    try {
      localStorage.setItem(SAVED_KEY, JSON.stringify(state.saved));
    } catch { /* 忽略存储失败 */ }
  }

  function saveCurrentSearch() {
    const cfg = captureSearch();
    const hasQuery = cfg.mode === 'tag' ? cfg.tags.length > 0 : cfg.ids.length > 0;
    if (!hasQuery) {
      showToast('先填写标签或作品 ID 再保存', 'error');
      return;
    }
    const signature = searchSignature(cfg);
    const oldIndex = state.saved.findIndex((entry) => searchSignature(entry) === signature);
    if (oldIndex >= 0) state.saved.splice(oldIndex, 1);
    state.saved.unshift({ id: Date.now(), name: searchName(cfg), ...cfg });
    state.saved = state.saved.slice(0, 12);
    persistSavedSearches();
    renderSavedSearches();
    showToast(oldIndex >= 0 ? '这条搜索已经保存过，已移到最前' : '已保存这次搜索');
  }

  function restoreSavedSearch(entry) {
    if (!entry) return;
    setMode(entry.mode === 'similar' ? 'similar' : 'tag');
    state.tags = Array.isArray(entry.tags) ? entry.tags.slice(0, 20) : [];
    renderTags();
    els.idInput.value = (entry.ids || []).join('\n');
    renderIdChips();
    setR18Mode(entry.r18Mode || (entry.r18 ? 'yes' : 'no'));
    if (els.excludeR18G) els.excludeR18G.checked = entry.excludeR18G !== false;
    const radio = document.querySelector(`input[name="workType"][value="${entry.workType}"]`);
    if (radio) radio.checked = true;
    if (SORTS.has(entry.sort)) els.sortSelect.value = entry.sort;
    if (entry.limit) els.limitSelect.value = String(entry.limit);
    els.bookmarkInput.value = String(entry.bookmark || 0);
    els.includeRelated.checked = entry.includeRelated !== false;
    els.seedTagLimit.value = String(entry.seedTagLimit || 6);
    saveSettings();
    updateSaveButton();
    setScanState(`已恢复保存的搜索：${trimText(searchName(entry), 40)}`);
    showToast('搜索条件已恢复，点「扫描匹配作品」重新抓取');
  }

  function removeSavedSearch(id) {
    state.saved = state.saved.filter((entry) => entry.id !== id);
    persistSavedSearches();
    renderSavedSearches();
  }

  function renderSavedSearches() {
    els.savedChips.textContent = '';
    els.savedRow.hidden = state.saved.length === 0;
    state.saved.forEach((entry) => {
      const chip = document.createElement('span');
      chip.className = 'chip saved-chip';
      chip.title = `恢复这条搜索：${entry.name}`;
      chip.tabIndex = 0;
      chip.setAttribute('role', 'button');
      const label = document.createElement('span');
      label.textContent = trimText(entry.name, 34);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.setAttribute('aria-label', `删除保存的搜索 ${trimText(entry.name, 20)}`);
      remove.textContent = '×';
      remove.addEventListener('click', (ev) => {
        ev.stopPropagation();
        removeSavedSearch(entry.id);
      });
      chip.addEventListener('click', () => restoreSavedSearch(entry));
      chip.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') {
          ev.preventDefault();
          restoreSavedSearch(entry);
        }
      });
      chip.append(label, remove);
      els.savedChips.appendChild(chip);
    });
  }

  function updateSaveButton() {
    const hasQuery = state.mode === 'tag' ? state.tags.length > 0 : state.ids.length > 0;
    if (els.saveSearchBtn) els.saveSearchBtn.disabled = !hasQuery;
  }

  /* ── 扫描 ───────────────────────────────────────── */

  function authorIdFromInput() {
    const raw = (els.authorInput && els.authorInput.value ? els.authorInput.value : '').trim();
    const match = raw.match(/(\d{3,12})/);
    return match ? Number(match[1]) : 0;
  }

  function currentPreviewPayload() {
    const isUser = state.mode === 'user';
    const limit = state.pageMode === 'page' ? state.pageSize : Number(els.limitSelect.value);
    // 标签搜索默认只要 20 个：以前不管数量都先抓 5 页（漫画还要再搜 2 页），
    // 每次刷新要串行等 6 个 API 间隔。按数量估算页数，剩下的由“加载更多”接上。
    const tagPages = Math.min(5, Math.max(1, Math.ceil((Number(limit) || 20) / 30)));
    return {
      mode: state.mode,
      tags: (state.mode === 'tag' || state.mode === 'similar') ? state.tags : [],
      ids: (state.mode === 'similar' || state.mode === 'related') ? state.ids : [],
      user_id: isUser ? authorIdFromInput() : 0,
      ...r18Payload(),
      ...blockedAuthorPayload(),
      work_type: getWorkType(),
      sort: els.sortSelect.value,
      limit,
      min_bookmarks: Math.max(0, Number(els.bookmarkInput.value) || 0),
      pages: state.pageMode === 'page' ? 1 : (state.mode === 'tag' ? tagPages : (isUser ? 2 : 5)),
      seed_tag_limit: Number(els.seedTagLimit.value),
      include_related: els.includeRelated.checked,
      skip_existing: els.skipExisting.checked,
    };
  }

  async function scan() {
    if (state.mode === 'related') {
      startRelatedCrawl();
      return;
    }
    if (state.mode === 'similar' && state.idAction === 'exact') {
      return scanExactIds();
    }
    if (state.scanning || state.jobId || isScanRunning()) return;
    if (!state.connected) {
      setScanState('请先连接账号后再扫描。', 'error');
      els.tokenInput.focus();
      return;
    }
    if (state.mode === 'tag' && !state.tags.length) {
      setScanState('请先添加至少一个标签。', 'error');
      els.tagInput.focus();
      return;
    }
    if (state.mode === 'similar' && !state.ids.length) {
      setScanState('请先填写至少一个作品 ID。', 'error');
      els.idInput.focus();
      return;
    }
    if (state.mode === 'user' && !authorIdFromInput()) {
      setScanState('请先填写作者 ID（数字），或粘贴作者主页链接。', 'error');
      els.authorInput.focus();
      return;
    }
    if (state.scan.view) {
      state.scan.view = false;
      applyWorkspaceView();
    }
    state.scanning = true;
    els.scanBtn.disabled = true;
    const oldLabel = els.scanBtn.innerHTML;
    els.scanBtn.textContent = '扫描中…';
    const started = performance.now();
    setScanState(
      state.mode === 'similar' ? '正在提取画风标签并检索相似作品…'
        : state.mode === 'user' ? '正在拉取该作者的作品…'
          : '正在按标签检索作品…',
    );
    try {
      const data = await api('/api/preview', { method: 'POST', body: currentPreviewPayload() });
      const items = Array.isArray(data.items) ? data.items : [];
      const elapsed = ((performance.now() - started) / 1000).toFixed(1);
      applyPreview(items, data);
      const stats = data.stats || {};
      setScanState(itemSummaryText(items, stats, elapsed), items.length ? 'ok' : '');
      if (!items.length) showToast('这次没有匹配到作品，试试放宽筛选条件', 'error');
    } catch (err) {
      setScanState(err.message, 'error');
      showToast(err.message, 'error');
    } finally {
      state.scanning = false;
      els.scanBtn.disabled = false;
      els.scanBtn.innerHTML = oldLabel;
    }
  }

  function updateNextButton() {
    const isTag = state.mode === 'tag';
    const isUser = state.mode === 'user';
    const canNext = state.itemsMode === state.mode && (isTag || isUser
      ? Boolean(state.tagCursor) && state.items.length > 0
      : (state.mode === 'similar' || state.mode === 'related') && state.items.length > 0);
    const exhausted = (isTag || isUser) ? !state.tagCursor : state.relatedExhausted;
    [els.relatedNextBtn, els.relatedNextTop].forEach((button) => {
      if (!button) return;
      button.hidden = !canNext || state.pageMode === 'page';
      button.disabled = Boolean(state.nextBusy || state.relatedBusy || exhausted);
    });
    if (els.relatedNextBtn) {
      els.relatedNextBtn.textContent = state.nextBusy
        ? '正在加载下一批…'
        : (exhausted ? '没有更多了' : '下一批（换一批）');
    }
    if (els.relatedNextTop) {
      els.relatedNextTop.textContent = exhausted ? '没有更多了' : '下一批';
    }
  }

  function appendItems(incoming, summaryLabel) {
    state.itemsMode = state.mode;
    const existing = new Set(state.items.map((item) => item.id));
    const fresh = dropBlockedAuthors(incoming).filter((item) => !existing.has(item.id));
    state.items = state.items.concat(fresh);
    fresh.forEach((item) => state.picked.set(item.id, true));
    renderGrid();
    els.emptyState.hidden = true;
    els.grid.hidden = state.items.length === 0;
    els.selectAllWrap.hidden = state.items.length === 0;
    const summaryText = `${summaryLabel}：本批 ${fresh.length} 个，共 ${state.items.length} 个。左键点图片选中，${rightClickHint()}。`;
    state.resultSummaryText = summaryText;
    els.resultSummary.textContent = summaryText;
    syncSelectAll();
    updateDownloadButton();
    return fresh.length;
  }

  async function nextTagBatch() {
    if (state.nextBusy || !state.tagCursor) return;
    state.nextBusy = true;
    updateNextButton();
    try {
      const payload = currentPreviewPayload();
      payload.cursor = state.tagCursor;
      payload.pages = 1;
      const data = await api('/api/preview', { method: 'POST', body: payload });
      state.tagCursor = data.next_cursor || '';
      const added = appendItems(data.items || [], '标签下一批');
      setScanState(
        added ? `已加载下一批：新增 ${added} 个，共 ${state.items.length} 个`
          : '没有更多结果了，可以换个标签或放宽筛选。',
        added ? 'ok' : '',
      );
      if (!added) showToast('没有更多结果了');
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      state.nextBusy = false;
      updateNextButton();
    }
  }

  async function nextSimilarBatch() {
    if (state.nextBusy || !state.items.length) return;
    if (state.relatedSession) {
      await nextRelatedBatch();
      return;
    }
    state.nextBusy = true;
    updateNextButton();
    try {
      const payload = relatedPayload();
      payload.exclude_ids = state.items.map((item) => item.id);
      const data = await api('/api/related/start', { method: 'POST', body: payload });
      applyRelatedBatch(data, true);
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      state.nextBusy = false;
      updateNextButton();
    }
  }

  function maybeAutoLoadSimilar() {
    if (state.mode !== 'similar' || state.itemsMode !== 'similar' || !state.items.length) return;
    if (state.scanning || state.nextBusy || state.relatedBusy || state.scan.view || state.jobId) return;
    if (state.relatedExhausted) return;
    const gap = document.documentElement.scrollHeight - (window.innerHeight + window.scrollY);
    if (gap < 700) nextSimilarBatch();
  }

  function maybeAutoLoadMore() {
    if (state.pageMode === 'page') return;
    if (!state.items.length || !state.itemsMode) return;
    if (state.scanning || state.nextBusy || state.relatedBusy || state.scan.view || state.jobId) return;
    if (state.relatedExhausted) return;
    if (els.relatedNextTop && els.relatedNextTop.disabled) return;
    if (window.scrollY <= 0) return;
    const gap = document.documentElement.scrollHeight - (window.innerHeight + window.scrollY);
    if (gap < 700) nextBatch();
  }

  async function nextBatch() {
    if (state.mode === 'tag' || state.mode === 'user') {
      return nextTagBatch();
    }
    if (state.mode === 'similar') return nextSimilarBatch();
    return nextRelatedBatch();
  }

  function relatedPayload() {
    return {
      ids: state.ids,
      ...r18Payload(),
      ...blockedAuthorPayload(),
      work_type: getWorkType(),
      min_bookmarks: Math.max(0, Number(els.bookmarkInput.value) || 0),
      batch_size: state.pageMode === 'page'
        ? state.pageSize
        : (Number(els.relatedBatch.value) || 20),
      skip_existing: els.skipExisting.checked,
    };
  }

  function applyRelatedBatch(data, append) {
    state.itemsMode = state.mode;
    const incoming = dropBlockedAuthors(Array.isArray(data.items) ? data.items : []);
    state.relatedSession = data.session_id || state.relatedSession;
    state.relatedBatchNo = Number(data.batch) || (state.relatedBatchNo + 1);
    state.relatedExhausted = Boolean(data.exhausted);
    if (!append) {
      state.items = incoming;
      state.gridPage = 1;
      state.picked = new Map();
      incoming.forEach((item) => state.picked.set(item.id, true));
    } else {
      const existing = new Set(state.items.map((item) => item.id));
      state.items = state.items.concat(incoming.filter((item) => !existing.has(item.id)));
      incoming.forEach((item) => {
        if (!state.picked.has(item.id)) state.picked.set(item.id, false);
      });
    }
    renderGrid();
    els.emptyState.hidden = true;
    els.grid.hidden = state.items.length === 0;
    els.selectAllWrap.hidden = state.items.length === 0;
    const added = append ? incoming.length : state.items.length;
    const batchLabel = state.mode === 'related' ? '相关推荐' : '相似相关';
    const summaryText = state.items.length
      ? `${batchLabel}第 ${state.relatedBatchNo} 批：本批 ${added} 个，共 ${state.items.length} 个。左键点图片选中，${rightClickHint()}。`
      : '没有找到相关推荐。';
    state.resultSummaryText = summaryText;
    els.resultSummary.textContent = summaryText;
    syncSelectAll();
    updateDownloadButton();
    const stats = data.stats || {};
    setScanState(
      `第 ${state.relatedBatchNo} 批 · 已发现 ${state.items.length} 个 · 待展开 ${stats.frontier || 0} 个`,
      state.items.length ? 'ok' : '',
    );
    updateNextButton();
    if (data.warnings && data.warnings.length) {
      showToast(data.warnings[data.warnings.length - 1], 'error');
    }
    if (!append && !state.items.length) {
      showToast('没有找到相关推荐，试试换种子作品或放宽筛选', 'error');
    }
  }

  async function startRelatedCrawl() {
    if (state.relatedBusy) return;
    if (!state.connected) {
      setScanState('请先连接账号后再搜索。', 'error');
      els.tokenInput.focus();
      return;
    }
    if (!state.ids.length) {
      setScanState('请先填写至少一个作品 ID。', 'error');
      els.idInput.focus();
      return;
    }
    state.relatedBusy = true;
    state.relatedSession = null;
    state.relatedBatchNo = 0;
    state.relatedExhausted = false;
    els.relatedStartBtn.disabled = true;
    els.relatedStartBtn.textContent = '正在收集相关推荐…';
    els.relatedNextBtn.hidden = true;
    if (els.relatedNextTop) els.relatedNextTop.hidden = true;
    if (state.scan.view) {
      state.scan.view = false;
      applyWorkspaceView();
    }
    try {
      const data = await api('/api/related/start', { method: 'POST', body: relatedPayload() });
      applyRelatedBatch(data, false);
    } catch (err) {
      setScanState(err.message, 'error');
      showToast(err.message, 'error');
    } finally {
      state.relatedBusy = false;
      els.relatedStartBtn.disabled = false;
      els.relatedStartBtn.textContent = '按相关推荐往下搜';
      updateNextButton();
    }
  }

  async function nextRelatedBatch() {
    if (state.relatedBusy || !state.relatedSession || state.relatedExhausted) return;
    state.relatedBusy = true;
    els.relatedNextBtn.disabled = true;
    els.relatedNextBtn.textContent = '正在加载下一批…';
    try {
      const data = await api('/api/related/next', {
        method: 'POST',
        body: {
          session_id: state.relatedSession,
          batch_size: state.pageMode === 'page'
            ? state.pageSize
            : (Number(els.relatedBatch.value) || 20),
        },
      });
      applyRelatedBatch(data, true);
      if (!data.items || !data.items.length) {
        showToast(data.exhausted ? '相关推荐已经走完了' : '这一批没有新的作品');
      }
    } catch (err) {
      setScanState(err.message, 'error');
      showToast(err.message, 'error');
    } finally {
      state.relatedBusy = false;
      updateNextButton();
    }
  }


  function itemSummaryText(items, stats, elapsed) {
    if (!items.length) return '没有匹配结果。可以减少筛选条件后重试。';
    const parts = [`匹配 ${items.length} 个作品`];
    if (stats.candidates) parts.push(`候选 ${stats.candidates} 个`);
    if (stats.api_calls) parts.push(`接口调用 ${stats.api_calls} 次`);
    if (elapsed) parts.push(`耗时 ${elapsed} 秒`);
    const summary = parts.join('，');
    const limit = Number(els.limitSelect.value) || 20;
    if (items.length < Math.max(3, limit * 0.4)) {
      return `${summary}。符合筛选的作品偏少，可把作品类型切到「全部」或降低最低收藏数。`;
    }
    return summary;
  }

  function applyPreview(items, data) {
    items = dropBlockedAuthors(items);
    state.items = items;
    state.gridPage = 1;
    state.itemsMode = state.mode;
    state.picked = new Map();
    items.forEach((item) => state.picked.set(item.id, true));
    state.tagCursor = (state.mode === 'tag' || state.mode === 'user')
      ? (data.next_cursor || '') : '';
    if (state.mode === 'similar') {
      state.relatedSession = null;
      state.relatedExhausted = false;
      state.relatedBatchNo = 0;
    }
    renderGrid();
    renderSeed(data.seed);
    els.emptyState.hidden = true;
    els.grid.hidden = items.length === 0;
    els.selectAllWrap.hidden = items.length === 0;
    const summaryText = items.length
      ? `共 ${items.length} 个作品，按匹配度排序。左键点图片选中，${rightClickHint()}。`
      : '没有结果';
    state.resultSummaryText = summaryText;
    els.resultSummary.textContent = summaryText;
    syncSelectAll();
    updateDownloadButton();
    updateNextButton();
  }

  function renderSeed(seed) {
    if (!seed || !Array.isArray(seed.tags) || !seed.tags.length) {
      els.seedNote.hidden = true;
      els.seedNote.textContent = '';
      return;
    }
    const tags = seed.tags.slice(0, 10);
    els.seedNote.hidden = false;
    els.seedNote.textContent = '';
    const label = document.createElement('span');
    label.className = 'seed-label';
    label.textContent = '种子画风标签';
    els.seedNote.appendChild(label);
    tags.forEach((tag) => {
      const chip = document.createElement('span');
      chip.className = 'chip chip-seed';
      if (tag.style) {
        chip.classList.add('is-style');
        chip.title = `画风关键词，权重 ${Number(tag.weight || 0).toFixed(2)}，${tag.count || 1} 个种子作品命中`;
      } else {
        chip.title = `权重 ${Number(tag.weight || 0).toFixed(2)}，${tag.count || 1} 个种子作品命中`;
      }
      const name = document.createElement('span');
      name.textContent = tag.name;
      const weight = document.createElement('span');
      weight.className = 'weight';
      weight.textContent = Number(tag.weight || 0).toFixed(1);
      chip.append(name, weight);
      els.seedNote.appendChild(chip);
    });
  }

  /* ── 结果网格 ───────────────────────────────────── */

  /* ── 逛逛：独立窗口的发现流 ─────────────────────── */

  const BROWSE_LIMIT = 24;
  const BROWSE_SCAN_CHUNK = 4;

  function browseState() {
    if (!state.browse) {
      state.browse = {
        source: 'recommended',
        tag: '',
        rankingMode: 'day',
        cursor: '',
        exhausted: false,
        busy: false,
        filling: false,
        items: [],
        users: [],
        loaded: false,
        filter: 'all',
        r18Mode: 'all',
        onlyNew: false,
        onlyAi: false,
        verdicts: {},
        scanBusy: false,
        scanTotal: 0,
        scanDone: 0,
        menuItem: null,
        detailItem: null,
        jobId: '',
        jobTimer: null,
        jobItem: null,
        autoScan: true,
        scanQueue: [],
        scanWorker: false,
        paused: false,
        bookmarked: {},
        followed: {},
        pageMode: 'scroll',
        pageSize: 20,
        page: 1,
      };
      try {
        const saved = JSON.parse(localStorage.getItem('pixiv-browse-page') || '{}') || {};
        state.browse.pageMode = saved.mode === 'page' ? 'page' : 'scroll';
        state.browse.pageSize = [10, 20, 30, 50].includes(Number(saved.size)) ? Number(saved.size) : 20;
      } catch { /* 隐私模式忽略 */ }
    }
    return state.browse;
  }

  function openBrowseWindow() {
    if (els.browseWindow) keepOpen(els.browseWindow);
    if (!els.browseWindow) return;
    els.browseWindow.hidden = false;
    document.body.classList.add('browse-open');
    const browse = browseState();
    if (!browse.loaded) {
      loadBrowse(true);
    } else {
      renderBrowseFeed();
      updateBrowseScanUi();
    }
    // 之前关窗时暂停的自动扫描，重新打开继续
    browse.paused = false;
    scheduleAutoScan();
    // 之前开的下载还在跑：把进度条接回来
    if (browse.jobId) {
      setBrowseJobBar(true);
      pollBrowseJob(browse.jobId);
    }
  }

  // 先播收起动画再隐藏；中途重新打开会取消动画，done 不会执行
  function fadeClose(node, done) {
    if (node.hidden || !node.animate) { done(); return; }
    node.getAnimations().forEach((a) => a.cancel());
    node.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(.95)' }],
      { duration: 180, easing: 'ease-in', fill: 'forwards', id: 'closing' }).onfinish = (e) => {
      done();
      e.target.cancel();
    };
  }

  function keepOpen(node) {
    node.getAnimations?.().filter((a) => a.id === 'closing').forEach((a) => a.cancel());
  }

  window.vxSnapshot = () => ({ items: state.items || [], payload: currentPreviewPayload() });
  window.vxToast = showToast;
  window.vxClearMainSelection = () => {
    state.picked = new Map();
    syncSelectAll();
    updateDownloadButton();
  };
  window.vxClearLibrarySelection = () => {
    state.library.selected.clear();
    renderLibrary();
  };
  addEventListener('vx-open', (e) => openBrowseViewer(e.detail));

  function closeBrowseWindow() {
    if (!els.browseWindow) return;
    fadeClose(els.browseWindow, () => {
      els.browseWindow.hidden = true;
      document.body.classList.remove('browse-open');
    });
    // 关窗即暂停自动扫描：队列保留，重新打开时继续，不在后台偷跑
    const closedBrowse = browseState();
    closedBrowse.paused = true;
    setBrowseScanStatus(closedBrowse.scanQueue.length ? '已暂停自动扫描（重新打开逛逛继续）' : '');
    hideBrowseMenu();
    closeBrowseDetail();
    closeBrowseViewer();
    // 逛逛里还在下载：关窗后交给主界面继续显示进度，别让任务变成"看不见"
    const browse = browseState();
    if (browse.jobId) {
      clearTimeout(browse.jobTimer);
      browse.jobTimer = null;
      if (state.jobId) pollJob();
    }
  }

  function setBrowseSource(source, options = {}) {
    const browse = browseState();
    browse.source = source;
    browse.page = 1;
    if (options.tag !== undefined) browse.tag = options.tag;
    Array.from(els.browseSources.querySelectorAll('button')).forEach((button) => {
      button.classList.toggle('is-active', button.dataset.source === source);
    });
    if (els.browseRankingMode) els.browseRankingMode.hidden = source !== 'ranking';
    if (els.browseTagRow) els.browseTagRow.hidden = source !== 'tag';
    if (source === 'tag') loadTrendingTags();
    loadBrowse(true);
  }

  async function loadTrendingTags(force = false) {
    if (!els.browseTagRow) return;
    if (!force && state.trendingTags.length) {
      renderTrendingTags();
      return;
    }
    try {
      const data = await api(`/api/trending-tags${force ? '?refresh=1' : ''}`);
      state.trendingTags = Array.isArray(data.tags) ? data.tags : [];
      renderTrendingTags();
    } catch (err) {
      if (els.browseStatus) els.browseStatus.textContent = `热门标签读取失败：${err.message}`;
    }
  }

  function renderTrendingTags() {
    if (!els.browseTagRow) return;
    els.browseTagRow.textContent = '';
    state.trendingTags.slice(0, 30).forEach((entry) => {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'chip';
      chip.textContent = entry.translated || entry.tag;
      chip.title = `按标签「${entry.tag}」浏览`;
      chip.dataset.tag = entry.tag;
      chip.addEventListener('click', () => {
        const browse = browseState();
        browse.tag = entry.tag;
        Array.from(els.browseTagRow.querySelectorAll('button')).forEach((button) => {
          button.classList.toggle('is-active', button.dataset.tag === entry.tag);
        });
        loadBrowse(true);
      });
      if (entry.tag === browseState().tag) chip.classList.add('is-active');
      els.browseTagRow.appendChild(chip);
    });
  }

  const BROWSE_R18_BASE = {
    day_r18: 'day',
    week_r18: 'week',
    day_male_r18: 'day',
    day_female_r18: 'day',
  };
  // 这些来源本身没有 R-18 内容（Pixiv 的推荐/新作流不返回 R-18）
  const BROWSE_NO_R18_SOURCES = new Set(['recommended', 'new', 'users']);

  function setBrowseR18(mode, options = {}) {
    const browse = browseState();
    const safe = ['all', 'no', 'only'].includes(mode) ? mode : 'all';
    browse.r18Mode = safe;
    if (safe === 'only') {
      // 没有 R-18 的来源直接切到 R-18 日榜（榜单模式不自动改，用户自己在下拉里选）
      if (BROWSE_NO_R18_SOURCES.has(browse.source)) {
        browse.source = 'ranking';
        browse.rankingMode = 'day_r18';
        if (els.browseSources) {
          els.browseSources.querySelectorAll('button').forEach((btn) => {
            btn.classList.toggle('is-active', btn.dataset.source === 'ranking');
          });
        }
        if (els.browseRankingMode) {
          els.browseRankingMode.hidden = false;
          els.browseRankingMode.value = 'day_r18';
        }
        if (els.browseTagRow) els.browseTagRow.hidden = true;
        showToast('「为你推荐 / 新作」没有 R-18 内容，已切到 R-18 日榜');
      }
    } else if (String(browse.rankingMode).endsWith('_r18')) {
      browse.rankingMode = BROWSE_R18_BASE[browse.rankingMode] || 'day';
    }
    if (els.browseRankingMode) {
      const hasOption = Array.from(els.browseRankingMode.options).some((opt) => opt.value === browse.rankingMode);
      if (hasOption) els.browseRankingMode.value = browse.rankingMode;
    }
    if (els.browseR18) {
      els.browseR18.querySelectorAll('button').forEach((btn) => {
        const on = btn.dataset.r18 === safe;
        btn.classList.toggle('is-active', on);
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    }
    if (options.persist !== false) {
      try {
        localStorage.setItem('pixiv-browse-r18', safe);
      } catch { /* 隐私模式忽略 */ }
    }
    if (options.reload !== false && browse.loaded) {
      browse.cursor = '';
      browse.exhausted = false;
      loadBrowse(true);
    }
  }

  async function loadBrowse(reset) {
    const browse = browseState();
    if (browse.busy) return;
    if (!reset && browse.exhausted) return;
    // 上一次刚失败：别让滚动/哨兵连着重试，给 5 秒冷却
    if (!reset && browse.lastErrorAt && Date.now() - browse.lastErrorAt < 5000) return;
    browse.busy = true;
    if (els.browseStatus) {
      els.browseStatus.textContent = reset ? '正在加载…' : '正在加载更多…';
    }
    try {
      const data = await api('/api/preview', {
        method: 'POST',
        body: {
          mode: 'browse',
          source: browse.source,
          tag: browse.tag,
          ranking_mode: browse.rankingMode,
          limit: browse.pageMode === 'page' ? browse.pageSize : BROWSE_LIMIT,
          pages: 2,
          r18: browse.r18Mode !== 'no',
          r18_only: browse.r18Mode === 'only',
          exclude_r18g: excludeR18GEnabled(),
          ...blockedAuthorPayload(),
          cursor: reset ? '' : browse.cursor,
        },
      });
      const incoming = Array.isArray(data.items) ? data.items : [];
      const incomingUsers = Array.isArray(data.users) ? data.users : [];
      if (reset) {
        browse.items = [];
        browse.users = [];
        browse.scanQueue = [];
        browse.page = 1;
      }
      const seenItems = new Set(browse.items.map((item) => item.id));
      incoming.forEach((item) => {
        if (!seenItems.has(item.id)) {
          seenItems.add(item.id);
          browse.items.push(item);
        }
      });
      const seenUsers = new Set(browse.users.map((user) => user.id));
      incomingUsers.forEach((user) => {
        if (!seenUsers.has(user.id)) {
          seenUsers.add(user.id);
          browse.users.push(user);
        }
      });
      browse.cursor = data.next_cursor || '';
      browse.exhausted = Boolean(data.exhausted);
      browse.loaded = true;
      renderBrowseFeed();
      const usersSource = browse.source === 'users' || browse.source === 'following';
      const count = usersSource ? browse.users.length : browse.items.length;
      const unit = usersSource ? '位画师' : '个作品';
      if (els.browseStatus) {
        if (count && browse.pageMode === 'page') {
          els.browseStatus.textContent = `第 ${Math.min(browse.page, browsePageTotal())} / ${browsePageTotal()} 页（共 ${count} ${unit}）`;
        } else {
          els.browseStatus.textContent = count
            ? `已加载 ${count} ${unit}${browse.exhausted ? '（到底了）' : '，继续下滑看更多'}`
            : (browse.r18Mode === 'only'
              ? (browse.source === 'ranking'
                ? '当前榜单没有 R-18 作品：请在上面榜单下拉里选「日榜 R-18 / 周榜 R-18」等'
                : '这个来源这次没有 R-18 作品：换「标签 / 关注 / AI 标签」，或稍后刷新')
              : '没有内容，换一个入口试试');
        }
      }
      updateBrowseScanUi();
      scheduleAutoScan();
      autoFillBrowse();
    } catch (err) {
      browse.lastErrorAt = Date.now();
      if (els.browseStatus) {
        els.browseStatus.textContent = state.connected
          ? err.message
          : `还没连上 Pixiv：${err.message}`;
      }
      showToast(err.message, 'error');
    } finally {
      browse.busy = false;
      if (els.browseFootHint) {
        els.browseFootHint.textContent = browse.exhausted ? '已经到底了' : '';
      }
      if (els.browseMoreBtn) {
        els.browseMoreBtn.hidden = browse.exhausted || !browse.items.length;
      }
    }
  }

  /** 内容不足一屏时自动继续加载，避免"没有滚动条所以永远不触发加载"。 */
  function autoFillBrowse() {
    const browse = browseState();
    if (browse.pageMode === 'page') return;
    if (browse.filling || browse.busy || browse.exhausted) return;
    if (!els.browseFeed) return;
    const needMore = els.browseFeed.scrollHeight <= els.browseFeed.clientHeight + 40;
    if (!needMore) return;
    browse.filling = true;
    setTimeout(() => {
      browse.filling = false;
      if (!browse.busy && !browse.exhausted) loadBrowse(false);
    }, 120);
  }

  const BLOCKED_AUTHORS_KEY = 'pixiv-blocked-authors';

  function loadBlockedAuthors() {
    try {
      const raw = JSON.parse(localStorage.getItem(BLOCKED_AUTHORS_KEY) || '[]');
      if (Array.isArray(raw)) {
        raw.forEach((entry) => {
          const id = Number(entry && entry.id);
          if (!id) return;
          state.blockedAuthorIds.add(id);
          state.blockedAuthorNames.set(id, String((entry && entry.name) || ''));
        });
      }
    } catch { /* 坏数据忽略 */ }
    updateBlockedAuthorsUi();
  }

  function persistBlockedAuthors() {
    try {
      const list = Array.from(state.blockedAuthorIds).map((id) => ({
        id,
        name: state.blockedAuthorNames.get(id) || '',
      }));
      localStorage.setItem(BLOCKED_AUTHORS_KEY, JSON.stringify(list));
    } catch { /* 隐私模式忽略 */ }
    updateBlockedAuthorsUi();
  }

  function isAuthorBlocked(id) {
    const key = Number(id);
    return Boolean(key) && state.blockedAuthorIds.has(key);
  }

  function dropBlockedAuthors(items) {
    const list = Array.isArray(items) ? items : [];
    if (!state.blockedAuthorIds.size) return list;
    return list.filter((item) => !isAuthorBlocked(item.author && (item.author.id || item.author.user_id)));
  }

  function toggleBlockAuthor(author) {
    const id = Number(author && (author.id || author.user_id));
    if (!id) {
      showToast('这个作品没有作者信息', 'error');
      return;
    }
    const name = (author && author.name) || `作者 ${id}`;
    if (state.blockedAuthorIds.has(id)) {
      state.blockedAuthorIds.delete(id);
      state.blockedAuthorNames.delete(id);
      showToast(`已取消拉黑：${name}`);
    } else {
      state.blockedAuthorIds.add(id);
      state.blockedAuthorNames.set(id, name);
      showToast(`已拉黑作者：${name}，他的作品不再显示`);
    }
    persistBlockedAuthors();
    // 已经拉进结果的卡片立刻取消勾选，避免混进下载
    state.items.forEach((item) => {
      if (isAuthorBlocked(item.author && item.author.id)) state.picked.set(item.id, false);
    });
    syncSelectAll();
    renderBrowseFeed();
    renderGrid();
  }

  async function clearBlockedAuthors() {
    if (!state.blockedAuthorIds.size) return;
    const count = state.blockedAuthorIds.size;
    if (!(await askConfirm(`清空拉黑名单（${count} 位作者）？清空后他们的作品会重新显示。`, '清空'))) return;
    state.blockedAuthorIds.clear();
    state.blockedAuthorNames.clear();
    persistBlockedAuthors();
    renderBrowseFeed();
    renderGrid();
    showToast('拉黑名单已清空');
  }

  function updateBlockedAuthorsUi() {
    if (!els.browseBlockedBtn) return;
    const count = state.blockedAuthorIds.size;
    els.browseBlockedBtn.hidden = count === 0;
    els.browseBlockedBtn.textContent = `已拉黑 ${count} 位作者`;
  }

  function browseBaseItems() {
    const browse = browseState();
    let base = browse.onlyNew
      ? browse.items.filter((item) => !item.already_downloaded)
      : browse.items;
    if (browse.onlyAi) {
      base = base.filter((item) => item.is_ai);
    }
    base = dropBlockedAuthors(base);
    return base;
  }

  function browseCounts() {
    const base = browseBaseItems();
    const counts = { all: base.length, ai: 0, clean: 0, unscanned: 0 };
    base.forEach((item) => {
      const verdict = browseState().verdicts[item.id];
      if (!verdict) counts.unscanned += 1;
      else if (verdict.ok && verdict.ai) counts.ai += 1;
      else if (verdict.ok) counts.clean += 1;
      else counts.unscanned += 1;
    });
    return counts;
  }

  function browseVisibleItems() {
    const browse = browseState();
    const base = browseBaseItems();
    if (browse.filter === 'all') return base;
    return base.filter((item) => {
      const verdict = browse.verdicts[item.id];
      if (browse.filter === 'ai') return Boolean(verdict && verdict.ok && verdict.ai);
      if (browse.filter === 'clean') return Boolean(verdict && verdict.ok && !verdict.ai);
      if (browse.filter === 'unscanned') return !verdict || !verdict.ok;
      return true;
    });
  }

  function renderBrowseFilters() {
    if (!els.browseFilters) return;
    const counts = browseCounts();
    els.browseFilters.querySelectorAll('button[data-filter]').forEach((button) => {
      const key = button.dataset.filter;
      button.classList.toggle('is-active', key === browseState().filter);
      const badge = button.querySelector('b');
      if (badge) badge.textContent = String(counts[key] || 0);
    });
  }

  function browseVerdictBadge(item) {
    const verdict = browseState().verdicts[item.id];
    if (!verdict) return null;
    const badge = document.createElement('span');
    if (!verdict.ok) {
      badge.className = 'browse-badge is-failed';
      badge.textContent = '扫描失败';
      badge.title = verdict.error || '';
    } else if (verdict.ai) {
      badge.className = 'browse-badge is-ai';
      badge.textContent = '有数据残留';
      badge.title = (verdict.markers || []).join(' · ') || '第一页检出元数据残留';
      bindResidueBadge(badge, item, verdict, false);
    } else {
      badge.className = 'browse-badge is-clean';
      badge.textContent = '无残留';
      badge.title = '第一页没有发现元数据残留';
      bindResidueBadge(badge, item, verdict, false);
    }
    return badge;
  }

  function browseHasResidue(item) {
    const verdict = browseState().verdicts[item.id];
    return Boolean(verdict && verdict.ok && verdict.ai);
  }

  function browseIllustCard(item) {
    const card = document.createElement('article');
    card.className = 'browse-card';
    card.dataset.id = String(item.id);
    card.dataset.ai = item.is_ai ? '1' : '';

    const thumb = document.createElement('button');
    thumb.type = 'button';
    thumb.className = 'browse-card-thumb';
    thumb.title = '点开看大图（右键更多）';
    if (item.thumb_url) {
      const img = document.createElement('img');
      img.loading = 'lazy';
      img.decoding = 'async';
      img.alt = '';
      img.src = item.thumb_url;
      img.addEventListener('error', () => img.removeAttribute('src'));
      thumb.appendChild(img);
    }
    if (Number(item.x_restrict) > 0) {
      const badge = document.createElement('span');
      badge.className = 'browse-badge is-r18';
      badge.textContent = 'R-18';
      thumb.appendChild(badge);
    }
    if (item.already_downloaded) {
      const badge = document.createElement('span');
      badge.className = 'browse-badge is-local';
      badge.textContent = '已下载';
      thumb.appendChild(badge);
    }
    if (browseState().bookmarked[item.id]) {
      const badge = document.createElement('span');
      badge.className = 'browse-badge is-marked';
      badge.textContent = '已收藏';
      thumb.appendChild(badge);
    }
    const verdictBadge = browseVerdictBadge(item);
    if (verdictBadge) thumb.appendChild(verdictBadge);
    if (browseHasResidue(item)) card.classList.add('has-residue');
    thumb.addEventListener('click', () => openBrowseViewer(item));
    thumb.addEventListener('dblclick', () => openBrowseViewer(item));
    card.appendChild(thumb);

    const body = document.createElement('div');
    body.className = 'browse-card-body';
    const title = document.createElement('h3');
    title.textContent = item.title || `作品 ${item.id}`;
    title.title = item.title || '';
    const meta = document.createElement('p');
    const authorName = item.author && item.author.name ? item.author.name : '未知作者';
    meta.textContent = authorName;
    if (item.author && item.author.followed) {
      const mark = document.createElement('span');
      mark.className = 'follow-mark';
      mark.textContent = '已关注';
      mark.title = '你在 Pixiv 关注了这位画师';
      meta.appendChild(mark);
    }
    if (item.is_r18g) {
      const guro = document.createElement('span');
      guro.className = 'r18g-mark';
      guro.textContent = 'R-18G';
      guro.title = '猎奇向（R-18G），可在筛选里排除';
      meta.appendChild(guro);
    }
    meta.appendChild(document.createTextNode(
      ` · ${Number(item.page_count) || 1} 页 · ♥ ${Number(item.bookmarks) || 0}`,
    ));
    const actions = document.createElement('div');
    actions.className = 'browse-card-actions';
    const viewBtn = document.createElement('button');
    viewBtn.type = 'button';
    viewBtn.className = 'btn btn-outline btn-sm';
    viewBtn.textContent = '看大图';
    viewBtn.addEventListener('click', () => openBrowseViewer(item));
    const dlBtn = document.createElement('button');
    dlBtn.type = 'button';
    dlBtn.className = 'btn btn-primary btn-sm';
    if (item.already_downloaded) {
      dlBtn.textContent = '已在库';
      dlBtn.disabled = true;
    } else {
      dlBtn.textContent = '下载到库';
      dlBtn.addEventListener('click', () => browseDownload(item, dlBtn));
    }
    actions.append(viewBtn, dlBtn);
    body.append(title, meta, actions);
    card.appendChild(body);

    card.addEventListener('contextmenu', (event) => {
      event.preventDefault();
      showBrowseMenu(event.clientX, event.clientY, item);
    });
    return card;
  }

  function browseUserCard(user) {
    const card = document.createElement('article');
    card.className = 'browse-card is-user';
    const head = document.createElement('button');
    head.type = 'button';
    head.className = 'browse-user-head';
    head.title = '看这个画师的作品';
    if (user.thumb) {
      const img = document.createElement('img');
      img.loading = 'lazy';
      img.alt = '';
      img.src = user.thumb;
      img.addEventListener('error', () => img.removeAttribute('src'));
      head.appendChild(img);
    }
    head.addEventListener('click', () => {
      closeBrowseWindow();
      if (els.authorInput) els.authorInput.value = String(user.id);
      setMode('user');
      scan();
    });
    const info = document.createElement('div');
    const name = document.createElement('h3');
    name.textContent = user.name || `画师 ${user.id}`;
    const account = document.createElement('p');
    account.textContent = `@${user.account || user.id}`;
    info.append(name, account);
    head.appendChild(info);
    card.appendChild(head);
    if (Array.isArray(user.samples) && user.samples.length) {
      const samples = document.createElement('div');
      samples.className = 'browse-user-samples';
      user.samples.forEach((src) => {
        const img = document.createElement('img');
        img.loading = 'lazy';
        img.alt = '';
        img.src = src;
        img.addEventListener('error', () => img.removeAttribute('src'));
        samples.appendChild(img);
      });
      card.appendChild(samples);
    }
    return card;
  }

  function renderBrowseFeed() {
    if (!els.browseFeed) return;
    const browse = browseState();
    if (browse.page < 1) browse.page = 1;
    const scrollTop = els.browseFeed.scrollTop;
    els.browseFeed.textContent = '';
    const frag = document.createDocumentFragment();
    if (browse.source === 'users' || browse.source === 'following') {
      browsePageSlice(browse.users).forEach((user) => frag.appendChild(browseUserCard(user)));
      if (!browse.users.length) {
        const empty = document.createElement('p');
        empty.className = 'hint browse-empty';
        empty.textContent = browse.source === 'following'
          ? '还没有关注任何画师，先去 Pixiv 关注几位再回来'
          : '这次没有推荐画师，换「关注画师」或稍后刷新';
        frag.appendChild(empty);
      }
    } else {
      const visible = browsePageSlice(browseVisibleItems());
      visible.forEach((item) => frag.appendChild(browseIllustCard(item)));
      if (!visible.length && browse.items.length) {
        const empty = document.createElement('p');
        empty.className = 'hint browse-empty';
        empty.textContent = browse.filter === 'unscanned'
          ? '都扫过了，没有未扫描的作品'
          : (browse.onlyNew
            ? '没有符合筛选的作品（试试取消「只看未下载」）'
            : '没有符合筛选的作品');
        frag.appendChild(empty);
      }
    }
    els.browseFeed.appendChild(frag);
    els.browseFeed.scrollTop = scrollTop;
    renderBrowseFilters();
    renderBrowsePager();
    updateBrowsePageStatus();
    if (els.browseMoreBtn) {
      els.browseMoreBtn.hidden = browse.pageMode === 'page'
        || browse.exhausted
        || !(browse.items.length || browse.users.length);
    }
  }

  function browsePageTotal() {
    const browse = browseState();
    const count = (browse.source === 'users' || browse.source === 'following')
      ? browse.users.length
      : browseVisibleItems().length;
    return Math.max(1, Math.ceil(count / browse.pageSize));
  }

  function persistBrowsePagePrefs() {
    const browse = browseState();
    try {
      localStorage.setItem('pixiv-browse-page', JSON.stringify({
        mode: browse.pageMode,
        size: browse.pageSize,
      }));
    } catch { /* 隐私模式忽略 */ }
  }

  function updateBrowsePageStatus() {
    const browse = browseState();
    if (browse.pageMode !== 'page' || !els.browseStatus) return;
    const usersSource = browse.source === 'users' || browse.source === 'following';
    const count = usersSource ? browse.users.length : browseVisibleItems().length;
    if (!count) return;
    els.browseStatus.textContent = `第 ${Math.min(browse.page, browsePageTotal())} / ${browsePageTotal()} 页（共 ${count} ${usersSource ? '位画师' : '个作品'}）`;
  }

  function browsePageSlice(list) {
    const browse = browseState();
    if (browse.pageMode !== 'page') return list;
    const start = Math.max(0, (browse.page - 1) * browse.pageSize);
    return list.slice(start, start + browse.pageSize);
  }

  async function gotoBrowsePage(target) {
    const browse = browseState();
    browse.page = Math.max(1, Math.floor(Number(target) || 1));
    renderBrowseFeed();
    let guard = 0;
    while (guard < 8) {
      const loaded = (browse.source === 'users' || browse.source === 'following')
        ? browse.users.length
        : browseVisibleItems().length;
      if (loaded >= browse.page * browse.pageSize || browse.exhausted || browse.busy) break;
      const before = browse.items.length + browse.users.length;
      await loadBrowse(false);
      if (before === browse.items.length + browse.users.length) break;
      guard += 1;
    }
    renderBrowseFeed();
  }

  function renderBrowsePager() {
    const el = els.browsePager;
    const browse = browseState();
    const enabled = browse.pageMode === 'page';
    if (els.browseModeSelect) els.browseModeSelect.value = browse.pageMode;
    if (els.browsePageSizeSelect) {
      els.browsePageSizeSelect.value = String(browse.pageSize);
      els.browsePageSizeSelect.hidden = !enabled;
    }
    if (!el) return;
    const total = browsePageTotal();
    const count = (browse.source === 'users' || browse.source === 'following')
      ? browse.users.length
      : browseVisibleItems().length;
    el.hidden = !enabled || count === 0;
    if (!enabled) return;
    el.textContent = '';
    const current = Math.min(Math.max(1, browse.page), total);
    const canMore = !browse.exhausted && !browse.busy;
    const addBtn = (label, page, options = {}) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = label;
      if (options.current) btn.classList.add('is-current');
      btn.disabled = Boolean(options.disabled);
      btn.addEventListener('click', () => gotoBrowsePage(page));
      el.appendChild(btn);
    };
    addBtn('‹', current - 1, { disabled: current <= 1 });
    const start = Math.max(1, current - 3);
    const end = Math.min(total, start + 6);
    for (let page = start; page <= end; page += 1) {
      addBtn(String(page), page, { current: page === current });
    }
    addBtn('›', current + 1, { disabled: !(current < total || canMore) });
  }

  /* ── 扫描第一页 AI ─────────────────────────────── */

  function browseScanCandidates() {
    const browse = browseState();
    const base = browseBaseItems();
    return base.filter((item) => !browse.verdicts[item.id]);
  }

  function updateBrowseScanUi() {
    const browse = browseState();
    const candidates = browseScanCandidates();
    if (els.browseScanBtn) {
      els.browseScanBtn.disabled = browse.scanBusy || !candidates.length;
      els.browseScanBtn.textContent = browse.scanBusy
        ? `扫描中 ${browse.scanDone}/${browse.scanTotal}`
        : (candidates.length ? `扫描第一页残留（${candidates.length}）` : '已全部扫描');
    }
    if (els.browseClearScan) {
      const hasVerdicts = Object.keys(browse.verdicts).length > 0;
      els.browseClearScan.hidden = !hasVerdicts || browse.scanBusy;
    }
    if (!browse.scanBusy) {
      const counts = browseCounts();
      if (els.browseScanStatus && !els.browseScanStatus.textContent) {
        els.browseScanStatus.textContent = counts.ai
          ? `已标注 ${counts.ai} 个有数据残留`
          : '';
      }
    }
  }

  function setBrowseScanStatus(text, tone) {
    if (!els.browseScanStatus) return;
    els.browseScanStatus.textContent = text || '';
    if (tone) els.browseScanStatus.dataset.tone = tone;
    else delete els.browseScanStatus.dataset.tone;
  }

  async function scanBrowseChunk(items) {
    const browse = browseState();
    const data = await api('/api/browse/scan', {
      method: 'POST',
      body: { ids: items.map((item) => item.id), quick: true },
    });
    const results = data.results || {};
    let ai = 0;
    let failed = 0;
    Object.keys(results).forEach((key) => {
      const verdict = results[key];
      browse.verdicts[Number(key)] = verdict;
      if (verdict.ok && verdict.ai) ai += 1;
      if (!verdict.ok) failed += 1;
    });
    return { ai, failed, handled: items.length };
  }

  async function scanBrowseItems() {
    const browse = browseState();
    if (browse.scanBusy) return;
    const targets = browseScanCandidates();
    if (!targets.length) {
      setBrowseScanStatus('没有需要扫描的作品', 'ok');
      return;
    }
    browse.scanBusy = true;
    browse.scanTotal = targets.length;
    browse.scanDone = 0;
    setBrowseScanStatus(`正在扫描 ${targets.length} 个作品的第一页…`);
    updateBrowseScanUi();
    let aiCount = 0;
    let failCount = 0;
    try {
      for (let i = 0; i < targets.length; i += BROWSE_SCAN_CHUNK) {
        const chunk = targets.slice(i, i + BROWSE_SCAN_CHUNK);
        const stats = await scanBrowseChunk(chunk);
        aiCount += stats.ai;
        failCount += stats.failed;
        browse.scanDone += chunk.length;
        const counts = browseCounts();
        setBrowseScanStatus(
          `扫描中 ${browse.scanDone}/${browse.scanTotal}：已发现 ${counts.ai} 个有数据残留`,
        );
        updateBrowseScanUi();
        renderBrowseFeed();
      }
      const counts = browseCounts();
      setBrowseScanStatus(
        `扫描完成：${counts.ai} 个有数据残留${failCount ? `，${failCount} 个没扫成` : ''}`,
        'ok',
      );
      if (aiCount && browse.filter === 'all') {
        showToast(`发现 ${aiCount} 个有数据残留，可用「有残留」筛选`);
      }
    } catch (err) {
      setBrowseScanStatus(`扫描失败：${err.message}`, 'error');
      showToast(err.message, 'error');
    } finally {
      browse.scanBusy = false;
      updateBrowseScanUi();
      renderBrowseFeed();
    }
  }

  /* ── 自动扫描：边逛边扫，可关闭 ─────────────────── */

  function browseAutoScanEnabled() {
    return Boolean(browseState().autoScan);
  }

  function scheduleAutoScan() {
    const browse = browseState();
    if (!browse.autoScan) return;
    const pending = browseScanCandidates();
    if (!pending.length) return;
    const queued = new Set(browse.scanQueue);
    pending.forEach((item) => {
      if (!queued.has(item.id)) browse.scanQueue.push(item.id);
    });
    if (!browse.scanWorker) runAutoScanWorker();
  }

  async function runAutoScanWorker() {
    const browse = browseState();
    browse.scanWorker = true;
    let failed = 0;
    try {
      while (browse.scanQueue.length) {
        if (!browse.autoScan) {
          browse.scanQueue = [];
          break;
        }
        if (browse.paused) {
          setBrowseScanStatus('自动扫描已暂停（重新打开逛逛继续）');
          break;
        }
        if (browse.scanBusy) {
          // 手动扫描在跑，让路，等它结束
          await new Promise((resolve) => setTimeout(resolve, 800));
          continue;
        }
        const ids = browse.scanQueue.splice(0, BROWSE_SCAN_CHUNK);
        const items = ids
          .map((id) => browse.items.find((item) => item.id === id))
          .filter(Boolean);
        if (!items.length) continue;
        try {
          const stats = await scanBrowseChunk(items);
          failed += stats.failed;
          const counts = browseCounts();
          setBrowseScanStatus(
            `自动扫描中：已扫 ${Object.keys(browse.verdicts).length} 个，发现 ${counts.ai} 个有数据残留`,
          );
          renderBrowseFeed();
        } catch (err) {
          setBrowseScanStatus(`自动扫描失败：${err.message}`, 'error');
          break;
        }
      }
      if (browse.autoScan) {
        const counts = browseCounts();
        setBrowseScanStatus(
          `自动扫描完成：${counts.ai} 个有数据残留${failed ? `，${failed} 个没扫成` : ''}`,
          'ok',
        );
      }
      updateBrowseScanUi();
    } finally {
      browse.scanWorker = false;
    }
  }

  function setBrowseAutoScan(enabled) {
    const browse = browseState();
    browse.autoScan = Boolean(enabled);
    if (els.browseAutoScan) els.browseAutoScan.checked = browse.autoScan;
    try {
      localStorage.setItem('pixiv-browse-autoscan', browse.autoScan ? '1' : '0');
    } catch { /* 隐私模式忽略 */ }
    if (browse.autoScan) {
      browse.paused = false;
      scheduleAutoScan();
    } else {
      browse.scanQueue = [];
      setBrowseScanStatus('自动扫描已关闭');
    }
    updateBrowseScanUi();
  }

  /* ── 右键菜单 ──────────────────────────────────── */

  function hideBrowseMenu() {
    if (els.browseMenu) {
      els.browseMenu.hidden = true;
      els.browseMenu.textContent = '';
    }
    browseState().menuItem = null;
  }

  /* ── 右键菜单项（可在设置里分别勾选） ─────────────── */

  const MENU_PREFS_KEY = 'pixiv-context-menus';

  const BROWSE_MENU_DEFS = [
    { id: 'view', label: '看大图' },
    { id: 'detail', label: '打开详细' },
    { id: 'download', label: '下载这个作品' },
    { id: 'pick', label: '加入下载列表' },
    { id: 'bookmarkPublic', label: '收藏到 P 站（公开）' },
    { id: 'bookmarkPrivate', label: '收藏（私密）' },
    { id: 'follow', label: '关注该作者' },
    { id: 'block', label: '拉黑作者' },
    { id: 'addId', label: '将 ID 加入抓取' },
    { id: 'addTags', label: '将标签加入抓取' },
    { id: 'copyTags', label: '复制标签' },
    { id: 'copyLink', label: '复制作品链接' },
    { id: 'copyId', label: '复制作品 ID' },
  ];

  const MENU_PREFS_VERSION = 2;
  const MENU_MAIN_V2_ITEMS = ['bookmarkPublic', 'bookmarkPrivate', 'follow', 'block', 'copyTags'];

  const MAIN_MENU_DEFS = [
    { id: 'seed', label: '把作品加入种子列表' },
    { id: 'tagsStyle', label: '只加画风标签到标签池' },
    { id: 'tagsAll', label: '加入全部标签到标签池' },
    { id: 'bookmarkPublic', label: '收藏到 P 站（公开）' },
    { id: 'bookmarkPrivate', label: '收藏（私密）' },
    { id: 'follow', label: '关注该作者' },
    { id: 'block', label: '拉黑作者' },
    { id: 'copyTags', label: '复制标签' },
    { id: 'pixiv', label: '在 Pixiv 打开详细页' },
    { id: 'copyLink', label: '复制作品链接' },
    { id: 'copyId', label: '复制作品 ID' },
  ];

  function defaultMenuPrefs() {
    return {
      browse: BROWSE_MENU_DEFS.map((def) => def.id),
      main: MAIN_MENU_DEFS.map((def) => def.id),
    };
  }

  function loadMenuPrefs() {
    const defaults = defaultMenuPrefs();
    let saved = null;
    try {
      saved = JSON.parse(localStorage.getItem(MENU_PREFS_KEY) || 'null');
    } catch { saved = null; }
    const pick = (scope, defs) => {
      if (!saved || !Array.isArray(saved[scope])) return defaults[scope];
      const valid = new Set(defs.map((def) => def.id));
      return saved[scope].filter((id) => valid.has(id));
    };
    state.menuPrefs = {
      browse: pick('browse', BROWSE_MENU_DEFS),
      main: pick('main', MAIN_MENU_DEFS),
    };
    if (saved && saved.version !== MENU_PREFS_VERSION) {
      const mainSet = new Set(state.menuPrefs.main);
      MENU_MAIN_V2_ITEMS.forEach((id) => mainSet.add(id));
      state.menuPrefs.main = Array.from(mainSet);
    }
    renderMenuPrefs();
  }

  function saveMenuPrefs() {
    try {
      localStorage.setItem(MENU_PREFS_KEY, JSON.stringify({
        version: MENU_PREFS_VERSION,
        ...state.menuPrefs,
      }));
    } catch { /* 隐私模式忽略 */ }
  }

  function menuPrefEnabled(scope, id) {
    const list = state.menuPrefs && state.menuPrefs[scope];
    if (!Array.isArray(list)) return true;
    return list.includes(id);
  }

  function filteredMenuEntries(entries, scope) {
    const out = [];
    entries.forEach((entry) => {
      if (entry.sep) {
        if (out.length && !out[out.length - 1].sep) out.push(entry);
        return;
      }
      if (!menuPrefEnabled(scope, entry.id)) return;
      out.push(entry);
    });
    while (out.length && out[out.length - 1].sep) out.pop();
    return out;
  }

  function renderMenuPrefs() {
    const GROUPS = [
      ['查看', ['view', 'detail', 'pixiv']],
      ['下载', ['download', 'pick', 'seed']],
      ['加入抓取', ['addId', 'addTags', 'tagsStyle', 'tagsAll']],
      ['Pixiv 操作', ['bookmarkPublic', 'bookmarkPrivate', 'follow', 'block']],
      ['复制', ['copyTags', 'copyLink', 'copyId']],
    ];
    const build = (container, defs, scope) => {
      if (!container) return;
      container.textContent = '';
      const byId = new Map(defs.map((def) => [def.id, def]));
      GROUPS.forEach(([title, ids]) => {
        const rows = ids.map((id) => byId.get(id)).filter(Boolean);
        if (!rows.length) return;
        const group = document.createElement('div');
        group.className = 'menu-group';
        const head = document.createElement('h5');
        head.textContent = title;
        group.appendChild(head);
        rows.forEach((def) => {
          const label = document.createElement('label');
          label.className = 'menu-switch';
          const input = document.createElement('input');
          input.type = 'checkbox';
          input.checked = menuPrefEnabled(scope, def.id);
          input.addEventListener('change', () => {
            const set = new Set((state.menuPrefs && state.menuPrefs[scope]) || []);
            if (input.checked) set.add(def.id);
            else set.delete(def.id);
            state.menuPrefs[scope] = Array.from(set);
            saveMenuPrefs();
          });
          const text = document.createElement('span');
          text.textContent = def.label;
          const knob = document.createElement('i');
          knob.setAttribute('aria-hidden', 'true');
          label.append(text, input, knob);
          group.appendChild(label);
        });
        container.appendChild(group);
      });
    };
    build(els.menuPrefsBrowse, BROWSE_MENU_DEFS, 'browse');
    build(els.menuPrefsMain, MAIN_MENU_DEFS, 'main');
  }

  function addWorkIdToGrab(item) {
    const id = Number(item && item.id);
    if (!id) return;
    if (state.ids.includes(id)) {
      showToast('这个作品 ID 已经在抓取里了');
      return;
    }
    if (state.ids.length >= 10) {
      showToast('抓取最多 10 个种子 ID，先删掉几个', 'error');
      return;
    }
    state.ids.push(id);
    els.idInput.value = state.ids.join('\n');
    renderIdChips();
    showToast(`已把作品 ${id} 加入抓取（种子列表）`);
  }

  function addWorkTagsToGrab(item) {
    const tags = Array.isArray(item && item.tags) ? item.tags.filter(Boolean) : [];
    if (!tags.length) {
      showToast('这个作品没有标签', 'error');
      return;
    }
    const buttons = tags.slice(0, 10);
    const added = addTags(buttons);
    showToast(added ? `已把 ${buttons.length} 个标签加入抓取` : '这些标签已经在抓取里了');
  }

  function showBrowseMenu(x, y, item) {
    hideBrowseMenu();
    const browse = browseState();
    browse.menuItem = item;
    const menu = els.browseMenu;
    const entries = [
      { id: 'view', label: '看大图', run: () => openBrowseViewer(item) },
      { id: 'detail', label: '打开详细', run: () => openBrowseDetail(item) },
      { sep: true },
      { id: 'download', label: '下载这个作品', run: () => browseDownload(item), accent: true },
      { id: 'pick', label: item.already_downloaded ? '已在下载列表' : '加入下载列表', run: () => browsePickItem(item) },
      { sep: true },
      { id: 'bookmarkPublic', label: '收藏到 P 站（公开）', run: () => browseBookmark(item, 'public'), accent: true },
      { id: 'bookmarkPrivate', label: '收藏（私密）', run: () => browseBookmark(item, 'private') },
      { id: 'follow', label: '关注该作者', run: () => browseFollow(item.author) },
      {
        id: 'block',
        label: isAuthorBlocked(item.author && item.author.id)
          ? '取消拉黑该作者'
          : '拉黑该作者（不再显示他的作品）',
        run: () => toggleBlockAuthor(item.author),
      },
      { sep: true },
      { id: 'addId', label: '将 ID 加入抓取', run: () => addWorkIdToGrab(item) },
      { id: 'addTags', label: '将标签加入抓取', run: () => addWorkTagsToGrab(item) },
      { sep: true },
      { id: 'copyTags', label: '复制标签', run: () => browseCopyTags(item) },
      { id: 'copyLink', label: '复制作品链接', run: () => browseCopyText(`https://www.pixiv.net/artworks/${item.id}`, '作品链接已复制') },
      { id: 'copyId', label: '复制作品 ID', run: () => browseCopyText(String(item.id), '作品 ID 已复制') },
    ];
    const visibleEntries = filteredMenuEntries(entries, 'browse');
    if (!visibleEntries.length) {
      showToast('逛逛右键菜单被全部关掉了，可以在「设置 → 右键菜单」里打开');
      return;
    }
    visibleEntries.forEach((entry) => {
      if (entry.sep) {
        const sep = document.createElement('div');
        sep.className = 'browse-menu-sep';
        menu.appendChild(sep);
        return;
      }
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = entry.label;
      if (entry.accent) button.className = 'is-accent';
      button.addEventListener('click', () => {
        hideBrowseMenu();
        entry.run();
      });
      menu.appendChild(button);
    });
    menu.hidden = false;
    const rect = menu.getBoundingClientRect();
    const left = Math.max(8, Math.min(window.innerWidth - rect.width - 8, x));
    const top = Math.max(8, Math.min(window.innerHeight - rect.height - 8, y));
    menu.style.left = left + 'px';
    menu.style.top = top + 'px';
  }

  /* ── 详情弹窗 ──────────────────────────────────── */

  function closeBrowseDetail() {
    if (!els.browseDetail) return;
    els.browseDetail.hidden = true;
    browseState().detailItem = null;
  }

  async function openBrowseDetail(item) {
    if (!els.browseDetail) return;
    const browse = browseState();
    browse.detailItem = item;
    els.browseDetail.hidden = false;
    if (els.bdTitle) els.bdTitle.textContent = item.title || `作品 ${item.id}`;
    if (els.bdThumb) {
      els.bdThumb.src = item.thumb_url || '/favicon.svg';
    }
    if (els.bdMeta) {
      els.bdMeta.textContent = [
        `${item.author && item.author.name ? item.author.name : '未知作者'}`,
        ...(item.author && item.author.followed ? ['已关注'] : []),
        ...(item.is_r18g ? ['R-18G'] : []),
        `${Number(item.page_count) || 1} 页`,
        `♥ ${Number(item.bookmarks) || 0}`,
        item.already_downloaded ? '已下载' : '未下载',
      ].join(' · ');
    }
    renderBrowseDetailVerdict(item);
    if (els.bdTags) {
      els.bdTags.textContent = '';
      const tags = Array.isArray(item.tags) ? item.tags : [];
      tags.slice(0, 24).forEach((tag) => {
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.textContent = tag;
        chip.title = `按标签「${tag}」搜索`;
        chip.addEventListener('click', () => {
          closeBrowseDetail();
          closeBrowseWindow();
          addTags([tag]);
          setMode('tag');
          scan();
        });
        els.bdTags.appendChild(chip);
      });
    }
    // 收藏 / 关注按钮跟随当前状态，别让人以为没点上
    if (els.bdBookmark) {
      const done = Boolean(browse.bookmarked[item.id]);
      els.bdBookmark.textContent = done ? '已收藏' : '收藏到 P 站';
      els.bdBookmark.disabled = done;
    }
    if (els.bdFollow) {
      const authorId = item.author && (item.author.id || item.author.user_id);
      const done = Boolean(authorId && browse.followed[Number(authorId)]);
      els.bdFollow.textContent = done ? '已关注' : '关注作者';
      els.bdFollow.disabled = done;
    }
  }

  function renderBrowseDetailVerdict(item) {
    if (!els.bdVerdict) return;
    els.bdVerdict.textContent = '';
    const verdict = browseState().verdicts[item.id];
    const chip = document.createElement('span');
    chip.className = 'v-chip';
    if (!verdict) {
      chip.classList.add('is-failed');
      chip.textContent = '未扫描';
      els.bdVerdict.appendChild(chip);
      const hint = document.createElement('span');
      hint.textContent = ' 点「扫描第一页残留」后会标出结果';
      els.bdVerdict.appendChild(hint);
      return;
    }
    if (!verdict.ok) {
      chip.classList.add('is-failed');
      chip.textContent = '扫描失败';
      els.bdVerdict.appendChild(chip);
      els.bdVerdict.appendChild(document.createTextNode(verdict.error || ''));
      return;
    }
    chip.classList.add(verdict.ai ? 'is-ai' : 'is-clean');
    chip.textContent = verdict.ai ? '有数据残留' : '无残留';
    els.bdVerdict.appendChild(chip);
    els.bdVerdict.appendChild(document.createTextNode(
      verdict.ai ? (verdict.evidence || '') : '第一页没有命中数据残留',
    ));
    const markers = Array.isArray(verdict.markers) ? verdict.markers : [];
    if (markers.length) {
      const wrap = document.createElement('div');
      wrap.className = 'v-markers';
      markers.forEach((marker) => {
        const tag = document.createElement('span');
        tag.textContent = marker;
        wrap.appendChild(tag);
      });
      els.bdVerdict.appendChild(wrap);
    }
    const viewBtn = document.createElement('button');
    viewBtn.type = 'button';
    viewBtn.className = 'btn btn-quiet btn-sm';
    viewBtn.textContent = '查看完整数据';
    viewBtn.addEventListener('click', () => showResidueData(item, verdict));
    els.bdVerdict.appendChild(viewBtn);
  }

  /* ── 动作：加入列表 / 下载 / 复制 ───────────────── */

  function browsePickItem(item) {
    const exists = state.items.some((entry) => entry.id === item.id);
    if (!exists) state.items = state.items.concat([item]);
    state.picked.set(item.id, true);
    renderGrid();
    updateDownloadButton();
    showToast(`已加入下载列表：${item.title || item.id}`);
  }

  function setBrowseJobBar(visible) {
    if (!els.browseJob) return;
    els.browseJob.hidden = !visible;
    els.browseJob.classList.remove('is-done', 'is-fail');
    if (visible && els.browseJobBar) els.browseJobBar.style.width = '0%';
  }

  function browseJobLine(job) {
    const works = Number(job.total_works) || 0;
    const done = Number(job.done_works) || 0;
    const pages = Number(job.total_pages) || 0;
    const donePages = Number(job.done_pages) || 0;
    const bytes = humanBytes(Number(job.total_bytes) || 0);
    if (job.phase === 'checking') {
      return `下载完成，正在检查数据残留…（${done}/${works} 个作品，${bytes}）`;
    }
    const speed = (Number(job.speed_bps) || 0) / (1024 * 1024);
    const parts = [`下载中 ${done}/${works} 个`];
    if (pages) parts.push(`${donePages}/${pages} 页`);
    if (bytes !== '0 B') parts.push(bytes);
    if (speed > 0.01) parts.push(`${speed.toFixed(2)} MB/s`);
    return parts.join(' · ');
  }

  function browseJobRatio(job) {
    if (job.phase === 'checking' || ['done', 'cancelled', 'error'].includes(job.state)) return 1;
    const works = Number(job.total_works) || 0;
    if (works > 0) return Math.min(1, (Number(job.done_works) || 0) / works);
    const pages = Number(job.total_pages) || 0;
    if (pages > 0) return Math.min(1, (Number(job.done_pages) || 0) / pages);
    return 0.08;
  }

  async function pollBrowseJob(jobId) {
    const browse = browseState();
    if (!jobId || browse.jobId !== jobId) return;
    try {
      const data = await api(`/api/jobs/${encodeURIComponent(jobId)}`);
      if (browseState().jobId !== jobId) return;  // 已经切换到更新的逛逛下载
      const job = data.job;
      if (!job) return;
      if (els.browseJobText) els.browseJobText.textContent = browseJobLine(job);
      if (els.browseJobBar) els.browseJobBar.style.width = Math.round(browseJobRatio(job) * 100) + '%';
      if (['done', 'cancelled', 'error'].includes(job.state)) {
        finishBrowseJob(job);
        return;
      }
      browse.jobTimer = setTimeout(() => pollBrowseJob(jobId), 1200);
    } catch (err) {
      if (browseState().jobId !== jobId) return;
      if (els.browseJobText) els.browseJobText.textContent = `读取进度失败：${err.message}`;
      browse.jobTimer = setTimeout(() => pollBrowseJob(jobId), 2500);
    }
  }

  function finishBrowseJob(job) {
    const browse = browseState();
    clearTimeout(browse.jobTimer);
    browse.jobTimer = null;
    browse.jobId = '';
    // 这期间可能已经从别处又点了一个下载并接管了主进度条；不要把它清掉。
    if (state.jobId === job.id) {
      state.jobId = null;
      els.dock.dataset.state = 'idle';
      els.cancelBtn.hidden = true;
      updateDownloadButton();
      updateStopAllVisibility();
    }
    const done = Number(job.done_works) || 0;
    const failed = Number(job.failed_works) || 0;
    const bytes = humanBytes(Number(job.total_bytes) || 0);
    if (els.browseJob) {
      els.browseJob.classList.remove('is-running');
      els.browseJob.classList.add(job.state === 'done' ? 'is-done' : 'is-fail');
    }
    if (els.browseJobBar) els.browseJobBar.style.width = '100%';
    if (els.browseJobText) {
      if (job.state === 'done') {
        els.browseJobText.textContent = `已完成 ${done} 个作品（${bytes}）· 自动分开：干净的在 作品/，有残留的在 有数据/`;
      } else if (job.state === 'cancelled') {
        els.browseJobText.textContent = `已停止：完成 ${done} 个作品${failed ? `，失败 ${failed} 个` : ''}`;
      } else {
        const reason = job.errors && job.errors[0] ? job.errors[0].message : '未知错误';
        els.browseJobText.textContent = `下载失败：${reason}`;
      }
    }
    const item = browse.jobItem;
    if (item && job.state === 'done') {
      item.already_downloaded = true;
      renderBrowseFeed();
      showToast(`逛逛里下载完成：${item.title || item.id}`);
    }
    browse.jobItem = null;
    setTimeout(() => {
      if (!browseState().jobId) setBrowseJobBar(false);
    }, 15000);
  }

  async function stopBrowseJob() {
    const browse = browseState();
    if (!browse.jobId) return;
    if (els.browseJobText) els.browseJobText.textContent = '正在停止…';
    try {
      await api(`/api/jobs/${encodeURIComponent(browse.jobId)}/cancel`, { method: 'POST', body: {} });
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  async function browseDownload(item, button) {
    if (!state.connected) {
      showToast('请先连接账号（右上角「连接账号」或重启程序自动连接）', 'error');
      return;
    }
    const wasBusy = Boolean(state.jobId);
    const label = button ? button.textContent : '';
    if (button) {
      button.disabled = true;
      button.textContent = '创建任务…';
    }
    showToast(wasBusy ? `正在加入下载队列：${item.title || item.id}` : `正在创建下载任务：${item.title || item.id}`);
    try {
      const data = await api('/api/download', {
        method: 'POST',
        body: {
          items: [{
            id: item.id,
            title: item.title,
            page_count: item.page_count,
            type: item.type,
            x_restrict: item.x_restrict,
            bookmarks: item.bookmarks,
            tags: item.tags,
            thumb_url: item.thumb_url,
            author: item.author,
          }],
          concurrency: Number(els.concurrencyInput.value) || 4,
          pages_limit: Number(els.pagesSelect.value) || 0,
          skip_existing: els.skipExisting.checked,
        },
      });
      const browse = browseState();
      if (!data.job_id) {
        if (button) {
          button.disabled = false;
          button.textContent = label || '下载到库';
        }
        const parts = [];
        if (data.already) parts.push(`已在库 ${data.already}`);
        if (data.queued) parts.push(`队列中 ${data.queued}`);
        const message = `没有新作品可下载${parts.length ? `：${parts.join('，')}` : ''}`;
        updateDownloadButton();
        showToast(message);
        return;
      }
      state.jobId = data.job_id;
      browse.jobId = data.job_id;
      browse.jobItem = item;
      // 主界面 dock 同步成"运行中"，但人留在逛逛窗口里看进度
      els.dock.dataset.state = 'running';
      els.openOutputBtn.hidden = true;
      els.cancelBtn.hidden = false;
      els.retryFailedBtn.hidden = true;
      els.sparkNote.hidden = true;
      els.logWrap.hidden = false;
      pollBrowseJob(data.job_id);
      showToast(wasBusy ? `已加入下载队列：${item.title || item.id}` : `已在逛逛里开始下载：${item.title || item.id}`);
    } catch (err) {
      if (button) {
        button.disabled = false;
        button.textContent = label || '下载到库';
      }
      showToast(err.message, 'error');
    }
  }

  async function browseCopyText(text, okMessage) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(okMessage || '已复制');
    } catch {
      showToast('复制失败，浏览器不允许访问剪贴板', 'error');
    }
  }

  function browseCopyTags(item) {
    const tags = Array.isArray(item.tags) ? item.tags : [];
    if (!tags.length) {
      showToast('这个作品没有标签', 'error');
      return;
    }
    browseCopyText(tags.join(' '), `已复制 ${tags.length} 个标签`);
  }

  /* ── 收藏 / 关注（写回 Pixiv） ───────────────────── */

  async function browseBookmark(item, restrict, button) {
    if (!state.connected) {
      showToast('还没连接账号：先点右上角「连接账号」，或重启程序自动连接', 'error');
      return;
    }
    const privateOn = restrict === 'private';
    const label = button ? button.textContent : '';
    if (button) {
      button.disabled = true;
      button.textContent = '收藏中…';
    }
    try {
      await api('/api/bookmark', {
        method: 'POST',
        body: { id: item.id, restrict: privateOn ? 'private' : 'public' },
      });
      browseState().bookmarked[item.id] = true;
      showToast(`已收藏到 P 站（${privateOn ? '私密' : '公开'}）：${item.title || item.id}`);
      renderBrowseFeed();
      if (button) {
        button.textContent = '已收藏';
        button.disabled = true;
      }
    } catch (err) {
      showToast(`收藏失败：${err.message}`, 'error');
      if (button) {
        button.disabled = false;
        button.textContent = label || '收藏到 P 站';
      }
    }
  }

  async function browseFollow(author, button) {
    if (!state.connected) {
      showToast('还没连接账号：先点右上角「连接账号」，或重启程序自动连接', 'error');
      return;
    }
    const userId = author && (author.id || author.user_id);
    if (!userId) {
      showToast('这个作品没有作者信息', 'error');
      return;
    }
    const label = button ? button.textContent : '';
    if (button) {
      button.disabled = true;
      button.textContent = '关注中…';
    }
    try {
      await api('/api/user/follow', {
        method: 'POST',
        body: { user_id: Number(userId), restrict: 'public' },
      });
      browseState().followed[Number(userId)] = true;
      showToast(`已关注作者：${author.name || userId}`);
      if (button) {
        button.textContent = '已关注';
        button.disabled = true;
      }
    } catch (err) {
      showToast(`关注失败：${err.message}`, 'error');
      if (button) {
        button.disabled = false;
        button.textContent = label || '关注作者';
      }
    }
  }

  /* ── 绑定 ──────────────────────────────────────── */

  function bindBrowseWindow() {
    if (!els.browseWindow) return;
    els.browseCloseBtn.addEventListener('click', closeBrowseWindow);
    els.browseRefreshBtn.addEventListener('click', () => loadBrowse(true));
    const topToggle = document.getElementById('browseTopToggle');
    const applyTopCollapsed = (collapsed, persist) => {
      els.browseWindow.classList.toggle('top-collapsed', collapsed);
      if (topToggle) {
        topToggle.textContent = collapsed ? '展开顶部' : '收起顶部';
        topToggle.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
        topToggle.title = collapsed ? '展开标题、来源和筛选区' : '收起标题、来源和筛选区，给作品列表腾空间';
      }
      if (persist) {
        try { localStorage.setItem('pixiv-browse-top-collapsed', collapsed ? '1' : '0'); } catch { /* 隐私模式忽略 */ }
      }
    };
    let savedTopCollapsed = false;
    try { savedTopCollapsed = localStorage.getItem('pixiv-browse-top-collapsed') === '1'; } catch { /* 隐私模式忽略 */ }
    applyTopCollapsed(savedTopCollapsed, false);
    if (topToggle) {
      topToggle.addEventListener('click', () => applyTopCollapsed(!els.browseWindow.classList.contains('top-collapsed'), true));
    }
    const queueBtn = document.getElementById('browseQueueBtn');
    if (queueBtn) queueBtn.addEventListener('click', () => document.querySelector('.dl-btn')?.click());
    els.browseSources.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-source]');
      if (!button) return;
      if (button.dataset.source === browseState().source && browseState().loaded) return;
      setBrowseSource(button.dataset.source);
    });
    els.browseRankingMode.addEventListener('change', () => {
      browseState().rankingMode = els.browseRankingMode.value;
      loadBrowse(true);
    });
    els.browseMoreBtn.addEventListener('click', () => loadBrowse(false));
    if (els.browseModeSelect) {
      els.browseModeSelect.addEventListener('change', () => {
        const browse = browseState();
        browse.pageMode = els.browseModeSelect.value === 'page' ? 'page' : 'scroll';
        browse.page = 1;
        persistBrowsePagePrefs();
        renderBrowseFeed();
      });
    }
    if (els.browsePageSizeSelect) {
      els.browsePageSizeSelect.addEventListener('change', () => {
        const browse = browseState();
        const value = Number(els.browsePageSizeSelect.value);
        browse.pageSize = [10, 20, 30, 50].includes(value) ? value : 20;
        browse.page = 1;
        persistBrowsePagePrefs();
        renderBrowseFeed();
      });
    }

    els.browseFilters.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-filter]');
      if (!button) return;
      browseState().filter = button.dataset.filter;
      browseState().page = 1;
      renderBrowseFeed();
    });
    els.browseOnlyNew.addEventListener('change', () => {
      browseState().onlyNew = els.browseOnlyNew.checked;
      browseState().page = 1;
      renderBrowseFeed();
      updateBrowseScanUi();
      autoFillBrowse();
    });
    if (els.browseOnlyAi) {
      els.browseOnlyAi.addEventListener('change', () => {
        browseState().onlyAi = els.browseOnlyAi.checked;
        browseState().page = 1;
        renderBrowseFeed();
        updateBrowseScanUi();
        autoFillBrowse();
      });
    }
    els.browseScanBtn.addEventListener('click', scanBrowseItems);
    if (els.browseBlockedBtn) {
      els.browseBlockedBtn.addEventListener('click', clearBlockedAuthors);
    }
    if (els.browseR18) {
      els.browseR18.querySelectorAll('button').forEach((btn) => {
        btn.addEventListener('click', () => setBrowseR18(btn.dataset.r18));
      });
      let savedR18 = 'all';
      try {
        savedR18 = localStorage.getItem('pixiv-browse-r18') || 'all';
      } catch { savedR18 = 'all'; }
      setBrowseR18(savedR18, { persist: false, reload: false });
    }
    if (els.browseJobStop) els.browseJobStop.addEventListener('click', stopBrowseJob);
    if (els.browseClearScan) {
      els.browseClearScan.addEventListener('click', () => {
        browseState().verdicts = {};
        setBrowseScanStatus('已清空扫描结果');
        renderBrowseFeed();
        updateBrowseScanUi();
      });
    }

    // 滚动到底自动加载（观察哨兵 + 滚动兜底），并显示回到顶部
    els.browseFeed.addEventListener('scroll', () => {
      const feed = els.browseFeed;
      if (els.browseTopBtn) {
        els.browseTopBtn.hidden = feed.scrollTop < 400;
      }
      if (feed.scrollTop + feed.clientHeight < feed.scrollHeight - 500) return;
      if (browseState().pageMode === 'page') return;
      loadBrowse(false);
    });
    if (els.browseTopBtn) {
      els.browseTopBtn.addEventListener('click', () => {
        els.browseFeed.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
    if (typeof IntersectionObserver === 'function' && els.browseSentinel) {
      const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && browseState().pageMode !== 'page') loadBrowse(false);
        });
      }, { root: els.browseWindow, rootMargin: '600px' });
      observer.observe(els.browseSentinel);
    }

    // 右键菜单 / 详情关闭
    document.addEventListener('click', (event) => {
      if (!els.browseMenu || els.browseMenu.hidden) return;
      if (!els.browseMenu.contains(event.target)) hideBrowseMenu();
    });
    document.addEventListener('scroll', hideBrowseMenu, true);
    if (els.browseDetail) {
      els.browseDetail.addEventListener('click', (event) => {
        if (event.target === els.browseDetail) closeBrowseDetail();
      });
    }
    if (els.bdClose) els.bdClose.addEventListener('click', closeBrowseDetail);
    if (els.bdView) {
      els.bdView.addEventListener('click', () => {
        const item = browseState().detailItem;
        if (item) {
          closeBrowseDetail();
          openBrowseViewer(item);
        }
      });
    }
    if (els.bdThumbBtn) {
      els.bdThumbBtn.addEventListener('click', () => {
        const item = browseState().detailItem;
        if (item) {
          closeBrowseDetail();
          openBrowseViewer(item);
        }
      });
    }
    if (els.bdDownload) {
      els.bdDownload.addEventListener('click', () => {
        const item = browseState().detailItem;
        if (item) browseDownload(item);
      });
    }
    if (els.bdPick) {
      els.bdPick.addEventListener('click', () => {
        const item = browseState().detailItem;
        if (item) browsePickItem(item);
      });
    }
    if (els.bdCopyTags) {
      els.bdCopyTags.addEventListener('click', () => {
        const item = browseState().detailItem;
        if (item) browseCopyTags(item);
      });
    }
    if (els.bdBookmark) {
      els.bdBookmark.addEventListener('click', () => {
        const item = browseState().detailItem;
        if (item) browseBookmark(item, 'public', els.bdBookmark);
      });
    }
    if (els.bdFollow) {
      els.bdFollow.addEventListener('click', () => {
        const item = browseState().detailItem;
        if (item && item.author) browseFollow(item.author, els.bdFollow);
      });
    }
    if (els.browseAutoScan) {
      // 默认不自动扫描：列表图是缩略图，但扫描每一页都要下载完整原图做 LSB 深扫，
      // 默认开启会让滚动/刷新一直占带宽。需要时用户自己勾「自动扫描」。
      let saved = '0';
      try {
        saved = localStorage.getItem('pixiv-browse-autoscan') || '0';
      } catch { saved = '0'; }
      browseState().autoScan = saved !== '0';
      els.browseAutoScan.checked = browseState().autoScan;
      els.browseAutoScan.addEventListener('change', () => {
        setBrowseAutoScan(els.browseAutoScan.checked);
      });
    }

    document.addEventListener('keydown', (event) => {
      if (!els.browseWindow || els.browseWindow.hidden) return;
      if (event.key === 'Escape') {
        if (els.browseMenu && !els.browseMenu.hidden) {
          hideBrowseMenu();
          return;
        }
        if (els.browseDetail && !els.browseDetail.hidden) {
          closeBrowseDetail();
          return;
        }
        if (!state.browseViewer || els.browseViewer.hidden) closeBrowseWindow();
      }
    });
  }

  function closeBrowseViewer() {
    if (!els.browseViewer) return;
    state.browseViewer = null;
    fadeClose(els.browseViewer, () => {
      els.browseViewer.hidden = true;
      els.bvImg.removeAttribute('src');
      els.bvThumbs.textContent = '';
      els.bvTags.textContent = '';
    });
  }

  async function openBrowseViewer(item) {
    if (els.browseViewer) keepOpen(els.browseViewer);
    if (!item || !item.id || !els.browseViewer) return;
    state.browseViewer = { item, pages: [], index: 0, tags: [], author: item.author || {} };
    dispatchEvent(new CustomEvent('vx-work', { detail: { box: 'browseViewer', id: item.id, author: item.author } }));
    els.browseViewer.hidden = false;
    els.bvTitle.textContent = item.title || `作品 ${item.id}`;
    els.bvMeta.textContent = '读取中…';
    els.bvTags.textContent = '';
    els.bvThumbs.textContent = '';
    els.bvImg.removeAttribute('src');
    els.bvPrev.disabled = true;
    els.bvNext.disabled = true;
    try {
      const data = await api(`/api/illust/${encodeURIComponent(item.id)}`);
      if (!state.browseViewer || state.browseViewer.item.id !== item.id) return;
      state.browseViewer.pages = Array.isArray(data.pages) ? data.pages : [];
      state.browseViewer.tags = Array.isArray(data.tags) ? data.tags : [];
      state.browseViewer.author = data.author || item.author || {};
      els.bvMeta.textContent = `${state.browseViewer.author.name || '未知作者'} · `
        + `${state.browseViewer.pages.length} 页 · ${Number(item.bookmarks) || 0} 收藏`;
      renderBrowseThumbs();
      renderBrowseTags();
      showBrowsePage(0);
    } catch (err) {
      if (state.browseViewer) els.bvMeta.textContent = `读取失败：${err.message}`;
    }
  }

  function renderBrowseThumbs() {
    const viewer = state.browseViewer;
    if (!viewer) return;
    els.bvThumbs.textContent = '';
    viewer.pages.forEach((page, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.setAttribute('aria-label', `第 ${index + 1} 页`);
      const img = document.createElement('img');
      img.loading = 'lazy';
      img.src = page.thumb;
      img.alt = '';
      button.appendChild(img);
      button.addEventListener('click', () => showBrowsePage(index));
      els.bvThumbs.appendChild(button);
    });
  }

  function showBrowsePage(index) {
    const viewer = state.browseViewer;
    if (!viewer || !viewer.pages.length) return;
    const total = viewer.pages.length;
    const current = Math.max(0, Math.min(total - 1, index));
    viewer.index = current;
    els.bvImg.src = viewer.pages[current].thumb;
    els.bvPrev.disabled = current <= 0;
    els.bvNext.disabled = current >= total - 1;
    Array.from(els.bvThumbs.children).forEach((child, i) => {
      child.classList.toggle('is-active', i === current);
    });
  }

  function renderBrowseTags() {
    const viewer = state.browseViewer;
    if (!viewer) return;
    els.bvTags.textContent = '';
    viewer.tags.slice(0, 16).forEach((tag) => {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.textContent = tag;
      chip.title = `按标签「${tag}」搜索`;
      chip.addEventListener('click', () => {
        addTags([tag]);
        closeBrowseViewer();
        setMode('tag');
        scan();
      });
      els.bvTags.appendChild(chip);
    });
  }

  function bindBrowseViewer() {
    if (!els.browseViewer) return;
    els.bvClose.addEventListener('click', closeBrowseViewer);
    els.bvPrev.addEventListener('click', () => showBrowsePage((state.browseViewer?.index || 0) - 1));
    els.bvNext.addEventListener('click', () => showBrowsePage((state.browseViewer?.index || 0) + 1));
    els.bvAuthor.addEventListener('click', () => {
      const author = (state.browseViewer && state.browseViewer.author) || {};
      if (!author.id) {
        showToast('这个作品没有作者信息', 'error');
        return;
      }
      if (els.authorInput) els.authorInput.value = String(author.id);
      closeBrowseViewer();
      setMode('user');
      scan();
    });
    els.bvSelect.addEventListener('click', () => {
      const viewer = state.browseViewer;
      if (!viewer) return;
      state.picked.set(viewer.item.id, true);
      renderGrid();
      updateDownloadButton();
      showToast('已选中，回列表点「下载所选」即可');
    });
    document.addEventListener('keydown', (ev) => {
      if (!els.browseViewer || els.browseViewer.hidden) return;
      if (ev.key === 'Escape') closeBrowseViewer();
      if (ev.key === 'ArrowLeft') showBrowsePage((state.browseViewer?.index || 0) - 1);
      if (ev.key === 'ArrowRight') showBrowsePage((state.browseViewer?.index || 0) + 1);
    });
  }

  function syncScanLabel() {
    if (!els.scanBtn) return;
    if (state.mode === 'similar' && state.idAction === 'exact') {
      els.scanBtn.textContent = '只取这些';
    } else {
      els.scanBtn.textContent = '扫描匹配作品';
    }
  }

  function setIdAction(action) {
    state.idAction = action === 'exact' ? 'exact' : 'similar';
    const isExact = state.idAction === 'exact';
    els.idActionSimilar.classList.toggle('is-active', !isExact);
    els.idActionExact.classList.toggle('is-active', isExact);
    syncScanLabel();
    if (els.idNote) {
      els.idNote.textContent = isExact
        ? '只按这些 ID 取作品本身，不去找相似；取到后直接勾选下载。最多 10 个。'
        : '填 2 到 10 个作品，按它们共同的画风找相似。';
    }
  }

  function bindIdAction() {
    if (!els.idActionSimilar || !els.idActionExact) return;
    els.idActionSimilar.addEventListener('click', () => setIdAction('similar'));
    els.idActionExact.addEventListener('click', () => setIdAction('exact'));
    setIdAction(state.idAction || 'similar');
  }

  async function scanExactIds() {
    const ids = parseIds(els.idInput.value);
    if (!ids.length) {
      setScanState('请先填写至少一个作品 ID。', 'error');
      els.idInput.focus();
      return;
    }
    if (state.scanning) return;
    state.scanning = true;
    els.scanBtn.disabled = true;
    const oldLabel = els.scanBtn.textContent;
    els.scanBtn.textContent = '读取中…';
    setScanState(`正在读取 ${ids.length} 个作品…`);
    try {
      const data = await api('/api/preview', {
        method: 'POST',
        body: {
          mode: 'ids',
          ids,
          skip_existing: false,
          ...r18Payload(),
          ...blockedAuthorPayload(),
          work_type: getWorkType(),
          min_bookmarks: Math.max(0, Number(els.bookmarkInput.value) || 0),
        },
      });
      const items = Array.isArray(data.items) ? data.items : [];
      const errors = Array.isArray(data.errors) ? data.errors : [];
      state.items = items;
      state.itemsMode = 'ids';
      state.picked = new Map();
      items.forEach((item) => state.picked.set(item.id, true));
      state.tagCursor = '';
      state.relatedExhausted = true;
      state.relatedSession = null;
      renderGrid();
      renderSeed(data.seed);
      els.emptyState.hidden = items.length > 0;
      els.grid.hidden = items.length === 0;
      els.selectAllWrap.hidden = items.length === 0;
      const failed = errors.length
        ? `，${errors.length} 个读取失败：${errors.map((e) => `${e.id}（${e.message}）`).join('；')}`
        : '';
      const excluded = Array.isArray(data.filtered) && data.filtered.length
        ? `，${data.filtered.length} 个不符合当前筛选`
        : '';
      const summary = items.length
        ? `只取到 ${items.length} 个作品${failed}${excluded}。左键点图片选中，${rightClickHint()}。`
        : `没有取到作品${failed}${excluded}`;
      state.resultSummaryText = summary;
      els.resultSummary.textContent = summary;
      setScanState(summary, items.length ? 'ok' : 'error');
      syncSelectAll();
      updateDownloadButton();
      updateNextButton();
    } catch (err) {
      setScanState(err.message, 'error');
      showToast(err.message, 'error');
    } finally {
      state.scanning = false;
      els.scanBtn.disabled = false;
      els.scanBtn.textContent = oldLabel;
      syncScanLabel();
    }
  }

  async function stopAllTasks() {
    if (!els.stopAllBtn) return;
    els.stopAllBtn.disabled = true;
    try {
      const data = await api('/api/stop-all', { method: 'POST', body: {} });
      const count = Number(data.count) || 0;
      state.jobId = null;
      state.scan.id = null;
      state.scan.view = false;
      state.scan.snapshot = null;
      const stopBrowse = browseState();
      stopBrowse.scanQueue = [];
      stopBrowse.paused = true;
      clearTimeout(state.pollTimer);
      clearTimeout(state.scan.timer);
      els.dock.dataset.state = 'idle';
      els.cancelBtn.hidden = true;
      els.aiScanToggle.checked = false;
      applyWorkspaceView();
      updateDownloadButton();
      updateStopAllVisibility();
      showToast(count ? `已停止 ${count} 个任务` : '没有在跑的任务');
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      els.stopAllBtn.disabled = false;
    }
  }

  function updateStopAllVisibility() {
    if (!els.stopAllBtn) return;
    const busy = Boolean(state.jobId) || isScanRunning();
    els.stopAllBtn.hidden = !busy;
  }

  function bindStopAll() {    if (!els.stopAllBtn) return;
    els.stopAllBtn.addEventListener('click', stopAllTasks);
    updateStopAllVisibility();
  }

  function updateMainScanLabel() {
    if (!els.mainScanBtn) return;
    els.mainScanBtn.textContent = state.mainScanAuto
      ? '扫描 AI 数据 · 开'
      : '扫描 AI 数据';
    els.mainScanBtn.setAttribute('aria-pressed', state.mainScanAuto ? 'true' : 'false');
  }

  function scheduleAutoMainScan() {
    if (!state.mainScanAuto || state.mainScanning || !state.connected) return;
    const pending = state.items.filter((item) => item.is_ai
      && !state.mainVerdicts.has(item.id)
      && !state.mainScanFailed.has(item.id));
    if (!pending.length || state.mainScanTimer) return;
    state.mainScanTimer = setTimeout(() => {
      state.mainScanTimer = null;
      scanMainItems(true);
    }, 900);
  }

  async function toggleMainScanAuto() {
    state.mainScanAuto = !state.mainScanAuto;
    updateMainScanLabel();
    saveSettings();
    if (state.mainScanAuto) {
      state.mainScanFailed.clear();
      showToast('已开启：只扫描带 AI 标记的作品，新结果会自动继续');
      await scanMainItems(false);
    } else {
      showToast('已关闭自动扫描 AI 数据');
    }
  }

  async function scanMainItems(quiet = false) {
    if (state.mainScanning) return;
    if (!state.items.length) {
      if (!quiet) showToast('先扫描出作品，再扫描 AI 数据');
      return;
    }
    if (!state.connected) {
      if (!quiet) showToast('请先连接账号再扫描', 'error');
      return;
    }
    const targets = state.items.filter((item) => item.is_ai
      && !state.mainVerdicts.has(item.id)
      && !state.mainScanFailed.has(item.id));
    if (!targets.length) {
      if (!quiet) {
        const aiCount = state.items.filter((item) => item.is_ai).length;
        showToast(aiCount ? '这些 AI 作品都扫过了' : '当前结果没有带 AI 标记的作品，已跳过');
      }
      return;
    }
    state.mainScanning = true;
    if (els.mainScanBtn) {
      els.mainScanBtn.disabled = true;
      els.mainScanBtn.textContent = `扫描 AI 数据 0/${targets.length}`;
    }
    let scanned = 0;
    let failed = 0;
    try {
      for (let i = 0; i < targets.length; i += 2) {
        const chunk = targets.slice(i, i + 2);
        const data = await api('/api/browse/scan', {
          method: 'POST',
          body: { ids: chunk.map((item) => item.id), quick: true },
        });
        const results = data.results || {};
        Object.keys(results).forEach((key) => {
          const verdict = results[key];
          state.mainVerdicts.set(Number(key), verdict);
          if (!verdict.ok) {
            state.mainScanFailed.add(Number(key));
            failed += 1;
          }
        });
        scanned += chunk.length;
        if (els.mainScanBtn) {
          els.mainScanBtn.textContent = `扫描 AI 数据 ${Math.min(scanned, targets.length)}/${targets.length}`;
        }
        renderGrid();
      }
      const hits = targets.filter((item) => {
        const verdict = state.mainVerdicts.get(item.id);
        return verdict && verdict.ok && verdict.ai;
      }).length;
      const summary = `AI 数据扫描完成：${hits} 个作品第一页带 AI 数据${failed ? `，${failed} 个没扫成` : ''}`;
      setScanState(summary, hits ? 'ok' : '');
      if (!quiet) showToast(summary);
    } catch (err) {
      showToast(`扫描失败：${err.message}`, 'error');
    } finally {
      state.mainScanning = false;
      if (els.mainScanBtn) els.mainScanBtn.disabled = false;
      updateMainScanLabel();
      scheduleAutoMainScan();
    }
  }

  function refreshResults() {
    if (state.scanning || state.scan.view || state.jobId) return;
    state.items = [];
    state.picked = new Map();
    state.tagCursor = '';
    state.relatedSession = null;
    state.relatedExhausted = false;
    state.relatedBatchNo = 0;
    state.mainVerdicts.clear();
    state.mainScanFailed.clear();
    state.gridPage = 1;
    renderGrid();
    updateNextButton();
    if (state.mode === 'related') {
      startRelatedCrawl();
      return;
    }
    scan();
  }

  function visibleMainItems() {
    const onlyAi = Boolean(state.onlyAi);
    return state.items.filter((item) => {
      if (isAuthorBlocked(item.author && item.author.id)) return false;
      if (onlyAi && !item.is_ai) return false;
      return true;
    });
  }

  function displayMainItems() {
    const base = visibleMainItems();
    if (state.pageMode !== 'page') return base;
    const start = Math.max(0, (state.gridPage - 1) * state.pageSize);
    return base.slice(start, start + state.pageSize);
  }

  function setOnlyAi(enabled) {
    state.onlyAi = Boolean(enabled);
    if (els.onlyAiToggle) els.onlyAiToggle.checked = state.onlyAi;
    state.gridPage = 1;
    if (state.onlyAi) {
      state.items.forEach((item) => {
        if (!item.is_ai) state.picked.set(item.id, false);
      });
    }
    renderGrid();
    syncSelectAll();
    updateDownloadButton();
    updateNextButton();
    saveSettings();
  }

  function renderGrid() {
    els.grid.textContent = '';
    const frag = document.createDocumentFragment();
    displayMainItems().forEach((item) => {
      frag.appendChild(buildCard(item));
    });
    els.grid.appendChild(frag);
    if (els.filterEmpty) {
      els.filterEmpty.hidden = !(visibleMainItems().length > 0 && els.grid.children.length === 0);
    }
    renderGridPager();
    updateDownloadButton();
    scheduleAutoMainScan();
  }

  function canLoadMorePages() {
    if (state.mode === 'tag' || state.mode === 'user') {
      return Boolean(state.tagCursor) && !state.nextBusy;
    }
    if (state.mode === 'related') {
      return Boolean(state.relatedSession) && !state.relatedExhausted && !state.relatedBusy;
    }
    if (state.mode === 'similar') {
      return state.relatedSession
        ? (!state.relatedExhausted && !state.relatedBusy)
        : (Boolean(state.ids.length) && !state.nextBusy);
    }
    return false;
  }

  async function gotoGridPage(target) {
    const page = Math.max(1, Math.floor(Number(target) || 1));
    state.gridPage = page;
    renderGrid();
    let guard = 0;
    while (visibleMainItems().length < page * state.pageSize && guard < 12 && canLoadMorePages()) {
      const before = state.items.length;
      await nextBatch();
      if (state.items.length === before) break;
      guard += 1;
    }
    renderGrid();
    saveSettings();
  }

  function renderGridPager() {
    const el = els.gridPager;
    if (!el) return;
    const enabled = state.pageMode === 'page';
    el.hidden = !enabled || visibleMainItems().length === 0;
    if (els.pageSizeSelect) els.pageSizeSelect.hidden = !enabled;
    if (!enabled) return;
    el.textContent = '';
    const totalLoaded = Math.max(1, Math.ceil(visibleMainItems().length / state.pageSize));
    const current = Math.min(Math.max(1, state.gridPage), totalLoaded);
    const canMore = canLoadMorePages();
    const addBtn = (label, page, options = {}) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = label;
      if (options.current) btn.classList.add('is-current');
      btn.disabled = Boolean(options.disabled);
      if (options.title) btn.title = options.title;
      btn.addEventListener('click', () => gotoGridPage(page));
      el.appendChild(btn);
    };
    addBtn('‹', current - 1, { disabled: current <= 1, title: '上一页' });
    const windowSize = 7;
    let start = Math.max(1, current - 3);
    let end = Math.min(totalLoaded, start + windowSize - 1);
    start = Math.max(1, end - windowSize + 1);
    if (start > 1) {
      addBtn('1', 1);
      if (start > 2) {
        const gap = document.createElement('span');
        gap.className = 'pager-gap';
        gap.textContent = '…';
        el.appendChild(gap);
      }
    }
    for (let page = start; page <= end; page += 1) {
      addBtn(String(page), page, { current: page === current });
    }
    if (end < totalLoaded) {
      addBtn(String(totalLoaded), totalLoaded);
    }
    addBtn('›', current + 1, {
      disabled: !(current < totalLoaded || canMore),
      title: canMore ? '下一页' : '没有更多了',
    });
  }

  function bindPageMode() {
    if (els.pageModeSelect) {
      els.pageModeSelect.addEventListener('change', () => {
        state.pageMode = els.pageModeSelect.value === 'page' ? 'page' : 'scroll';
        state.gridPage = 1;
        if (els.pageSizeSelect) els.pageSizeSelect.hidden = state.pageMode !== 'page';
        renderGrid();
        updateNextButton();
        saveSettings();
      });
    }
    if (els.pageSizeSelect) {
      els.pageSizeSelect.addEventListener('change', () => {
        const value = Number(els.pageSizeSelect.value);
        state.pageSize = [10, 20, 30, 50].includes(value) ? value : 20;
        state.gridPage = 1;
        renderGrid();
        updateNextButton();
        saveSettings();
      });
    }
  }

  function buildCard(item) {
    const card = document.createElement('article');
    card.className = 'card';
    card.dataset.id = String(item.id);
    card.dataset.ai = item.is_ai ? '1' : '';
    card.dataset.picked = String(Boolean(state.picked.get(item.id)));

    const pick = document.createElement('label');
    pick.className = 'pick';
    const cb = document.createElement('input');
    cb.type = 'checkbox';
    cb.checked = Boolean(state.picked.get(item.id));
    cb.setAttribute('aria-label', `选择作品 ${item.title || item.id}`);
    const setCardPicked = (on) => {
      state.picked.set(item.id, on);
      card.dataset.picked = String(on);
      cb.checked = on;
      syncSelectAll();
      updateDownloadButton();
    };
    cb.addEventListener('change', () => setCardPicked(cb.checked));
    const box = document.createElement('span');
    box.className = 'check-box';
    pick.append(cb, box);

    const thumbWrap = document.createElement('div');
    thumbWrap.className = 'thumb-wrap';
    thumbWrap.title = `左键点图片选中或取消，${rightClickHint()}`;
    thumbWrap.addEventListener('click', () => setCardPicked(!state.picked.get(item.id)));
    // 双击看大图：不下载，走 /api/thumb 代理直接看原图
    thumbWrap.addEventListener('dblclick', (ev) => {
      ev.preventDefault();
      openBrowseViewer(item);
    });
    thumbWrap.addEventListener('contextmenu', (ev) => {
      ev.preventDefault();
      openCardMenu(item, ev.clientX, ev.clientY);
    });
    if (item.thumb_url) {
      const img = document.createElement('img');
      img.loading = 'lazy';
      img.decoding = 'async';
      img.alt = '';
      img.draggable = false;
      img.src = item.thumb_url;
      img.addEventListener('error', () => {
        img.dataset.state = 'error';
        img.removeAttribute('src');
      });
      thumbWrap.appendChild(img);
    }
    if (Number(item.x_restrict) > 0) {
      const badge = document.createElement('span');
      badge.className = 'r18-badge';
      badge.textContent = 'R-18';
      thumbWrap.appendChild(badge);
    }
    const verdict = state.mainVerdicts.get(item.id);
    if (verdict && verdict.ok && verdict.ai) {
      card.classList.add('has-residue');
      const badge = document.createElement('span');
      badge.className = 'residue-badge';
      badge.textContent = '有数据残留';
      badge.title = verdict.evidence || '检测到生成参数残留';
      bindResidueBadge(badge, item, verdict);
      thumbWrap.appendChild(badge);
    }
    const score = document.createElement('span');
    score.className = 'score-badge';
    score.textContent = `${Math.round((Number(item.score) || 0) * 100)}%`;
    score.title = '与抓取方向的匹配度';
    thumbWrap.appendChild(score);

    const body = document.createElement('div');
    body.className = 'card-body';

    const title = document.createElement('h3');
    title.className = 'card-title';
    title.textContent = item.title || `作品 ${item.id}`;
    title.title = item.title || '';

    const meta = document.createElement('p');
    meta.className = 'card-meta';
    const author = document.createElement('span');
    author.textContent = item.author?.name || '未知作者';
    const pages = document.createElement('span');
    pages.textContent = `${Number(item.page_count) || 1} 页`;
    const marks = document.createElement('span');
    marks.className = 'mono';
    marks.textContent = `收藏 ${formatCount(item.bookmarks)}`;
    meta.append(author, pages, marks);

    const tags = document.createElement('div');
    tags.className = 'card-tags';
    const shown = (item.match_tags && item.match_tags.length ? item.match_tags : item.tags || []).slice(0, 3);
    shown.forEach((tag) => {
      const tagEl = document.createElement('span');
      tagEl.textContent = typeof tag === 'string' ? tag : tag.name;
      tagEl.title = tagEl.textContent;
      tags.appendChild(tagEl);
    });

    body.append(title, meta, tags);

    const foot = document.createElement('div');
    foot.className = 'card-foot';
    const detail = document.createElement('a');
    detail.className = 'detail-link';
    detail.href = `https://www.pixiv.net/artworks/${item.id}`;
    detail.target = '_blank';
    detail.rel = 'noopener noreferrer';
    detail.title = '在 Pixiv 打开详细页';
    detail.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M11 4h5v5"/><path d="m16 4-6.5 6.5"/><path d="M15 12v3.5a1 1 0 0 1-1 1H5.5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1H9"/></svg><span>详细页</span>';
    foot.appendChild(detail);
    body.appendChild(foot);

    const status = document.createElement('span');
    status.className = 'card-state';
    status.textContent = '';

    card.append(pick, status, thumbWrap, body);
    return card;
  }

  /* ── 选择 ───────────────────────────────────────── */

  function syncSelectAll() {
    const visible = displayMainItems();
    const total = visible.length;
    const picked = visible.reduce((n, item) => n + (state.picked.get(item.id) ? 1 : 0), 0);
    els.selectAll.checked = total > 0 && picked === total;
    els.selectAll.indeterminate = picked > 0 && picked < total;
    els.selectAllLabel.textContent = total ? `已选 ${picked} / ${total}` : '全选';
    $$('.card', els.grid).forEach((card) => {
      const on = state.picked.get(Number(card.dataset.id));
      card.dataset.picked = String(Boolean(on));
      const cb = $('.pick input', card);
      if (cb) cb.checked = Boolean(on);
    });
  }

  function bindSelectAll() {
    els.selectAll.addEventListener('change', () => {
      const on = els.selectAll.checked;
      displayMainItems().forEach((item) => state.picked.set(item.id, on));
      syncSelectAll();
      updateDownloadButton();
    });
  }

  function updateDownloadButton() {
    const running = Boolean(state.jobId);
    const scanRunning = isScanRunning();
    const count = displayMainItems().reduce((n, item) => n + (state.picked.get(item.id) ? 1 : 0), 0);
    const disabled = scanRunning || !state.connected || count === 0;
    if (!state.scanning) els.scanBtn.disabled = running || scanRunning;
    els.cancelBtn.hidden = !running;
    if (els.topCancelBtn) els.topCancelBtn.hidden = !running;
    if (els.downloadTopBtn) {
      els.downloadTopBtn.disabled = disabled;
      els.downloadTopBtn.textContent = count > 0 ? `下载所选 ${count} 个` : '下载所选';
    }
  }

  /* ── 下载任务 ───────────────────────────────────── */

  async function startDownload() {
    if (!state.connected) {
      showToast('请先连接账号', 'error');
      return;
    }
    if (isScanRunning()) {
      showToast('AI 扫描进行中，请先关闭扫描', 'error');
      return;
    }
    const pickedItems = displayMainItems().filter((item) => state.picked.get(item.id));
    if (!pickedItems.length) {
      showToast('还没有勾选作品', 'error');
      return;
    }
    // 每批最多 100，「下一批」是追加且默认全选，连点几次就过 500 了。
    // 后端会 400，这里提前拦住并说清楚，别让人等到最后一刻才看到一句 toast。
    if (pickedItems.length > DOWNLOAD_LIMIT) {
      showToast(`一次最多下载 ${DOWNLOAD_LIMIT} 个作品，当前已选 ${pickedItems.length} 个`, 'error');
      setScanState(`已选 ${pickedItems.length} 个，超过单次上限 ${DOWNLOAD_LIMIT} 个`, 'error');
      return;
    }
    if (els.downloadTopBtn) els.downloadTopBtn.disabled = true;
    const wasBusy = Boolean(state.jobId);
    setScanState(`准备下载 ${pickedItems.length} 个作品…`);
    try {
      const data = await api('/api/download', {
        method: 'POST',
        body: {
          items: pickedItems.map((item) => ({
            id: item.id,
            title: item.title,
            page_count: item.page_count,
            type: item.type,
            x_restrict: item.x_restrict,
            bookmarks: item.bookmarks,
            tags: item.tags,
            thumb_url: item.thumb_url,
            author: item.author,
          })),
          concurrency: Number(els.concurrencyInput.value),
          pages_limit: Number(els.pagesSelect.value) || 0,
          skip_existing: els.skipExisting.checked,
        },
      });
      if (!data.job_id) {
        const parts = [];
        if (data.already) parts.push(`已在库 ${data.already}`);
        if (data.queued) parts.push(`队列中 ${data.queued}`);
        const message = `没有新作品可下载${parts.length ? `：${parts.join('，')}` : ''}`;
        updateDownloadButton();
        setScanState(message);
        showToast(message);
        return;
      }
      state.jobId = data.job_id;
      updateDownloadButton();
      els.dock.dataset.state = 'running';
      if (els.topCancelBtn) els.topCancelBtn.hidden = false;
      els.openOutputBtn.hidden = true;
      els.cancelBtn.hidden = false;
      els.retryFailedBtn.hidden = true;
      els.sparkNote.hidden = true;
      els.logWrap.hidden = false;
      state.sparkPoints = [];
      resetProgress(pickedItems.length);
      showToast(wasBusy ? `已加入下载队列：${pickedItems.length} 个作品` : '下载任务已开始');
      pollJob();
    } catch (err) {
      showToast(err.message, 'error');
      setScanState(err.message, 'error');
      updateDownloadButton();
    }
  }

  function showTopProgress(active) {
    if (!els.topProgress) return;
    if (state.topProgressTimer) {
      clearTimeout(state.topProgressTimer);
      state.topProgressTimer = null;
    }
    els.topProgress.hidden = false;
  }

  function resetTopProgress() {
    if (!els.topProgress) return;
    if (els.topSpeed) els.topSpeed.textContent = '0.00';
    if (els.topMeta) els.topMeta.textContent = '0/0';
    if (els.topProgressFill) els.topProgressFill.style.width = '0%';
  }

  function resetProgress(totalWorks) {
    showTopProgress(true);
    if (els.topSpeed) els.topSpeed.textContent = '0.00';
    if (els.topMeta) els.topMeta.textContent = `0/${totalWorks}`;
    if (els.topProgressFill) els.topProgressFill.style.width = '0%';
    els.speedValue.textContent = '0.00';
    els.speedPages.textContent = '0.0 页/秒';
    els.speedWorks.textContent = `0 / ${totalWorks} 作品`;
    els.speedEta.textContent = '剩余时间未知';
    els.barFill.style.width = '0%';
    els.pageCounter.textContent = '0 / 0 页';
    els.byteCounter.textContent = '0 B';
    els.currentList.innerHTML = '<p class="current-empty">正在准备工作目录…</p>';
    els.jobLog.textContent = '';
    drawSpark([], 0);
  }

  function pollJob() {
    clearTimeout(state.pollTimer);
    const jobId = state.jobId;
    if (!jobId) return;
    state.pollTimer = setTimeout(async () => {
      try {
        const data = await api(`/api/jobs/${encodeURIComponent(jobId)}`);
        if (state.jobId !== jobId) return;  // 已经切换到更新的下载任务
        state.pollFailures = 0;
        applyJob(data.job);
        if (data.job && ['done', 'cancelled', 'error'].includes(data.job.state)) {
          finishJob(data.job);
        } else {
          pollJob();
        }
      } catch (err) {
        if (state.jobId !== jobId) return;
        state.pollFailures += 1;
        if (state.pollFailures >= 4) {
          state.jobId = null;
          els.dock.dataset.state = 'idle';
          resetTopProgress();
          setScanState(`任务状态读取失败：${err.message}`, 'error');
          showToast(err.message, 'error');
          updateDownloadButton();
        } else {
          pollJob();
        }
      }
    }, 500);
  }

  function applyJob(job) {
    if (!job) return;
    state.job = job;
    updateStopAllVisibility();
    const totalWorks = Number(job.total_works) || 0;
    const doneWorks = Number(job.done_works) || 0;
    const totalPages = Number(job.total_pages) || 0;
    const donePages = Number(job.done_pages) || 0;
    const speedBps = Number(job.speed_bps) || 0;

    els.speedValue.textContent = (speedBps / (1024 * 1024)).toFixed(2);
    els.speedPages.textContent = `${(Number(job.speed_pages) || 0).toFixed(1)} 页/秒`;
    els.speedWorks.textContent = `${doneWorks} / ${totalWorks} 作品`;
    let etaText = '剩余时间计算中';
    const etaRaw = Number(job.eta_seconds);
    if (job.state === 'done') {
      etaText = '全部完成';
    } else if (Number.isFinite(etaRaw) && etaRaw > 0.5) {
      etaText = formatEta(etaRaw);
    } else if (totalPages > donePages && Number(job.speed_pages) > 0.05) {
      etaText = formatEta((totalPages - donePages) / Number(job.speed_pages));
    }
    els.speedEta.textContent = etaText;
    els.pageCounter.textContent = `${donePages} / ${totalPages} 页`;
    els.byteCounter.textContent = humanBytes(job.total_bytes);

    let ratio = 0;
    if (totalPages > 0) ratio = donePages / totalPages;
    else if (totalWorks > 0) ratio = doneWorks / totalWorks;
    els.barFill.style.width = `${Math.min(100, Math.max(0, ratio * 100)).toFixed(1)}%`;
    if (els.topProgress) {
      els.topProgress.hidden = false;
      if (els.topSpeed) els.topSpeed.textContent = (speedBps / (1024 * 1024)).toFixed(2);
      if (els.topMeta) {
        els.topMeta.textContent = `${doneWorks}/${totalWorks} · ${humanBytes(job.total_bytes)}`;
      }
      if (els.topProgressFill) {
        els.topProgressFill.style.width = `${Math.min(100, Math.max(0, ratio * 100)).toFixed(1)}%`;
      }
    }

    const series = Array.isArray(job.speed_series) ? job.speed_series : [];
    state.sparkPoints = series.map((p) => ({ bps: Number(p.bps) || 0, t: Number(p.t) || 0 }));
    drawSpark(state.sparkPoints, speedBps);

    renderCurrent(job.current, totalPages, donePages);
    renderLog(job.log);
    updateCardsFromJob(job.items);

    if (job.state === 'running') {
      els.dock.dataset.state = 'running';
      setScanState(`下载中 · ${doneWorks} / ${totalWorks} 作品`, 'ok');
    }
  }

  function renderCurrent(current, totalPages, donePages) {
    if (!Array.isArray(current) || !current.length) {
      if (!state.items.length) return;
      els.currentList.innerHTML = `<p class="current-empty">${donePages} / ${totalPages} 页完成</p>`;
      return;
    }
    els.currentList.textContent = '';
    current.slice(0, 3).forEach((item) => {
      const row = document.createElement('div');
      row.className = 'current-item';
      const name = document.createElement('span');
      name.className = 'ci-name';
      name.textContent = item.title || `作品 ${item.id}`;
      name.title = name.textContent;
      const bar = document.createElement('span');
      bar.className = 'ci-bar';
      const fill = document.createElement('span');
      const pagesTotal = Number(item.pages_total) || 0;
      const pagesDone = Number(item.pages_done) || 0;
      const pct = pagesTotal > 0 ? Math.min(100, (pagesDone / pagesTotal) * 100) : 0;
      fill.style.width = `${pct.toFixed(1)}%`;
      bar.appendChild(fill);
      row.append(name, bar);
      els.currentList.appendChild(row);
    });
  }

  function renderLog(log) {
    if (!Array.isArray(log) || !log.length) {
      els.jobLog.textContent = '';
      return;
    }
    const lines = log.slice(-40);
    els.jobLog.textContent = '';
    lines.forEach((entry) => {
      const line = document.createElement('div');
      if (entry.level === 'error') line.className = 'log-error';
      else if (entry.level === 'warn') line.className = 'log-warn';
      const time = entry.t ? new Date(entry.t).toLocaleTimeString('zh-CN', { hour12: false }) : '';
      line.textContent = `${time}  ${entry.text || ''}`;
      els.jobLog.appendChild(line);
    });
    els.jobLog.scrollTop = els.jobLog.scrollHeight;
  }

  function updateCardsFromJob(items) {
    if (!Array.isArray(items)) return;
    items.forEach((item) => {
      const card = els.grid.querySelector(`.card[data-id="${item.id}"]`);
      if (!card) return;
      const status = $('.card-state', card);
      const textMap = { done: '已下载', skipped: '已存在', failed: '失败', cancelled: '已取消' };
      if (item.state && textMap[item.state]) {
        card.dataset.download = item.state;
        if (status) {
          status.textContent = textMap[item.state];
          if (item.state === 'failed' && item.error) status.title = item.error;
        }
        if (item.state === 'failed') card.dataset.picked = 'false';
      }
    });
  }

  function finishJob(job) {
    state.jobId = null;
    clearTimeout(state.pollTimer);
    els.dock.dataset.state = 'idle';
    els.cancelBtn.hidden = true;
    if (els.topCancelBtn) els.topCancelBtn.hidden = true;
    els.openOutputBtn.hidden = false;
    els.sparkNote.hidden = false;
    els.sparkNote.textContent = '任务结束，速度曲线已定格';
    updateDownloadButton();
    updateStopAllVisibility();

    const done = Number(job.done_works) || 0;
    const skipped = Number(job.skipped_works) || 0;
    const failed = Number(job.failed_works) || 0;
    els.retryFailedBtn.hidden = failed === 0;
    if (els.topRetryBtn) els.topRetryBtn.hidden = failed === 0;
    const bytes = humanBytes(job.total_bytes);
    const summary = `完成 ${done} 个作品${skipped ? `，跳过 ${skipped} 个` : ''}${failed ? `，失败 ${failed} 个` : ''}，共 ${bytes}`;
    if (job.state === 'cancelled') {
      setScanState('任务已停止。' + summary);
      showToast('任务已停止');
    } else if (job.state === 'error') {
      setScanState(`任务出错：${job.errors?.[0]?.message || '未知错误'}`, 'error');
      showToast('任务出错，请查看日志', 'error');
    } else {
      setScanState(summary, failed ? 'error' : 'ok');
      showToast(summary);
    }
    if (els.topProgress) {
      if (els.topSpeed) els.topSpeed.textContent = '0.00';
      if (els.topMeta) {
        els.topMeta.textContent = job.state === 'done'
          ? `完成 ${done} 个`
          : (job.state === 'cancelled' ? `已停止 ${done} 个` : '出错');
      }
      if (els.topProgressFill) els.topProgressFill.style.width = '100%';
      state.topProgressTimer = setTimeout(resetTopProgress, 8000);
    }
    if (job.state === 'done') {
      els.speedValue.textContent = '0.00';
      els.speedPages.textContent = '0.0 页/秒';
      els.speedEta.textContent = '全部完成';
    }
    if (Array.isArray(job.items)) {
      job.items.forEach((item) => {
        if (item.state === 'failed') {
          const line = document.createElement('p');
          line.className = 'current-empty';
          line.textContent = `失败：${item.title || item.id} ${item.error || ''}`;
          els.currentList.appendChild(line);
        }
      });
    }
  }

  async function retryFailedDownloads() {
    const job = state.job;
    if (!job || !job.id) {
      showToast('没有可重试的任务', 'error');
      return;
    }
    if (Number(job.failed_works) <= 0) {
      showToast('这个任务没有失败作品');
      return;
    }
    els.retryFailedBtn.disabled = true;
    try {
      const data = await api(`/api/jobs/${encodeURIComponent(job.id)}/retry`, { method: 'POST', body: {} });
      state.jobId = data.job_id;
      els.retryFailedBtn.hidden = true;
      els.dock.dataset.state = 'running';
      els.openOutputBtn.hidden = true;
      els.cancelBtn.hidden = false;
      els.sparkNote.hidden = true;
      state.sparkPoints = [];
      resetProgress(Number(data.retry_count) || 1);
      showToast(`开始重试 ${data.retry_count} 个失败作品`);
      pollJob();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      els.retryFailedBtn.disabled = false;
    }
  }

  async function cancelJob() {
    if (!state.jobId) return;
    els.cancelBtn.disabled = true;
    if (els.topCancelBtn) els.topCancelBtn.disabled = true;
    try {
      await api(`/api/jobs/${encodeURIComponent(state.jobId)}/cancel`, { method: 'POST', body: {} });
      showToast('已请求停止，正在收尾');
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      els.cancelBtn.disabled = false;
      if (els.topCancelBtn) els.topCancelBtn.disabled = false;
    }
  }

  /* ── AI 元数据扫描 ─────────────────────────────── */

  function getScanBatchSize() {
    const value = Number(els.scanBatchSelect && els.scanBatchSelect.value);
    return [5, 10, 20, 30, 50].includes(value) ? value : 10;
  }

  function setScanStatus(text, tone = '') {
    els.aiScanStatus.textContent = text;
    if (tone) els.aiScanStatus.dataset.tone = tone;
    else delete els.aiScanStatus.dataset.tone;
  }

  function isScanRunning() {
    return Boolean(state.scan.snapshot && state.scan.snapshot.state === 'running');
  }

  function scanConfigPayload() {
    const payload = currentPreviewPayload();
    // 选了画风（或没填标签）时按标签搜索，并加上 AIイラスト 提高命中密度
    const style = document.getElementById('scanStyle').value;
    let tags = payload.tags;
    if (payload.mode === 'tag' && (style || !(tags && tags.length))) {
      tags = [...(tags || []), style, 'AIイラスト'].filter(Boolean);
    }
    return {
      mode: payload.mode,
      tags,
      families: Array.from(document.querySelectorAll('[data-family]:checked'), (n) => n.dataset.family),
      skip_scanned: !document.getElementById('scanAgain').checked,
      ids: payload.ids,
      r18: payload.r18,
      exclude_r18g: excludeR18GEnabled(),
      blocked_author_ids: Array.from(state.blockedAuthorIds),
      work_type: payload.work_type,
      min_bookmarks: payload.min_bookmarks,
      seed_tag_limit: payload.seed_tag_limit,
      include_related: payload.include_related,
      pages_limit: Number(els.pagesSelect.value) || 0,
      concurrency: Number(els.concurrencyInput.value),
      batch_size: getScanBatchSize(),
      hits_goal: Number(document.getElementById('scanGoal').value),
      max_inspect: Number(document.getElementById('scanMax').value),
      full_hits: document.getElementById('scanFullHits').checked,
      keep_misses: document.getElementById('scanKeepMisses').checked,
    };
  }

  function applyWorkspaceView() {
    const scanning = state.scan.view;
    els.scanPanel.hidden = !scanning;
    els.emptyState.hidden = scanning || state.items.length > 0;
    els.grid.hidden = scanning || state.items.length === 0;
    els.dock.hidden = scanning;
    els.selectAllWrap.hidden = scanning || state.items.length === 0;
    els.savedRow.hidden = scanning || state.saved.length === 0;
    els.saveSearchBtn.hidden = scanning;
    const hasSeedNote = els.seedNote.textContent.trim() !== '';
    els.seedNote.hidden = scanning || !(state.mode === 'similar' && hasSeedNote);
    els.scanBackBtn.hidden = !scanning || isScanRunning();
    if (scanning) {
      els.wsTitle.textContent = 'AI 扫描结果';
      els.resultSummary.textContent = !state.scan.snapshot
        ? '正在启动扫描…'
        : (isScanRunning()
          ? '持续扫描中，命中的作品会实时出现在下方。'
          : '扫描已结束，命中结果如下。');
    } else {
      els.wsTitle.textContent = '匹配结果';
      els.resultSummary.textContent = state.resultSummaryText;
    }
  }

  function resetScanPanel() {
    state.scan.lastHits = 0;
    state.scan.lastHitKey = '';
    state.scan.expanded.clear();
    state.scan.hitDetails.clear();
    els.scanMetrics.hidden = false;
    els.scanBatchValue.textContent = '0';
    els.scanDownloadValue.textContent = '0';
    els.scanHitValue.textContent = '0';
    els.scanProgressValue.textContent = `0/${getScanBatchSize()}`;
    els.scanPanelSummary.textContent = '正在准备扫描…';
    els.scanBarFill.style.width = '0%';
    els.scanProgressText.textContent = '准备中';
    els.scanSpeedText.textContent = '';
    els.scanHitHint.hidden = true;
    els.scanHits.textContent = '';
    els.scanHitsEmpty.hidden = false;
    els.scanLog.textContent = '';
    els.scanFolderRow.hidden = true;
    els.scanSessionHint.textContent = '';
    els.aiScanStopBtn.hidden = false;
    els.scanBackBtn.hidden = true;
  }

  function closeScanConfirm() {
    if (els.scanConfirm && els.scanConfirm.open) els.scanConfirm.close();
    state.scan.pendingConfig = null;
    state.scan.pendingItems = [];
    state.scan.pendingIds = [];
  }

  function renderScanConfirm(items) {
    if (!els.scanConfirmGrid) return;
    els.scanConfirmGrid.textContent = '';
    items.slice(0, 30).forEach((item) => {
      const card = document.createElement('div');
      card.className = 'scan-confirm-item';
      if (item.thumb_url) {
        const img = document.createElement('img');
        img.loading = 'lazy';
        img.alt = '';
        img.src = item.thumb_url;
        card.appendChild(img);
      }
      const label = document.createElement('p');
      label.textContent = item.title || `作品 ${item.id}`;
      label.title = `${item.title || ''}${item.author && item.author.name ? ` · ${item.author.name}` : ''}`;
      card.appendChild(label);
      els.scanConfirmGrid.appendChild(card);
    });
    if (els.scanConfirmSummary) {
      els.scanConfirmSummary.textContent = `将扫描 ${items.length} 个作品（每个只扫第一页）`;
    }
  }

  async function prepareAiScan() {
    if (state.scan.starting) return;
    if (!state.connected) {
      els.aiScanToggle.checked = false;
      setScanStatus('请先连接账号', 'error');
      showToast('请先连接账号再开启 AI 扫描', 'error');
      return;
    }
    if (state.mode === 'user') {
      els.aiScanToggle.checked = false;
      setScanStatus('AI 扫描暂时不支持「按作者」方向', 'error');
      showToast('按作者方向请用结果工具栏的扫描；AI 扫描请切到找作品或相关推荐', 'error');
      return;
    }
    if (state.mode === 'tag' && !state.tags.length && !scanConfigPayload().tags.length) {
      els.aiScanToggle.checked = false;
      setScanStatus('请先添加标签', 'error');
      showToast('请先添加至少一个标签', 'error');
      els.tagInput.focus();
      return;
    }
    if (state.mode === 'similar' && !state.ids.length) {
      els.aiScanToggle.checked = false;
      setScanStatus('请先填写种子作品 ID', 'error');
      showToast('请先填写至少一个作品 ID', 'error');
      els.idInput.focus();
      return;
    }
    state.scan.starting = true;
    setScanStatus('正在准备要扫描的作品…');
    els.aiScanToggle.checked = true;
    try {
      const config = scanConfigPayload();
      let previewItems = [];
      if (state.mode === 'related') {
        const payload = relatedPayload();
        payload.batch_size = Number(config.batch_size) || 10;
        const data = await api('/api/related/start', { method: 'POST', body: payload });
        previewItems = Array.isArray(data.items) ? data.items : [];
      } else {
        const payload = currentPreviewPayload();
        if (config.mode === 'tag') payload.tags = config.tags;
        payload.limit = Number(config.batch_size) || 10;
        const data = await api('/api/preview', { method: 'POST', body: payload });
        previewItems = Array.isArray(data.items) ? data.items : [];
      }
      // 只扫 Pixiv 标记为 AI 的作品，确认列表也只显示这些
      const items = dropBlockedAuthors(previewItems).filter((item) => item && item.is_ai);
      if (!items.length) {
        els.aiScanToggle.checked = false;
        const reason = previewItems.length
          ? '这批里没有带 AI 标记的作品，扫描已取消'
          : '当前方向/筛选没有可扫描的作品';
        setScanStatus(reason, 'error');
        showToast(reason, 'error');
        return;
      }
      state.scan.pendingConfig = config;
      state.scan.pendingItems = items;
      state.scan.pendingIds = items.map((item) => Number(item.id)).filter(Boolean);
      renderScanConfirm(items);
      if (els.scanConfirm) els.scanConfirm.showModal();
      setScanStatus(`待确认：将扫描 ${items.length} 个作品`);
    } catch (err) {
      els.aiScanToggle.checked = false;
      setScanStatus(err.message, 'error');
      showToast(err.message, 'error');
    } finally {
      state.scan.starting = false;
    }
  }

  async function startAiScan(configOverride) {
    if (state.scan.starting) return;
    if (!state.connected) {
      els.aiScanToggle.checked = false;
      setScanStatus('请先连接账号', 'error');
      showToast('请先连接账号再开启 AI 扫描', 'error');
      return;
    }
    if (state.mode === 'tag' && !state.tags.length && !scanConfigPayload().tags.length) {
      els.aiScanToggle.checked = false;
      setScanStatus('请先添加标签', 'error');
      showToast('请先添加至少一个标签', 'error');
      els.tagInput.focus();
      return;
    }
    if ((state.mode === 'similar' || state.mode === 'related') && !state.ids.length) {
      els.aiScanToggle.checked = false;
      setScanStatus('请先填写种子作品 ID', 'error');
      showToast('请先填写至少一个作品 ID', 'error');
      els.idInput.focus();
      return;
    }
    state.scan.starting = true;
    setScanStatus('正在启动…');
    try {
      const data = await api('/api/scan/start', {
        method: 'POST',
        body: configOverride || scanConfigPayload(),
      });
      state.scan.id = data.scan_id;
      state.scan.snapshot = null;
      state.scan.view = true;
      els.aiScanToggle.checked = true;
      resetScanPanel();
      applyWorkspaceView();
      updateDownloadButton();
      startScanPolling();
      maybeRequestNotificationPermission();
      showToast('AI 元数据扫描已开始');
    } catch (err) {
      els.aiScanToggle.checked = false;
      state.scan.view = false;
      setScanStatus(err.message, 'error');
      showToast(err.message, 'error');
      applyWorkspaceView();
    } finally {
      state.scan.starting = false;
    }
  }

  async function stopAiScan() {
    const scanId = state.scan.id;
    if (!scanId) {
      setScanStatus('未开启');
      return;
    }
    els.aiScanStopBtn.disabled = true;
    setScanStatus('正在停止…');
    try {
      await api(`/api/scan/${encodeURIComponent(scanId)}/stop`, { method: 'POST', body: {} });
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      els.aiScanStopBtn.disabled = false;
    }
  }

  function startScanPolling() {
    clearTimeout(state.scan.timer);
    if (!state.scan.id) return;
    state.scan.timer = setTimeout(pollScan, 700);
  }

  async function pollScan() {
    const scanId = state.scan.id;
    if (!scanId) return;
    try {
      const data = await api(`/api/scan/${encodeURIComponent(scanId)}`);
      state.scan.pollFailures = 0;
      const scan = data.scan;
      applyScanSnapshot(scan);
      if (scan && scan.state === 'running') {
        startScanPolling();
      } else {
        finishAiScan(scan);
      }
    } catch (err) {
      // 一次网络抖动就把整个扫描视图丢掉太狠：后端还在跑，界面上却什么都没有，
      // 再开开关还会被 409 拒绝。跟下载轮询一样容忍几次连续失败。
      state.scan.pollFailures = Number(state.scan.pollFailures || 0) + 1;
      if (state.scan.pollFailures < 4) {
        setScanStatus(`读取扫描状态失败，正在重试（${state.scan.pollFailures}/4）：${err.message}`);
        startScanPolling();
        return;
      }
      clearTimeout(state.scan.timer);
      state.scan.id = null;
      state.scan.view = false;
      state.scan.pollFailures = 0;
      els.aiScanToggle.checked = false;
      setScanStatus(`读取扫描状态失败：${err.message}`, 'error');
      showToast(err.message, 'error');
      applyWorkspaceView();
      updateDownloadButton();
    }
  }

  function applyScanSnapshot(scan) {
    if (!scan) return;
    state.scan.snapshot = scan;
    state.scan.view = true;
    updateStopAllVisibility();
    els.scanMetrics.hidden = false;
    els.wsTitle.textContent = 'AI 扫描结果';
    els.resultSummary.textContent = scan.state === 'running'
      ? '持续扫描中，命中的作品会实时出现在下方。'
      : '扫描已结束，命中结果如下。';
    if (scan.session_rel) {
      els.scanFolderRow.hidden = false;
      els.scanSessionHint.textContent = scan.session_rel;
    }
    const batchSize = Number(scan.batch_size) || getScanBatchSize();
    const current = Array.isArray(scan.current_batch) ? scan.current_batch : [];
    const doneStates = new Set(['done', 'hit', 'skipped', 'failed', 'cancelled']);
    const doneInBatch = current.filter((entry) => doneStates.has(entry.state)).length;
    const download = scan.download || null;
    const donePages = download ? Number(download.done_pages) || 0 : 0;
    const totalPages = download ? Number(download.total_pages) || 0 : 0;
    const speedBps = download ? Number(download.speed_bps) || 0 : 0;
    const speedPages = download ? Number(download.speed_pages) || 0 : 0;
    const downloadDoneWorks = download ? Number(download.done_works) || 0 : 0;
    const worksDone = Math.min(batchSize, Math.max(doneInBatch, downloadDoneWorks));

    els.scanBatchValue.textContent = String(scan.batch_index || 0);
    els.scanDownloadValue.textContent = String((Number(scan.downloaded_total) || 0) + downloadDoneWorks);
    els.scanHitValue.textContent = String(scan.hits_total || 0);
    els.scanProgressValue.textContent = `${worksDone}/${batchSize}`;

    let ratio = 0;
    if (download && totalPages > 0) ratio = donePages / totalPages;
    else if (current.length) ratio = worksDone / batchSize;
    els.scanBarFill.style.width = `${Math.min(100, Math.max(0, ratio * 100)).toFixed(1)}%`;

    let progressText = current.length
      ? `第 ${scan.batch_index || 1} 批 ${worksDone}/${batchSize} 个作品`
      : `第 ${scan.batch_index || 0} 批`;
    if (download && totalPages > 0) progressText += ` · 页 ${donePages}/${totalPages}`;
    els.scanProgressText.textContent = progressText;
    const speedParts = [];
    if (speedBps > 0) speedParts.push(`${(speedBps / (1024 * 1024)).toFixed(2)} MB/s`);
    if (speedPages > 0.05) speedParts.push(`${speedPages.toFixed(1)} 页/秒`);
    els.scanSpeedText.textContent = speedParts.length
      ? speedParts.join(' · ')
      : (scan.state === 'running' ? '等待下载' : '');

    els.scanPanelSummary.textContent = `第 ${scan.batch_index || 0} 批 · 下载 ${(Number(scan.downloaded_total) || 0) + downloadDoneWorks} 个 · 检查 ${scan.inspected_total || 0} 个 · 命中 ${scan.hits_total || 0} 个`;
    setScanStatus(scanStatusText(scan), scan.state === 'error' ? 'error' : (scan.state === 'running' ? '' : 'ok'));
    els.aiScanStopBtn.hidden = scan.state !== 'running';
    els.scanBackBtn.hidden = scan.state === 'running';
    if (scan.state !== 'running') els.aiScanToggle.checked = false;

    const hits = Array.isArray(scan.hits) ? scan.hits : [];
    const hitKey = hits.map((hit) => `${hit.id}:${(hit.field_keys || []).join(',')}`).join('|');
    if (hitKey !== state.scan.lastHitKey) {
      renderScanHits(hits);
      state.scan.lastHitKey = hitKey;
    }
    els.scanHitsEmpty.hidden = hits.length > 0;
    els.scanHitHint.hidden = !((Number(scan.hits_total) || 0) > 0 || hits.length > 0);

    if (Number(scan.hits_total) > state.scan.lastHits && state.scan.lastHits > 0 && hits.length) {
      const latest = hits[hits.length - 1];
      showToast(`发现元数据命中：${trimText(latest.title || latest.id, 26)}`);
      notifyHit(trimText(latest.title || String(latest.id), 40));
    }
    state.scan.lastHits = Number(scan.hits_total) || 0;

    renderScanLog(scan.log);
    updateDownloadButton();
  }

  function scanStatusText(scan) {
    if (scan.state === 'error') return `出错：${scan.error || '未知错误'}`;
    if (scan.state === 'stopped') return `已停止 · 命中 ${scan.hits_total || 0}`;
    if (scan.state === 'done') return `扫描结束 · 命中 ${scan.hits_total || 0}`;
    const phaseText = {
      preparing: '准备中',
      discovering: '寻找 AI 作品',
      waiting: '等待新作品',
      downloading: '下载中',
      inspecting: '检查元数据',
      finished: '收尾中',
    }[scan.phase] || '运行中';
    return `运行中 · 第 ${Math.max(1, scan.batch_index || 1)} 批 · ${phaseText}`;
  }

  function renderScanHits(hits) {
    els.scanHits.textContent = '';
    const recent = hits.slice(-20).reverse();
    recent.forEach((hit) => {
      const card = document.createElement('article');
      card.className = 'scan-hit';

      const thumb = document.createElement('a');
      thumb.className = 'scan-hit-thumb';
      thumb.href = `https://www.pixiv.net/artworks/${hit.id}`;
      thumb.target = '_blank';
      thumb.rel = 'noopener noreferrer';
      if (hit.thumb_url) {
        const img = document.createElement('img');
        img.loading = 'lazy';
        img.alt = '';
        img.src = hit.thumb_url;
        thumb.appendChild(img);
      }

      const body = document.createElement('div');
      body.className = 'scan-hit-body';
      const title = document.createElement('a');
      title.className = 'scan-hit-title';
      title.href = `https://www.pixiv.net/artworks/${hit.id}`;
      title.target = '_blank';
      title.rel = 'noopener noreferrer';
      title.textContent = hit.title || `作品 ${hit.id}`;

      const meta = document.createElement('p');
      meta.className = 'scan-hit-meta';
      const author = document.createElement('span');
      author.textContent = hit.author?.name || '未知作者';
      const batch = document.createElement('span');
      batch.textContent = `第 ${hit.batch || '?'} 批`;
      const pages = document.createElement('span');
      pages.textContent = `${Number(hit.page_count) || 1} 页`;
      meta.append(author, batch, pages);

      const keys = document.createElement('p');
      keys.className = 'scan-hit-keys';
      const label = document.createElement('strong');
      label.textContent = '命中字段 ';
      keys.appendChild(label);
      const cleanedKeys = Array.from(new Set((hit.field_keys || []).map((key) => (
        String(key).replace(/^\d+_p\d+\.(?:jpg|jpeg|png|webp|gif):/i, '')
      ))));
      const keyText = cleanedKeys.length
        ? `${cleanedKeys.slice(0, 3).join('、')}${cleanedKeys.length > 3 ? ` 等 ${cleanedKeys.length} 个字段` : ''}`
        : ((hit.markers || []).join('、') || '已检测到元数据');
      keys.appendChild(document.createTextNode(keyText));

      const evidence = document.createElement('p');
      evidence.className = 'scan-hit-evidence';
      evidence.textContent = hit.evidence || '';
      evidence.title = hit.evidence || '';

      const exposure = hit.exposure || {};
      let exposureLine = null;
      if (exposure.summary) {
        exposureLine = document.createElement('p');
        exposureLine.className = 'scan-hit-exposure';
        if (exposure.level) exposureLine.dataset.level = exposure.level;
        exposureLine.textContent = `暴露情况（${exposure.level || '?'}）：${exposure.summary}`;
      }

      const details = document.createElement('details');
      details.className = 'scan-exposure';
      details.dataset.hitId = String(hit.id);
      const expSummary = document.createElement('summary');
      const fieldCount = Number(hit.field_count) || (hit.field_keys || []).length;
      expSummary.textContent = `展开暴露的数据（${fieldCount} 个字段）`;
      const expBody = document.createElement('div');
      expBody.className = 'exposure-body';
      expBody.textContent = '展开后加载…';
      details.append(expSummary, expBody);
      details.addEventListener('toggle', () => {
        if (details.open) {
          state.scan.expanded.add(hit.id);
          loadHitExposure(hit.id, expBody);
        } else {
          state.scan.expanded.delete(hit.id);
        }
      });

      const actions = document.createElement('div');
      actions.className = 'scan-hit-actions';
      const detail = document.createElement('a');
      detail.href = `https://www.pixiv.net/artworks/${hit.id}`;
      detail.target = '_blank';
      detail.rel = 'noopener noreferrer';
      detail.textContent = '详细页';
      const openDir = document.createElement('button');
      openDir.type = 'button';
      openDir.textContent = '打开作品文件夹';
      openDir.addEventListener('click', () => openScanSubdir(hit.dir));
      actions.append(detail, openDir);

      body.append(title, meta);
      if (hit.model) {
        const model = document.createElement('p');
        model.className = 'scan-model';
        model.textContent = `${{ anima: 'Anima', sdxl: 'SDXL 系' }[hit.family] || '其他'} · ${hit.model}`;
        body.append(model);
      }
      if (exposureLine) body.append(exposureLine);
      body.append(keys, evidence, details, actions);
      card.append(thumb, body);
      els.scanHits.appendChild(card);
      if (state.scan.expanded.has(hit.id)) {
        details.open = true;
        loadHitExposure(hit.id, expBody);
      }
    });
    if (hits.length > recent.length) {
      const more = document.createElement('p');
      more.className = 'scan-empty';
      more.textContent = `只显示最近 ${recent.length} 个命中，完整结果在扫描文件夹的 report.json / report.md。`;
      els.scanHits.appendChild(more);
    }
    els.scanHitsEmpty.hidden = hits.length > 0;
  }

  async function loadHitExposure(hitId, container) {
    if (!container) return;
    const cached = state.scan.hitDetails.get(hitId);
    if (cached) {
      renderHitExposure(container, cached);
      return;
    }
    if (container.dataset.loading === '1') return;
    container.dataset.loading = '1';
    container.textContent = '读取中…';
    const scanId = state.scan.snapshot && state.scan.snapshot.id;
    if (!scanId) {
      container.textContent = '扫描会话已结束，无法读取原始字段';
      container.dataset.loading = '0';
      return;
    }
    try {
      const data = await api(`/api/scan/${encodeURIComponent(scanId)}/hit/${hitId}`);
      state.scan.hitDetails.set(hitId, data.hit);
      renderHitExposure(container, data.hit);
    } catch (err) {
      container.textContent = `读取失败：${err.message}`;
    } finally {
      container.dataset.loading = '0';
    }
  }

  function renderHitExposure(container, hit) {
    container.textContent = '';
    const fields = hit.fields || {};
    const entries = Object.entries(fields);
    if (!entries.length) {
      const empty = document.createElement('p');
      empty.className = 'exposure-empty';
      empty.textContent = '这个作品没有可展示的原始字段。';
      container.appendChild(empty);
      return;
    }
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'btn btn-outline btn-sm';
    copy.textContent = '复制全部参数';
    copy.onclick = () => navigator.clipboard.writeText(entries.map(([k, v]) => `${k}\n${v}`).join('\n\n'))
      .then(() => showToast('参数已复制'), () => showToast('复制失败，请手动选择文字', 'error'));
    container.appendChild(copy);
    entries.forEach(([key, value]) => {
      const field = document.createElement('dl');
      field.className = 'exposure-field';
      const term = document.createElement('dt');
      term.textContent = key;
      const desc = document.createElement('dd');
      desc.textContent = String(value);
      field.append(term, desc);
      container.appendChild(field);
    });
  }

  function renderScanLog(log) {
    if (!Array.isArray(log) || !log.length) {
      els.scanLog.textContent = '';
      return;
    }
    els.scanLog.textContent = '';
    log.slice(-40).forEach((entry) => {
      const line = document.createElement('div');
      if (entry.level === 'error') line.className = 'log-error';
      else if (entry.level === 'warn') line.className = 'log-warn';
      const stamp = entry.t ? new Date(entry.t).toLocaleTimeString('zh-CN', { hour12: false }) : '';
      line.textContent = `${stamp}  ${entry.text || ''}`;
      els.scanLog.appendChild(line);
    });
    els.scanLog.scrollTop = els.scanLog.scrollHeight;
  }

  function finishAiScan(scan) {
    clearTimeout(state.scan.timer);
    state.scan.id = null;
    els.aiScanToggle.checked = false;
    els.aiScanStopBtn.hidden = true;
    els.scanBackBtn.hidden = false;
    els.scanBtn.disabled = false;
    updateDownloadButton();
    const tone = scan && scan.state === 'error' ? 'error' : 'ok';
    setScanStatus(scan ? scanStatusText(scan) : '已停止', tone);
    applyWorkspaceView();
    if (scan) {
      const head = scan.state === 'error' ? '扫描出错' : '扫描结束';
      els.scanPanelSummary.textContent = `${head} · ${scan.batch_index || 0} 批 · 下载 ${scan.downloaded_total || 0} 个 · 检查 ${scan.inspected_total || 0} 个 · 命中 ${scan.hits_total || 0} 个`;
      if (scan.state === 'error') {
        showToast(`扫描出错：${scan.error || '未知错误'}`, 'error');
      } else if (Number(scan.hits_total) > 0) {
        showToast(`扫描结束，命中 ${scan.hits_total} 个带残留元数据的作品`);
      } else {
        showToast('扫描结束，没有发现残留元数据');
      }
    }
  }

  async function openScanSubdir(subdir) {
    if (!subdir) {
      showToast('还没有可打开的扫描文件夹', 'error');
      return;
    }
    try {
      await api('/api/open-output', { method: 'POST', body: { subdir } });
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  function openScanRoot() {
    const rel = state.scan.snapshot && state.scan.snapshot.session_rel;
    openScanSubdir(rel);
  }

  async function adoptActiveScan() {
    try {
      const data = await api('/api/scan/active');
      if (!data.scan || data.scan.state !== 'running') return;
      state.scan.id = data.scan_id;
      state.scan.view = true;
      state.scan.lastHits = Number(data.scan.hits_total) || 0;
      els.aiScanToggle.checked = true;
      applyScanSnapshot(data.scan);
      applyWorkspaceView();
      startScanPolling();
      showToast('已恢复正在运行的 AI 元数据扫描');
    } catch {
      /* 旧后端没有该接口时忽略 */
    }
  }

  async function adoptActiveJob() {
    try {
      const data = await api('/api/jobs/active');
      const job = data.job;
      if (!job || job.state !== 'running') return;
      state.jobId = data.job_id || job.session_id || job.id;
      els.dock.dataset.state = 'running';
      els.openOutputBtn.hidden = true;
      els.cancelBtn.hidden = false;
      els.retryFailedBtn.hidden = true;
      els.sparkNote.hidden = true;
      els.logWrap.hidden = false;
      state.sparkPoints = [];
      resetProgress(Number(job.total_works) || 0);
      applyJob(job);
      pollJob();
      showToast('已恢复正在运行的下载任务');
    } catch {
      /* 旧后端没有该接口时忽略 */
    }
  }

  /* ── 速度曲线 ───────────────────────────────────── */

  function drawSpark(points, currentBps = 0) {
    const canvas = els.spark;
    if (!canvas) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const cssW = canvas.clientWidth || 520;
    const cssH = 64;
    if (canvas.width !== Math.round(cssW * dpr) || canvas.height !== Math.round(cssH * dpr)) {
      canvas.width = Math.round(cssW * dpr);
      canvas.height = Math.round(cssH * dpr);
    }
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const styles = getComputedStyle(document.documentElement);
    const accent = styles.getPropertyValue('--accent').trim() || '#b4402a';
    const soft = styles.getPropertyValue('--accent-soft').trim() || '#f0d8d0';
    const line = styles.getPropertyValue('--line').trim() || '#ddd0b9';
    const pad = 2;
    const w = cssW;
    const h = cssH;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    ctx.strokeStyle = line;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pad, h - pad);
    ctx.lineTo(w - pad, h - pad);
    ctx.stroke();

    const series = points.slice(-60);
    const values = series.map((p) => p.bps);
    if (currentBps > 0) values.push(currentBps);
    if (!values.length) {
      ctx.strokeStyle = accent;
      ctx.globalAlpha = 0.5;
      ctx.beginPath();
      ctx.moveTo(pad, h - pad);
      ctx.lineTo(w - pad, h - pad);
      ctx.stroke();
      ctx.globalAlpha = 1;
      return;
    }
    const max = Math.max(1, ...values);
    const stepX = (w - pad * 2) / Math.max(1, values.length - 1);
    const pointsXY = values.map((v, i) => ({
      x: pad + i * stepX,
      y: h - pad - (Math.max(0, v) / max) * (h - pad * 2),
    }));

    ctx.beginPath();
    ctx.moveTo(pointsXY[0].x, h - pad);
    pointsXY.forEach((p) => ctx.lineTo(p.x, p.y));
    ctx.lineTo(pointsXY[pointsXY.length - 1].x, h - pad);
    ctx.closePath();
    ctx.fillStyle = soft;
    ctx.globalAlpha = 0.75;
    ctx.fill();
    ctx.globalAlpha = 1;

    ctx.beginPath();
    pointsXY.forEach((p, i) => {
      if (i === 0) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    });
    ctx.strokeStyle = accent;
    ctx.lineWidth = 1.8;
    ctx.stroke();
  }

  /* ── 打开文件夹 ─────────────────────────────────── */

  async function openOutput() {
    try {
      await api('/api/open-output', { method: 'POST', body: { subdir: '' } });
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  /* ── 初始化 ─────────────────────────────────────── */

  async function init() {
    loadSettings();
    loadBlockedAuthors();
    loadMenuPrefs();
    loadUiAppearance();
    loadSavedInputs();
    loadSavedSearches();
    syncWorksModeFromIds();
    bindTabs();
    bindIdAction();
    bindStopAll();
    bindAppSettings();
    bindMcpSettings();
    setupAppearancePanel();
    bindRailNav();
    bindFilterCollapse();
    bindBrowseViewer();
    bindBrowseWindow();
    bindInputFolder();
    bindSingleExtract();
    bindRawDialog();
    bindResidueDialog();
    if (els.installDepsBtn) els.installDepsBtn.addEventListener('click', installMissingDeps);
    if (els.recheckDepsBtn) els.recheckDepsBtn.addEventListener('click', loadCapabilities);
    bindTagInput();
    bindSelectAll();
    renderIdChips();
    renderAccount();
    drawSpark([], 0);
    els.tagHistoryClear.addEventListener('click', clearSavedTags);
    els.idHistoryClear.addEventListener('click', clearSavedIds);
    els.saveTagsBtn.addEventListener('click', saveInputTags);
    if (els.clearTagsBtn) {
      els.clearTagsBtn.addEventListener('click', () => {
        state.tags = [];
        els.tagInput.value = '';
        renderTags();
        saveSettings();
        showToast('标签已清空');
      });
    }
    els.saveIdsBtn.addEventListener('click', saveInputIds);

    els.tokenInput.addEventListener('input', () => {
      if (!state.connected) {
        els.connectNote.textContent = '密钥仅保存在本机，不会上传到任何第三方。';
        delete els.connectNote.dataset.tone;
      }
    });
    els.toggleToken.addEventListener('click', () => {
      const showing = els.tokenInput.type === 'text';
      els.tokenInput.type = showing ? 'password' : 'text';
      els.toggleToken.setAttribute('aria-label', showing ? '显示密钥' : '隐藏密钥');
      els.toggleToken.title = showing ? '显示密钥' : '隐藏密钥';
    });
    els.connectBtn.addEventListener('click', connect);
    els.extractKeyBtn.addEventListener('click', openExtractDialog);
    els.autoLoginBtn.addEventListener('click', startAutoLogin);
    els.libraryBtn.addEventListener('click', openLibraryDialog);
    els.libraryClose.addEventListener('click', closeLibraryDialog);
    els.libraryDialog.addEventListener('click', (ev) => {
      if (ev.target === els.libraryDialog) closeLibraryDialog();
    });
    els.libSearch.addEventListener('input', () => {
      clearTimeout(state.library.timer);
      state.library.timer = setTimeout(() => loadLibrary(true), 350);
    });
    [els.libSource, els.libType, els.libR18, els.libHit, els.libAuthor, els.libSession, els.libSort].forEach((select) => {
      select.addEventListener('change', () => loadLibrary(true));
    });
    els.libGroup.addEventListener('change', renderLibrary);
    els.libRefresh.addEventListener('click', () => loadLibrary(true, true));
    els.libMore.addEventListener('click', () => loadLibrary(false));
    els.libSelectAll.addEventListener('click', selectAllLibrary);
    els.libDeleteSelected.addEventListener('click', deleteSelectedLibrary);
    els.libViewerClose.addEventListener('click', closeLibraryViewer);
    els.libViewerPrev.addEventListener('click', () => showLibraryPage(state.library.page - 1));
    els.libViewerNext.addEventListener('click', () => showLibraryPage(state.library.page + 1));
    els.libViewerFolder.addEventListener('click', openLibraryFolder);
    els.libViewerPixiv.addEventListener('click', openLibraryPixiv);
    els.libViewerDelete.addEventListener('click', deleteCurrentLibraryItem);
    document.addEventListener('click', (ev) => {
      if (els.libTagBox.open && !els.libTagBox.contains(ev.target)) {
        els.libTagBox.open = false;
      }
    });
    document.addEventListener('keydown', (ev) => {
      if (els.libViewer.hidden) return;
      if (ev.key === 'Escape') {
        ev.preventDefault();
        ev.stopPropagation();
        closeLibraryViewer();
      } else if (ev.key === 'ArrowLeft') {
        ev.preventDefault();
        showLibraryPage(state.library.page - 1);
      } else if (ev.key === 'ArrowRight') {
        ev.preventDefault();
        showLibraryPage(state.library.page + 1);
      }
    });
    els.networkBtn.addEventListener('click', openSettingsDialog);
    els.settingsClose.addEventListener('click', closeSettingsDialog);
    els.settingsDialog.addEventListener('click', (ev) => {
      if (ev.target === els.settingsDialog) closeSettingsDialog();
    });
    els.proxyMode.addEventListener('change', syncProxyInputState);
    els.runSpeedtestBtn.addEventListener('click', runSpeedtest);
    els.saveSettingsBtn.addEventListener('click', saveSettingsFromForm);
    els.historyClose.addEventListener('click', closeHistoryDialog);
    if (els.scanHistoryBtn) els.scanHistoryBtn.addEventListener('click', openHistoryDialog);
    els.historyBackBtn.addEventListener('click', showHistoryList);
    els.historySearch.addEventListener('input', () => {
      clearTimeout(state.history.timer);
      state.history.timer = setTimeout(() => loadHistoryHits(true), 350);
    });
    els.historyLevel.addEventListener('change', () => loadHistoryHits(true));
    els.historyMore.addEventListener('click', () => loadHistoryHits(false));
    els.historyExportCsv.addEventListener('click', () => exportHistory('csv'));
    els.historyExportJson.addEventListener('click', () => exportHistory('json'));
    els.historyOpenFolder.addEventListener('click', openHistoryFolder);
    els.historyDialog.addEventListener('click', (ev) => {
      if (ev.target === els.historyDialog) closeHistoryDialog();
    });
    document.addEventListener('click', (ev) => {
      if (!els.cardMenu.hidden && !els.cardMenu.contains(ev.target)) closeCardMenu();
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && !els.cardMenu.hidden) closeCardMenu();
    });
    window.addEventListener('scroll', closeCardMenu, true);
    els.scanBatchSelect.addEventListener('change', () => {
      const size = Number(els.scanBatchSelect.value);
      if (state.settings) state.settings.scan_batch_size = size;
      // 以前只改内存里的设置，刷新就回到旧值：顺手落盘
      api('/api/settings', { method: 'POST', body: { scan_batch_size: size } }).catch(() => {});
    });
    els.keyDialogClose.addEventListener('click', closeExtractDialog);
    els.extractOpenBtn.addEventListener('click', openPixivLogin);
    els.extractPasteBtn.addEventListener('click', pasteExtractCode);
    els.extractFinishBtn.addEventListener('click', finishExtract);
    els.refreshSourcesBtn.addEventListener('click', refreshTokenSources);
    els.extractCode.addEventListener('keydown', (ev) => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key === 'Enter') {
        ev.preventDefault();
        finishExtract();
      }
    });
    els.keyDialog.addEventListener('click', (ev) => {
      if (ev.target === els.keyDialog) closeExtractDialog();
    });
    els.tokenInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') connect();
    });
    els.scanBtn.addEventListener('click', scan);
    els.relatedStartBtn.addEventListener('click', startRelatedCrawl);
    els.relatedNextBtn.addEventListener('click', nextBatch);
    els.relatedNextTop.addEventListener('click', nextBatch);
    els.relatedBatch.addEventListener('change', saveSettings);
    els.aiScanToggle.addEventListener('change', () => {
      if (els.aiScanToggle.checked) {
        if (state.scan.id || isScanRunning()) return;
        prepareAiScan();
      } else if (state.scan.id) {
        stopAiScan();
      } else {
        setScanStatus('未开启');
      }
    });
    els.aiScanStopBtn.addEventListener('click', () => {
      els.aiScanToggle.checked = false;
      stopAiScan();
    });
    const cancelScanConfirm = () => {
      closeScanConfirm();
      els.aiScanToggle.checked = false;
      setScanStatus('未开启');
    };
    if (els.scanConfirmCancel) els.scanConfirmCancel.addEventListener('click', cancelScanConfirm);
    if (els.scanConfirmClose) els.scanConfirmClose.addEventListener('click', cancelScanConfirm);
    if (els.scanConfirm) {
      els.scanConfirm.addEventListener('cancel', (event) => {
        event.preventDefault();
        cancelScanConfirm();
      });
    }
    if (els.scanConfirmStart) {
      els.scanConfirmStart.addEventListener('click', () => {
        const config = state.scan.pendingConfig
          ? { ...state.scan.pendingConfig, seed_ids: state.scan.pendingIds.slice() }
          : null;
        closeScanConfirm();
        if (config) startAiScan(config);
      });
    }
    els.scanBackBtn.addEventListener('click', () => {
      state.scan.view = false;
      applyWorkspaceView();
    });
    els.openScanFolderBtn.addEventListener('click', openScanRoot);
    els.saveSearchBtn.addEventListener('click', saveCurrentSearch);
    if (els.refreshResultsBtn) els.refreshResultsBtn.addEventListener('click', refreshResults);
    if (els.mainScanBtn) els.mainScanBtn.addEventListener('click', toggleMainScanAuto);
    window.addEventListener('scroll', maybeAutoLoadMore, { passive: true });
    if (els.downloadTopBtn) els.downloadTopBtn.addEventListener('click', startDownload);
    els.cancelBtn.addEventListener('click', cancelJob);
    els.retryFailedBtn.addEventListener('click', retryFailedDownloads);
    if (els.topCancelBtn) els.topCancelBtn.addEventListener('click', cancelJob);
    if (els.topRetryBtn) els.topRetryBtn.addEventListener('click', retryFailedDownloads);
    bindPageMode();
    els.openOutputBtn.addEventListener('click', openOutput);
    els.openOutputTop.addEventListener('click', openOutput);
    els.concurrencyInput.addEventListener('input', () => {
      syncConcurrency();
      saveSettings();
    });
    [els.sortSelect, els.limitSelect, els.pagesSelect, els.skipExisting, els.includeRelated, els.seedTagLimit]
      .forEach((el) => el.addEventListener('change', saveSettings));
    $$('input[name="r18Mode"]').forEach((el) => el.addEventListener('change', saveSettings));
    if (els.excludeR18G) els.excludeR18G.addEventListener('change', saveSettings);
    if (els.onlyAiToggle) {
      els.onlyAiToggle.addEventListener('change', () => setOnlyAi(els.onlyAiToggle.checked));
    }
    els.bookmarkInput.addEventListener('change', saveSettings);
    $$('input[name="workType"]').forEach((el) => el.addEventListener('change', saveSettings));
    els.idInput.addEventListener('input', () => {
      renderIdChips();
      syncWorksModeFromIds();
    });
    window.addEventListener('resize', () => drawSpark(state.sparkPoints, 0));

    try {
      const cfg = await api('/api/config');
      state.apiToken = cfg.api_token || '';
      state.outputDir = cfg.output_dir || '';
      state.hasKeyFile = !!cfg.has_key;
      applySettingsToUi(cfg.settings || null);
      bindBgPanel();
      await useDefaultUiPresetIfPending();
      probeBackground();
      if (cfg.has_key) {
        els.keySource.textContent = '已从密钥文件读取';
        els.keySource.title = cfg.key_file || '';
        els.rememberKey.checked = false;
        // 后端不再把 refresh_token 下发给页面；密钥文件里的内容由后端在连接时自己读取
        if (!els.tokenInput.value) {
          els.tokenInput.placeholder = cfg.user
            ? '已用保存的密钥自动连接，无需填写'
            : '密钥文件已就绪，留空直接点连接即可';
        }
      } else {
        els.keySource.textContent = '未找到密钥文件';
      }
      if (cfg.user) {
        state.connected = true;
        state.user = cfg.user;
        renderAccount();
      }
      state.autoLogin = cfg.auto_login || null;
      if (cfg.auto_login && cfg.auto_login.state === 'running') {
        // 服务端正在用保存的密钥登录，等它一会儿，别让用户还要手点一下
        els.connectNote.textContent = '正在用保存的密钥自动连接…';
        pollAutoLogin(0);
      }
      updateDownloadButton();
      if (state.outputDir) {
        els.openOutputBtn.title = state.outputDir;
        els.openOutputTop.title = state.outputDir;
      }
    } catch (err) {
      els.keySource.textContent = '服务未就绪';
      els.keySource.title = err.message;
      setScanState(err.message, 'error');
    }

    await adoptActiveScan();
    await adoptActiveJob();
  }

  function pollAutoLogin(attempt) {
    clearTimeout(state.autoLoginTimer);
    state.autoLoginTimer = setTimeout(async () => {
      try {
        const cfg = await api('/api/config');
        if (cfg.user) {
          state.connected = true;
          state.user = cfg.user;
          state.apiToken = cfg.api_token || state.apiToken;
          state.autoLogin = cfg.auto_login || null;
          renderAccount();
          updateDownloadButton();
          els.connectNote.textContent = '已用保存的密钥自动连接。';
          delete els.connectNote.dataset.tone;
          showToast(`已自动连接 ${cfg.user.name || cfg.user.account || ''}`.trim());
          return;
        }
        const auto = cfg.auto_login || {};
        if (auto.state === 'running' && attempt < 8) {
          pollAutoLogin(attempt + 1);
          return;
        }
        if (auto.state === 'fail') {
          els.connectNote.textContent = `自动连接失败：${auto.message}。可以手动点「连接账号」重试。`;
          els.connectNote.dataset.tone = 'error';
        }
      } catch (err) {
        if (attempt < 8) pollAutoLogin(attempt + 1);
      }
    }, attempt === 0 ? 600 : 1200);
  }

  document.addEventListener('DOMContentLoaded', init);
})();
