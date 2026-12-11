const FRONTEND_VERSION = '0.2.97';

const state = {
  accountId: '',
  accountType: 'STOCK',
  accountKey: '',
  defaultAccountId: '',
  defaultAccountType: 'STOCK',
  defaultAccountKey: '',
  bridgeId: 'default',
  defaultBridgeId: 'default',
  queryChannel: 'normal',
  currentView: 'overview',
  settingsTab: 'tcp-listener',
  statusTimer: null,
  accountCacheRefreshInFlight: false,
  lastOrderConfirm: '',
  callbackSeq: 0,
  orderSnapshot: new Map(),
  orderSnapshotReady: false,
  orderHighlights: new Map(),
  orderHighlightTimer: null,
  orderCallbackSocket: null,
  orderCallbackKey: '',
  orderCallbackSocketState: 'idle',
  orderCallbackSocketDetail: '',
  orderCallbackHello: null,
  orderCallbackReconnectTimer: null,
  orderCallbackRefreshTimer: null,
  orderCallbackRefreshInFlight: false,
  orderCallbackRefreshPending: false,
  orderCallbackRefreshLastAt: -Infinity,
  orderCallbackRefreshSections: new Set(),
  orderCallbackMeta: new Map(),
  latestOrders: [],
  orderSort: { key: 'time', direction: 'desc' },
  cfquantOrderIds: new Set(),
  cfquantOrderRemarks: new Set(),
  callbackEvents: [],
  callbackEventFilters: null,
  callbackLastEventAt: '',
  callbackLastEventName: '',
  tcpStatus: null,
  bridges: {},
  accountPairs: {},
  accountConfigs: {},
  setup: null,
  pythonEnvironment: null,
  qmtLoginDependencies: null,
  accountRouteMode: null,
  accountRouteFallback: false,
  envBridges: {},
  apiEndpointId: 'quote_subscribe_whole',
  apiKey: '',
  apiSocket: null,
  apiDebugRequestSeq: 0,
  downloadSocket: null,
  downloadJobId: '',
  downloadJobStatus: 'idle',
  downloadEvents: [],
  downloadStartedAt: 0,
  downloadRequestDoneAt: 0,
  downloadProgressTimer: null,
  taskProgressKind: 'download',
  serverAccess: null,
  webAuthToken: '',
  webAuthStatus: null,
  userProfile: null,
  builtinAvatars: [],
  profileSelectedAvatarUrl: '',
  profileUploadLimit: 2 * 1024 * 1024,
  appStarted: false,
  logCleanup: null,
  qmtLogLanguage: null,
  transportMode: 'ctypes',
  bridgeStatus: null,
  pipeHubStatus: null,
  updateStatus: null,
  updateBusy: false,
  qmtUpdateProgress: null,
  qmtUpdateProgressTimer: null,
  updateRestartNotice: null,
  updateConfirmResolver: null,
  updateRestartNoticeTimer: null,
  updateRestartNoticeDeadline: 0,
  versionInfo: null,
  systemInfo: null,
  versionCheckInFlight: false,
  versionCheckPromise: null,
  versionRemoteCheckedAt: 0,
  qmtVersionCheckPromise: null,
  qmtVersionCheckBridgeId: '',
  qmtVersionInfo: null,
  qmtVersionCheckedAt: 0,
  qmtVersionError: '',
  versionUpdateBusy: false,
  projectUpdateStatus: null,
  projectUpdateBusy: false,
  apiOpenGroups: new Set(),
  quoteRows: new Map(),
  quoteLatencyMode: false,
  quoteLatencyWindow: [],
  quoteLatencyBatch: null,
  quoteLatencyPending: null,
  quoteLatencyPaused: false,
  quoteLatencyPage: 1,
  quoteLatencyPageSize: 100,
  quoteLatencyFilter: '',
  quoteLatencySort: 'code',
  quoteSeq: 0,
  quoteEventCount: 0,
  quoteSubscribeId: '',
  quoteSubscriptionRequest: null,
  quoteConnectGeneration: 0,
  quoteSourceText: '',
  quoteConnectionText: '未连接',
  quoteLiveActive: false,
  quoteRenderTimer: null,
  quoteSocketLogCount: 0,
  quoteSocketMessageCount: 0,
  apiDebugBusy: false,
  onboardingStep: 'intro',
  tutorialReaderSession: null,
  onboardingDoneSteps: new Set(),
  statusRefreshInFlight: false,
  callbackRefreshInFlight: false,
  bindingStatusRefreshInFlight: null,
  bindingStatusRetryTimer: null,
  bindingStatusSnapshot: null,
  bindingAccountKey: '',
  bindingAccountIdentity: '',
  bindingAccountRevision: 0,
  bindingAccountRefresh: null,
  bindingVerifyBusyKey: '',
  bindingActionBusyKey: '',
  bindingActionBusyType: '',
  bindingPythonRuntime: null,
  bindingPythonRuntimeContexts: {},
  bindingPythonRuntimeChoice: '',
  bindingPythonRuntimeChoiceManual: false,
  bindingPythonRuntimeChoiceDirty: false,
  bindingPythonRuntimeContext: '',
  bindingPythonRuntimeChecking: false,
  bindingPythonRuntimeError: null,
  bindingPythonRuntimeJobContext: '',
  bindingPythonRuntimeJobRuntime: '',
  bindingPythonRuntimeCheckToken: 0,
  bindingPythonRuntimeCheckTimer: null,
  bindingPythonRuntimeSocket: null,
  bindingPythonRuntimePollTimer: null,
  bindingPythonRuntimeJobId: '',
  bindingPythonRuntimeProgress: null,
  bindingPythonRuntimeDeferred: false,
  bindingNoticeTimer: null,
  tests: [],
  testSourceId: '',
  testSearchText: '',
  testSourceLoaded: false,
  testSourceBusy: false,
  bindingQmtGuideValues: null,
  bindingQmtGuideDeploy: null,
  bindingQmtGuideAutoLogin: null,
  bindingQmtAutoLoginBusy: false,
  bindingQmtGuideContext: '',
  bindingQmtGuideCheckInFlight: false,
  bindingQmtGuideCheckAttempt: 0,
  bindingQmtGuideCheckToken: 0,
  onboardingBindingValues: null,
  onboardingBindingFlowContext: '',
  onboardingBindingFlowReturnTarget: '',
  onboardingBindingFlowActive: false,
  onboardingBridgeCheckInFlight: false,
  onboardingBridgeCheckToken: 0,
  onboardingBridgeCheckAttempt: 0,
  bindingQmtProcessCheckInFlight: false,
  bindingQmtProcessCheckToken: 0,
  bindingQmtProcessResolver: null,
  bindingQmtProcessPromptResults: [],
  bindingQmtProcessAutoCloseTimer: null,
  bindingQmtProcessCountdownTimer: null,
  bindingQmtProcessAutoCloseDeadline: 0,
  bindingQmtProcessStopping: false,
  bindingQmtProcessDeferStop: false,
  bindingQmtProcessStatusOverride: false,
  bindingQmtRestartTargets: [],
  updateQmtRestartTargets: [],
};

const $ = (id) => document.getElementById(id);
const ACCOUNT_PAIR_KEY = 'cfquant.account_bridge_pairs';
const ACCOUNT_SELECTION_KEY = 'cfquant.account_key';
const TUTORIAL_TOPIC_KEY = 'cfquant.tutorial_topic';
const DEPLOY_MODE_TAB_KEY = 'cfquant.deploy_mode_tab';
const ONBOARDING_AUTO_SHOWN_KEY = 'cfquant.onboarding_auto_shown.v3';
const SETTINGS_TAB_KEY = 'cfquant.settings_tab';
const API_OPEN_GROUPS_KEY = 'cfquant.api_open_groups.v2';
const ACCOUNT_CONFIG_CACHE_KEY = 'cfquant.account_config_cache.v1';
const WEB_AUTH_TOKEN_KEY = 'cfquant.web_auth_token';
const TEST_SOURCE_SELECTION_KEY = 'cfquant.test_source';
const WEB_AUTH_SESSION_TOKEN_KEY = 'cfquant.web_auth_session_token';
const WEB_AUTH_REMEMBER_KEY = 'cfquant.web_auth_remember';
const DEFAULT_AVATAR_URL = '/avatars/market-blue.svg';
const DEFAULT_BUILTIN_AVATARS = [
  { id: 'market-blue', name: 'Market Blue', url: '/avatars/market-blue.svg' },
  { id: 'signal-green', name: 'Signal Green', url: '/avatars/signal-green.svg' },
  { id: 'copper-grid', name: 'Copper Grid', url: '/avatars/copper-grid.svg' },
  { id: 'violet-node', name: 'Violet Node', url: '/avatars/violet-node.svg' },
  { id: 'slate-wave', name: 'Slate Wave', url: '/avatars/slate-wave.svg' },
  { id: 'amber-pulse', name: 'Amber Pulse', url: '/avatars/amber-pulse.svg' },
  { id: 'teal-orbit', name: 'Teal Orbit', url: '/avatars/teal-orbit.svg' },
  { id: 'rose-circuit', name: 'Rose Circuit', url: '/avatars/rose-circuit.svg' },
];
const CREDIT_ORDER_ACTIONS = [
  { value: 'credit_buy', label: '担保品买入', side: 'buy' },
  { value: 'credit_sell', label: '担保品卖出', side: 'sell' },
  { value: 'credit_fin_buy', label: '融资买入', side: 'buy' },
  { value: 'credit_slo_sell', label: '融券卖出', side: 'sell' },
  { value: 'credit_buy_secu_repay', label: '买券还券', side: 'buy' },
  { value: 'credit_direct_secu_repay', label: '直接还券', side: 'buy' },
  { value: 'credit_sell_secu_repay', label: '卖券还款', side: 'sell' },
  { value: 'credit_direct_cash_repay', label: '直接还款', side: 'sell' },
  { value: 'credit_fin_buy_special', label: '专项融资买入', side: 'buy' },
  { value: 'credit_slo_sell_special', label: '专项融券卖出', side: 'sell' },
  { value: 'credit_buy_secu_repay_special', label: '专项买券还券', side: 'buy' },
  { value: 'credit_direct_secu_repay_special', label: '专项直接还券', side: 'buy' },
  { value: 'credit_sell_secu_repay_special', label: '专项卖券还款', side: 'sell' },
  { value: 'credit_direct_cash_repay_special', label: '专项直接还款', side: 'sell' },
];
const CREDIT_ORDER_ACTION_MAP = new Map(CREDIT_ORDER_ACTIONS.map((item) => [item.value, item]));
const FIX_PRICE = 11;
const ACCOUNT_TYPE_OPTIONS = [
  { value: 'STOCK', label: '普通证券账户' },
  { value: 'CREDIT', label: '信用账户' },
  { value: 'FUTURE', label: '期货账户' },
  { value: 'FUTURE_OPTION', label: '期货期权账户' },
  { value: 'STOCK_OPTION', label: '股票期权账户' },
  { value: 'HUGANGTONG', label: '沪港通账户' },
  { value: 'SHENGANGTONG', label: '深港通账户' },
];
const ACCOUNT_TYPE_LABELS = {
  STOCK: '普通',
  CREDIT: '信用',
  FUTURE: '期货',
  FUTURE_OPTION: '期货期权',
  STOCK_OPTION: '股票期权',
  HUGANGTONG: '沪港通',
  SHENGANGTONG: '深港通',
};
const PRICE_TYPE_OPTIONS = [
  { value: '11', label: 'FIX_PRICE 11' },
  { value: '5', label: 'LATEST_PRICE 5' },
  { value: '12', label: 'PRTP_MARKET 12' },
  { value: '18', label: 'MARKET_BEST 18' },
  { value: '19', label: 'MARKET_CANCEL 19' },
  { value: '20', label: 'MARKET_CANCEL_ALL 20' },
  { value: '21', label: 'MARKET_CANCEL_1 21' },
  { value: '22', label: 'MARKET_CANCEL_5 22' },
  { value: '23', label: 'MARKET_CONVERT_1 23' },
  { value: '24', label: 'MARKET_CONVERT_5 24' },
  { value: '42', label: 'MARKET_SH_CONVERT_5_CANCEL 42' },
  { value: '43', label: 'MARKET_SH_CONVERT_5_LIMIT 43' },
  { value: '44', label: 'MARKET_PEER_PRICE_FIRST 44' },
  { value: '45', label: 'MARKET_MINE_PRICE_FIRST 45' },
  { value: '46', label: 'MARKET_SZ_INSTBUSI_RESTCANCEL 46' },
  { value: '47', label: 'MARKET_SZ_CONVERT_5_CANCEL 47' },
  { value: '48', label: 'MARKET_SZ_FULL_OR_CANCEL 48' },
];
const FUTURE_ORDER_ACTIONS = [
  { value: 'future_open_long', label: '期货开多', side: 'buy', order_type: 0 },
  { value: 'future_close_long_history', label: '期货平昨多', side: 'sell', order_type: 1 },
  { value: 'future_close_long_today', label: '期货平今多', side: 'sell', order_type: 2 },
  { value: 'future_open_short', label: '期货开空', side: 'sell', order_type: 3 },
  { value: 'future_close_short_history', label: '期货平昨空', side: 'buy', order_type: 4 },
  { value: 'future_close_short_today', label: '期货平今空', side: 'buy', order_type: 5 },
  { value: 'future_close_long_today_first', label: '期货平多今优先', side: 'sell', order_type: 6 },
  { value: 'future_close_long_history_first', label: '期货平多昨优先', side: 'sell', order_type: 7 },
  { value: 'future_close_short_today_first', label: '期货平空今优先', side: 'buy', order_type: 8 },
  { value: 'future_close_short_history_first', label: '期货平空昨优先', side: 'buy', order_type: 9 },
  { value: 'future_close_long_today_history_then_open_short', label: '平多今昨后开空', side: 'sell', order_type: 10 },
  { value: 'future_close_long_history_today_then_open_short', label: '平多昨今后开空', side: 'sell', order_type: 11 },
  { value: 'future_close_short_today_history_then_open_long', label: '平空今昨后开多', side: 'buy', order_type: 12 },
  { value: 'future_close_short_history_today_then_open_long', label: '平空昨今后开多', side: 'buy', order_type: 13 },
  { value: 'future_open', label: '期货开仓', side: '', order_type: 14 },
  { value: 'future_close', label: '期货平仓', side: '', order_type: 15 },
  { value: 'future_arbitrage_open', label: '期货套利开仓', side: '', order_type: 16 },
  { value: 'future_arbitrage_close_history_first', label: '套利平仓昨优先', side: '', order_type: 17 },
  { value: 'future_arbitrage_close_today_first', label: '套利平仓今优先', side: '', order_type: 18 },
  { value: 'future_renew_long_close_history_first', label: '多头换月平昨优先', side: 'sell', order_type: 19 },
  { value: 'future_renew_long_close_today_first', label: '多头换月平今优先', side: 'sell', order_type: 20 },
  { value: 'future_renew_short_close_history_first', label: '空头换月平昨优先', side: 'buy', order_type: 21 },
  { value: 'future_renew_short_close_today_first', label: '空头换月平今优先', side: 'buy', order_type: 22 },
];
const FUTURE_OPTION_ORDER_ACTIONS = [
  ...FUTURE_ORDER_ACTIONS,
  { value: 'future_option_exercise', label: '期货期权行权', side: '', order_type: 100 },
];
const STOCK_OPTION_ORDER_ACTIONS = [
  { value: 'stock_option_buy_open', label: '股票期权买入开仓', side: 'buy', order_type: 48, qmt_order_type: 50 },
  { value: 'stock_option_sell_close', label: '股票期权卖出平仓', side: 'sell', order_type: 49, qmt_order_type: 51 },
  { value: 'stock_option_sell_open', label: '股票期权卖出开仓', side: 'sell', order_type: 50, qmt_order_type: 52 },
  { value: 'stock_option_buy_close', label: '股票期权买入平仓', side: 'buy', order_type: 51, qmt_order_type: 53 },
  { value: 'stock_option_covered_open', label: '股票期权备兑开仓', side: 'sell', order_type: 52, qmt_order_type: 54 },
  { value: 'stock_option_covered_close', label: '股票期权备兑平仓', side: 'buy', order_type: 53, qmt_order_type: 55 },
  { value: 'stock_option_call_exercise', label: '股票期权认购行权', side: '', order_type: 54, qmt_order_type: 56 },
  { value: 'stock_option_put_exercise', label: '股票期权认沽行权', side: '', order_type: 55, qmt_order_type: 57 },
  { value: 'stock_option_secu_lock', label: '股票期权证券锁定', side: '', order_type: 56, qmt_order_type: 58 },
  { value: 'stock_option_secu_unlock', label: '股票期权证券解锁', side: '', order_type: 57, qmt_order_type: 59 },
];
const DERIVATIVE_ORDER_ACTIONS_BY_ACCOUNT_TYPE = {
  FUTURE: FUTURE_ORDER_ACTIONS,
  FUTURE_OPTION: FUTURE_OPTION_ORDER_ACTIONS,
  STOCK_OPTION: STOCK_OPTION_ORDER_ACTIONS,
};
const DERIVATIVE_ACCOUNT_TYPES = new Set(Object.keys(DERIVATIVE_ORDER_ACTIONS_BY_ACCOUNT_TYPE));
const DERIVATIVE_ORDER_ACTION_MAPS = Object.fromEntries(
  Object.entries(DERIVATIVE_ORDER_ACTIONS_BY_ACCOUNT_TYPE).map(([accountType, actions]) => [
    accountType,
    new Map(actions.map((item) => [item.value, item])),
  ])
);
const DEFAULT_UPDATE_REPO_URL = 'https://github.com/95ge/cfquant.git';
const DEFAULT_OFFICIAL_SITE_URL = 'https://cfquant.org';
const API_DEBUG_TIMEOUT_MS = 18000;
const API_DEBUG_QMT_TIMEOUT_SECONDS = 12;
const HELP_TOOLTIP_LAYER_ID = 'helpTooltipLayer';
let mermaidRendererReady = false;
let forceCloseVersionPopover = () => {};
let activeHelpTooltipButton = null;
let pinnedHelpTooltipButton = null;

const DEFAULT_BINDING_MODE = 'lite';

function normalizeTransportMode(mode) {
  const value = String(mode || 'ctypes').trim().toLowerCase();
  if (value === 'lite_advanced') return value;
  if (['lite', 'extreme', 'extreme_lite', 'lite_extreme', 'lite_extreme_pipe', 'extreme_pipe', 'cfquant_lite', 'ultimate'].includes(value)) return 'lite';
  if (['socket', 'tcp', 'normal', 'default'].includes(value)) return 'socket';
  return 'ctypes';
}

function isCtypesTransportMode(mode) {
  return normalizeTransportMode(mode) !== 'socket';
}

function isAdvancedTransportMode(mode) {
  return ['socket', 'lite_advanced'].includes(normalizeTransportMode(mode));
}

function transportModeLabel(mode, short = false) {
  const value = normalizeTransportMode(mode);
  if (value === 'lite_advanced') return short ? '高级' : '高级模式';
  if (value === 'lite') return short ? '极致' : '极致模式';
  if (value === 'socket') return short ? '高级' : '高级模式';
  return short ? '通用' : '通用模式';
}

function transportModeDetailLabel(mode) {
  const value = normalizeTransportMode(mode);
  if (value === 'lite_advanced') return 'ctypes 行情回调 / 独立交易双端';
  if (value === 'lite') return '纯 ctypes 自包含版';
  if (value === 'socket') return 'TCP 普通/极速双桥';
  return 'ctypes 通用版';
}

function transportModeRequestScope(mode) {
  const value = normalizeTransportMode(mode);
  if (value === 'lite_advanced') return 'ctypes 行情回调端 + 交易端';
  if (value === 'lite') return '纯 ctypes 单文件双通道';
  if (value === 'socket') return '普通桥 + 交易桥';
  return '单文件双通道';
}

const QMT_MARKET_LABELS = { SH: '上海', SZ: '深圳' };
const QMT_LOGIN_REMINDER = '项目会先结束对应目录的旧进程，确认退出后重新启动 QMT。勾选“自动输入账号和密码”时，使用绑定中保存的信息登录；取消勾选后由 QMT 自行登录，项目不填写账号密码或点击登录。计划重启仅在 A 股交易日执行，默认北京时间 09:00。请先完成 QMT 内的 Python 库下载。';

function qmtDeploymentTargets(values = {}) {
  const marketRouting = values.marketRoutingEnabled !== undefined
    ? !!values.marketRoutingEnabled : !!values.market_routing_enabled;
  if (marketRouting) {
    const routes = normalizeMarketRoutes({
      ...values, market_bridges: values.marketBridges || values.market_bridges || {},
    });
    return ['SH', 'SZ'].map((market) => ({
      role: `${QMT_MARKET_LABELS[market]}策略`, qmt_dir: qmtDeploymentPath(routes[market].qmt_dir || values.qmtDir || values.qmt_dir || ''),
    }));
  }
  if (isAdvancedTransportMode(values.mode)) {
    return [
      { role: '普通端 QMT', qmt_dir: qmtDeploymentPath(values.qmt_dir || '') },
      { role: '极速交易端 QMT', qmt_dir: qmtDeploymentPath(values.qmt_trade_dir || '') },
    ];
  }
  return [{ role: `${transportModeLabel(values.mode)} QMT`, qmt_dir: qmtDeploymentPath(values.qmt_dir || '') }];
}

function qmtDeploymentPath(path) {
  return qmtCoreDirPath(path);
}

function normalizeQmtDeploymentTargets(values = {}) {
  const next = { ...(values || {}) };
  if (next.qmt_dir) next.qmt_dir = qmtDeploymentPath(next.qmt_dir);
  if (next.qmt_trade_dir) next.qmt_trade_dir = qmtDeploymentPath(next.qmt_trade_dir);
  if (next.qmtTradeDir) next.qmtTradeDir = qmtDeploymentPath(next.qmtTradeDir);
  const routes = next.marketBridges || next.market_bridges;
  if (routes && typeof routes === 'object') {
    const normalizedRoutes = {};
    ['SH', 'SZ'].forEach((market) => {
      const row = routes[market] || routes[market.toLowerCase()] || {};
      normalizedRoutes[market] = {
        ...row,
        qmt_dir: row.qmt_dir ? qmtDeploymentPath(row.qmt_dir) : '',
      };
    });
    if (next.marketBridges) next.marketBridges = normalizedRoutes;
    if (next.market_bridges) next.market_bridges = normalizedRoutes;
  }
  return next;
}

function defaultQmtAutoLoginSettings(value = undefined) {
  return value === undefined || value === null
    ? { enabled: true, auto_fill_credentials: true, auto_update: true, restart_times: ['09:00'] }
    : normalizeQmtAutoLoginSettings(value);
}

function strategyDeployTargetDetail(target = {}) {
  target = target && typeof target === 'object' ? target : {};
  const strategies = Array.isArray(target.strategies)
    ? target.strategies.filter(Boolean)
    : (target.strategies ? [target.strategies] : []);
  const name = strategies.join(' / ') || target.root || target.role || 'QMT';
  const reasons = [target.error, target.detail, target.reason, target.message]
    .map((value) => String(value || '').trim())
    .filter(Boolean);
  const stateMessages = {
    waiting_exit: 'QMT 仍在运行，部署文件暂未写入；请完全退出对应 QMT，保持 cfquant 运行，等待绑定列表显示模型配置完成，系统会自动重试',
    waiting_import: '策略包已放入 QMT 导入队列；请启动并登录 QMT，在模型交易中确认导入',
    waiting_import_save: '策略已导入但模型配置尚未保存；请退出 QMT，等待配置完成后再启动',
    waiting_start: '策略配置已写入；请启动并登录 QMT，等待托管策略上线',
    waiting_manual_start: '策略已导入；请在 QMT 的模型交易中手动运行托管策略',
    waiting_account: '等待 QMT 登录生成账号绑定键；首次登录后请正常退出 QMT，再重新启动以完成策略部署。仍无法识别时，请检查 QMT 登录状态并联系技术支持。',
  };
  let reason = stateMessages[target.state] || reasons.find((value) => !['error', '策略部署失败'].includes(value))
    || reasons[0] || target.state || '';
  if (target.state === 'error' && (!reason || reason === 'error' || reason === '策略部署失败')) {
    reason = '策略部署失败，后端未返回具体原因，请查看 QMT 目录、权限和日志';
  }
  if (!reason) reason = '等待部署状态';
  const root = target.root && !String(name).includes(String(target.root)) ? `，目录：${target.root}` : '';
  return `${name}：${reason}${root}`;
}

function strategyDeployTopLevelDetail(deploy = {}) {
  const error = String(deploy.error || '').trim();
  const message = String(deploy.message || '').trim();
  return (message && message !== '策略部署失败' ? message : error || message);
}

function strategyDeployErrorDetail(deploy = {}) {
  if (!deploy || typeof deploy !== 'object') return '';
  const details = [];
  const topLevel = strategyDeployTopLevelDetail(deploy);
  if (topLevel) details.push(topLevel);
  (deploy.targets || []).forEach((target) => {
    if (!target) return;
    if (target.error || target.state === 'error') details.push(strategyDeployTargetDetail(target));
  });
  return details.filter(Boolean).join('；');
}

function qmtStartupInstruction(values = {}) {
  const deploy = values.qmt_strategy_deploy || {};
  const targets = Array.isArray(deploy.targets) ? deploy.targets : [];
  const strategy = values.qmt_strategy || {};
  const autoLogin = values.qmt_auto_login || {};
  if (values.enabled === false) return '账号绑定已停用；需要使用时，请启用绑定并保存。';
  if (autoLogin.strategy_bootstrap_phase === 'error') {
    return autoLogin.strategy_bootstrap_error || autoLogin.message || 'QMT 首次初始化未完成，请查看绑定状态中的处理建议。';
  }
  if (['waiting_login', 'closing', 'configuring', 'restarting'].includes(autoLogin.strategy_bootstrap_phase)) {
    return autoLogin.strategy_deploy_message || autoLogin.message || '正在自动完成 QMT 首次初始化，请保持 cfquant 运行。';
  }
  const needsAction = (target) => ['waiting_exit', 'waiting_import', 'waiting_import_save', 'waiting_start', 'waiting_manual_start', 'waiting_account'].includes(target.state)
    && !(target.state === 'waiting_start' && qmtAutoLoginGuideEnabled(autoLogin));
  const actionableWaiting = targets.some(needsAction);
  if (actionableWaiting) {
    const detail = targets
      .filter(needsAction)
      .map((target) => strategyDeployTargetDetail(target))
      .join('；');
    return detail || '部署正在等待 QMT 完成下一步操作，请查看绑定状态中的处理建议。';
  }
  if (deploy.error || targets.some((target) => target.error || target.state === 'error')) {
    const detail = strategyDeployErrorDetail(deploy);
    return `策略部署失败${detail ? `：${detail}` : ''}。请根据下方错误检查 QMT 目录、权限和账号配置，然后返回上一步重新保存绑定。`;
  }
  if (strategy.enabled === false) {
    return '自动导入并管理 QMT 策略未启用。请返回账号配置，勾选后保存以完成自动部署。';
  }
  if (targets.some((target) => target.state === 'waiting_account')) {
    return strategyDeployTargetDetail(targets.find((target) => target.state === 'waiting_account'));
  }
  let message;
  if (targets.some((target) => ['waiting_exit', 'waiting_import_save'].includes(target.state))) {
    message = '请正常退出对应 QMT，保持 cfquant 运行，等待绑定列表显示模型配置完成后，再启动并登录 QMT。';
  } else if (autoLogin.error) {
    message = `QMT 自动启动失败，请手动启动并登录 QMT。原因：${autoLogin.error}`;
  } else if (targets.length && targets.every((target) => target.state === 'running')) {
    message = '托管策略已在线，可以查看账号状态或测试接口。';
  } else if (qmtAutoLoginGuideEnabled(autoLogin)) {
    message = normalizeQmtAutoLoginSettings(autoLogin).auto_fill_credentials
      ? '已勾选自动启动 QMT，项目将自动完成登录；可在下方查看结果。'
      : '已勾选自动启动 QMT，由 QMT 自行登录；项目不填写账号密码或点击登录。若仅记住密码，请手动点击登录。';
  } else {
    message = '请重启对应 QMT 并登录，使绑定配置生效。';
  }
  if (qmtAutoLoginGuideEnabled(autoLogin) && qmtDeploymentTargets(values).some(
    (target) => !qmtDirsAreSame(target.qmt_dir, values.qmt_dir)
  )) {
    message += ' 自动启动仅作用于绑定的主 QMT 目录，其他目录的 QMT 请分别启动并登录。';
  }
  if (strategy.autorun === false || targets.some((target) => target.state === 'waiting_manual_start')) {
    message += ' 未勾选“QMT 启动后自动运行”时，请在登录后到“模型交易”运行已导入的托管策略。';
  }
  return message;
}

function helpTooltipLayer() {
  let layer = $(HELP_TOOLTIP_LAYER_ID);
  if (!layer) {
    layer = document.createElement('div');
    layer.id = HELP_TOOLTIP_LAYER_ID;
    layer.className = 'help-tooltip-layer';
    layer.setAttribute('role', 'tooltip');
    layer.setAttribute('aria-hidden', 'true');
    document.body.appendChild(layer);
  }
  return layer;
}

function positionHelpTooltip(button = activeHelpTooltipButton) {
  if (!button || !button.isConnected) {
    closeHelpTooltips();
    return;
  }
  const layer = helpTooltipLayer();
  if (!layer.classList.contains('is-visible')) return;
  const rect = button.getBoundingClientRect();
  const margin = 16;
  const gap = 8;
  const viewportWidth = window.innerWidth || document.documentElement.clientWidth || 0;
  const viewportHeight = window.innerHeight || document.documentElement.clientHeight || 0;
  const layerRect = layer.getBoundingClientRect();
  const maxLeft = Math.max(margin, viewportWidth - layerRect.width - margin);
  const left = Math.min(Math.max(margin, rect.right - layerRect.width), maxLeft);
  const belowTop = rect.bottom + gap;
  const aboveTop = rect.top - layerRect.height - gap;
  const canFitBelow = belowTop + layerRect.height <= viewportHeight - margin;
  const canFitAbove = aboveTop >= margin;
  const placement = canFitBelow || !canFitAbove ? 'bottom' : 'top';
  const preferredTop = placement === 'bottom' ? belowTop : aboveTop;
  const maxTop = Math.max(margin, viewportHeight - layerRect.height - margin);
  const top = Math.min(Math.max(margin, preferredTop), maxTop);
  layer.dataset.placement = placement;
  layer.style.left = `${Math.round(left)}px`;
  layer.style.top = `${Math.round(top)}px`;
}

function showHelpTooltip(button, options = {}) {
  if (!button || !button.dataset.helpText) return;
  const layer = helpTooltipLayer();
  activeHelpTooltipButton = button;
  layer.textContent = button.dataset.helpText;
  layer.classList.add('is-visible');
  layer.setAttribute('aria-hidden', 'false');
  button.setAttribute('aria-describedby', HELP_TOOLTIP_LAYER_ID);
  if (options.pinned) {
    pinnedHelpTooltipButton = button;
    button.classList.add('is-open');
    button.setAttribute('aria-expanded', 'true');
  }
  positionHelpTooltip(button);
}

function hideHelpTooltip(button = null) {
  if (pinnedHelpTooltipButton && pinnedHelpTooltipButton === activeHelpTooltipButton) return;
  if (button && activeHelpTooltipButton && activeHelpTooltipButton !== button) return;
  const layer = $(HELP_TOOLTIP_LAYER_ID);
  if (layer) {
    layer.classList.remove('is-visible');
    layer.setAttribute('aria-hidden', 'true');
  }
  activeHelpTooltipButton = null;
}

function closeHelpTooltips(except = null) {
  document.querySelectorAll('.help-tooltip-trigger.is-open').forEach((button) => {
    if (button === except) return;
    button.classList.remove('is-open');
    button.setAttribute('aria-expanded', 'false');
  });
  if (except) {
    pinnedHelpTooltipButton = except.classList.contains('is-open') ? except : null;
    if (pinnedHelpTooltipButton) showHelpTooltip(pinnedHelpTooltipButton, { pinned: true });
    return;
  }
  pinnedHelpTooltipButton = null;
  const layer = $(HELP_TOOLTIP_LAYER_ID);
  if (layer) {
    layer.classList.remove('is-visible');
    layer.setAttribute('aria-hidden', 'true');
  }
  activeHelpTooltipButton = null;
}

function wireHelpTooltips() {
  document.querySelectorAll('.help-tooltip-trigger').forEach((button) => {
    if (button.dataset.helpBound === '1') return;
    button.dataset.helpBound = '1';
    button.addEventListener('mouseenter', () => {
      if (!pinnedHelpTooltipButton) showHelpTooltip(button);
    });
    button.addEventListener('mouseleave', () => {
      if (pinnedHelpTooltipButton !== button) hideHelpTooltip(button);
    });
    button.addEventListener('focus', () => {
      if (!pinnedHelpTooltipButton) showHelpTooltip(button);
    });
    button.addEventListener('blur', () => {
      if (pinnedHelpTooltipButton !== button) hideHelpTooltip(button);
    });
    button.addEventListener('click', (event) => {
      event.preventDefault();
      event.stopPropagation();
      const isOpen = button.classList.contains('is-open');
      closeHelpTooltips();
      if (!isOpen) showHelpTooltip(button, { pinned: true });
    });
  });
  if (document.body.dataset.helpTooltipsWired === '1') return;
  document.body.dataset.helpTooltipsWired = '1';
  document.addEventListener('click', (event) => {
    if (!(event.target instanceof Element) || !event.target.closest('.help-tooltip-trigger')) {
      closeHelpTooltips();
    }
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeHelpTooltips();
  });
  window.addEventListener('resize', () => positionHelpTooltip());
  window.addEventListener('scroll', () => positionHelpTooltip(), true);
}

async function copyTextWithFallback(text) {
  const value = String(text || '');
  if (navigator.clipboard && navigator.clipboard.writeText) {
    try {
      await navigator.clipboard.writeText(value);
      return;
    } catch (_error) {
      // Fallback below handles browsers that block clipboard access for this page.
    }
  }
  const textarea = document.createElement('textarea');
  textarea.value = value;
  textarea.setAttribute('readonly', '');
  textarea.style.position = 'fixed';
  textarea.style.left = '-9999px';
  textarea.style.top = '0';
  document.body.appendChild(textarea);
  textarea.focus();
  textarea.select();
  const ok = document.execCommand('copy');
  document.body.removeChild(textarea);
  if (!ok) throw new Error('浏览器拒绝复制');
}

function escapeRegExp(value) {
  return String(value || '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function pythonStringLiteral(value) {
  return JSON.stringify(String(value == null ? '' : value));
}

function commandValue(value) {
  return `"${String(value == null ? '' : value).replace(/"/g, '\\"')}"`;
}

function testSourceKind(item = {}) {
  const name = String(item.name || '');
  const category = String(item.category || '');
  if (/^(1|2|3|21)_/.test(name) || category.includes('行情')) return 'quote';
  if (/^(4|5|6|7|8|18)_/.test(name) || category.includes('交易') || category.includes('联调')) return 'trade';
  return 'generic';
}

function testSourceKindLabel(kind) {
  if (kind === 'quote') return '行情测试';
  if (kind === 'trade') return '交易测试';
  return '通用测试';
}

function testSourceHasOption(source, option) {
  const pattern = new RegExp(`["']${escapeRegExp(option)}["']`);
  return pattern.test(String(source || ''));
}

function activeDataProviderEntry() {
  const entries = accountConfigEntries();
  const setupKey = String(state.setup && state.setup.data_provider_account_key || '').trim();
  if (setupKey) {
    const exact = entries.find((item) => item.accountKey === setupKey && item.enabled);
    if (exact) return exact;
  }
  const selected = selectedAccountInfo();
  if (selected && selected.config && selected.config.data_provider && accountConfigEnabled(selected.config)) {
    return {
      accountKey: selected.accountKey,
      accountId: selected.accountId,
      accountType: selected.accountType,
      bridgeId: selected.bridgeId,
      displayName: String(selected.config.display_name || selected.config.account_name || '').trim(),
      enabled: true,
      config: selected.config,
    };
  }
  return entries.find((item) => item.enabled && item.config && item.config.data_provider) || null;
}

function testRuntimeHostInfo() {
  const tcp = state.tcpStatus || {};
  const pageHost = String(window.location && window.location.hostname || '').trim();
  const localHosts = new Set(['', '127.0.0.1', 'localhost', '::1', '[::1]', '0.0.0.0']);
  let host = String(tcp.host || '').trim();
  if (!host || (pageHost && !localHosts.has(pageHost) && localHosts.has(host))) {
    host = pageHost || host || '127.0.0.1';
  }
  const port = Number(tcp.port || 2049);
  return {
    host: host || '127.0.0.1',
    port: Number.isFinite(port) && port > 0 ? port : 2049,
  };
}

function defaultTestStockCodeForSource(item = {}) {
  const name = String(item.name || '');
  if (name.startsWith('5_') || name.startsWith('7_')) return '000001.SZ';
  return '000001.SZ';
}

function accountEntryLabel(entry) {
  if (!entry) return '';
  const name = String(entry.displayName || (entry.config && (entry.config.display_name || entry.config.account_name)) || '').trim();
  const id = String(entry.accountId || '').trim();
  return name && id ? `${name}（${id}）` : (name || id || '');
}

function marketRouteText(config = {}) {
  if (!isMarketRoutingEnabled(config)) return '';
  const routes = normalizeMarketRoutes(config);
  return ['SH', 'SZ'].map((market) => {
    const route = routes[market] || {};
    const queryAccount = route.position_account_key || route.position_account_id || route.query_account_id || '';
    return `${market}:${route.bridge_id || '自动'}${queryAccount ? `/查询Key ${queryAccount}` : ''}`;
  }).join('；');
}

function testRuntimeConfigForSource(item = {}) {
  const kind = testSourceKind(item);
  const selected = selectedAccountInfo();
  const provider = activeDataProviderEntry();
  const runtimeEntry = kind === 'quote' && provider ? provider : selected;
  const runtimeConfig = runtimeEntry && runtimeEntry.config ? runtimeEntry.config : {};
  const tradeConfig = selected && selected.config ? selected.config : {};
  const hostInfo = testRuntimeHostInfo();
  return {
    kind,
    transport: 'auto',
    bridgeId: String(runtimeEntry && runtimeEntry.bridgeId || state.bridgeId || state.defaultBridgeId || 'default').trim() || 'default',
    accountId: String(selected && selected.accountId || state.defaultAccountId || '').trim(),
    accountType: normalizeAccountType(selected && selected.accountType || state.defaultAccountType || 'STOCK'),
    accountKey: String(selected && selected.accountKey || '').trim(),
    runtimeAccountId: String(runtimeEntry && runtimeEntry.accountId || '').trim(),
    runtimeAccountType: normalizeAccountType(runtimeEntry && runtimeEntry.accountType || 'STOCK'),
    runtimeAccountLabel: accountEntryLabel(runtimeEntry),
    dataProviderAccountId: provider ? String(provider.accountId || '').trim() : '',
    dataProviderAccountType: provider ? normalizeAccountType(provider.accountType || 'STOCK') : '',
    dataProviderBridgeId: provider ? String(provider.bridgeId || '').trim() : '',
    dataProviderLabel: accountEntryLabel(provider),
    dataProviderEnabled: !!provider,
    mode: normalizeTransportMode(runtimeConfig.mode || tradeConfig.mode || state.transportMode || 'ctypes'),
    stockCode: defaultTestStockCodeForSource(item),
    markets: 'SH,SZ,BJ',
    host: hostInfo.host,
    port: hostInfo.port,
    tradeMarketRoutes: marketRouteText(tradeConfig),
  };
}

function replacePythonConstant(source, name, literal) {
  const pattern = new RegExp(`^(\\s*${escapeRegExp(name)}\\s*=\\s*)(?:["'][^"']*["']|-?\\d+(?:\\.\\d+)?|None|True|False)`, 'm');
  return source.replace(pattern, `$1${literal}`);
}

function replacePythonArgDefault(source, option, literal) {
  const lines = String(source || '').split(/\r?\n/);
  const optionDouble = `"${option}"`;
  const optionSingle = `'${option}'`;
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    if (!line.includes(optionDouble) && !line.includes(optionSingle)) continue;
    for (let next = index; next < Math.min(lines.length, index + 18); next += 1) {
      if (next > index && /^\s*parser\.add_argument\s*\(/.test(lines[next])) break;
      if (/\bdefault\s*=/.test(lines[next])) {
        lines[next] = lines[next].replace(
          /(\bdefault\s*=\s*)(default_account_id\(\)|DEFAULT_[A-Z0-9_]+|None|True|False|["'][^"']*["']|-?\d+(?:\.\d+)?)/,
          `$1${literal}`,
        );
        break;
      }
      if (/\)\s*$/.test(lines[next])) break;
    }
  }
  return lines.join('\n');
}

function replacePythonRequiredArgWithDefault(source, option, literal) {
  const lines = String(source || '').split(/\r?\n/);
  const optionDouble = `"${option}"`;
  const optionSingle = `'${option}'`;
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    if (!line.includes(optionDouble) && !line.includes(optionSingle)) continue;
    for (let next = index; next < Math.min(lines.length, index + 18); next += 1) {
      if (next > index && /^\s*parser\.add_argument\s*\(/.test(lines[next])) break;
      if (/\brequired\s*=\s*True/.test(lines[next])) {
        lines[next] = lines[next].replace(/\brequired\s*=\s*True/, `default=${literal}`);
        break;
      }
      if (/\bdefault\s*=/.test(lines[next]) || /\)\s*$/.test(lines[next])) break;
    }
  }
  return lines.join('\n');
}

function splitPythonPreamble(source) {
  const lines = String(source || '').split(/\r?\n/);
  const preamble = [];
  let index = 0;
  if (lines[index] && lines[index].startsWith('#!')) {
    preamble.push(lines[index]);
    index += 1;
  }
  if (lines[index] && /coding[:=]\s*[-\w.]+/.test(lines[index])) {
    preamble.push(lines[index]);
    index += 1;
  }
  return {
    preamble,
    body: lines.slice(index).join('\n'),
  };
}

function testHelperSource() {
  const helper = (state.tests || []).find((item) => item && item.name === '_helpers.py');
  return String(helper && helper.source || '');
}

function stripPythonPreamble(source) {
  return splitPythonPreamble(source).body.replace(/^\s+/, '').replace(/\s+$/, '');
}

function removeHelperImport(source) {
  return String(source || '')
    .replace(/^\s*from\s+_helpers\s+import\s+\([\s\S]*?^\s*\)\s*\r?\n?/m, '')
    .replace(/^\s*from\s+_helpers\s+import\s+.*\r?\n?/m, '');
}

function inlineHelperImportForStandalone(source) {
  const text = String(source || '');
  if (!/^\s*from\s+_helpers\s+import\b/m.test(text)) {
    return { source: text, inlined: false };
  }
  const helper = testHelperSource();
  if (!helper) return { source: text, inlined: false };
  const { preamble, body } = splitPythonPreamble(text);
  const helperBody = stripPythonPreamble(helper);
  const originalBody = removeHelperImport(body).replace(/^\s+/, '');
  return {
    source: [
      ...preamble,
      '',
      '# ===== 网页复制版：内联 _helpers.py，避免单文件运行时找不到辅助模块 =====',
      helperBody,
      '',
      '# ===== 原测试脚本开始 =====',
      originalBody,
    ].join('\n'),
    inlined: true,
  };
}

function addConfiguredSourceHeader(source, runtime) {
  const lines = String(source || '').split(/\r?\n/);
  let insertAt = 0;
  if (lines[insertAt] && lines[insertAt].startsWith('#!')) insertAt += 1;
  if (lines[insertAt] && /coding[:=]\s*[-\w.]+/.test(lines[insertAt])) insertAt += 1;
  const header = [
    '# 页面显示源码已根据当前 Web 配置自动替换；cfquant/tests 原文件未修改。',
    `# 当前测试类型: ${testSourceKindLabel(runtime.kind)}`,
    `# 运行桥接: ${runtime.bridgeId}; transport=${runtime.transport}`,
    `# 当前交易账号: ${runtime.accountId || '未选择'} / ${runtime.accountType}`,
    `# 当前行情源: ${runtime.dataProviderLabel || '未单独配置，使用当前账号或默认路由'}${runtime.dataProviderBridgeId ? ` / ${runtime.dataProviderBridgeId}` : ''}`,
    runtime.tradeMarketRoutes ? `# 同账号独立市场路由: ${runtime.tradeMarketRoutes}` : '',
  ].filter(Boolean);
  lines.splice(insertAt, 0, ...header, '');
  return lines.join('\n');
}

function configurePythonTestSource(source, item, runtime) {
  const inlineResult = inlineHelperImportForStandalone(source);
  let text = inlineResult.source;
  const bridgeLiteral = pythonStringLiteral(runtime.bridgeId || 'default');
  const transportLiteral = pythonStringLiteral(runtime.transport || 'auto');
  const name = String(item.name || '');
  const shouldReplaceStockCode = !name.startsWith('1_') && (runtime.kind === 'quote' || name.startsWith('5_') || name.startsWith('7_'));
  text = replacePythonArgDefault(text, '--transport', transportLiteral);
  text = replacePythonArgDefault(text, '--bridge-id', bridgeLiteral);
  text = replacePythonArgDefault(text, '--markets', pythonStringLiteral(runtime.markets));
  if (shouldReplaceStockCode) {
    text = replacePythonArgDefault(text, '--stock-code', pythonStringLiteral(runtime.stockCode));
  }
  if (testSourceHasOption(text, '--host') && runtime.host) {
    text = replacePythonArgDefault(text, '--host', pythonStringLiteral(runtime.host));
  }
  if (testSourceHasOption(text, '--port') && runtime.port) {
    text = replacePythonArgDefault(text, '--port', String(runtime.port));
  }
  if (runtime.accountId) {
    const accountLiteral = pythonStringLiteral(runtime.accountId);
    text = replacePythonArgDefault(text, '--account-id', accountLiteral);
    text = replacePythonRequiredArgWithDefault(text, '--account-id', accountLiteral);
    text = replacePythonConstant(text, 'ACCOUNT_ID', accountLiteral);
    text = replacePythonConstant(text, 'DEFAULT_ACCOUNT_ID', accountLiteral);
  }
  if (runtime.accountType) {
    const accountTypeLiteral = pythonStringLiteral(runtime.accountType);
    text = replacePythonArgDefault(text, '--account-type', accountTypeLiteral);
    text = replacePythonConstant(text, 'ACCOUNT_TYPE', accountTypeLiteral);
  }
  text = replacePythonConstant(text, 'BRIDGE_ID', bridgeLiteral);
  text = replacePythonConstant(text, 'TRANSPORT', transportLiteral);
  text = replacePythonConstant(text, 'DEFAULT_TRANSPORT', transportLiteral);
  if (shouldReplaceStockCode) {
    text = replacePythonConstant(text, 'STOCK_CODE', pythonStringLiteral(runtime.stockCode));
    text = replacePythonConstant(text, 'DEFAULT_STOCK_CODE', pythonStringLiteral(runtime.stockCode));
  }
  if (name.startsWith('18_')) {
    text = replacePythonRequiredArgWithDefault(text, '--output-dir', pythonStringLiteral('.\\private_docs\\高级模式复测'));
    text = text.replace(/\bbridge_id\s*=\s*["']default["']/g, `bridge_id=${bridgeLiteral}`);
  }
  text = addConfiguredSourceHeader(text, runtime);
  if (inlineResult.inlined) {
    text = text.replace(
      '# 页面显示源码已根据当前 Web 配置自动替换；cfquant/tests 原文件未修改。',
      '# 页面显示源码已根据当前 Web 配置自动替换，并已内联 _helpers.py；cfquant/tests 原文件未修改。',
    );
  }
  return text;
}

function configureMarkdownTestSource(source, runtime) {
  let text = String(source || '');
  if (runtime.accountId) {
    text = text
      .replace(/你的模拟账号/g, runtime.accountId)
      .replace(/你的资金账号/g, runtime.accountId)
      .replace(/你的信用资金账号/g, runtime.accountId);
  }
  text = text.replace(/--bridge-id\s+default/g, `--bridge-id ${runtime.bridgeId || 'default'}`);
  text = text.replace(/--stock-code\s+000001\.SZ/g, `--stock-code ${runtime.stockCode || '000001.SZ'}`);
  const header = [
    '> 页面显示内容已根据当前 Web 配置补齐示例参数，源文件未修改。',
    `> 当前交易账号：${runtime.accountId || '未选择'} / ${runtime.accountType}；运行桥接：${runtime.bridgeId || 'default'}；行情源：${runtime.dataProviderLabel || '未单独配置'}`,
    '',
  ].join('\n');
  return `${header}${text}`;
}

function configuredTestSource(item, runtime) {
  const source = String(item && item.source || '');
  if (!source) return '';
  const name = String(item.name || '');
  if (name.endsWith('.py')) return configurePythonTestSource(source, item, runtime);
  if (name.endsWith('.md')) return configureMarkdownTestSource(source, runtime);
  return source;
}

function testCommandArgs(args) {
  const output = [];
  args.forEach((arg) => {
    if (!arg) return;
    if (Array.isArray(arg)) {
      const [name, value] = arg;
      if (!name || value === undefined || value === null || value === '') return;
      output.push(name, commandValue(value));
      return;
    }
    output.push(String(arg));
  });
  return output.join(' ');
}

function configuredTestCommand(item, runtime) {
  if (!item || !item.command || item.dangerous) return '';
  const source = String(item.source || '');
  const name = String(item.name || '');
  if (!name.endsWith('.py')) return item.command || '';
  if (item.command.includes('-m pytest')) return item.command;
  const args = [];
  if (testSourceHasOption(source, '--transport') || /add_runtime_args\s*\(/.test(source)) {
    args.push(['--transport', runtime.transport || 'auto']);
    args.push(['--bridge-id', runtime.bridgeId || 'default']);
    args.push(['--timeout', '15']);
  }
  if (testSourceHasOption(source, '--host') && runtime.host) args.push(['--host', runtime.host]);
  if (testSourceHasOption(source, '--port') && runtime.port) args.push(['--port', String(runtime.port)]);
  if (testSourceHasOption(source, '--account-id') && runtime.accountId) args.push(['--account-id', runtime.accountId]);
  if (testSourceHasOption(source, '--account-type') && runtime.accountType) args.push(['--account-type', runtime.accountType]);
  if (testSourceHasOption(source, '--markets')) args.push(['--markets', runtime.markets || 'SH,SZ,BJ']);
  if (testSourceHasOption(source, '--stock-code') && runtime.kind === 'quote' && !name.startsWith('1_')) args.push(['--stock-code', runtime.stockCode || '000001.SZ']);
  if (testSourceHasOption(source, '--period') && name.startsWith('21_')) args.push(['--period', 'tick']);
  if (testSourceHasOption(source, '--seconds') && (name.startsWith('1_') || name.startsWith('21_'))) args.push(['--seconds', '10']);
  if (testSourceHasOption(source, '--output-dir') && name.startsWith('18_')) args.push(['--output-dir', '.\\private_docs\\高级模式复测']);
  if (testSourceHasOption(source, '--skip-order') && name.startsWith('18_')) args.push('--skip-order');
  const suffix = testCommandArgs(args);
  return `python -X utf8 "cfquant/tests/${name}"${suffix ? ` ${suffix}` : ''}`;
}

function selectedTestSourceViewModel(selected) {
  if (!selected) return { source: '', command: '', runtime: testRuntimeConfigForSource({}) };
  const runtime = testRuntimeConfigForSource(selected);
  const source = configuredTestSource(selected, runtime);
  const command = configuredTestCommand(selected, runtime);
  return {
    source,
    command,
    runtime,
    helperInlined: source.includes('内联 _helpers.py'),
    sourceAdjusted: source !== String(selected.source || ''),
    commandAdjusted: command !== String(selected.command || ''),
  };
}

function renderTestConfigSummary(model, selected) {
  const runtime = model && model.runtime ? model.runtime : testRuntimeConfigForSource(selected || {});
  const accountText = runtime.accountId
    ? `${runtime.accountId} / ${accountTypeLabel(runtime.accountType)}`
    : '未选择账号';
  const providerText = runtime.dataProviderLabel
    ? `${runtime.dataProviderLabel} / ${runtime.dataProviderBridgeId || 'default'}`
    : '未单独配置，使用当前账号或 Web 默认路由';
  const chips = [
    `<span class="configured">显示源码已套用当前配置</span>`,
    `<span>${esc(testSourceKindLabel(runtime.kind))}</span>`,
    `<code>account_id=${esc(accountText)}</code>`,
    `<code>bridge_id=${esc(runtime.bridgeId || 'default')}</code>`,
    `<code>transport=${esc(runtime.transport || 'auto')}</code>`,
    `<span>行情源：${esc(providerText)}</span>`,
  ];
  if (runtime.host && testSourceHasOption(selected && selected.source || '', '--host')) {
    chips.push(`<code>TCP=${esc(runtime.host)}:${esc(runtime.port)}</code>`);
  }
  if (runtime.tradeMarketRoutes) {
    chips.push(`<span>独立市场：${esc(runtime.tradeMarketRoutes)}</span>`);
  }
  return chips.join('');
}

function formatTestSourceSize(value) {
  const size = Number(value || 0);
  if (!Number.isFinite(size) || size <= 0) return '--';
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1024 / 1024).toFixed(2)} MB`;
}

function selectedTestSource() {
  if (!state.tests.length) return null;
  const selected = state.tests.find((item) => item.name === state.testSourceId);
  return selected || state.tests[0] || null;
}

function filteredTestSources() {
  const keyword = String(state.testSearchText || '').trim().toLowerCase();
  if (!keyword) return state.tests.slice();
  return state.tests.filter((item) => {
    const text = [
      item.title,
      item.name,
      item.category,
      item.description,
      item.command,
    ].map((value) => String(value || '').toLowerCase()).join('\n');
    return text.includes(keyword);
  });
}

function setTestSourceSummary(text) {
  const node = $('testSourceSummary');
  if (node) node.textContent = text;
}

function renderTestSourceList() {
  const list = $('testSourceList');
  if (!list) return;
  if (state.testSourceBusy && !state.tests.length) {
    list.innerHTML = '<div class="test-source-empty">正在读取测试脚本...</div>';
    return;
  }
  if (!state.tests.length) {
    list.innerHTML = '<div class="test-source-empty">暂未找到测试脚本。</div>';
    return;
  }
  const items = filteredTestSources();
  if (items.length && !items.some((item) => item.name === state.testSourceId)) {
    state.testSourceId = items[0].name;
  }
  if (!items.length) {
    list.innerHTML = '<div class="test-source-empty">没有匹配的测试脚本。</div>';
    return;
  }
  list.innerHTML = items.map((item) => {
    const active = item.name === state.testSourceId;
    const commandBadge = item.command ? '可复制命令' : '只读源码';
    const danger = item.dangerous ? '<em>真实委托</em>' : '';
    return `<button class="test-source-item${active ? ' active' : ''}${item.dangerous ? ' dangerous' : ''}" type="button" data-test-name="${esc(item.name)}">
      <span>${esc(item.category || '测试脚本')}${danger}</span>
      <strong>${esc(item.title || item.name)}</strong>
      <small>${esc(item.name)}</small>
      <b>${esc(commandBadge)}</b>
    </button>`;
  }).join('');
}

function renderSelectedTestSource() {
  const selected = selectedTestSource();
  const title = $('testSourceTitle');
  const desc = $('testSourceDesc');
  const configSummary = $('testConfigSummary');
  const meta = $('testSourceMeta');
  const code = $('testSourceCode');
  const copyCodeButton = $('copyTestSourceBtn');
  const copyCommandButton = $('copyTestCommandBtn');
  if (!selected) {
    if (title) title.textContent = state.testSourceBusy ? '正在读取测试脚本' : '暂无测试脚本';
    if (desc) desc.textContent = state.testSourceBusy ? '请稍候。' : 'cfquant/tests 目录下未找到可展示的 .py 或 .md 文件。';
    if (configSummary) configSummary.innerHTML = '';
    if (meta) meta.innerHTML = '';
    if (code) code.innerHTML = `<code>${state.testSourceBusy ? '正在读取测试脚本...' : '暂无内容'}</code>`;
    if (copyCodeButton) copyCodeButton.disabled = true;
    if (copyCommandButton) copyCommandButton.disabled = true;
    return;
  }
  const model = selectedTestSourceViewModel(selected);
  if (title) title.textContent = selected.title || selected.name;
  if (desc) desc.textContent = selected.description || '';
  const parts = [
    `<span>${esc(selected.category || '测试脚本')}</span>`,
    `<code>${esc(selected.name)}</code>`,
    `<span>${Number(selected.line_count || 0).toLocaleString('zh-CN')} 行</span>`,
    `<span>${esc(formatTestSourceSize(selected.size))}</span>`,
  ];
  if (selected.updated_at_text) parts.push(`<span>更新 ${esc(selected.updated_at_text)}</span>`);
  if (model.sourceAdjusted) parts.push('<span class="configured">源码已按当前配置替换</span>');
  if (model.helperInlined) parts.push('<span class="configured">已内联 _helpers.py</span>');
  if (model.command) parts.push(`<code>${esc(model.command)}</code>`);
  if (selected.command && !model.command && selected.dangerous) parts.push('<span class="danger">真实委托脚本不提供一键运行命令</span>');
  if (selected.warning) parts.push(`<span class="danger">${esc(selected.warning)}</span>`);
  if (configSummary) configSummary.innerHTML = renderTestConfigSummary(model, selected);
  if (meta) meta.innerHTML = parts.join('');
  if (code) code.innerHTML = `<code>${esc(model.source || '')}</code>`;
  if (copyCodeButton) copyCodeButton.disabled = !model.source;
  if (copyCommandButton) copyCommandButton.disabled = !model.command;
}

function renderTestsView() {
  renderTestSourceList();
  renderSelectedTestSource();
  if (!state.testSourceLoaded && !state.testSourceBusy) {
    loadTestSources().catch((error) => {
      setTestSourceSummary(`测试脚本读取失败：${error.message}`);
    });
  }
}

function refreshTestsIfVisible() {
  if (state.currentView === 'tests') renderSelectedTestSource();
}

async function loadTestSources(options = {}) {
  if (state.testSourceBusy) return;
  state.testSourceBusy = true;
  setTestSourceSummary('正在读取 cfquant/tests...');
  renderTestSourceList();
  renderSelectedTestSource();
  try {
    const data = await api('/api/tests/source');
    const tests = Array.isArray(data.tests) ? data.tests : [];
    state.tests = tests;
    state.testSourceLoaded = true;
    const saved = localStorage.getItem(TEST_SOURCE_SELECTION_KEY) || '';
    if (options.force || !state.testSourceId || !tests.some((item) => item.name === state.testSourceId)) {
      state.testSourceId = tests.some((item) => item.name === saved)
        ? saved
        : ((tests[0] && tests[0].name) || '');
    }
    setTestSourceSummary(`已读取 ${tests.length} 个测试文件`);
  } catch (error) {
    state.testSourceLoaded = false;
    setTestSourceSummary(`测试脚本读取失败：${error.message}`);
    const list = $('testSourceList');
    const code = $('testSourceCode');
    if (list) list.innerHTML = `<div class="test-source-empty error">读取失败：${esc(error.message)}</div>`;
    if (code) code.innerHTML = `<code>读取失败：${esc(error.message)}</code>`;
    throw error;
  } finally {
    state.testSourceBusy = false;
    renderTestSourceList();
    renderSelectedTestSource();
  }
}

function selectTestSource(name) {
  if (!state.tests.some((item) => item.name === name)) return;
  state.testSourceId = name;
  localStorage.setItem(TEST_SOURCE_SELECTION_KEY, name);
  renderTestSourceList();
  renderSelectedTestSource();
}

async function copySelectedTestSource() {
  const selected = selectedTestSource();
  if (!selected || !selected.source) return;
  const model = selectedTestSourceViewModel(selected);
  if (!model.source) return;
  try {
    await copyTextWithFallback(model.source);
    setTestSourceSummary(`${selected.title || selected.name} 已复制套用配置后的代码`);
  } catch (error) {
    setTestSourceSummary(`复制失败：${error.message}`);
  }
}

async function copySelectedTestCommand() {
  const selected = selectedTestSource();
  if (!selected) return;
  const model = selectedTestSourceViewModel(selected);
  if (!model.command) return;
  try {
    await copyTextWithFallback(model.command);
    setTestSourceSummary(`${selected.title || selected.name} 已复制套用配置后的运行命令`);
  } catch (error) {
    setTestSourceSummary(`复制失败：${error.message}`);
  }
}

function wireTestsView() {
  const refreshButton = $('refreshTestsBtn');
  if (refreshButton) {
    refreshButton.addEventListener('click', () => {
      loadTestSources({ force: true }).catch((error) => log('测试脚本读取失败', { error: error.message }));
    });
  }
  const searchInput = $('testSearchInput');
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      state.testSearchText = searchInput.value || '';
      renderTestSourceList();
      renderSelectedTestSource();
    });
  }
  const list = $('testSourceList');
  if (list) {
    list.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-test-name]');
      if (!button) return;
      selectTestSource(button.dataset.testName || '');
    });
  }
  const copyCodeButton = $('copyTestSourceBtn');
  if (copyCodeButton) copyCodeButton.addEventListener('click', copySelectedTestSource);
  const copyCommandButton = $('copyTestCommandBtn');
  if (copyCommandButton) copyCommandButton.addEventListener('click', copySelectedTestCommand);
}

function bindingQmtDeployRoleLabel(item = {}) {
  const market = String(item.market || '').toUpperCase();
  if (market === 'SH') return '\u4e0a\u6d77 QMT \u6838\u5fc3\u5305';
  if (market === 'SZ') return '\u6df1\u5733 QMT \u6838\u5fc3\u5305';
  if (item.qmt_role === 'trade') return '\u6781\u901f\u4ea4\u6613\u7aef QMT \u6838\u5fc3\u5305';
  return '\u666e\u901a\u7aef QMT \u6838\u5fc3\u5305';
}

function bindingQmtDeployStatusHtml(deploy) {
  const results = deploy && Array.isArray(deploy.results) ? deploy.results : [];
  const summary = deploy && deploy.summary ? deploy.summary : null;
  if (!results.length) {
    return '<div class="binding-qmt-status-row is-warn"><strong>QMT 核心包</strong><span>未返回自动部署结果，请核对 QMT 目录后重新保存绑定。</span></div>';
  }
  const rows = results.map((item) => {
    const status = item.error ? 'error' : (item.updated ? 'success' : (item.warning ? 'warn' : 'info'));
    const label = item.error
      ? '\u540c\u6b65\u5931\u8d25'
      : (item.updated ? '\u5df2\u540c\u6b65' : (item.skipped ? '\u65e0\u9700\u540c\u6b65' : '\u5df2\u5904\u7406'));
    const detail = item.error || item.warning || item.message || label;
    const target = item.python_dir || item.configured_dir || item.qmt_dir || '';
    return `<div class="binding-qmt-status-row is-${status}">
      <strong>${esc(bindingQmtDeployRoleLabel(item))}</strong>
      <span><b>${esc(label)}</b>${target ? ` <code>${esc(target)}</code>` : ''}${detail && detail !== label ? ` <small>${esc(detail)}</small>` : ''}</span>
    </div>`;
  }).join('');
  const summaryRow = summary && summary.message
    ? `<div class="binding-qmt-status-summary">${esc(summary.message)}</div>`
    : '';
  return `${summaryRow}${rows}`;
}

function normalizeQmtRestartTimes(value) {
  const items = Array.isArray(value)
    ? value
    : (typeof value === 'string' ? value.split(/[,;\s]+/) : (value == null ? [] : [value]));
  const result = [];
  const seen = new Set();
  items.forEach((item) => {
    const text = String(item || '').trim();
    if (!text) return;
    const match = text.match(/^([01]?\d|2[0-3]):([0-5]\d)$/);
    if (!match) return;
    const normalized = `${String(Number(match[1])).padStart(2, '0')}:${match[2]}`;
    if (seen.has(normalized)) return;
    seen.add(normalized);
    result.push(normalized);
  });
  return result;
}

function normalizeQmtAutoLoginSettings(value = {}) {
  if (!value || typeof value !== 'object') {
    return { enabled: !!value, auto_fill_credentials: true, auto_update: false, login_environment: 'live', restart_times: value ? ['09:00'] : [] };
  }
  const result = {
    enabled: configBool(value.enabled, true),
    auto_fill_credentials: configBool(value.auto_fill_credentials, true),
    restart_times: normalizeQmtRestartTimes(value.restart_times ?? value.restartTimes ?? value.restart_time ?? value.restartTime ?? ['09:00']),
    login_account: String(value.login_account || ''),
    password_saved: !!value.password_saved,
    login_environment: value.login_environment ?? 'live',
  };
  if (Object.prototype.hasOwnProperty.call(value, 'auto_update')) result.auto_update = configBool(value.auto_update, false);
  return result;
}

function qmtAutoLoginGuideEnabled(autoLogin) {
  return !!autoLogin && !!normalizeQmtAutoLoginSettings(autoLogin).enabled;
}

function qmtDependencyStatusHtml(report, prefix = '') {
  if (!report) return '';
  const failures = (report.checks || []).filter(item => !item.ok);
  const commands = report.repair_commands || [];
  const enabled = prefix && $(`${prefix}QmtAutoLogin`)?.checked;
  return `<p role="status"><strong>${esc(report.message || '自动登录组件检测未完成')}</strong></p>
    <details><summary>检测详情与修复方法</summary>
      <p>当前 Web 服务 Python：<code>${esc(report.python_executable || '')}</code></p>
      <p>${esc([report.environment, report.python_version, report.packages?.pywin32 && `pywin32 ${report.packages.pywin32}`, report.packages?.frida && `Frida ${report.packages.frida}`].filter(Boolean).join(' · '))}</p>
      ${report.pywin32_runtime?.loaded_dll ? `<p>pywintypes DLL：<code>${esc(report.pywin32_runtime.loaded_dll)}</code></p>` : ''}
      ${failures.map(item => `<p><code>${esc(item.name)}</code>：${esc(item.error || '')}</p>`).join('')}
      ${report.error ? `<p>${esc(report.error)}</p>` : ''}
      ${commands.length ? `<p>${esc(report.repair_note || '')}</p><pre>${esc(commands.join('\n'))}</pre>
        <button type="button" data-qmt-dependency-action="copy">复制修复命令</button>` : ''}
    </details>
    <div class="qmt-dependency-actions">
      <button type="button" data-qmt-dependency-action="refresh">重新检测</button>
      ${enabled ? `<button type="button" data-qmt-dependency-action="manual" data-prefix="${esc(prefix)}">改为手动登录</button>` : ''}
      <span data-qmt-dependency-feedback role="status"></span>
    </div>`;
}

function renderQmtDependencyStatus(report = state.qmtLoginDependencies) {
  state.qmtLoginDependencies = report || null;
  for (const prefix of ['setup', 'onboarding', 'binding', 'settings']) {
    const panel = $(`${prefix}QmtDependencies`);
    if (!panel) continue;
    const visible = !!report && report.supported && (prefix === 'settings' || (report.ok === false && qmtAutoFillCredentials(prefix)));
    panel.classList.toggle('hidden', !visible);
    panel.innerHTML = visible ? qmtDependencyStatusHtml(report, prefix === 'settings' ? '' : prefix) : '';
  }
}

async function handleQmtDependencyAction(event) {
  const button = event.target.closest('[data-qmt-dependency-action]');
  if (!button) return;
  const panel = button.closest('.qmt-dependency-status');
  const feedback = panel?.querySelector('[data-qmt-dependency-feedback]');
  const action = button.dataset.qmtDependencyAction;
  if (action === 'manual') {
    const prefix = button.dataset.prefix;
    const checkbox = $(`${prefix}QmtAutoLogin`);
    if (checkbox) {
      checkbox.checked = false;
      resetQmtLoginPassword(prefix);
      checkbox.dispatchEvent(new Event('change', { bubbles: true }));
      const updated = panel.querySelector('[data-qmt-dependency-feedback]');
      if (updated) updated.textContent = '已选择手动登录，保存配置后生效。';
    }
    return;
  }
  button.disabled = true;
  try {
    if (action === 'copy') {
      await copyTextWithFallback((state.qmtLoginDependencies?.repair_commands || []).join('\n'));
      if (feedback) feedback.textContent = '已复制，请在运行 CFQuant 的电脑上执行。';
    } else if (action === 'refresh') {
      if (feedback) feedback.textContent = '正在检测…';
      renderQmtDependencyStatus(await api('/api/qmt-auto-login/dependencies?refresh=1'));
    }
  } catch (error) {
    if (feedback) feedback.textContent = `操作失败：${error.message}`;
  } finally {
    button.disabled = false;
  }
}

function bindingQmtAutoLoginStatusHtml(autoLogin) {
  if (!qmtAutoLoginGuideEnabled(autoLogin)) return '';
  const rows = [];
  const restartTimes = normalizeQmtRestartTimes(autoLogin.restart_times || autoLogin.restartTimes || []);
  const processPids = Array.isArray(autoLogin.processes)
    ? autoLogin.processes.map((item) => item && item.pid).filter(Boolean)
    : [];
  const pidValues = [
    autoLogin.pid,
    autoLogin.launch_pid,
    autoLogin.restart_pid,
    ...(autoLogin.launch && autoLogin.launch.pid ? [autoLogin.launch.pid] : []),
    ...(autoLogin.restart && autoLogin.restart.pid ? [autoLogin.restart.pid] : []),
    ...processPids,
  ].map((value) => Number(value || 0)).filter((value, index, list) => value > 0 && list.indexOf(value) === index);
  const manualLogin = autoLogin.login_state === 'manual_login_required';
  const initializing = ['waiting_login', 'closing', 'configuring', 'restarting'].includes(autoLogin.strategy_bootstrap_phase);
  const status = autoLogin.error || autoLogin.strategy_bootstrap_phase === 'error' ? 'error' : (manualLogin || initializing ? 'warn' : (pidValues.length ? 'success' : 'warn'));
  const bootstrapLabels = { waiting_login: '首次登录中', closing: '正在保存账号配置', configuring: '正在配置策略账户', restarting: '正在重新登录', error: '首次初始化未完成' };
  const label = bootstrapLabels[autoLogin.strategy_bootstrap_phase] || (autoLogin.login_succeeded ? '已登录' : manualLogin ? '等待手动登录' : autoLogin.login_state === 'logging_in' ? '正在登录' : autoLogin.error
    ? (autoLogin.dependency_error ? '组件不可用' : (autoLogin.login_state ? '登录失败' : '自动启动失败'))
    : (autoLogin.login_state === 'client_login' ? '由 QMT 自行登录' : (autoLogin.restarted ? '已重启' : (autoLogin.started ? '已启动' : (pidValues.length ? '已运行' : '已启用')))));
  rows.push(`<div class="binding-qmt-status-row is-${status}">
    <strong>运行状态</strong>
    <span><b>${esc(label)}</b>${autoLogin.message ? ` <small>${esc(autoLogin.message)}</small>` : ''}</span>
  </div>`);
  const binDir = autoLogin.bin_dir || autoLogin.qmt_dir || '';
  if (binDir) {
    rows.push(`<div class="binding-qmt-status-row is-info">
      <strong>绑定目录</strong><span><code>${esc(binDir)}</code></span>
    </div>`);
  }
  if (pidValues.length) {
    rows.push(`<div class="binding-qmt-status-row is-info">
      <strong>PID</strong><span>${esc(pidValues.join(' / '))}</span>
    </div>`);
  }
  rows.push(`<div class="binding-qmt-status-row is-info">
    <strong>交易日重启</strong><span>${esc(restartTimes.length ? `${restartTimes.join(' / ')}（北京时间）` : '未设置')}</span>
  </div>`);
  return rows.join('');
}

function renderBindingQmtAutoLoginStatus(autoLogin = state.bindingQmtGuideAutoLogin) {
  const panel = $('bindingQmtAutoLoginPanel');
  const status = $('bindingQmtAutoLoginStatus');
  const enabled = qmtAutoLoginGuideEnabled(autoLogin);
  if (panel) panel.classList.toggle('hidden', !enabled);
  if (status) status.innerHTML = enabled ? bindingQmtAutoLoginStatusHtml(autoLogin) : '';
}

function bindingQmtLoginCheckHtml(data = null, error = null) {
  const values = state.bindingQmtGuideValues || {};
  const readiness = onboardingBridgeReadiness(data || state.bridgeStatus, values);
  const rows = [];
  rows.push(`<div class="binding-qmt-status-row is-info"><strong>检测次数</strong><span>${esc(state.bindingQmtGuideCheckAttempt ? `第 ${state.bindingQmtGuideCheckAttempt} 次` : '尚未检测')}</span></div>`);
  readiness.requirements.forEach((item) => {
    const status = error ? 'error' : (item.online ? 'success' : 'warn');
    const text = error ? `检测失败：${error.message}` : `${item.detail}：${item.online ? '在线' : '等待上线'}`;
    rows.push(`<div class="binding-qmt-status-row is-${status}"><strong>${esc(item.label)}</strong><span>${esc(text)}</span></div>`);
  });
  return rows.join('');
}

function renderBindingQmtLoginCheck(data = null, error = null) {
  const panel = $('bindingQmtLoginCheckPanel');
  const status = $('bindingQmtLoginCheckStatus');
  if (!panel || !status) return;
  const shouldShow = !!data || !!error || state.bindingQmtGuideCheckInFlight || state.bindingQmtGuideCheckAttempt > 0;
  panel.classList.toggle('hidden', !shouldShow);
  if (shouldShow) status.innerHTML = bindingQmtLoginCheckHtml(data, error);
}

function setBindingQmtGuideCheckBusy(busy) {
  state.bindingQmtGuideCheckInFlight = !!busy;
  const button = $('checkBindingQmtConnectionBtn');
  if (button) {
    button.disabled = !!busy;
    button.textContent = busy ? '正在检测...' : '检测 QMT 登录';
  }
}

function finishBindingQmtGuide() {
  closeBindingQmtGuide();
}

function closeBindingQmtGuide() {
  const overlay = $('bindingQmtGuideOverlay');
  if (!overlay) return;
  closeHelpTooltips();
  state.bindingQmtGuideContext = '';
  state.bindingQmtGuideCheckToken += 1;
  setBindingQmtGuideCheckBusy(false);
  overlay.classList.add('hidden');
  overlay.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('binding-dialog-open');
}

async function checkBindingQmtConnection() {
  const values = state.bindingQmtGuideValues;
  if (!values || !values.account_id) {
    renderBindingQmtLoginCheck(null, new Error('缺少账号信息，请返回上一步重新保存绑定'));
    return;
  }
  if (state.bindingQmtGuideCheckInFlight) return;
  const checkToken = ++state.bindingQmtGuideCheckToken;
  state.bindingQmtGuideCheckAttempt += 1;
  setBindingQmtGuideCheckBusy(true);
  renderBindingQmtLoginCheck(null, null);
  try {
    const params = new URLSearchParams();
    params.set('account_id', values.account_id);
    params.set('account_type', values.account_type || 'STOCK');
    if (values.account_key) params.set('account_key', values.account_key);
    params.set('bridge_id', values.bridge_id || bridgeIdForAccount(values.account_id, values.account_type) || selectedBridge());
    const data = await api(`/api/status?${params.toString()}`);
    if (checkToken !== state.bindingQmtGuideCheckToken
        || state.bindingQmtGuideValues !== values) return;
    state.bridgeStatus = data;
    renderBindingQmtLoginCheck(data, null);
    const readiness = onboardingBridgeReadiness(data, values);
    const instruction = $('bindingQmtGuideInstruction');
    if (readiness.ready) {
      if (instruction) instruction.textContent = 'QMT 登录和通道检测成功，托管策略已在线，可以查看账号状态或测试接口。';
      setBindingNotice('QMT 登录和通道检测成功。', 'success');
    } else if (instruction) {
      instruction.textContent = `仍有 QMT 通道未在线，请完成登录并确认托管策略已运行后再次检测。${qmtStartupInstruction(values)}`;
    }
  } catch (error) {
    if (checkToken !== state.bindingQmtGuideCheckToken
        || state.bindingQmtGuideValues !== values) return;
    renderBindingQmtLoginCheck(null, error);
    const instruction = $('bindingQmtGuideInstruction');
    if (instruction) instruction.textContent = `检测失败：${error.message}。请完成 QMT 登录后重新检测。`;
  } finally {
    if (checkToken === state.bindingQmtGuideCheckToken) setBindingQmtGuideCheckBusy(false);
  }
}

function showBindingQmtGuide(values, deploy, options = {}) {
  const overlay = $('bindingQmtGuideOverlay');
  if (!overlay) return;
  values = normalizeQmtDeploymentTargets({
    ...(values || {}),
    qmt_auto_login: options.qmtAutoLogin || (values || {}).qmt_auto_login,
    qmt_strategy_deploy: options.qmtStrategyDeploy || (values || {}).qmt_strategy_deploy,
  });
  state.bindingQmtGuideValues = values;
  if (deploy !== undefined) state.bindingQmtGuideDeploy = deploy;
  state.bindingQmtGuideAutoLogin = values.qmt_auto_login || null;
  state.bindingQmtAutoLoginBusy = false;
  state.bindingQmtGuideCheckToken += 1;
  setBindingQmtGuideCheckBusy(false);
  state.bindingQmtGuideCheckAttempt = 0;
  state.bindingQmtGuideContext = options.context || '';
  const title = $('bindingQmtGuideTitle');
  const subtitle = $('bindingQmtGuideSubtitle');
  const instruction = $('bindingQmtGuideInstruction');
  const status = $('bindingQmtGuideStatus');
  const backButton = $('backBindingQmtGuideBtn');
  if (title) title.textContent = '绑定已保存，QMT 启动提醒';
  if (subtitle) subtitle.textContent = values.account_id
    ? `${values.account_id} / ${transportModeLabel(values.mode)}` : 'QMT 启动提醒';
  if (instruction) instruction.textContent = qmtStartupInstruction(values);
  if (status) status.innerHTML = bindingQmtDeployStatusHtml(state.bindingQmtGuideDeploy);
  const strategyStatus = $('bindingQmtStrategyStatus');
  if (strategyStatus) strategyStatus.textContent = qmtStrategyDeploySummary(values.qmt_strategy_deploy)
    || (values.qmt_strategy && values.qmt_strategy.enabled === false
      ? '未启用自动管理策略' : '未返回策略部署状态，请在绑定列表检查部署结果。');
  if (backButton) backButton.textContent = state.bindingQmtGuideContext === 'onboarding'
    ? '返回账号配置' : '返回绑定配置';
  const targets = $('bindingQmtGuideTargets');
  if (targets) targets.innerHTML = qmtDeploymentTargets(values).map((target) =>
    `<div class="binding-qmt-status-row is-info"><strong>${esc(target.role)}</strong><span><code>${esc(target.qmt_dir || '未填写 QMT 目录')}</code></span></div>`
  ).join('');
  renderBindingQmtLoginCheck(null, null);
  overlay.classList.remove('hidden');
  overlay.setAttribute('aria-hidden', 'false');
  const dialog = overlay.querySelector('.binding-qmt-guide-dialog');
  if (dialog) dialog.scrollTop = 0;
  const loginReminder = $('bindingQmtLoginReminder');
  if (loginReminder) loginReminder.textContent = normalizeQmtAutoLoginSettings(values.qmt_auto_login).auto_fill_credentials
    ? QMT_LOGIN_REMINDER : '已关闭自动输入账号和密码。项目只负责启动和定时重启，登录由 QMT 自己完成。请在 QMT 内开启自动登录；如果仅记住密码，仍需手动点击登录。在线情况以绑定连接状态为准。';
  document.body.classList.add('binding-dialog-open');
  renderBindingQmtAutoLoginStatus(state.bindingQmtGuideAutoLogin);
  window.setTimeout(() => {
    const close = $('closeBindingQmtGuideBtn');
    if (close) close.focus({ preventScroll: true });
  }, 0);
}
const DEFAULT_UPDATE_REF = 'main';
const QUOTE_RENDER_INTERVAL_MS = 500;
const QUOTE_RESPONSE_LOG_LIMIT = 20;
const QUOTE_EVENT_PROCESS_LIMIT = 160;
const STATUS_REFRESH_INTERVAL_MS = 30000;
const ACCOUNT_CACHE_POLL_INTERVAL_MS = 15000;
const ORDER_CACHE_POLL_INTERVAL_MS = 2000;
const BINDING_POLL_INTERVAL_MS = 5000;
const ONBOARDING_BRIDGE_POLL_MS = 3000;
const CALLBACK_POLL_INTERVAL_MS = 3000;
const ORDER_SNAPSHOT_LIMIT = 500;
const ORDER_HIGHLIGHT_MS = 6500;
const DOWNLOAD_EVENT_PREFIX = 'xtdata:download';
const DOWNLOAD_CALLBACK_EVENT = 'xtdata:download_progress';
const DOWNLOAD_EVENT_LIMIT = 80;

const API_GROUPS = [
  { id: 'qmt_inner', title: '大 QMT 内置接口', children:
    Object.entries(window.CFQUANT_QMT_INNER_API?.groups || {}).map(([category, title]) => ({
      id: `qmt_inner_${category}`, title,
    })),
  },
  { id: 'cftrader', title: 'cftrader 独立下单/撤单接口' },
  { id: 'algorithm', title: '算法交易 · 条件单 / 仓位 / TWAP' },
  { id: 'data', title: '数据' },
  { id: 'trade', title: '交易' },
  { id: 'system', title: '系统' },
  { id: 'transport', title: '通信' },
];

const API_ENDPOINTS = [
  ...(window.CFQUANT_QMT_INNER_API?.entries || []).map(entry => ({
    id: entry.id, group: `qmt_inner_${entry.category}`, title: entry.title, functionName: entry.name,
    method: 'DOC', path: entry.signature.split('(')[0], desc: entry.description, fields: [], nativeEntry: entry,
  })),
  ...(window.CFQUANT_CFTRADER_API || []).map((entry) => {
    if (entry.operation === 'algorithm') return {
      id: entry.id, group: 'algorithm', title: entry.title, functionName: entry.name,
      method: 'DOC', path: entry.http.path, desc: entry.description, fields: [], sdkEntry: entry,
    };
    const isBatch = entry.name.includes('batch');
    const isCancelBatch = entry.name.startsWith('cancel_order_stock_batch');
    return {
      id: entry.id, group: 'cftrader', title: entry.title, method: 'POST',
      path: `/api/cftrader/${entry.name}`, desc: entry.description,
      fields: ['account_id', 'account_type', ...(isBatch
        ? [isCancelBatch ? 'batch_cancels_json' : 'batch_orders_json', 'stop_on_error']
        : ['stock_code', 'sdk_order_type', 'order_volume', 'price_type', 'price']),
        ...(isCancelBatch ? [] : ['strategy_name', 'order_remark']), 'sdk_confirm_text', 'timeout'],
      defaults: { timeout: '30', ...(isCancelBatch ? {} : { strategy_name: 'cfquant_web_test' }), ...(isBatch
        ? (isCancelBatch
          ? { stop_on_error: false, cancels_json: '[{"order_id":"1001","stock_code":"000001.SZ"},{"order_id":"1002","market":"SH"}]' }
          : { stop_on_error: false, orders_json: '[{"stock_code":"000001.SZ","order_type":23,"order_volume":100,"price_type":11,"price":10.0},{"stock_code":"600000.SH","order_type":23,"order_volume":100,"price_type":11,"price":8.5}]' })
        : { stock_code: '000001.SZ', order_type: '23', order_volume: '100', price: '' }) },
      sdkEntry: entry,
    };
  }),
  {
    id: 'quote_latency',
    group: 'data',
    title: '内部延迟',
    method: 'POST',
    path: '/api/diagnostics/quotes/subscribe',
    desc: '复用项目共享全推行情，诊断订阅可独立取消。分别显示行情时间 → QMT 回调入口、行情时间 → Web 接收回调，以及 QMT 发送前 → Web 接收回调的时间差。默认订阅 SH,SZ,BJ 全市场，也可填写证券代码筛选回调范围。保留本批全部数据，支持分页、代码筛选、排序和导出。订阅后点击“连接推送”；可暂停刷新以检查某一批数据。',
    defaults: { channel: 'normal', markets: 'SH,SZ,BJ', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'whole_quote_channel', 'markets', 'timeout'],
  },
  {
    id: 'quote_subscribe_whole',
    group: 'data',
    title: '订阅全推行情',
    method: 'POST',
    path: '/api/quotes/whole/subscribe',
    desc: '按市场或证券代码列表订阅全推行情，支持 WebSocket 行情回调。已有共享订阅时自动复用其行情源，页面显示实际来源；订阅后点击“连接推送”，已过期的页面订阅会自动恢复。',
    defaults: { channel: 'normal', markets: 'SH,SZ,BJ', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'whole_quote_channel', 'markets', 'timeout'],
  },
  {
    id: 'quote_latest',
    group: 'data',
    title: '读取行情事件',
    method: 'GET',
    path: '/api/quotes/latest',
    desc: '读取服务端缓存的最新行情事件，可按订阅 ID 过滤。',
    defaults: { since: '0', limit: '50' },
    fields: ['quote_subscribe_id', 'since', 'limit'],
  },
  {
    id: 'full_tick',
    group: 'data',
    title: '实时 Tick',
    method: 'POST',
    path: '/api/data/full-tick',
    desc: '查询指定证券的实时全推快照。极致模式通过命名管道接入中心 A， 高级模式按所选通道请求。',
    defaults: { channel: 'trade', code_list: '000001.SZ,600000.SH', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'code_list', 'timeout'],
  },
  {
    id: 'market_data',
    group: 'data',
    title: '行情数据',
    functionName: 'get_market_data',
    method: 'POST',
    path: '/api/data/market',
    desc: '查询行情数据，网页测试默认读取最近 1000 根 K 线。count=-1 且起止时间为空时读取全部可用历史；大结果仅显示部分预览，可下载完整结果。极致模式通过命名管道接入中心 A，高级模式支持极速优先并回退普通 QMT。',
    defaults: { channel: 'trade', field_list: 'open,high,low,close,volume', stock_list: '000001.SZ', period: '1d', count: '1000', dividend_type: 'none', fill_data: '1', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'field_list', 'stock_list', 'period', 'start_time', 'end_time', 'count', 'dividend_type', 'fill_data', 'timeout'],
  },
  {
    id: 'market_data_ex',
    group: 'data',
    title: '扩展行情数据',
    functionName: 'get_market_data_ex',
    method: 'POST',
    path: '/api/data/market-ex',
    desc: '测试 get_market_data_ex，网页测试默认读取最近 1000 根 K 线，结果按证券代码 → 时间 → 字段展示。count=-1 读取指定范围内全部数据，起止时间为空时读取全部可用历史；大结果仅显示部分预览，可下载完整结果。请求完成后可查看 QMT 取数、编码及页面往返耗时。',
    defaults: { channel: 'trade', field_list: 'open,high,low,close,volume', stock_list: '000001.SZ', period: '1d', count: '1000', dividend_type: 'none', fill_data: '1', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'field_list', 'stock_list', 'period', 'start_time', 'end_time', 'count', 'dividend_type', 'fill_data', 'timeout'],
  },
  {
    id: 'quote_subscribe_single',
    group: 'data',
    title: '订阅单股行情',
    method: 'POST',
    path: '/api/quotes/subscribe',
    desc: '通过当前模式订阅单只证券行情，订阅事件同样通过 WebSocket 行情接收。',
    defaults: { channel: 'normal', stock_code: '000001.SZ', period: '1d', count: '0', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'stock_code', 'period', 'start_time', 'end_time', 'count', 'dividend_type', 'timeout'],
  },
  {
    id: 'ws_quotes',
    group: 'data',
    title: 'WebSocket 行情',
    method: 'WS',
    path: '/ws/quotes',
    desc: '实时接收全推行情事件，可按订阅 ID 过滤。',
    fields: ['quote_subscribe_id'],
  },
  {
    id: 'instrument_detail',
    group: 'data',
    title: '合约详情',
    method: 'POST',
    path: '/api/data/instrument',
    desc: '查询证券合约详情。极致模式通过命名管道接入中心 A，高级模式支持极速优先并回退普通 QMT。',
    defaults: { channel: 'trade', stock_code: '000001.SZ', iscomplete: '0', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'stock_code', 'iscomplete', 'timeout'],
  },
  {
    id: 'sector_stocks',
    group: 'data',
    title: '板块成分',
    method: 'POST',
    path: '/api/data/sector',
    desc: '查询指定板块的证券列表。极致模式通过命名管道接入中心 A，高级模式支持极速优先并回退普通 QMT。',
    defaults: { channel: 'trade', sector_name: '沪深A股', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'sector_name', 'timeout'],
  },
  {
    id: 'divid_factors', group: 'data', title: '除权除息因子', method: 'POST', path: '/api/data/divid-factors',
    desc: '查询证券除权除息因子，返回与 cfquant Python 接口一致的 DataFrame 数据。',
    defaults: { channel: 'trade', stock_code: '600000.SH', start_time: '20230101', end_time: '', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'stock_code', 'start_time', 'end_time', 'timeout'],
  },
  {
    id: 'trading_dates', group: 'data', title: '交易日列表', method: 'POST', path: '/api/data/trading-dates',
    desc: '按市场查询交易日列表，使用 cfquant 对 xtquant 参数的适配结果。',
    defaults: { channel: 'normal', market: 'SH', start_time: '20230101', end_time: '', count: '-1', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'market', 'start_time', 'end_time', 'count', 'timeout'],
  },
  {
    id: 'history_download',
    group: 'data',
    title: '下载历史数据',
    method: 'POST',
    path: '/api/data/history/download',
    desc: '触发 QMT 下载指定证券历史行情数据。下载请求固定通过普通 QMT 发送，便于接收下载进度回调。',
    defaults: { channel: 'normal', stock_code: '000001.SZ', period: '1d', incrementally: '', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'stock_code', 'period', 'start_time', 'end_time', 'incrementally', 'timeout'],
  },
  {
    id: 'financial_data',
    group: 'data',
    title: '财务数据',
    method: 'POST',
    path: '/api/data/financial',
    desc: '读取财务数据，支持填充数据和原始数据两种模式。极致模式通过命名管道接入中心 A，高级模式支持极速优先并回退普通 QMT。',
    defaults: { channel: 'trade', stock_code: '000001.SZ', table: 'ASHAREBALANCESHEET', fields: 'fix_assets', mode: 'filled', report_type: 'announce_time', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'stock_code', 'financial_table', 'financial_fields', 'financial_mode', 'start_time', 'end_time', 'report_type', 'timeout'],
  },
  {
    id: 'financial_download',
    group: 'data',
    title: '校验财务本地数据',
    method: 'POST',
    path: '/api/data/financial/download',
    desc: '按大 QMT 官方能力读取并校验本地财务数据。财务数据需要先在 QMT 客户端“数据管理 - 财务数据下载”中下载，脚本侧不提供真正下载函数。',
    defaults: { channel: 'normal', stock_code: '000001.SZ', table: 'ASHAREBALANCESHEET', fields: 'fix_assets', mode: 'raw', report_type: 'report_time', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'stock_code', 'financial_table', 'financial_fields', 'financial_mode', 'start_time', 'end_time', 'report_type', 'timeout'],
  },
  {
    id: 'data_export',
    group: 'data',
    title: '导出交易数据',
    method: 'POST',
    path: '/api/trade/export-data',
    desc: '调用 QMT xttrader.export_data 导出指定账号的数据。导出耗时较长时会显示任务进度，避免误判为失败。',
    defaults: { channel: 'trade', result_path: 'D:\\cfquant_export', data_type: 'order', user_param_json: '{}', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'trade_channel', 'account_id', 'account_type', 'export_result_path', 'export_data_type', 'start_time', 'end_time', 'export_user_param_json', 'timeout'],
  },
  {
    id: 'quote_unsubscribe',
    group: 'data',
    title: '取消行情订阅',
    method: 'POST',
    path: '/api/quotes/unsubscribe',
    desc: '取消指定的行情订阅。',
    defaults: { channel: 'normal', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['bridge_id', 'channel', 'quote_subscribe_id', 'timeout'],
  },
  {
    id: 'quote_status',
    group: 'data',
    title: '行情订阅状态',
    method: 'GET',
    path: '/api/quotes/status',
    desc: '查看当前 Web 服务内的行情订阅、事件缓存和 WebSocket 客户端数量。',
    fields: [],
  },
  {
    id: 'asset',
    group: 'trade',
    title: '查资金',
    method: 'GET',
    path: '/api/account',
    desc: '实时查询指定账号的资金信息。接口测试默认直连交易端，不使用账户缓存。',
    defaults: { sections: 'asset', force: '1', subscribe: '0', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'timeout'],
  },
  {
    id: 'positions',
    group: 'trade',
    title: '查持仓',
    method: 'GET',
    path: '/api/account',
    desc: '实时查询指定账号的持仓列表。接口测试默认直连交易端，不使用账户缓存。',
    defaults: { sections: 'positions', force: '1', subscribe: '0', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'timeout'],
  },
  {
    id: 'orders',
    group: 'trade',
    title: '查委托',
    method: 'GET',
    path: '/api/account',
    desc: '实时查询指定账号的委托列表。接口测试默认直连交易端，不使用账户缓存。',
    defaults: { sections: 'orders', force: '1', subscribe: '0', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'timeout'],
  },
  {
    id: 'trades',
    group: 'trade',
    title: '查成交',
    method: 'GET',
    path: '/api/account',
    desc: '实时查询指定账号的成交列表。接口测试默认直连交易端，不使用账户缓存。',
    defaults: { sections: 'trades', force: '1', subscribe: '0', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'timeout'],
  },
  {
    id: 'credit_query',
    group: 'trade',
    title: '信用查询',
    method: 'POST',
    path: '/api/credit/query',
    desc: '查询信用账户专用信息，包括融资融券明细、可融券标的、担保品和合约负债。需要选择或填写信用账户。',
    defaults: { account_type: 'CREDIT', credit_query_action: 'detail', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'credit_query_action', 'timeout'],
  },
  {
    id: 'credit_probe',
    group: 'trade',
    title: '信用能力探测',
    method: 'POST',
    path: '/api/credit/probe',
    desc: '只读探测信用账户在当前 QMT 下可用的资产、持仓、委托、成交和信用专项查询能力。',
    defaults: { account_type: 'CREDIT', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'timeout'],
  },
  {
    id: 'credit_actions',
    group: 'trade',
    title: '信用动作',
    method: 'GET',
    path: '/api/credit/actions',
    desc: '查看内置信用账户查询动作和信用委托业务动作清单。',
    fields: [],
  },
  {
    id: 'order_actions',
    group: 'trade',
    title: '委托动作',
    method: 'GET',
    path: '/api/order/actions',
    desc: '查看信用、期货、期货期权和股票期权委托动作清单。',
    fields: [],
  },
  {
    id: 'xttrader_compat',
    group: 'system',
    title: 'xtquant 平替说明',
    method: 'DOC',
    path: 'docs/xtquant原版接口适配清单.md',
    desc: '说明 cfquant 对 xtquant.xttrader 和 xtquant.xtdata 的平替进度、已实装接口和当前限制。',
    fields: [],
  },
  {
    id: 'transport_mode',
    group: 'transport',
    title: '通信模式',
    method: 'GET',
    path: '/api/transport',
    desc: '查看运行模式：默认单 QMT 极致模式；高级模式使用两个独立 QMT，通信类型可选 ctypes（lite_advanced）或 socket。ctypes 旧模式值仅用于兼容已有配置。',
    fields: [],
  },
  {
    id: 'pipe_hub',
    group: 'transport',
    title: 'PipeHub 状态',
    method: 'GET',
    path: '/api/pipe-hub',
    desc: '查看 ctypes 通用版 PipeHub 是否在线，以及当前 pipe 状态文件内容。',
    fields: [],
  },
  {
    id: 'status',
    group: 'system',
    title: '通道状态',
    method: 'GET',
    path: '/api/status',
    desc: '查看高级模式所需的普通 QMT 和极速交易端状态；极致模式可通过 PipeHub 状态确认对应账号桥是否接入。',
    fields: ['bridge_id'],
  },
  {
    id: 'callbacks',
    group: 'trade',
    title: '查回调',
    method: 'GET',
    path: '/api/callbacks',
    desc: '按账号拉取委托/成交回调事件，内部通道由账号配置自动决定。',
    defaults: { since: '0', limit: '50' },
    fields: ['account_id', 'account_type', 'since', 'limit'],
  },
  {
    id: 'ws_callbacks',
    group: 'trade',
    title: 'WebSocket 回调',
    method: 'WS',
    path: '/ws/callbacks',
    desc: '按账号实时接收委托/成交等回调事件。API Key 会通过 apikey 查询参数传入。',
    fields: ['account_id', 'account_type'],
  },
  {
    id: 'order',
    group: 'trade',
    title: '提交委托',
    method: 'POST',
    path: '/api/order',
    desc: '按账号配置对应的内部通道提交委托。信用账户可指定信用业务动作，期货和期权账户可指定 MiniQMT 业务动作，后端要求确认文本完全匹配。',
    defaults: { timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'side', 'credit_order_action', 'order_action', 'stock_code', 'price_type', 'price', 'volume', 'confirm_text', 'timeout'],
  },
  {
    id: 'async_order',
    group: 'trade',
    title: '提交异步委托',
    method: 'POST',
    path: '/api/order_async',
    desc: '提交异步委托后立即返回请求序号 seq；真实委托编号通过委托回调或回调记录获取。',
    defaults: { timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'side', 'credit_order_action', 'order_action', 'stock_code', 'price_type', 'price', 'volume', 'confirm_text', 'timeout'],
  },
  {
    id: 'async_order_example',
    group: 'trade',
    title: '异步委托调用示例',
    method: 'POST',
    path: '/api/cftrader/order_stock_async',
    desc: '使用 cftrader 单笔异步下单接口提交委托。接口立即返回请求序号 seq；真实 order_id 通过交易回调或回调记录获取，seq 不能用于撤单。',
    defaults: {
      account_type: 'STOCK',
      strategy_name: 'cfquant_web_async_test',
      timeout: '30',
    },
    fields: ['account_id', 'account_type', 'stock_code', 'sdk_order_type', 'order_volume', 'price_type', 'price', 'strategy_name', 'order_remark', 'sdk_confirm_text', 'timeout'],
    sdkEntry: (window.CFQUANT_CFTRADER_API || []).find(item => item.name === 'order_stock_async'),
  },
  {
    id: 'credit_order',
    group: 'trade',
    title: '信用委托',
    method: 'POST',
    path: '/api/credit/order',
    desc: '提交信用账户专用业务委托，包括担保品买卖、融资买入、融券卖出和还款还券。',
    defaults: { account_type: 'CREDIT', credit_order_action: 'credit_buy', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'credit_order_action', 'stock_code', 'price_type', 'price', 'volume', 'confirm_text', 'timeout'],
  },
  {
    id: 'future_order',
    group: 'trade',
    title: '期货委托',
    method: 'POST',
    path: '/api/future/order',
    desc: '提交期货账户业务委托，order_action 使用 MiniQMT FUTURE_* 语义。',
    defaults: { account_type: 'FUTURE', order_action: 'future_open_long', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'order_action', 'stock_code', 'price_type', 'price', 'volume', 'confirm_text', 'timeout'],
  },
  {
    id: 'future_option_order',
    group: 'trade',
    title: '期货期权委托',
    method: 'POST',
    path: '/api/future-option/order',
    desc: '提交期货期权账户业务委托，兼容 MiniQMT 期货方向动作并支持期权行权。',
    defaults: { account_type: 'FUTURE_OPTION', order_action: 'future_open_long', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'order_action', 'stock_code', 'price_type', 'price', 'volume', 'confirm_text', 'timeout'],
  },
  {
    id: 'stock_option_order',
    group: 'trade',
    title: '股票期权委托',
    method: 'POST',
    path: '/api/stock-option/order',
    desc: '提交股票期权账户业务委托，输入保持 MiniQMT STOCK_OPTION_* order_type 语义，桥接层转换为大 QMT passorder opType。',
    defaults: { account_type: 'STOCK_OPTION', order_action: 'stock_option_buy_open', timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'order_action', 'stock_code', 'price_type', 'price', 'volume', 'confirm_text', 'timeout'],
  },
  {
    id: 'batch_order',
    group: 'trade',
    title: '批量委托',
    method: 'POST',
    path: '/api/orders/batch',
    desc: '按账号配置对应的内部通道批量提交委托。orders 使用 JSON 数组，后端内部逐笔调用 QMT 下单。',
    defaults: {
      orders_json: '[{"stock_code":"000001.SZ","price":10.0,"volume":100},{"stock_code":"600000.SH","price":8.5,"volume":200}]',
      confirm_text: 'BATCH 2',
      timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS),
    },
    fields: ['account_id', 'account_type', 'credit_order_action', 'order_action', 'price_type', 'batch_orders_json', 'batch_confirm_text', 'timeout'],
  },
  {
    id: 'credit_batch_order',
    group: 'trade',
    title: '批量信用委托',
    method: 'POST',
    path: '/api/credit/orders/batch',
    desc: '批量提交信用账户业务委托。每条委托可单独携带 credit_action，未携带时使用默认信用业务。',
    defaults: {
      account_type: 'CREDIT',
      credit_order_action: 'credit_buy',
      orders_json: '[{"credit_action":"credit_fin_buy","stock_code":"000001.SZ","price":10.0,"volume":100}]',
      confirm_text: 'BATCH 1',
      timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS),
    },
    fields: ['account_id', 'account_type', 'credit_order_action', 'price_type', 'batch_orders_json', 'batch_confirm_text', 'timeout'],
  },
  {
    id: 'future_batch_order',
    group: 'trade',
    title: '批量期货委托',
    method: 'POST',
    path: '/api/future/orders/batch',
    desc: '批量提交期货账户业务委托。每条委托可单独携带 order_action。',
    defaults: {
      account_type: 'FUTURE',
      order_action: 'future_open_long',
      orders_json: '[{"order_action":"future_open_long","stock_code":"IF2601.IF","price":4200.0,"volume":1}]',
      confirm_text: 'BATCH 1',
      timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS),
    },
    fields: ['account_id', 'account_type', 'order_action', 'price_type', 'batch_orders_json', 'batch_confirm_text', 'timeout'],
  },
  {
    id: 'future_option_batch_order',
    group: 'trade',
    title: '批量期货期权委托',
    method: 'POST',
    path: '/api/future-option/orders/batch',
    desc: '批量提交期货期权账户业务委托。每条委托可单独携带 order_action。',
    defaults: {
      account_type: 'FUTURE_OPTION',
      order_action: 'future_open_long',
      orders_json: '[{"order_action":"future_open_long","stock_code":"IO2601-C-4200.IF","price":100.0,"volume":1}]',
      confirm_text: 'BATCH 1',
      timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS),
    },
    fields: ['account_id', 'account_type', 'order_action', 'price_type', 'batch_orders_json', 'batch_confirm_text', 'timeout'],
  },
  {
    id: 'stock_option_batch_order',
    group: 'trade',
    title: '批量股票期权委托',
    method: 'POST',
    path: '/api/stock-option/orders/batch',
    desc: '批量提交股票期权账户业务委托。每条委托可单独携带 order_action。',
    defaults: {
      account_type: 'STOCK_OPTION',
      order_action: 'stock_option_buy_open',
      orders_json: '[{"order_action":"stock_option_buy_open","stock_code":"10000001.SH","price":0.100,"volume":1}]',
      confirm_text: 'BATCH 1',
      timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS),
    },
    fields: ['account_id', 'account_type', 'order_action', 'price_type', 'batch_orders_json', 'batch_confirm_text', 'timeout'],
  },
  {
    id: 'cancel',
    group: 'trade',
    title: '撤单',
    method: 'POST',
    path: '/api/cancel',
    desc: '按账号配置对应的内部通道撤销指定委托。后端要求确认文本完全匹配。',
    defaults: { timeout: String(API_DEBUG_QMT_TIMEOUT_SECONDS) },
    fields: ['account_id', 'account_type', 'order_id', 'cancel_confirm_text', 'timeout'],
  },
  {
    id: 'tcp',
    group: 'system',
    title: 'A TCP 状态',
    method: 'GET',
    path: '/api/tcp',
    desc: '查看 A 内置 TCP 端点是否运行。',
    fields: [],
  },
  {
    id: 'qmt_python_runtime_download',
    group: 'system',
    title: 'QMT Python 库下载',
    method: 'POST',
    path: '/api/qmt/python-runtime/download',
    desc: '检测并下载指定 QMT 版本支持的 Python 库。任务会通过网页进度面板实时显示下载字节数、百分比、速度和阶段；旧版 QMT 会自动限制为 py36。',
    defaults: { runtime: 'py312', restart: true },
    fields: ['qmt_dir', 'account_id', 'qmt_runtime', 'qmt_runtime_restart'],
  },
  {
    id: 'notification_send', group: 'system', title: '发送自定义消息', functionName: 'notify.send',
    method: 'POST', path: '/api/notifications/send',
    desc: '发送用户自定义文本；指定资金账号时使用绑定的 Webhook。SDK/HTTP 同时提供 webhook_url 和 provider 时完整覆盖账号配置。',
    defaults: { timeout: '8' }, fields: ['account_id', 'notify_account_key', 'notify_message', 'notify_title', 'timeout'],
    notificationEntry: (window.CFQUANT_NOTIFY_API || [])[0],
  },
];

const API_FIELD_META = {
  notify_message: { label: '消息内容', type: 'textarea', param: 'message', wide: true },
  notify_title: { label: '标题（可选）', type: 'text', param: 'title' },
  notify_account_key: { label: '绑定标识 account_key（同号多绑定时填写）', type: 'text', param: 'account_key' },
  sdk_order_type: { label: '交易类型 order_type', type: 'number', param: 'order_type', step: '1' },
  order_volume: { label: '委托数量 order_volume', type: 'number', step: '1' },
  strategy_name: { label: '策略名称 strategy_name', type: 'text' },
  order_remark: { label: '委托备注 order_remark', type: 'text' },
  stop_on_error: { label: '明确拒单时停止后续提交', type: 'checkbox' },
  sdk_confirm_text: { label: '操作确认', type: 'text', param: 'confirm_text', wide: true },
  bridge_id: { label: '内部通道', type: 'bridge' },
  account_id: { label: '账号', type: 'text', placeholder: '请输入资金账号' },
  qmt_dir: { label: 'QMT 安装目录或核心目录', type: 'text', placeholder: 'D:\\国金证券QMT交易端 或 D:\\国金证券QMT交易端\\bin.x64', wide: true },
  qmt_runtime: { label: 'Python 运行时', type: 'qmt_runtime', param: 'runtime' },
  qmt_runtime_restart: { label: '完成后自动重启 QMT', type: 'checkbox', param: 'restart' },
  account_type: { label: '账户类型', type: 'account_type' },
  credit_query_action: { label: '信用查询', type: 'credit_query_action', param: 'action' },
  credit_order_action: { label: '信用业务', type: 'credit_order_action', param: 'credit_action' },
  order_action: { label: '交易业务', type: 'order_action' },
  channel: { label: '查询通道', type: 'channel' },
  timeout: { label: '超时秒数', type: 'number', placeholder: '12' },
  whole_quote_channel: { label: '订阅通道', type: 'fixed_channel', param: 'channel' },
  trade_channel: { label: '交易通道', type: 'trade_channel', param: 'channel' },
  side: { label: '方向', type: 'side' },
  stock_code: { label: '证券代码', type: 'text', placeholder: '000001.SZ' },
  price_type: { label: '报价类型', type: 'price_type' },
  price: { label: '价格', type: 'number', placeholder: '10.000', step: '0.001' },
  volume: { label: '数量', type: 'number', placeholder: '100', step: '100' },
  confirm_text: { label: '确认文本', type: 'text', placeholder: 'BUY 000001.SZ 100 @ 10.000', wide: true },
  batch_confirm_text: { label: '确认文本', type: 'text', placeholder: 'BATCH 2', param: 'confirm_text', wide: true },
  batch_orders_json: { label: '委托列表 JSON', type: 'textarea', placeholder: '[{"stock_code":"000001.SZ","price":10.0,"volume":100}]', param: 'orders_json', wide: true },
  batch_cancels_json: { label: '撤单列表 JSON', type: 'textarea', placeholder: '[{"order_id":"1001","stock_code":"000001.SZ"},{"order_id":"1002","market":"SH"}]', param: 'cancels_json', wide: true },
  cancel_confirm_text: { label: '确认文本', type: 'text', placeholder: 'CANCEL 委托编号', param: 'confirm_text', wide: true },
  order_id: { label: '委托编号', type: 'text' },
  since: { label: '起始序号', type: 'number', placeholder: '0' },
  limit: { label: '条数', type: 'number', placeholder: '50' },
  markets: { label: '市场 / 证券代码', type: 'text', placeholder: 'SH,SZ,BJ,000001.SZ' },
  quote_subscribe_id: { label: '订阅 ID', type: 'text', placeholder: '订阅成功后返回的 subscribe_id', param: 'subscribe_id' },
  code_list: { label: '证券列表', type: 'text', placeholder: '000001.SZ,600000.SH' },
  stock_list: { label: '证券列表', type: 'text', placeholder: '000001.SZ,600000.SH' },
  field_list: { label: '字段列表', type: 'text', placeholder: 'open,high,low,close,volume' },
  period: { label: '周期', type: 'text', placeholder: '1d' },
  start_time: { label: '开始时间', type: 'text', placeholder: '20240101' },
  end_time: { label: '结束时间', type: 'text', placeholder: '20241231' },
  count: { label: '数量', type: 'number', placeholder: '-1' },
  dividend_type: { label: '复权方式', type: 'text', placeholder: 'none' },
  fill_data: { label: '填充数据', type: 'text', placeholder: '1' },
  iscomplete: { label: '完整信息', type: 'text', placeholder: '0' },
  sector_name: { label: '板块名称', type: 'text', placeholder: '沪深A股' },
  incrementally: { label: '增量下载', type: 'text', placeholder: '留空/1/0' },
  financial_table: { label: '财务表', type: 'text', placeholder: 'ASHAREBALANCESHEET', param: 'table' },
  financial_fields: { label: '财务字段', type: 'text', placeholder: 'fix_assets 或 ASHAREBALANCESHEET.fix_assets', param: 'fields' },
  financial_mode: { label: '财务模式', type: 'financial_mode', param: 'mode' },
  report_type: { label: '报表时间', type: 'report_type' },
  export_result_path: { label: '导出目录', type: 'text', placeholder: 'D:\\cfquant_export', param: 'result_path', wide: true },
  export_data_type: { label: '导出数据类型', type: 'text', placeholder: 'order / deal / position / account', param: 'data_type' },
  export_user_param_json: { label: '导出参数 JSON', type: 'textarea', placeholder: '{"remark":"cfquant"}', param: 'user_param_json', wide: true },
  transport_mode: { label: '通信模式', type: 'transport_mode' },
};

const API_PARAM_DOCS = {
  bridge_id: '内部通道 ID。账号接口通常不用填，会按账号配置自动决定。',
  account_id: '资金账号。',
  account_type: '账户类型。普通证券账户填 STOCK，信用账户填 CREDIT，期货填 FUTURE，期货期权填 FUTURE_OPTION，股票期权填 STOCK_OPTION，沪港通填 HUGANGTONG（如 00700.HGT），深港通填 SHENGANGTONG（如 00700.SGT）。',
  qmt_dir: 'QMT 安装目录或 bin.x64 核心目录。只填写本机路径，不会上传到外部服务。',
  runtime: 'Python 运行时。py36 适用于旧版 QMT；py312 仅适用于版本 2.1.33.0 及以上。',
  restart: '下载并安装后是否自动停止、切换并重启对应 QMT。',
  action: '信用查询动作，detail/subjects/slo_code/assure/compacts。',
  credit_action: '信用委托动作，例如 credit_buy、credit_fin_buy、credit_slo_sell、credit_direct_cash_repay。',
  order_action: '期货、期货期权或股票期权委托动作，例如 future_open_long、future_open_short、stock_option_buy_open。',
  channel: '高级模式下 normal 为普通 QMT，trade 为极速交易端；极致模式由中心 A 按账号绑定路由到单 QMT。',
  timeout: '本次调试等待 QMT 响应的秒数。网络或桥接异常时建议保持 12 秒，避免页面长时间请求中。',
  sections: '账号数据段，asset/positions/orders/trades。',
  force: '是否强制刷新缓存，1 表示立即查询。',
  subscribe: '是否订阅账户缓存。接口测试中的账户查询默认为 0，表示直接查询 QMT/交易端。',
  since: '回调起始序号。',
  limit: '返回条数上限。',
  side: '普通账户委托方向，buy 或 sell；信用账户未指定信用业务时用于默认担保品买卖。',
  stock_code: '证券代码，如 000001.SZ；沪港通 00700.HGT、深港通 00700.SGT，须选择匹配的账户类型。',
  price_type: '报价类型，保持 MiniQMT order_stock 的 price_type 数值，默认 FIX_PRICE=11。',
  price: '委托价格。price_type=11 固定价时必须大于 0，市价或最新价类报价可为 0。',
  volume: '委托数量。',
  confirm_text: '确认文本；普通下单格式为 BUY/SELL code volume @ price，信用和派生品下单格式为 ACTION code volume @ price，撤单格式为 CANCEL order_id。',
  orders_json: '批量委托数组，每项包含 stock_code、price、volume；信用账户可选 credit_action，期货和期权账户可选 order_action。',
  cancels_json: '批量撤单数组，可直接填写委托号，也可填写包含 order_id、stock_code 或 market 的对象；同账号独立市场路由建议带 stock_code 或 market。',
  order_id: '委托编号。',
  markets: '市场或证券代码列表，无预设白名单，多个值用英文逗号分隔。',
  subscribe_id: '行情订阅 ID，由订阅接口返回；为空时读取或接收全部行情事件。',
  code_list: '证券代码列表，多个代码用英文逗号分隔。',
  stock_list: '证券代码列表，多个代码用英文逗号分隔。',
  field_list: '行情字段列表，多个字段用英文逗号分隔。',
  period: '行情周期，例如 tick、1m、5m、1d。',
  start_time: '开始时间，按 QMT 接口要求填写。',
  end_time: '结束时间，按 QMT 接口要求填写。',
  count: '返回数量，-1 表示按区间返回全部数据；起止时间为空时读取全部可用历史。分钟线测试建议先填写 1000。',
  dividend_type: '复权方式，例如 none/front/back，按 QMT 环境支持为准。',
  fill_data: '是否填充数据，1 表示填充，0 表示不填充。',
  iscomplete: '是否查询完整合约信息，1 表示完整。',
  sector_name: '板块名称。',
  incrementally: '历史数据是否增量下载，留空表示使用 QMT 默认行为。',
  table: '财务数据表名，例如 ASHAREBALANCESHEET、ASHAREINCOME、ASHARECASHFLOW、CAPITALSTRUCTURE、PERSHAREINDEX。',
  fields: '财务字段列表，多个字段用英文逗号分隔。可填 fix_assets，服务端会与 table 组合；也可直接填 ASHAREBALANCESHEET.fix_assets。',
  mode: '财务查询模式，filled 调用 get_financial_data，raw 调用 get_raw_financial_data。',
  report_type: '报表时间类型，announce_time 按公告日期，report_time 按报告期。',
  result_path: '导出结果目录，必须是 QMT 所在机器可访问的本地路径。',
  data_type: '导出数据类型，按 QMT export_data 支持值填写，例如 order、deal、position、account 等。',
  user_param: '导出附加参数 JSON 对象，不需要时填 {}。',
  user_param_json: '导出附加参数 JSON 对象，不需要时填 {}。页面会在发送前转换为 user_param。',
  transport_mode: '运行模式：lite 为默认极致模式；lite_advanced 为 ctypes 高级模式；socket 为 socket 高级模式。旧值 ctypes 仅兼容已有配置。',
};

const API_RETURN_DOCS = {
  quote_subscribe_whole: [
    ['subscribe_id', '行情订阅 ID'],
    ['markets', '已订阅市场'],
    ['latency_ms', '请求耗时'],
  ],
  quote_latest: [
    ['events[]', '行情事件列表'],
    ['events[].subscribe_id', '行情订阅 ID'],
    ['events[].data', '行情数据'],
    ['status.subscriptions', '当前订阅列表'],
  ],
  full_tick: [
    ['result', '实时 tick 快照'],
    ['latency_ms', '请求耗时'],
    ['timing', 'QMT 排队、原生取数、转换和编解码耗时；未取得 QMT 计时时 available 为 false。'],
  ],
  market_data: [
    ['result', '行情数据结果'],
    ['latency_ms', '请求耗时'],
    ['timing', '分阶段耗时，含旧接口回退情况和每次原生调用；单位毫秒，各阶段有包含关系。'],
  ],
  market_data_ex: [
    ['result', '扩展行情数据结果'],
    ['latency_ms', '请求耗时'],
    ['timing', 'QMT 排队、原生取数、结果编解码及 Web 转换耗时；单位毫秒。'],
  ],
  quote_subscribe_single: [
    ['subscribe_id', '行情订阅 ID'],
    ['stock_code', '证券代码'],
    ['latency_ms', '请求耗时'],
  ],
  ws_quotes: [
    ['type', '消息类型。hello 表示连接成功，quote 表示行情事件。'],
    ['event.subscribe_id', '行情订阅 ID'],
    ['event.data', '行情数据'],
  ],
  instrument_detail: [
    ['result', '合约详情'],
    ['latency_ms', '请求耗时'],
  ],
  sector_stocks: [
    ['result', '板块证券列表'],
    ['latency_ms', '请求耗时'],
  ],
  history_download: [
    ['job_id', '下载任务 ID，用于匹配实时进度回调'],
    ['callback_event', '下载进度事件名，当前为 xtdata:download_progress'],
    ['progress_ws_path', '本次任务对应的 WebSocket 进度地址'],
    ['result', '下载任务返回值'],
    ['latency_ms', '请求耗时'],
  ],
  qmt_python_runtime_download: [
    ['job_id', 'QMT Python 库任务 ID'],
    ['runtime', '实际使用的 Python 运行时；旧版 QMT 固定为 py36'],
    ['progress', '当前下载阶段、百分比、字节数、速度和预计剩余时间'],
    ['callback_event', '下载进度事件名，当前为 xtdata:download_progress'],
    ['progress_ws_path', '本次任务对应的 WebSocket 进度地址'],
  ],
  financial_data: [
    ['result', '财务数据结果'],
    ['channel', '实际调用通道'],
    ['fallback', '是否从极速回退到普通 QMT'],
  ],
  financial_download: [
    ['job_id', '校验任务 ID，用于匹配实时进度回调'],
    ['download_supported', '固定为 false，表示 QMT 官方脚本侧没有财务下载函数'],
    ['manual_download_required', '是否需要先在 QMT 客户端手工下载财务数据'],
    ['manual_download_hint', '手工下载提示'],
    ['query_action', '实际调用的本地财务读取接口'],
    ['query_summary', '本地财务数据返回摘要'],
    ['callback_event', '进度事件名，当前为 xtdata:download_progress'],
    ['progress_ws_path', '本次任务对应的 WebSocket 进度地址'],
    ['channel', '实际调用通道'],
    ['fallback', '是否从极速回退到普通 QMT'],
  ],
  data_export: [
    ['job_id', '导出任务 ID，用于页面进度展示'],
    ['result_path', 'QMT 侧导出的目标目录'],
    ['data_type', '导出的数据类型'],
    ['result', '底层 export_data 返回值'],
    ['latency_ms', '请求耗时'],
    ['channel', '实际调用通道'],
    ['fallback', '是否从高级模式回退'],
  ],
  quote_unsubscribe: [
    ['subscribe_id', '已取消的订阅 ID'],
    ['result', '底层取消订阅返回值'],
  ],
  quote_status: [
    ['subscriptions', '当前订阅列表'],
    ['event_count', '服务端缓存事件数'],
    ['websocket_clients', 'WebSocket 客户端数量'],
  ],
  asset: [
    ['cache.response_latency_ms', '本次 Web 缓存响应耗时（毫秒）'],
    ['asset.refresh_latency_ms', '后台刷新资金数据耗时（毫秒）'],
    ['balance', '总资产'],
    ['available', '可用资金'],
    ['market_value', '总市值'],
    ['position_profit', '持仓盈亏'],
  ],
  positions: [
    ['cache.response_latency_ms', '本次 Web 缓存响应耗时（毫秒）'],
    ['positions.refresh_latency_ms', '后台刷新持仓数据耗时（毫秒）'],
    ['stock_code', '证券代码'],
    ['instrument_name', '证券名称'],
    ['volume', '持仓数量'],
    ['can_use_volume', '可用数量'],
    ['market_value', '市值'],
  ],
  orders: [
    ['cache.response_latency_ms', '本次 Web 缓存响应耗时（毫秒）'],
    ['orders.refresh_latency_ms', '后台刷新委托数据耗时（毫秒）'],
    ['order_time', '委托时间'],
    ['order_source', '委托来源：cfquant 或 其他'],
    ['stock_code', '证券代码'],
    ['instrument_name', '证券名称'],
    ['order_volume', '委托数量'],
    ['traded_volume', '成交数量'],
    ['order_status', '委托状态'],
    ['m_strOrderSysID', '委托编号'],
  ],
  trades: [
    ['cache.response_latency_ms', '本次 Web 缓存响应耗时（毫秒）'],
    ['trades.refresh_latency_ms', '后台刷新成交数据耗时（毫秒）'],
    ['trade_time', '成交时间'],
    ['stock_code', '证券代码'],
    ['instrument_name', '证券名称'],
    ['price', '成交价格'],
    ['volume', '成交数量'],
    ['trade_amount', '成交金额'],
  ],
  credit_query: [
    ['account_type', '固定为 CREDIT'],
    ['query', '信用查询动作'],
    ['result', 'QMT 返回的信用账户查询结果'],
    ['latency_ms', '请求耗时'],
  ],
  credit_probe: [
    ['account_type', '固定为 CREDIT'],
    ['capabilities', '各信用查询能力是否可用'],
    ['checks', '每个探测项的耗时、通道和错误信息'],
    ['supported_count', '可用能力数量'],
  ],
  credit_actions: [
    ['orders[]', '信用委托动作清单，包含 action、label、side 和 order_type'],
    ['queries[]', '信用查询动作清单'],
  ],
  order_actions: [
    ['credit_orders[]', '信用委托动作清单'],
    ['future_orders[]', '期货委托动作清单，order_type 与 MiniQMT FUTURE_* 常量一致'],
    ['future_option_orders[]', '期货期权委托动作清单'],
    ['stock_option_orders[]', '股票期权委托动作清单，包含 MiniQMT order_type 和大 QMT qmt_order_type'],
  ],
  status: [
    ['normal.online', '普通 QMT 是否在线'],
    ['trade.online', '极速交易端是否在线'],
    ['checked_at_text', '检测时间'],
  ],
  transport_mode: [
    ['transport.mode', '当前通信模式，ctypes、lite、lite_advanced 或 socket'],
    ['transport.label', '展示名称'],
    ['client.mode', '请求客户端模式'],
    ['client.request_channel', '默认请求频道'],
  ],
  pipe_hub: [
    ['running', 'PipeHub 是否运行'],
    ['pipe_name', '命名管道名称'],
    ['status.pipe_name', '状态文件中的管道名'],
    ['status.qmt_connected', '是否已连接 QMT 桥'],
    ['status.pending_count', '待处理请求数'],
  ],
  callbacks: [
    ['events[].event', '回调类型'],
    ['events[].account_id', '账号'],
    ['events[].data', '回调数据'],
  ],
  ws_callbacks: [
    ['type', '消息类型。hello 表示连接成功，callback 表示实时回调。'],
    ['channel', 'hello 消息中的通道名称，固定为 callbacks。'],
    ['bridge_id', '当前连接过滤的内部通道。按账号连接时由后端自动解析。'],
    ['account_id', '当前连接过滤的账号。为空表示不过滤账号。'],
    ['event.seq', '服务端回调序号，用于排序和断点拉取。'],
    ['event.event', '回调事件名，例如 trader:on_stock_order。'],
    ['event.account_id', '回调所属账号。'],
    ['event.bridge_id', '回调所属内部通道。'],
    ['event.received_at', '服务端收到回调的时间戳，单位秒。'],
    ['event.data', 'QMT 回调对象转换后的字段数据。'],
  ],
  order: [
    ['order_id', '委托编号'],
    ['order_type', '最终传入 QMT passorder 的 opType'],
    ['credit_action', '信用账户业务动作；普通账户为空'],
    ['order_action', '期货或期权账户业务动作；普通和信用账户为空'],
    ['order_remark', '委托备注'],
    ['latency_ms', '请求耗时'],
  ],
  async_order_example: [
    ['result.seq', '异步请求序号；仅用于关联后续回调，不能用于撤单'],
    ['result.accepted', 'QMT 是否接受了异步下单请求'],
    ['result.request_result', 'QMT 原始下单调用结果'],
    ['latency_ms', '网页请求耗时'],
    ['trader:on_order_stock_async_response', '异步响应回调，包含 seq 和真实 order_id'],
  ],
  credit_order: [
    ['order_id', '委托编号'],
    ['order_type', '最终传入 QMT passorder 的信用 opType'],
    ['credit_action', '信用账户业务动作'],
    ['credit_action_label', '信用业务中文名称'],
    ['latency_ms', '请求耗时'],
  ],
  batch_order: [
    ['result.total', '请求委托总数'],
    ['result.submitted', '提交成功数量'],
    ['result.failed', '失败数量'],
    ['result.results[]', '每笔委托结果，包含 index、ok、stock_code、result/error'],
    ['latency_ms', '请求耗时'],
  ],
  credit_batch_order: [
    ['result.total', '请求委托总数'],
    ['result.submitted', '提交成功数量'],
    ['result.failed', '失败数量'],
    ['result.results[]', '每笔信用委托结果，包含 action、order_type 和 result/error'],
    ['latency_ms', '请求耗时'],
  ],
  cancel: [
    ['cancel_result', '撤单结果'],
    ['order_id', '委托编号'],
    ['latency_ms', '请求耗时'],
  ],
  tcp: [
    ['running', 'A TCP 是否运行'],
    ['port', 'A TCP 端口'],
    ['managed_pids', '可管理进程 PID'],
  ],
};

['future_order', 'future_option_order', 'stock_option_order'].forEach((id) => {
  API_RETURN_DOCS[id] = API_RETURN_DOCS.order;
});
['future_batch_order', 'future_option_batch_order', 'stock_option_batch_order'].forEach((id) => {
  API_RETURN_DOCS[id] = API_RETURN_DOCS.batch_order;
});

const WS_CALLBACK_EVENT_DOCS = [
  ['trader:on_stock_asset', '资金变化回调'],
  ['trader:on_stock_position', '持仓变化回调'],
  ['trader:on_stock_order', '委托状态回调'],
  ['trader:on_stock_trade', '成交回调'],
  ['trader:on_order_error', '下单错误回调'],
  ['trader:on_cancel_error', '撤单错误回调'],
  ['trader:on_order_stock_async_response', '异步下单响应'],
  ['trader:on_cancel_order_stock_async_response', '异步撤单响应'],
    ['xtdata:download_progress', '历史下载进度或财务本地校验进度回调，按 meta.job_id 匹配任务'],
];

const WS_CALLBACK_DATA_DOCS = [
  ['stock_code', '证券代码，系统根据 m_strInstrumentID + m_strExchangeID 组合生成。'],
  ['m_strAccountID', '资金账号。'],
  ['m_strInstrumentID', '证券代码主体。'],
  ['m_strExchangeID', '交易所代码。'],
  ['m_strInstrumentName', '证券名称。'],
  ['m_nVolumeTotalOriginal', '原始委托数量。'],
  ['m_nVolumeTraded', '已成交数量。'],
  ['m_nVolume', '成交数量或持仓数量，取决于事件类型。'],
  ['m_dPrice', '成交价格或委托价格，取决于事件类型。'],
  ['m_dTradeAmount', '成交金额。'],
  ['m_nOrderStatus', '委托状态数字。'],
  ['m_strOrderSysID', '柜台委托编号。'],
  ['m_strOrderID', '委托编号。'],
  ['m_nOrderID', 'QMT 本地委托编号。'],
  ['m_strStatusMsg', '状态或错误说明。'],
  ['m_dBalance', '总资产。'],
  ['m_dAvailable', '可用资金。'],
  ['m_dInstrumentValue', '证券市值。'],
  ['m_dPositionProfit', '持仓盈亏。'],
  ['meta.job_id', '下载任务 ID，仅下载进度事件使用。'],
  ['meta.stage', '下载阶段，例如 submitted、progress、request_done、error。'],
    ['meta.download_kind', '任务类型，例如 history、financial_check。'],
];

const WS_CALLBACK_EXAMPLE = {
  type: 'callback',
  event: {
    seq: 12,
    event: 'trader:on_stock_order',
    account_id: 'YOUR_ACCOUNT_ID',
    bridge_id: 'default',
    received_at: 1783440000.123,
    data: {
      stock_code: '000001.SZ',
      m_strAccountID: 'YOUR_ACCOUNT_ID',
      m_strInstrumentID: '000001',
      m_strExchangeID: 'SZ',
      m_strInstrumentName: '平安银行',
      m_nVolumeTotalOriginal: 100,
      m_nVolumeTraded: 0,
      m_nOrderStatus: 50,
      m_strOrderSysID: '123456789',
    },
  },
};

function money(value) {
  if (value === null || value === undefined || value === '') return '--';
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  return number.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function plain(value) {
  if (value === null || value === undefined || value === '') return '--';
  return String(value);
}

function esc(value) {
  return plain(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

const ORDER_STATUS_MAP = {
  '48': '未报',
  '49': '待报',
  '50': '已报',
  '51': '已报待撤',
  '52': '部成待撤',
  '53': '部撤',
  '54': '已撤',
  '55': '部成',
  '56': '已成',
  '57': '废单',
};

const SUBMIT_STATUS_MAP = {
  '48': '已经提交',
  '49': '撤单已经提交',
  '50': '修改已经提交',
  '51': '已经接受',
  '52': '报单已经被拒绝',
  '53': '撤单已经被拒绝',
  '54': '改单已经被拒绝',
};

const LOCAL_STATUS_MAP = {
  submitted: '已提交',
  cancel_requested: '撤单已提交',
};

function hasValue(value) {
  return value !== null && value !== undefined && value !== '';
}

function mappedStatus(value, map) {
  if (!hasValue(value)) return '';
  const text = String(value).trim();
  return LOCAL_STATUS_MAP[text] || map[text] || text;
}

function signedClass(value) {
  const number = typeof value === 'string'
    ? Number.parseFloat(value.replace(/,/g, '').replace(/%$/, ''))
    : Number(value);
  if (!Number.isFinite(number) || number === 0) return '';
  return number > 0 ? 'positive' : 'negative';
}

function nowText() {
  return new Date().toLocaleString('zh-CN', { hour12: false });
}

function pad2(value) {
  return String(value).padStart(2, '0');
}

function formatDateTime(date) {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) return '';
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}:${pad2(date.getSeconds())}`;
}

function parseCompactDateTime(value) {
  const text = String(value || '').trim();
  let match = text.match(/^(\d{4})(\d{2})(\d{2})\s+(\d{2}):(\d{2}):(\d{2})$/);
  if (!match) {
    match = text.match(/^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})$/);
  }
  if (!match) return '';
  const [, year, month, day, hour, minute, second] = match;
  return `${year}-${month}-${day} ${hour}:${minute}:${second}`;
}

function formatQuoteTime(value, event) {
  if (value !== null && value !== undefined && value !== '') {
    if (typeof value === 'number' && Number.isFinite(value)) {
      return formatDateTime(new Date(value > 100000000000 ? value : value * 1000));
    }
    const text = String(value).trim();
    const compact = parseCompactDateTime(text);
    if (compact) return compact;
    if (/^\d+$/.test(text)) {
      const number = Number(text);
      if (Number.isFinite(number)) {
        return formatDateTime(new Date(text.length >= 13 ? number : number * 1000));
      }
    }
    const parsed = new Date(text);
    const formatted = formatDateTime(parsed);
    if (formatted) return formatted;
    return text;
  }
  if (event && event.received_at) {
    return formatDateTime(new Date(Number(event.received_at) * 1000));
  }
  return formatDateTime(new Date());
}

function normalizeApiBaseUrl(value) {
  value = String(value || '').trim();
  if (!value) return window.location.origin;
  if (!/^https?:\/\//i.test(value)) value = `http://${value}`;
  try {
    const url = new URL(value);
    return url.origin;
  } catch (error) {
    return window.location.origin;
  }
}

function isPrivateApiHost(host) {
  host = String(host || '').trim().toLowerCase();
  if (!host || host === 'localhost' || host === '::1' || host === '[::1]') return true;
  if (/^127\./.test(host)) return true;
  const parts = host.split('.').map((item) => Number(item));
  if (parts.length !== 4 || parts.some((item) => !Number.isInteger(item) || item < 0 || item > 255)) return false;
  return parts[0] === 10
    || parts[0] === 192 && parts[1] === 168
    || parts[0] === 172 && parts[1] >= 16 && parts[1] <= 31
    || parts[0] === 169 && parts[1] === 254;
}

function apiBaseUrlForPage(value) {
  const configured = normalizeApiBaseUrl(value);
  const page = normalizeApiBaseUrl(window.location.origin);
  try {
    const configuredUrl = new URL(configured);
    const pageUrl = new URL(page);
    // A saved LAN address belongs to the machine that last ran Web. When the
    // page is opened from another private/loopback address, follow the current
    // page so changing the host IP does not leave the tester pointing at the
    // old machine. Public/explicit remote URLs remain user-configurable.
    if (isPrivateApiHost(configuredUrl.hostname)
        && isPrivateApiHost(pageUrl.hostname)
        && configuredUrl.hostname !== pageUrl.hostname) {
      return page;
    }
  } catch (error) {
    return page;
  }
  return configured;
}

function currentApiBaseUrl() {
  const input = $('apiBaseUrlInput');
  if (input && input.value.trim()) return apiBaseUrlForPage(input.value);
  return normalizeApiBaseUrl(window.location.origin);
}

function apiUrl(path) {
  return `${currentApiBaseUrl()}${path}`;
}

function apiWsUrl(path, options = {}) {
  const base = new URL(currentApiBaseUrl());
  base.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:';
  const url = new URL(`${base.protocol}//${base.host}${path}`);
  const token = state.webAuthToken || '';
  if (options.preferApiKey && state.apiKey) {
    url.searchParams.set('apikey', state.apiKey);
  } else if (webAuthEnabled() && token) {
    url.searchParams.set('web_token', token);
  } else if (state.apiKey) {
    url.searchParams.set('apikey', state.apiKey);
  }
  return url.toString();
}

function logAccountContext(data = {}, identity = null) {
  const type = identity?.[1] || data.account_type || selectedAccountType();
  const bridge = identity?.[2] || data.bridge_id || selectedBridge();
  const key = identity?.[0] || data.account_key
    || (data.account_id ? makeAccountKey(data.account_id, type, bridge) : selectedAccountKey());
  const config = findAccountConfigByKey(key);
  const id = data.account_id || config?.account_id || (identity ? String(key).split(':').pop() : selectedAccount());
  return {
    key, id, type, bridge, channel: identity?.[3] || '',
    label: [config?.display_name || config?.account_name, id, accountTypeLabel(type)].filter(Boolean).join(' · '),
  };
}

function syncActivityLogContext() {
  window.CfquantActivityLog?.setContext({ view: state.currentView, account: logAccountContext() });
}

function log(message, data, options = {}) {
  const category = options.category || (/回调/.test(message) ? 'callbacks'
    : /(?:资产|持仓|委托|成交)(?:查询|刷新)|账户缓存|账号数据/.test(message) ? 'account'
      : /委托|撤单/.test(message) ? 'trade' : 'system');
  const account = options.account || (category !== 'system' || data?.account_key || data?.account_id
    ? logAccountContext(data || {}) : {});
  window.CfquantActivityLog?.add(message, data, { ...options, category, account });
}

function logRequestError(message, error, data = {}, options = {}) {
  // refreshAccount records transport failures with the request's original
  // account. Its callers must not report them again as callback/order failures.
  if (error.accountQueryLogged) return;
  log(message, { ...data, error: error.message }, options);
}

function setBindingNotice(message = '', level = 'info', options = {}) {
  const nodes = [$('bindingPageNotice'), $('bindingSaveStatus')].filter(Boolean);
  if (!nodes.length) return;
  if (state.bindingNoticeTimer) {
    window.clearTimeout(state.bindingNoticeTimer);
    state.bindingNoticeTimer = null;
  }
  const safeLevel = ['info', 'success', 'warn', 'error', 'busy'].includes(level) ? level : 'info';
  nodes.forEach((node) => {
    node.textContent = message || '';
    node.classList.toggle('hidden', !message);
    ['is-info', 'is-success', 'is-warn', 'is-error', 'is-busy'].forEach((name) => node.classList.remove(name));
    if (message) node.classList.add(`is-${safeLevel}`);
  });
  if (message && options.autoHide !== false) {
    state.bindingNoticeTimer = window.setTimeout(() => setBindingNotice(''), options.duration || 6500);
  }
}

function setBindingSaveBusy(isBusy, text = '保存中...') {
  state.bindingSaveBusy = !!isBusy;
  const form = $('bindingForm');
  const submitBtn = form ? form.querySelector('button[type="submit"]') : null;
  if (submitBtn) {
    if (!submitBtn.dataset.defaultText) submitBtn.dataset.defaultText = submitBtn.textContent || '保存绑定';
    submitBtn.disabled = !!isBusy;
    submitBtn.textContent = isBusy ? text : submitBtn.dataset.defaultText;
  }
  const savePairBtn = $('savePairBtn');
  if (savePairBtn) {
    if (!savePairBtn.dataset.defaultText) savePairBtn.dataset.defaultText = savePairBtn.textContent || '保存当前账号';
    savePairBtn.disabled = !!isBusy;
    savePairBtn.textContent = isBusy ? text : savePairBtn.dataset.defaultText;
  }
}

function bindingMarketRouteHasMissingDir(enabled, routes = {}) {
  if (!enabled) return false;
  return ['SH', 'SZ'].some((market) => !String(routes[market] && routes[market].qmt_dir || '').trim());
}

function syncAdvancedQmtDirField(inputId, mode) {
  const input = $(inputId);
  if (!input) return;
  const field = input.closest('.field');
  const advanced = isAdvancedTransportMode(mode);
  if (field) field.classList.toggle('hidden', !advanced);
  input.required = advanced;
  if (inputId === 'bindingQmtTradeDir') {
    $('bindingAdvancedTransportField')?.classList.toggle('hidden', !advanced);
    if ($('bindingAdvancedTransport')) $('bindingAdvancedTransport').value = mode === 'socket' ? 'socket' : 'ctypes';
    const socket = normalizeTransportMode(mode) === 'socket';
    const runtime = $('bindingRuntimeSettings');
    if (runtime) runtime.classList.toggle('hidden', socket);
    if ($('bindingQmtTimerInterval')) $('bindingQmtTimerInterval').disabled = socket;
    if ($('bindingQmtLogEnabled')) $('bindingQmtLogEnabled').disabled = socket;
    const label = $('bindingQmtDir')?.closest('.field')?.querySelector(':scope > span');
    if (label?.firstChild) label.firstChild.textContent = advanced
      ? '普通端 QMT 目录（行情与回调）' : 'QMT 安装目录或核心目录';
  }
}

function fillBindingRuntimeSettings(settings) {
  const value = settings || {};
  if ($('bindingQmtTimerInterval')) $('bindingQmtTimerInterval').value = String(value.timer_interval_ms ?? 1);
  const enabled = settings === undefined ? false : value.log_enabled;
  if ($('bindingQmtLogEnabled')) $('bindingQmtLogEnabled').value = enabled === true ? 'on' : enabled === false ? 'off' : 'inherit';
}

function readBindingRuntimeSettings(form) {
  const raw = String(form.qmt_timer_interval_ms.value).trim();
  const interval = Number(raw);
  if (!raw || !Number.isInteger(interval) || interval < 1 || interval > 1000) return null;
  const choice = form.qmt_log_enabled.value;
  return { timer_interval_ms: interval, log_enabled: choice === 'inherit' ? null : choice === 'on' };
}

function setBindingVmSettingsOpen(open) {
  $('bindingVmSettingsBody')?.classList.toggle('hidden', !open);
  const button = $('bindingVmSettingsToggle');
  if (button) {
    button.setAttribute('aria-expanded', String(!!open));
    button.textContent = open ? '收起设置' : '设置';
  }
}

function syncBindingVmSettingsSummary() {
  const enabled = [];
  if ($('bindingDisableVm')?.checked) enabled.push('虚拟机检测适配：开启');
  if ($('bindingInjectMac')?.checked) enabled.push('MAC 注入：开启');
  if ($('bindingVmSettingsSummary')) $('bindingVmSettingsSummary').textContent = enabled.join(' · ') || '两项均关闭';
}

function fillBindingVmSettings(settings) {
  const value = settings || {};
  if ($('bindingDisableVm')) $('bindingDisableVm').checked = value.disable_vm === true;
  if ($('bindingInjectMac')) $('bindingInjectMac').checked = value.inject_mac === true;
  if ($('bindingMacAddress')) $('bindingMacAddress').value = value.mac_address || '';
  if ($('bindingForm')) $('bindingForm').dataset.qmtVmConfigured = settings ? 'true' : 'false';
  setBindingVmSettingsOpen(false);
  syncBindingVmSettingsSummary();
}

function readBindingVmSettings() {
  const mac = String($('bindingMacAddress')?.value || '').trim().toUpperCase().replace(/:/g, '-');
  const settings = { disable_vm: !!$('bindingDisableVm')?.checked,
    inject_mac: !!$('bindingInjectMac')?.checked, mac_address: mac };
  const octets = mac.split('-').map(value => parseInt(value, 16));
  if ((mac && (!/^(?:[0-9A-F]{2}-){5}[0-9A-F]{2}$/.test(mac)
      || (octets[0] & 1) || !octets.some(value => value))) || (settings.inject_mac && !mac)) {
    setBindingVmSettingsOpen(true);
    setBindingNotice('请填写有效的非零单播 MAC 地址，例如 02-11-22-33-44-55。', 'error', { autoHide: false });
    revealBindingControl($('bindingMacAddress'));
    $('bindingMacAddress')?.focus();
    return null;
  }
  return settings;
}

function verifySavedBindingVmSettings(account, requested) {
  const saved = account?.qmt_vm;
  if (!saved && !requested.disable_vm && !requested.inject_mac && !requested.mac_address
      && $('bindingForm')?.dataset.qmtVmConfigured !== 'true') return;
  if (!saved || ['disable_vm', 'inject_mac', 'mac_address'].some(key => saved[key] !== requested[key])) {
    throw new Error('虚拟机与 MAC 设置未被后端保存，请重启 Web 后端后重新保存。');
  }
}

function qmtDirsAreSame(first, second) {
  const normalize = (value) => qmtDeploymentPath(value).replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase();
  return normalize(first) && normalize(first) === normalize(second);
}

function bindingQmtAutoLoginSettingsEnabled() {
  const form = $('bindingForm');
  if (!form || !form.qmt_auto_login) return;
  return !!form.qmt_auto_login.checked;
}

function syncBindingQmtAutoLoginSettingsVisibility() {
  const panel = $('bindingQmtAutoLoginSettings');
  const enabled = bindingQmtAutoLoginSettingsEnabled();
  if (panel) panel.classList.toggle('hidden', !enabled);
  const hint = $('bindingQmtAutoLoginHint');
  if (hint) hint.textContent = enabled
    ? '建议保持勾选，让项目自动启动 QMT，并在交易日按设定时间重启，减少忘记启动或长期运行带来的连接问题。'
    : '提醒：尚未开启自动启动和交易日重启，需自行启动并维护 QMT。建议勾选上方选项，由项目自动管理启动与重启。';
  syncQmtLoginCredentialFields('binding');
}

function addBindingQmtRestartTime(value = '') {
  const list = $('bindingQmtRestartTimes');
  if (!list) return;
  const row = document.createElement('div');
  row.className = 'binding-qmt-restart-row';
  const input = document.createElement('input');
  input.type = 'time';
  input.className = 'binding-qmt-restart-time';
  input.value = normalizeQmtRestartTimes([value])[0] || '';
  const remove = document.createElement('button');
  remove.type = 'button';
  remove.textContent = '删除';
  remove.dataset.action = 'remove-qmt-restart-time';
  row.appendChild(input);
  row.appendChild(remove);
  list.appendChild(row);
}

function renderBindingQmtRestartTimes(times = []) {
  const list = $('bindingQmtRestartTimes');
  if (!list) return;
  list.innerHTML = '';
  normalizeQmtRestartTimes(times).forEach((timeValue) => addBindingQmtRestartTime(timeValue));
}

function readBindingQmtRestartTimes(form = $('bindingForm')) {
  const source = form || document;
  return normalizeQmtRestartTimes(Array.from(source.querySelectorAll('.binding-qmt-restart-time')).map((input) => input.value));
}

function readBindingQmtAutoLoginSettings(form = $('bindingForm')) {
  const enabled = !!(form && form.qmt_auto_login && form.qmt_auto_login.checked);
  const result = {
    enabled,
    auto_fill_credentials: qmtAutoFillCredentials('binding'),
    restart_times: enabled ? readBindingQmtRestartTimes(form) : [],
  };
  const autoUpdate = $('bindingQmtAutoUpdate');
  const environment = $('bindingQmtLoginEnvironment');
  if (environment) result.login_environment = environment.value;
  if (autoUpdate?.checked || autoUpdate?.dataset.configured === 'true') result.auto_update = !!autoUpdate.checked;
  const account = form.qmt_login_account ? form.qmt_login_account.value.trim() : '';
  if (result.auto_fill_credentials && (account || form.dataset.qmtLoginAccount)) result.login_account = account;
  const password = enteredQmtLoginPassword('binding');
  if (enabled && result.auto_fill_credentials && password) result.password = password;
  return result;
}

function fillBindingQmtLoginCredentials(settings = {}) {
  const form = $('bindingForm');
  if (!form) return;
  const environment = $('bindingQmtLoginEnvironment');
  if (environment) environment.value = settings.login_environment || 'live';
  form.dataset.qmtLoginAccount = settings.login_account || '';
  fillQmtLoginCredentials('binding', settings, form.qmt_dir ? form.qmt_dir.value : '', form.dataset.accountKey);
}

function inheritSharedQmtLogin() {
  const form = $('bindingForm');
  if (!form?.qmt_dir?.value) return;
  const directory = form.qmt_dir.value;
  const rows = Object.values(state.accountConfigs || {});
  const existing = rows.find(row => row.account_id === form.account_id.value.trim()
    && normalizeAccountType(row.account_type) === normalizeAccountType(form.account_type.value)
    && row.qmt_dir && qmtDirsAreSame(row.qmt_dir, directory));
  if (existing) return;
  const peers = rows.filter(row => configBool(row.enabled, true) && row.qmt_dir && qmtDirsAreSame(row.qmt_dir, directory));
  const owner = peers.find(row => peers.some(peer => peer.qmt_terminal_owner_key === row.account_key)) || peers[0];
  if (!owner) return;
  const settings = normalizeQmtAutoLoginSettings(owner.qmt_auto_login || {});
  form.qmt_auto_login.checked = settings.enabled;
  renderBindingQmtRestartTimes(settings.restart_times);
  fillBindingQmtLoginCredentials(settings);
  fillBindingVmSettings(owner.qmt_vm);
  syncBindingQmtAutoLoginSettingsVisibility();
  const hint = $('bindingQmtAutoLoginHint');
  if (hint) hint.textContent = '共用已有 QMT 的登录和重启设置。保存后统一重启，该目录下所有账号会短暂断开。';
}

function fillQmtLoginCredentials(prefix, settings = {}, directory = '', accountKey = '') {
  const autoFill = $(`${prefix}QmtAutoFillCredentials`);
  if (autoFill) autoFill.checked = configBool(settings.auto_fill_credentials, true);
  const autoUpdate = $(`${prefix}QmtAutoUpdate`);
  if (autoUpdate) {
    autoUpdate.checked = configBool(settings.auto_update, false);
    autoUpdate.dataset.configured = Object.prototype.hasOwnProperty.call(settings, 'auto_update') ? 'true' : 'false';
  }
  const account = $(`${prefix}QmtLoginAccount`);
  const password = $(`${prefix}QmtLoginPassword`);
  if (account) account.value = settings.login_account || '';
  if (password) {
    resetQmtLoginPassword(prefix);
    password.dataset.saved = settings.password_saved ? 'true' : 'false';
    password.dataset.savedAccount = settings.login_account || '';
    password.dataset.savedDirectory = directory;
    password.dataset.savedAccountKey = accountKey || '';
  }
  syncQmtLoginCredentialFields(prefix);
}

function canReuseQmtLoginPassword(prefix, account, directory) {
  const input = $(`${prefix}QmtLoginPassword`);
  return !!(input && input.dataset.saved === 'true' && account
    && account === input.dataset.savedAccount && directory
    && qmtDirsAreSame(directory, input.dataset.savedDirectory));
}

function qmtAutoFillCredentials(prefix) {
  return $(`${prefix}QmtAutoFillCredentials`)?.checked !== false;
}

function syncQmtLoginCredentialFields(prefix) {
  const autoStart = !!($(`${prefix}QmtAutoLogin`) && $(`${prefix}QmtAutoLogin`).checked);
  const autoFill = $(`${prefix}QmtAutoFillCredentials`);
  if (autoFill) autoFill.disabled = !autoStart;
  const autoUpdate = $(`${prefix}QmtAutoUpdate`);
  if (autoUpdate) autoUpdate.disabled = !autoStart;
  const enabled = autoStart && qmtAutoFillCredentials(prefix);
  const account = $(`${prefix}QmtLoginAccount`);
  const password = $(`${prefix}QmtLoginPassword`);
  const directory = $(`${prefix}QmtDir`);
  const saved = canReuseQmtLoginPassword(prefix, account ? account.value.trim() : '', directory ? directory.value : '');
  if (account) {
    account.disabled = !enabled;
    account.setAttribute('aria-required', String(enabled));
  }
  if (password) {
    password.disabled = !enabled;
    password.setAttribute('aria-required', String(enabled && !saved));
    password.placeholder = saved ? '留空保留已保存的密码' : '自动输入时必填，本机加密保存';
  }
  const hint = $(`${prefix}QmtPasswordStatus`);
  if (hint) hint.textContent = !qmtAutoFillCredentials(prefix)
    ? '已关闭自动输入，不需要填写登录账号和密码。请确认 QMT 自身能够自动登录；仅记住密码时仍需手动点击登录。'
    : saved
    ? '已保存加密密码，可点击查看；账号和目录不变时可留空，填写新密码则替换。'
    : '启用自动输入时必须填写登录账号和密码；密码加密保存，默认隐藏。';
  syncQmtPasswordToggle(prefix);
  renderQmtDependencyStatus();
}

function enteredQmtLoginPassword(prefix) {
  const input = $(`${prefix}QmtLoginPassword`);
  return input && input.dataset.revealedSaved !== 'true' ? input.value : '';
}

function resetQmtLoginPassword(prefix) {
  const input = $(`${prefix}QmtLoginPassword`);
  if (!input) return;
  input._qmtRevealGeneration = (input._qmtRevealGeneration || 0) + 1;
  input.dataset.revealedSaved = 'false';
  input.dataset.loading = 'false';
  input.value = '';
  input.type = 'password';
  syncQmtPasswordToggle(prefix);
}

function syncQmtPasswordToggle(prefix) {
  const input = $(`${prefix}QmtLoginPassword`);
  const button = $(`${prefix}QmtPasswordToggle`);
  if (!input || !button) return;
  const account = $(`${prefix}QmtLoginAccount`);
  const directory = $(`${prefix}QmtDir`);
  const saved = canReuseQmtLoginPassword(prefix, account ? account.value.trim() : '', directory ? directory.value : '');
  button.disabled = input.disabled || input.dataset.loading === 'true' || (!input.value && !saved);
  button.textContent = input.dataset.loading === 'true' ? '读取中…'
    : input.type === 'text' ? '隐藏密码' : !input.value && saved ? '查看已保存密码' : '显示密码';
  button.setAttribute('aria-pressed', String(input.type === 'text'));
}

async function toggleQmtLoginPassword(prefix) {
  const input = $(`${prefix}QmtLoginPassword`);
  if (!input || input.disabled || input.dataset.loading === 'true') return;
  if (input.type === 'text') {
    if (input.dataset.revealedSaved === 'true') resetQmtLoginPassword(prefix);
    else input.type = 'password';
  } else if (input.value) {
    input.type = 'text';
  } else {
    const account = $(`${prefix}QmtLoginAccount`).value.trim();
    const directory = $(`${prefix}QmtDir`).value;
    if (!canReuseQmtLoginPassword(prefix, account, directory)) return;
    const generation = input._qmtRevealGeneration;
    input.dataset.loading = 'true';
    syncQmtPasswordToggle(prefix);
    try {
      const data = await api('/api/account-config/qmt-password', {
        method: 'POST', cache: 'no-store',
        body: JSON.stringify({account_key: input.dataset.savedAccountKey, login_account: account, qmt_dir: directory}),
      });
      // An old response must never repopulate a closed/reopened or edited form.
      if (generation !== input._qmtRevealGeneration) return;
      if ($(`${prefix}QmtLoginAccount`).value.trim() !== account
          || !qmtDirsAreSame($(`${prefix}QmtDir`).value, directory)) return;
      if (!data.password) throw new Error('该绑定尚未保存 QMT 登录密码。');
      input.value = data.password;
      input.dataset.revealedSaved = 'true';
      input.type = 'text';
    } catch (error) {
      if (generation !== input._qmtRevealGeneration) return;
      const hint = $(`${prefix}QmtPasswordStatus`);
      if (hint) hint.textContent = error.message || '读取密码失败，请重新填写并保存。';
    } finally {
      if (generation === input._qmtRevealGeneration) input.dataset.loading = 'false';
      syncQmtPasswordToggle(prefix);
    }
  }
  syncQmtPasswordToggle(prefix);
}

function qmtLoginValidationError(prefix, settings, directory) {
  if (!settings.enabled) return '';
  if (configBool(settings.auto_fill_credentials, true) === false) {
    if (directory) return '';
    $(`${prefix}QmtDir`)?.focus();
    return '开启 QMT 自动重启时必须填写 QMT 目录。';
  }
  if (state.qmtLoginDependencies?.ok === false) {
    return '自动登录组件不可用，请先修复并重新检测，或点击“改为手动登录”后保存。';
  }
  const account = String(settings.login_account || '').trim();
  let field = '', message = '';
  if (!directory) {
    field = 'QmtDir'; message = '开启 QMT 自动重启时必须填写 QMT 目录。';
  } else if (!account) {
    field = 'QmtLoginAccount'; message = '开启 QMT 自动重启时必须填写 QMT 登录账号。';
  } else if (!enteredQmtLoginPassword(prefix) && !canReuseQmtLoginPassword(prefix, account, directory)) {
    field = 'QmtLoginPassword'; message = '开启 QMT 自动重启时必须填写 QMT 登录密码；更换账号或目录后请重新填写密码。';
  }
  if (field && $(`${prefix}${field}`)) $(`${prefix}${field}`).focus();
  return message;
}

function editableInstallDependencyWarning(install) {
  const requirements = install && install.requirements_install ? install.requirements_install : {};
  return !!(
    install
    && (
      install.requirements_failed
      || install.dependency_install_skipped
      || (requirements.attempted && requirements.ok === false)
    )
  );
}

function editableInstallSummaryText(payload) {
  const install = payload && payload.editable_install ? payload.editable_install : {};
  if (!install.attempted) return '';
  if (!install.ok) return install.message ? `Python SDK 更新失败：${install.message}` : 'Python SDK 更新失败';
  const version = install.installed_version ? `安装后版本 ${install.installed_version}` : '安装后版本已刷新';
  const details = install.python_executable ? `已在 ${install.python_executable} 中安装当前 cfquant 版本，${version}` : version;
  const dependencyWarning = editableInstallDependencyWarning(install)
    ? '；依赖更新失败已跳过，请在完全退出 QMT/Python 后补跑依赖更新'
    : '';
  return `Python SDK 已更新（${details}${dependencyWarning}）`;
}

function qmtCoreDeploySummaryText(deploy) {
  const summary = deploy && deploy.summary ? deploy.summary : null;
  if (!summary) return '';
  return String(summary.message || '').trim();
}

function qmtCoreDeployHasIssues(deploy) {
  const summary = deploy && deploy.summary ? deploy.summary : null;
  return !!(summary && (summary.error_count || summary.warning_count));
}

function qmtCoreDeployLogPayload(deploy) {
  if (!deploy || typeof deploy !== 'object') return null;
  return {
    summary: deploy.summary || null,
    results: (deploy.results || []).map((item) => ({
      qmt_role: item.qmt_role || '',
      market: item.market || '',
      bridge_id: item.bridge_id || '',
      qmt_dir: item.configured_dir || item.qmt_dir || '',
      python_dir: item.python_dir || '',
      current_core: item.current_core || '',
      updated: !!item.updated,
      skipped: !!item.skipped,
      error: item.error || '',
      warning: item.warning || '',
    })),
  };
}

function mountQmtStrategySettings() {
  ['binding', 'setup', 'onboarding'].forEach((prefix) => {
    const target = $(`${prefix}StrategySettings`);
    if (!target) return;
    target.innerHTML = `
      <input id="${prefix}StrategyEnabled" type="checkbox" checked hidden>
      <p class="metric-note wide">自动导入并管理 QMT 策略，保存绑定后自动配置。</p>
      <label class="field"><span>策略运行环境</span><select id="${prefix}StrategyRunMode"><option value="1" selected>实盘运行</option><option value="0">模拟运行</option></select></label>
      <label class="toggle"><input id="${prefix}StrategyAutorun" type="checkbox" checked><span>QMT 启动后自动运行</span></label>
      <input id="${prefix}StrategyStock" type="hidden" value="SH000300">
      <small class="wide">系统自动识别 QMT 账号。新装 QMT 启用自动启动、自动输入账号密码及策略管理后，会自动完成首次登录、退出、账户识别和重新启动。</small>`;
    const toggle = $(`${prefix}StrategyEnabled`);
    toggle.addEventListener('change', () => syncQmtStrategyControls(prefix));
  });
}

function syncQmtStrategyControls(prefix) {
  const target = $(`${prefix}StrategySettings`);
  const toggle = $(`${prefix}StrategyEnabled`);
  if (!target || !toggle) return;
  // Strategy management is mandatory, including restored drafts from older pages.
  toggle.checked = true;
  target.querySelectorAll('input, select').forEach((input) => {
    if (input !== toggle) input.disabled = !toggle.checked;
  });
}

function fillQmtStrategySettings(prefix, settings) {
  if (!$(`${prefix}StrategyEnabled`)) return;
  const value = settings || {};
  $(`${prefix}StrategyEnabled`).checked = true;
  $(`${prefix}StrategyRunMode`).value = value.live !== false ? '1' : '0';
  $(`${prefix}StrategyAutorun`).checked = value.autorun !== false;
  $(`${prefix}StrategyStock`).value = value.stock || 'SH000300';
  // Preserve existing overrides without asking users to edit internal account identifiers.
  $(`${prefix}StrategySettings`).legacyAccountKeys = { ...(value.account_keys || {}) };
  syncQmtStrategyControls(prefix);
}

function readQmtStrategySettings(prefix) {
  const toggle = $(`${prefix}StrategyEnabled`);
  if (!toggle) return undefined;
  return {
    enabled: true,
    live: $(`${prefix}StrategyRunMode`).value === '1',
    autorun: $(`${prefix}StrategyAutorun`).checked,
    stock: $(`${prefix}StrategyStock`).value.trim() || 'SH000300',
    account_keys: { ...($(`${prefix}StrategySettings`).legacyAccountKeys || {}) },
  };
}

function qmtStrategyDeploySummary(deploy) {
  if (!deploy) return '';
  if (deploy.error) return strategyDeployTopLevelDetail(deploy);
  return (deploy.targets || []).map((target) => strategyDeployTargetDetail(target)).join('；') || deploy.message || '';
}

function bindingSaveSummary({
  accountId,
  accountType,
  displayName,
  mode,
  qmtDir,
  qmtTradeDir,
  dataProvider,
  enabled = true,
  qmtAutoLogin = false,
  marketRoutingEnabled,
  marketBridges,
  legacyFallback,
  qmtCoreDeploy,
  qmtStrategyDeploy,
} = {}) {
  const name = displayName ? `${displayName} / ${accountId}` : accountId;
  const parts = [
    `绑定已保存：${name || '未命名账号'}`,
    accountTypeLabel(accountType || 'STOCK'),
    `${transportModeLabel(mode || 'ctypes', true)}模式`,
  ];
  if (!configBool(enabled, true)) parts.push('已禁用，不参与路由');
  if (marketRoutingEnabled) {
    const missing = ['SH', 'SZ'].filter((market) => !String(marketBridges && marketBridges[market] && marketBridges[market].qmt_dir || '').trim());
    parts.push(missing.length && !qmtDir ? '市场路由已启用，请填写主 QMT 目录' : '市场路由已启用，SH/SZ 分别运行独立策略');
  } else {
    parts.push(qmtDir ? 'QMT目录已记录' : 'QMT目录未填写');
  }
  if (isAdvancedTransportMode(mode)) {
    parts.push(qmtDir && qmtTradeDir ? '高级模式两个 QMT 目录已记录' : '高级模式需要两个 QMT 目录');
  }
  if (qmtAutoLogin) parts.push('QMT 自动启动已启用');
  if (dataProvider) parts.push('共享行情源');
  if (legacyFallback) parts.push('后端使用兼容保存，重启 Web 后可保存完整运行配置');
  const deployMessage = qmtCoreDeploySummaryText(qmtCoreDeploy);
  if (deployMessage) parts.push(deployMessage);
  const strategyMessage = qmtStrategyDeploySummary(qmtStrategyDeploy);
  if (strategyMessage) parts.push(strategyMessage);
  return parts.join('，');
}

async function api(path, options = {}) {
  const headers = { 'Content-Type': 'application/json' };
  Object.assign(headers, authHeaders());
  const response = await fetch(path, {
    headers,
    ...options,
  });
  const payload = await response.json();
  if (response.status === 401 && webAuthEnabled()) {
    clearWebAuthToken();
    showWebAuthOverlay('请先登录');
  }
  if (!payload.ok) {
    const error = new Error(payload.error || `HTTP ${response.status}`);
    error.status = response.status;
    error.payload = payload;
    throw error;
  }
  return payload.data;
}

function versionCompareText(value, remoteError = '') {
  if (value === 'same') return '已是最新';
  if (value === 'newer' || value === 'different') return '发现新版本';
  if (value === 'older') return '本地版本较新';
  if (remoteError) return '远端检查失败';
  return '未检查远端';
}

function projectVersionClass(info) {
  if (state.versionCheckInFlight) return 'status-checking';
  const remote = info && info.remote ? info.remote : {};
  if (remote.error) return 'status-error';
  const comparison = info && info.comparison ? info.comparison : 'unknown';
  if (comparison === 'same') return 'status-same';
  if (comparison === 'newer') return 'status-newer';
  if (comparison === 'different') return 'status-different';
  if (comparison === 'older') return 'status-older';
  return 'status-unknown';
}

function renderVersionLog(changelog, title) {
  const info = changelog || {};
  const items = Array.isArray(info.items) ? info.items : [];
  const version = info.version ? ` / ${info.version}` : '';
  if (!items.length) {
    return `<section class="version-log"><span>${esc(title)}${esc(version)}</span><ul><li>暂无更新日志</li></ul></section>`;
  }
  return `<section class="version-log"><span>${esc(title)}${esc(version)}</span><ul>${items.map((item) => `<li>${esc(item)}</li>`).join('')}</ul></section>`;
}

function qmtRuntimeLabel(report = {}) {
  if (report.reported && report.version) return report.version;
  if (report.has_report) return '未运行';
  return '未上报';
}

function qmtKnownVersion(info = {}, report = {}) {
  return info.latest_qmt_core_version
    || info.qmt_builtin_version
    || report.saved_core_version
    || report.saved_version
    || (report.has_report ? report.version : '')
    || '';
}

function qmtKnownDetail(report = {}) {
  const reportedAt = report.reported_at_text || report.saved_reported_at_text || '--';
  if (report.reported && report.version) {
    return `当前在线，上报时间 ${reportedAt}。`;
  }
  if (report.has_report && report.version) {
    return `最近一次上报 ${reportedAt}，当前上报已过期，仅用于版本识别和对比。`;
  }
  return '尚未保存 QMT 内置核心版本；运行 QMT 桥接脚本后会自动记录。';
}

function qmtRuntimeDetail(report = {}) {
  const reportedAt = report.reported_at_text || report.saved_reported_at_text || '--';
  if (report.reported && report.version) {
    const source = report.source || 'QMT 运行时';
    const modeName = report.runtime_mode || report.mode || '';
    const mode = modeName ? ` / ${transportModeLabel(modeName) || modeName}` : '';
    const entry = report.entry_version
      ? ` / 入口 ${report.entry_script || 'QMT 脚本'} ${report.entry_version}`
      : (report.entry_script ? ` / 入口 ${report.entry_script}` : '');
    const checked = reportedAt !== '--' ? ` / ${reportedAt}` : '';
    return `来源：${source}${mode}${entry}${checked}`;
  }
  if (report.has_report && report.version) {
    return `最近已知版本 ${report.version}，上报时间 ${reportedAt}；当前未收到新的在线上报。`;
  }
  return report.message || '未收到 QMT 运行时版本上报，请先运行对应 QMT 桥接脚本后再查看。';
}

function projectUpdateBusy() {
  const operation = state.projectUpdateStatus && state.projectUpdateStatus.operation;
  return !!(state.projectUpdateBusy || (operation && operation.busy));
}

function renderProjectVersionLegacyRuntime(info) {
  state.versionInfo = info || state.versionInfo || null;
  const data = state.versionInfo || {};
  const qmtRuntime = data.qmt_runtime || data.qmt_saved_report || {};
  const qmtReported = Boolean(qmtRuntime.reported && qmtRuntime.version);
  const qmtSavedVersion = qmtKnownVersion(data, qmtRuntime);
  const qmtVersion = qmtSavedVersion || qmtRuntimeLabel(qmtRuntime);
  const webCoreVersion = data.core_version || data.current_version || (data.local && data.local.version) || '--';
  const serverFrontendVersion = data.frontend_version || data.web_version || '--';
  const browserFrontendVersion = FRONTEND_VERSION;
  const widget = $('versionWidget');
  const badge = $('versionBadge');
  const label = $('versionBadgeLabel');
  const latestLabel = $('versionBadgeLatestLabel');
  const badgeState = $('versionBadgeState');
  const badgeEntry = $('versionBadgeEntry');
  const badgeMeta = $('versionBadgeMeta');
  const checkState = $('versionCheckState');
  const body = $('versionPopoverBody');
  const alert = $('versionAlert');
  const runtimeEntryScript = qmtRuntime.entry_script || qmtRuntime.qmt_runtime_entry_script || '';
  const runtimeEntryVersion = qmtRuntime.entry_version || qmtRuntime.runtime_entry_version || qmtRuntime.qmt_runtime_entry_version || '';
  const runtimeMode = qmtRuntime.runtime_mode || qmtRuntime.mode || qmtRuntime.transport || '';
  const runtimeReportedAt = qmtRuntime.reported_at_text || qmtRuntime.saved_reported_at_text || '';
  const badgeStatusText = state.versionCheckInFlight
    ? '正在检查版本'
    : qmtReported
      ? 'QMT 正在运行'
      : (qmtSavedVersion ? '最近上报已过期' : '等待 QMT 上报');
  const badgeEntryText = runtimeEntryScript
    ? `入口 ${runtimeEntryScript}${runtimeEntryVersion ? ` / ${runtimeEntryVersion}` : ''}`
    : (qmtSavedVersion ? '未记录入口脚本' : '入口脚本待上报');
  const badgeMetaText = state.versionCheckInFlight
    ? '正在同步本地、QMT 和远端版本'
    : qmtReported
      ? (runtimeReportedAt ? `最近上报 ${runtimeReportedAt}` : '已收到运行时版本上报')
      : (qmtSavedVersion
        ? (runtimeReportedAt ? `最后上报 ${runtimeReportedAt}` : '保存的运行版本')
        : '运行 QMT 桥接脚本后会自动同步');
  if (label) label.textContent = qmtSavedVersion || '--';
  if (badgeState) badgeState.textContent = badgeStatusText;
  if (badgeEntry) badgeEntry.textContent = badgeEntryText;
  if (badgeMeta) {
    badgeMeta.textContent = badgeMetaText;
  }
  if (badge) {
    badge.setAttribute(
      'aria-label',
      `QMT 核心版本 ${qmtSavedVersion || '未上报'}，${badgeStatusText}。${badgeEntryText}`,
    );
  }
  const qmtComparison = data.qmt_version_comparison || data.qmt_runtime_comparison || data.qmt_saved_comparison || data.comparison;
  const qmtClassData = { ...data, comparison: qmtComparison, update_available: data.qmt_update_available };
  if (widget) {
    widget.classList.remove(
      'status-same',
      'status-newer',
      'status-different',
      'status-older',
      'status-error',
      'status-checking',
      'status-unknown',
    );
    widget.classList.add(state.versionCheckInFlight ? 'status-checking' : (qmtSavedVersion ? projectVersionClass(qmtClassData) : 'status-unknown'));
  }
  const remote = data.remote || {};
  const remoteVersionText = remote.web_version
    ? `${remote.version || remote.core_version || '--'} / ${remote.web_version}`
    : (remote.version || remote.core_version || '--');
  if (latestLabel) latestLabel.textContent = remoteVersionText;
  const compareText = versionCompareText(qmtComparison, remote.error);
  if (checkState) {
    checkState.textContent = state.versionCheckInFlight
      ? '正在检查'
      : (qmtSavedVersion ? compareText : '等待 QMT 上报');
  }
  if (alert) {
    const showAlert = !!(remote.error && !state.versionCheckInFlight);
    alert.classList.toggle('hidden', !showAlert);
    alert.textContent = showAlert ? `版本探测失败：${remote.error}` : '版本探测失败，不影响交易和行情功能';
    alert.title = showAlert ? remote.error : '';
  }
  if (!body) return;
  const local = data.local || {};
  const importedCoreVersion = data.imported_core_version || local.imported_version || '';
  const coreImportStale = Boolean(data.core_version_import_stale || local.import_stale);
  const runtimeDetail = qmtRuntimeDetail(qmtRuntime);
  const webDetail = coreImportStale
    ? `磁盘 ${webCoreVersion} / Web 进程 ${importedCoreVersion || '--'}，重启 Web 后端后生效`
    : `Web 后端 ${webCoreVersion} / 前端 ${browserFrontendVersion}`;
  const remoteDetail = remote.error
    ? `检查失败：${remote.error}`
    : remote.version
      ? remoteUpdateDetail(remote, data.repo_url || DEFAULT_UPDATE_REPO_URL)
      : '尚未检查官网版本';
  const actionBusy = state.versionCheckInFlight || projectUpdateBusy() || state.versionUpdateBusy;
  const updateDisabled = projectUpdateBusy() ? ' disabled' : '';
  const recheckDisabled = state.versionCheckInFlight ? ' disabled' : '';
  const displayCompareText = qmtSavedVersion ? compareText : '无法判断';
  const stateDetail = qmtReported
    ? (data.qmt_update_available ? '官网有不同的 QMT 核心版本，设置页可执行更新。' : '当前 QMT 运行时未发现需要更新。')
    : (qmtSavedVersion ? 'QMT 暂未在线，正在使用最近一次保存的内置版本做对比。' : '当前无法确认 QMT 内部实际加载版本，请先运行 QMT 桥接脚本。');
  const runtimeStateText = state.versionCheckInFlight
    ? '正在检查'
    : qmtReported
      ? '运行中'
      : (qmtSavedVersion ? '上次运行记录' : '未上报');
  const runtimeStateClass = state.versionCheckInFlight
    ? 'is-checking'
    : qmtReported
      ? 'is-ok'
      : (qmtSavedVersion ? 'is-stale' : 'is-wait');
  const runtimeModeText = runtimeMode ? (transportModeLabel(runtimeMode) || runtimeMode) : '--';
  const runtimeEntryText = runtimeEntryScript || '--';
  const runtimeEntryVersionText = runtimeEntryVersion || '--';
  const runtimeReportedText = runtimeReportedAt || '--';
  body.innerHTML = `
    <div class="version-primary-action">
      <button type="button" class="primary" data-version-action="project-update"${updateDisabled}>更新 Web</button>
    </div>
    <section class="version-runtime-hero ${runtimeStateClass}">
      <div class="version-runtime-head">
        <div>
          <span class="version-section-label">当前 QMT 运行时</span>
          <strong>${esc(runtimeStateText)}</strong>
        </div>
        <span class="version-runtime-status">${esc(qmtReported ? '在线上报' : (qmtSavedVersion ? '历史记录' : '等待连接'))}</span>
      </div>
      <div class="version-runtime-value">
        <span>核心版本</span>
        <strong>${esc(qmtVersion)}</strong>
      </div>
      <dl class="version-runtime-facts">
        <div><dt>入口脚本</dt><dd>${esc(runtimeEntryText)}</dd></div>
        <div><dt>入口版本</dt><dd>${esc(runtimeEntryVersionText)}</dd></div>
        <div><dt>运行模式</dt><dd>${esc(runtimeModeText)}</dd></div>
        <div><dt>最近上报</dt><dd>${esc(runtimeReportedText)}</dd></div>
      </dl>
      <p>${esc(runtimeDetail)}</p>
    </section>
    <section class="version-compare-section">
      <div class="version-section-head">
        <span>版本对比</span>
        <strong>${esc(state.versionCheckInFlight ? '检查中' : displayCompareText)}</strong>
      </div>
      <div class="version-compare-row">
        <div>
          <span>${esc(remoteUpdateSourceLabel(remote))}</span>
          <strong>${esc(remoteVersionText)}</strong>
        </div>
        <small>${esc(remoteDetail)}</small>
      </div>
      <div class="version-compare-row">
        <div>
          <span>Web 控制台</span>
          <strong>${esc(webCoreVersion)} / ${esc(browserFrontendVersion)}</strong>
        </div>
        <small>${esc(coreImportStale ? webDetail : '后端核心版本 / 浏览器前端版本')}</small>
      </div>
    </section>
    <details class="version-details">
      <summary>详细版本</summary>
      <div class="version-detail-list">
        <div><span>Web 项目</span><strong>${esc(webCoreVersion)}</strong><small>${esc(webDetail)}</small></div>
        <div><span>服务端前端</span><strong>${esc(serverFrontendVersion)}</strong><small>${esc(serverFrontendVersion !== browserFrontendVersion ? '浏览器可能仍在使用旧静态资源，建议强制刷新页面。' : '前后端静态资源版本一致。')}</small></div>
      </div>
      <div class="version-log-wrap">
        ${renderVersionLog(local.changelog, '当前更新日志')}
        ${remote.version || remote.error ? renderVersionLog(remote.changelog, `${remoteUpdateSourceLabel(remote)}更新日志`) : ''}
      </div>
    </details>
    <div class="version-actions">
      <button type="button" data-version-action="recheck"${recheckDisabled}>重新检查</button>
      <button type="button" data-version-action="qmt-update"${actionBusy ? ' disabled' : ''}>更新 QMT</button>
      <button type="button" data-version-action="open-update">更新设置</button>
    </div>
    <div class="version-action-status">${esc(state.versionCheckInFlight ? '正在连接官网和 QMT 运行时...' : stateDetail)}</div>`;
}

function renderProjectVersion(info) {
  state.versionInfo = info || state.versionInfo || null;
  const data = state.versionInfo || {};
  renderSystemInfo(data.system_info || null, data);
  const currentVersion = data.core_version || data.current_version || (data.local && data.local.version) || '--';
  const remote = data.remote || {};
  const latestVersion = remote.core_version || remote.version || '--';
  const comparison = data.core_comparison || (currentVersion !== '--' && currentVersion === latestVersion ? 'same' : data.comparison) || 'unknown';
  const webComparison = data.web_comparison || 'unknown';
  const checking = state.versionCheckInFlight;
  const coreUpdateAvailable = comparison === 'newer' || comparison === 'different';
  const webUpdateAvailable = webComparison === 'newer' || webComparison === 'different';
  const updateAvailable = coreUpdateAvailable || webUpdateAvailable;
  const remoteError = remote.error || '';
  const statusText = checking
    ? '正在检查版本'
    : (remoteError ? '版本检查失败'
      : (coreUpdateAvailable ? '发现新版本'
        : (webUpdateAvailable ? 'Web 版本有更新' : (comparison === 'same' ? '已是最新版本' : '版本信息'))));
  const statusClass = checking
    ? 'status-checking'
    : (remoteError ? 'status-error' : projectVersionClass({ ...data, comparison: webUpdateAvailable ? webComparison : comparison }));
  const widget = $('versionWidget');
  const badge = $('versionBadge');
  const label = $('versionBadgeLabel');
  const latestLabel = $('versionBadgeLatestLabel');
  const badgeState = $('versionBadgeState');
  const badgeEntry = $('versionBadgeEntry');
  const badgeMeta = $('versionBadgeMeta');
  const checkState = $('versionCheckState');
  const body = $('versionPopoverBody');
  const alert = $('versionAlert');

  if (label) label.textContent = currentVersion;
  if (latestLabel) latestLabel.textContent = latestVersion;
  if (badgeState) badgeState.textContent = statusText;
  if (badgeEntry) badgeEntry.textContent = coreUpdateAvailable || webUpdateAvailable ? '点击查看更新' : '点击查看版本';
  if (badgeMeta) {
    badgeMeta.textContent = checking
      ? '正在连接官网版本源'
      : (remoteError ? '稍后可重新检查'
        : (webUpdateAvailable && !coreUpdateAvailable ? '查看详情中的 Web 版本差异'
          : (latestVersion !== '--' ? `版本来源：${remoteUpdateSourceLabel(remote)}` : '点击检查最新版本')));
  }
  if (badge) badge.setAttribute('aria-label', `当前版本 ${currentVersion}，最新版本 ${latestVersion}，${statusText}`);
  if (checkState) checkState.textContent = statusText;
  if (widget) {
    widget.classList.remove(
      'status-same',
      'status-newer',
      'status-different',
      'status-older',
      'status-error',
      'status-checking',
      'status-unknown',
    );
    widget.classList.add(statusClass);
  }
  if (alert) {
    alert.classList.toggle('hidden', !remoteError || checking);
    alert.textContent = remoteError ? `版本探测失败：${remoteError}` : '版本探测失败，不影响交易和行情功能';
    alert.title = remoteError;
  }
  if (!body) return;

  const remoteDetail = remoteError
    ? `检查失败：${remoteError}`
    : (latestVersion !== '--' ? remoteUpdateDetail(remote, data.repo_url || DEFAULT_UPDATE_REPO_URL) : '尚未检查官网版本');
  const compareText = webUpdateAvailable && !coreUpdateAvailable ? 'Web 版本有更新' : projectUpdateCompareText(comparison, remoteError);
  const updateDisabled = projectUpdateBusy() || checking || remoteError || !updateAvailable ? ' disabled' : '';
  const recheckDisabled = checking ? ' disabled' : '';
  const heroClass = checking ? 'is-checking' : (remoteError ? 'is-wait' : (updateAvailable ? 'is-stale' : 'is-ok'));
  const changelog = remote.changelog || {};
  const bridgeId = selectedBridge();
  const runtimeInfo = state.qmtVersionInfo && state.qmtVersionInfo.bridge_id === bridgeId
    ? state.qmtVersionInfo : (data.bridge_id === bridgeId ? data : {});
  const runtime = runtimeInfo.qmt_runtime || {};
  const runtimeChecking = state.qmtVersionCheckPromise && state.qmtVersionCheckBridgeId === bridgeId;
  const runtimeError = state.qmtVersionInfo?.bridge_id === bridgeId ? state.qmtVersionError : '';
  const runtimeStatus = runtimeChecking ? '后台检查中' : qmtRuntimeLabel(runtime);
  const runtimeDetail = runtimeChecking
    ? '正在刷新 QMT 运行状态，版本检查结果已独立显示。'
    : (runtimeError || qmtRuntimeDetail(runtime));
  body.innerHTML = `
    <div class="version-primary-action">
      <button type="button" class="primary" data-version-action="project-update"${updateDisabled}>${updateAvailable ? '立即更新' : '暂无可用更新'}</button>
    </div>
    <section class="version-runtime-hero ${heroClass}">
      <div class="version-runtime-head">
        <div>
          <span class="version-section-label">版本信息</span>
          <strong>${esc(statusText)}</strong>
        </div>
        <span class="version-runtime-status">${esc(compareText)}</span>
      </div>
      <div class="version-runtime-value">
        <span>当前版本</span>
        <strong>${esc(currentVersion)}</strong>
      </div>
      <p>一次更新会替换完整项目，并把最新 cfquant 核心同步到所有已绑定的 QMT 目录。</p>
    </section>
    <section class="version-compare-section">
      <div class="version-section-head">
        <span>最新版本</span>
        <strong>${esc(latestVersion)}</strong>
      </div>
      <div class="version-compare-row">
        <div>
          <span>更新状态</span>
          <strong>${esc(compareText)}</strong>
        </div>
        <small>${esc(remoteDetail)}</small>
      </div>
      <div class="version-compare-row">
        <div><span>当前 Web 版本</span><strong>${esc(data.web_version || '--')}</strong></div>
        <small>当前服务加载的 Web 构建</small>
      </div>
      <div class="version-compare-row">
        <div><span>最新 Web 版本</span><strong>${esc(remote.web_version || '--')}</strong></div>
        <small>发布包中的 Web 构建</small>
      </div>
      <div class="version-compare-row" data-version-runtime>
        <div><span>QMT 运行时</span><strong>${esc(runtimeStatus)}</strong></div>
        <small>${esc(runtimeDetail)}</small>
      </div>
    </section>
    ${remote.version || remote.error ? `<div class="version-log-wrap">${renderVersionLog(changelog, '版本说明')}</div>` : ''}
    <div class="version-actions">
      <button type="button" data-version-action="recheck"${recheckDisabled}>重新检查</button>
      <button type="button" data-version-action="open-update">更新设置</button>
    </div>
    <div class="version-action-status">${esc(projectUpdateBusy() ? '正在更新完整版本并同步已绑定 QMT 目录...' : '更新完成后，请完全退出并重启 QMT 加载新版本。')}</div>`;
}

function setSystemInfoText(id, value) {
  const node = $(id);
  if (node) node.textContent = value === undefined || value === null || value === '' ? '--' : String(value);
}

function renderSystemInfo(info = null, versionInfo = null) {
  const version = versionInfo || state.versionInfo || {};
  const merged = {
    ...(state.systemInfo || {}),
    ...((version && version.system_info) || {}),
    ...(info || {}),
  };
  state.systemInfo = merged;
  const coreVersion = merged.core_version || version.core_version || version.current_version || (version.local && version.local.version) || '';
  const webVersion = merged.web_version || version.web_version || version.frontend_version || '';
  const frontendVersion = merged.frontend_version || version.frontend_version || webVersion || '';
  const versionText = coreVersion && webVersion && coreVersion !== webVersion
    ? `${coreVersion} / ${webVersion}`
    : (coreVersion || webVersion || '--');
  const pythonSdkVersion = merged.python_sdk_version || '';
  const pythonSdkVersionMeta = pythonSdkVersion
    ? '当前 Web Python 环境中的已安装版本'
    : (merged.python_sdk_version_error
      ? `读取失败：${merged.python_sdk_version_error}`
      : '未检测到 cfquant 安装元数据');
  const versionMeta = [
    coreVersion ? `核心 ${coreVersion}` : '',
    webVersion ? `Web ${webVersion}` : '',
    frontendVersion ? `静态资源 ${frontendVersion}` : '',
    FRONTEND_VERSION ? `浏览器 ${FRONTEND_VERSION}` : '',
    (merged.short_commit || merged.git_commit) ? `Git ${merged.short_commit || String(merged.git_commit).slice(0, 7)}` : '',
    merged.build_version ? `Build ${merged.build_version}` : '',
  ].filter(Boolean).join(' / ');
  const updatedAt = merged.version_updated_at
    || merged.web_version_date
    || merged.core_version_date
    || '';
  const checkedAt = merged.checked_at_text
    ? `数据刷新：${merged.checked_at_text}`
    : '等待版本接口返回';
  const startState = merged.start_script_exists === false
    ? '未检测到文件，请确认项目目录是否完整。'
    : '运行该 bat 可以启动当前 Web 服务。';

  setSystemInfoText('systemInfoVersion', versionText);
  const settingsVersion = $('settingsVersion');
  if (settingsVersion) {
    settingsVersion.textContent = coreVersion ? `v${coreVersion}` : '';
    settingsVersion.hidden = !coreVersion;
  }
  setSystemInfoText('systemInfoVersionMeta', versionMeta || '当前进程正在使用的版本信息');
  setSystemInfoText('systemInfoUpdatedAt', updatedAt || '--');
  setSystemInfoText('systemInfoCheckedAt', checkedAt);
  setSystemInfoText('systemInfoPythonSdkVersion', pythonSdkVersion);
  setSystemInfoText('systemInfoPythonSdkVersionMeta', pythonSdkVersionMeta);
  const pythonSdkReleaseDate = merged.python_sdk_release_date || '';
  const pythonSdkReleaseDateSource = merged.python_sdk_release_date_source || '';
  const pythonSdkReleaseDateText = pythonSdkReleaseDate
    ? (pythonSdkReleaseDateSource === 'package_metadata'
      ? `\u53d1\u5e03\u65e5\u671f\uff1a${pythonSdkReleaseDate}`
      : `\u9879\u76ee\u7248\u672c\u65e5\u671f\uff1a${pythonSdkReleaseDate}\uff08\u5b89\u88c5\u5305\u672a\u63d0\u4f9b\u53d1\u5e03\u65e5\u671f\uff09`)
    : '\u672a\u63d0\u4f9b\u53d1\u5e03\u65e5\u671f';
  setSystemInfoText('systemInfoPythonSdkReleaseDate', pythonSdkReleaseDateText);
  setSystemInfoText('systemInfoProjectDir', merged.project_dir || merged.base_dir || '');
  setSystemInfoText('systemInfoStartScript', merged.start_script || '');
  setSystemInfoText('systemInfoStartScriptState', startState);
  setSystemInfoText('systemInfoPython', merged.python_executable || '');
  setSystemInfoText('systemInfoRuntimeDir', merged.runtime_dir || '');
  setSystemInfoText('systemInfoLogDir', merged.log_dir || '');
  setSystemInfoText('systemInfoStaticDir', merged.static_dir || '');
}

async function copySystemInfoField(button) {
  if (!button) return;
  const key = button.dataset.copySystemInfo || '';
  const value = state.systemInfo && key ? state.systemInfo[key] : '';
  if (!value) return;
  const original = button.textContent;
  try {
    await copyTextWithFallback(value);
    button.textContent = '已复制';
    window.setTimeout(() => {
      if (button.isConnected) button.textContent = original || '复制';
    }, 1200);
  } catch (error) {
    button.textContent = '复制失败';
    window.setTimeout(() => {
      if (button.isConnected) button.textContent = original || '复制';
    }, 1600);
  }
}

function renderProjectVersionLegacy(info) {
  state.versionInfo = info || state.versionInfo || null;
  const data = state.versionInfo || {};
  const coreVersion = data.core_version || data.current_version || (data.local && data.local.version) || '--';
  const serverFrontendVersion = data.frontend_version || data.web_version || '--';
  const browserFrontendVersion = FRONTEND_VERSION;
  const widget = $('versionWidget');
  const label = $('versionBadgeLabel');
  const checkState = $('versionCheckState');
  const body = $('versionPopoverBody');
  const alert = $('versionAlert');
  if (label) label.textContent = state.versionCheckInFlight ? '检查中...' : `v ${coreVersion}`;
  if (widget) {
    widget.classList.remove(
      'status-same',
      'status-newer',
      'status-different',
      'status-older',
      'status-error',
      'status-checking',
      'status-unknown',
    );
    widget.classList.add(projectVersionClass(data));
  }
  const remote = data.remote || {};
  const remoteVersionText = remote.web_version
    ? `${remote.version || remote.core_version || '--'} / ${remote.web_version}`
    : (remote.version || remote.core_version || '--');
  const stateText = state.versionCheckInFlight ? '正在检查远端' : versionCompareText(data.comparison, remote.error);
  if (checkState) checkState.textContent = stateText;
  if (alert) {
    const showAlert = !!(remote.error && !state.versionCheckInFlight);
    alert.classList.toggle('hidden', !showAlert);
    alert.textContent = showAlert
      ? '版本探测失败：当前网络可能无法访问官网或 GitHub，不影响交易和行情功能'
      : '版本探测失败，不影响交易和行情功能';
    alert.title = showAlert ? `版本探测失败：${remote.error}` : '';
  }
  if (!body) return;
  const local = data.local || {};
  const importedCoreVersion = data.imported_core_version || local.imported_version || '';
  const coreImportStale = Boolean(data.core_version_import_stale || local.import_stale);
  const coreSource = data.core_version_source || local.source || '本地版本文件';
  const readmeNote = coreImportStale
    ? `磁盘版本 ${coreVersion} / Web进程导入 ${importedCoreVersion || '--'}，建议重启 Web 后端完成运行态切换`
    : (local.matches_readme === false
      ? `版本日志版本为 ${local.changelog_version || '--'}，与核心版本不一致`
      : `来源：${coreSource}${local.checked_at_text ? ` / ${local.checked_at_text}` : ''}`);
  const frontendNote = serverFrontendVersion && serverFrontendVersion !== '--' && serverFrontendVersion !== browserFrontendVersion
    ? `浏览器 ${browserFrontendVersion} / 服务端 ${serverFrontendVersion}，建议强制刷新页面`
    : `浏览器前端 ${browserFrontendVersion}${serverFrontendVersion && serverFrontendVersion !== '--' ? ` / 服务端 ${serverFrontendVersion}` : ''}`;
  const remoteNote = remote.error
    ? `检查失败：${remote.error}`
    : remote.version
      ? remoteUpdateDetail(remote, data.repo_url || DEFAULT_UPDATE_REPO_URL)
      : '尚未检查官网版本';
  const actionBusy = state.versionCheckInFlight || projectUpdateBusy() || state.versionUpdateBusy;
  const updateDisabled = projectUpdateBusy() ? ' disabled' : '';
  const recheckDisabled = state.versionCheckInFlight ? ' disabled' : '';
  const actionStatus = projectUpdateBusy()
    ? 'Web 项目正在更新，完成后会自动重启。'
    : state.versionCheckInFlight
      ? '正在连接远端版本源...'
      : (remote.error ? '当前远端不可达，可以稍后重新检查。' : '可在这里直接更新 Web 项目，或进入设置页处理 QMT 核心更新。');
  body.innerHTML = `
    <div class="version-primary-action">
      <button type="button" class="primary" data-version-action="project-update"${updateDisabled}>立即更新 Web</button>
    </div>
    <div class="version-summary">
      <div class="version-info-row">
        <span>核心版本</span>
        <strong>${esc(coreVersion)}</strong>
        <small>${esc(readmeNote)}</small>
      </div>
      <div class="version-info-row">
        <span>前端版本</span>
        <strong>${esc(browserFrontendVersion)}</strong>
        <small>${esc(frontendNote)}</small>
      </div>
      <div class="version-info-row">
        <span>${esc(remoteUpdateSourceLabel(remote))}</span>
        <strong>${esc(remoteVersionText)}</strong>
        <small>${esc(remoteNote)}</small>
      </div>
      <div class="version-info-row">
        <span>版本状态</span>
        <strong>${esc(stateText)}</strong>
        <small>${esc(data.update_available ? '远端有新版本，进入设置页可执行更新。' : '基于官网发布包或版本日志判断。')}</small>
      </div>
    </div>
    <div class="version-log-wrap">
      ${renderVersionLog(local.changelog, '当前更新日志')}
      ${remote.version || remote.error ? renderVersionLog(remote.changelog, `${remoteUpdateSourceLabel(remote)}更新日志`) : ''}
    </div>
    <div class="version-actions">
      <button type="button" data-version-action="recheck"${recheckDisabled}>重新检查</button>
      <button type="button" data-version-action="qmt-update"${actionBusy ? ' disabled' : ''}>更新 QMT 核心</button>
      <button type="button" data-version-action="open-update">更新设置</button>
    </div>
    <div class="version-action-status">${esc(actionStatus)}</div>`;
}

function refreshProjectVersion(options = {}) {
  if (state.versionCheckPromise) return state.versionCheckPromise;
  const remote = options.remote !== false;
  const cacheMs = state.versionInfo?.remote?.error ? 15000 : 300000;
  if (remote && !options.force && state.versionInfo?.remote
      && state.versionRemoteCheckedAt && Date.now() - state.versionRemoteCheckedAt < cacheMs) {
    return Promise.resolve(state.versionInfo);
  }
  state.versionCheckInFlight = true;
  renderProjectVersion(state.versionInfo);
  const request = (async () => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), remote ? 45000 : 10000);
    try {
      // force_remote refreshes the release source without triggering legacy QMT probes.
      const data = await api(`/api/version?remote=${remote ? '1' : '0'}&force_remote=${remote && options.force ? '1' : '0'}&probe_qmt=0&bridge_id=${encodeURIComponent(selectedBridge())}`, { signal: controller.signal });
      if (remote) {
        state.versionRemoteCheckedAt = Date.now();
      } else if (state.versionInfo?.remote) {
        // A local/system-info refresh must not erase the release check result.
        for (const key of ['remote', 'comparison', 'core_comparison', 'web_comparison', 'installed_web_comparison', 'update_available']) {
          data[key] = state.versionInfo[key];
        }
      }
      renderProjectVersion(data);
      if (options.log) {
        log('版本状态已刷新', {
          current_version: data.current_version || '',
          remote_version: data.remote && data.remote.version ? data.remote.version : '',
          comparison: data.comparison || '',
        });
      }
      return data;
    } catch (error) {
      const message = controller.signal.aborted ? '版本检查超时，请稍后重试' : error.message;
      const fallback = { ...(state.versionInfo || { current_version: '--', comparison: 'unknown' }) };
      if (remote) {
        fallback.remote = { ...(fallback.remote || {}), error: message };
        state.versionRemoteCheckedAt = Date.now();
      }
      renderProjectVersion(fallback);
      if (options.log !== false) log('版本状态刷新失败', { error: message });
      return fallback;
    } finally {
      window.clearTimeout(timer);
    }
  })();
  state.versionCheckPromise = request.finally(() => {
    state.versionCheckPromise = null;
    state.versionCheckInFlight = false;
    renderProjectVersion(state.versionInfo);
  });
  return state.versionCheckPromise;
}

function refreshQmtRuntimeVersion(options = {}) {
  if (state.qmtVersionCheckPromise) return state.qmtVersionCheckPromise;
  const bridgeId = selectedBridge();
  const cacheMs = state.qmtVersionError ? 15000 : 60000;
  if (!options.force && state.qmtVersionInfo?.bridge_id === bridgeId
      && state.qmtVersionCheckedAt && Date.now() - state.qmtVersionCheckedAt < cacheMs) {
    return Promise.resolve(state.qmtVersionInfo);
  }
  state.qmtVersionError = '';
  state.qmtVersionCheckBridgeId = bridgeId;
  const request = (async () => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 15000);
    try {
      const data = await api(`/api/version?remote=0&probe_qmt=1&bridge_id=${encodeURIComponent(bridgeId)}`, { signal: controller.signal });
      if (bridgeId === selectedBridge()) {
        state.qmtVersionInfo = data;
        state.qmtVersionCheckedAt = Date.now();
      }
      return data;
    } catch (error) {
      if (bridgeId === selectedBridge()) {
        state.qmtVersionError = controller.signal.aborted ? 'QMT 运行状态检查超时' : `QMT 运行状态检查失败：${error.message}`;
        if (state.qmtVersionInfo?.bridge_id !== bridgeId) state.qmtVersionInfo = { bridge_id: bridgeId };
        state.qmtVersionCheckedAt = Date.now();
      }
      return state.qmtVersionInfo;
    } finally {
      window.clearTimeout(timer);
    }
  })();
  state.qmtVersionCheckPromise = request.finally(() => {
    state.qmtVersionCheckPromise = null;
    renderProjectVersion(state.versionInfo);
  });
  renderProjectVersion(state.versionInfo);
  return state.qmtVersionCheckPromise;
}

function wireVersionBadge() {
  const widget = $('versionWidget');
  const badge = $('versionBadge');
  const popover = $('versionPopover');
  let popoverPinned = false;
  let closePopover = () => {};
  if (widget) {
    let closeTimer = null;
    const check = () => {
      refreshProjectVersion({ remote: true, log: false }).catch((error) => log('版本状态刷新失败', { error: error.message }));
      refreshQmtRuntimeVersion();
    };
    const openPopover = () => {
      if (closeTimer) {
        window.clearTimeout(closeTimer);
        closeTimer = null;
      }
      widget.classList.add('open');
      if (badge) badge.setAttribute('aria-expanded', 'true');
      check();
    };
    closePopover = (force = false) => {
      if (popoverPinned && !force) return;
      widget.classList.remove('open');
      if (badge) badge.setAttribute('aria-expanded', 'false');
    };
    forceCloseVersionPopover = () => {
      popoverPinned = false;
      closePopover(true);
    };
    const pointerInsideVersionArea = () => (
      widget.matches(':hover')
      || (popover && popover.matches(':hover'))
      || widget.contains(document.activeElement)
      || (popover && popover.contains(document.activeElement))
    );
    const scheduleClose = () => {
      if (closeTimer) window.clearTimeout(closeTimer);
      closeTimer = window.setTimeout(() => {
        if (pointerInsideVersionArea()) return;
        closePopover();
      }, 260);
    };
    widget.addEventListener('mouseenter', openPopover);
    widget.addEventListener('mouseleave', scheduleClose);
    widget.addEventListener('focusin', openPopover);
    widget.addEventListener('focusout', scheduleClose);
    if (popover) {
      popover.addEventListener('mouseenter', openPopover);
      popover.addEventListener('mouseleave', scheduleClose);
      popover.addEventListener('focusin', openPopover);
      popover.addEventListener('focusout', scheduleClose);
    }
    widget.addEventListener('click', (event) => {
      const action = event.target.closest('[data-version-action]');
      if (!action) return;
      event.preventDefault();
      event.stopPropagation();
      if (action.dataset.versionAction === 'recheck') {
        refreshProjectVersion({ remote: true, force: true, log: true }).catch((error) => log('版本状态刷新失败', { error: error.message }));
        refreshQmtRuntimeVersion({ force: true });
      } else if (action.dataset.versionAction === 'project-update') {
        runProjectGithubUpdateFromUi({ source: 'version-popover' }).catch((error) => log('Web 项目更新失败', { error: error.message }));
      } else if (action.dataset.versionAction === 'qmt-update') {
        runGithubUpdateFromUi({ source: 'version-popover' }).catch((error) => log('QMT 核心更新失败', { error: error.message }));
      } else if (action.dataset.versionAction === 'open-update') {
        setView('settings');
        setSettingsTab('update');
      }
    });
  }
  if (badge) {
    badge.addEventListener('click', (event) => {
      event.preventDefault();
      if (widget) {
        popoverPinned = !popoverPinned;
        if (popoverPinned) {
          widget.classList.add('open');
          badge.setAttribute('aria-expanded', 'true');
        } else {
          closePopover(true);
        }
      }
      if (popoverPinned) {
        refreshProjectVersion({ remote: true, log: false }).catch((error) => log('版本状态刷新失败', { error: error.message }));
        refreshQmtRuntimeVersion();
      }
    });
  }
  document.addEventListener('click', (event) => {
    if (!widget || widget.contains(event.target) || (popover && popover.contains(event.target))) return;
    popoverPinned = false;
    closePopover(true);
  });
}

function webAuthEnabled() {
  if (state.serverAccess && Object.prototype.hasOwnProperty.call(state.serverAccess, 'web_auth_enabled')) {
    return !!state.serverAccess.web_auth_enabled;
  }
  return !!state.webAuthToken;
}

function authHeaders() {
  if (webAuthEnabled()) {
    return state.webAuthToken ? { 'X-CFQUANT-WEB-TOKEN': state.webAuthToken } : {};
  }
  return state.apiKey ? { 'X-API-Key': state.apiKey } : {};
}

function authQueryString() {
  const params = new URLSearchParams();
  if (webAuthEnabled() && state.webAuthToken) {
    params.set('web_token', state.webAuthToken);
  } else if (!webAuthEnabled() && state.apiKey) {
    params.set('apikey', state.apiKey);
  }
  return params.toString();
}

function safeAvatarUrl(url) {
  const value = String(url || '').trim();
  if (value.startsWith('/avatars/') || value.startsWith('/media/avatars/')) return value;
  return DEFAULT_AVATAR_URL;
}

function userProfileLabel(profile = state.userProfile) {
  const row = profile || {};
  return row.display_name || row.display_label || row.username || '管理员';
}

function setUserProfileStatus(message, type = '') {
  const node = $('userProfileStatus');
  if (!node) return;
  node.textContent = message || '';
  node.classList.toggle('is-ok', type === 'ok');
  node.classList.toggle('is-error', type === 'error');
  node.classList.toggle('is-busy', type === 'busy');
}

function renderBuiltinAvatarGrid() {
  const grid = $('builtinAvatarGrid');
  if (!grid) return;
  const avatars = state.builtinAvatars.length ? state.builtinAvatars : DEFAULT_BUILTIN_AVATARS;
  const selected = safeAvatarUrl(state.profileSelectedAvatarUrl || (state.userProfile && state.userProfile.avatar_url));
  grid.innerHTML = avatars.map((avatar) => {
    const url = safeAvatarUrl(avatar.url);
    const active = url === selected;
    return `<button type="button" class="builtin-avatar-option${active ? ' active' : ''}" data-avatar-url="${esc(url)}" aria-pressed="${active ? 'true' : 'false'}" title="${esc(avatar.name || '内置头像')}">
      <img src="${esc(url)}" alt="">
    </button>`;
  }).join('');
}

function renderUserProfile(payload = {}) {
  const profile = payload.profile || payload.user_profile || payload || {};
  const avatars = payload.avatars || payload.builtin_avatars || [];
  if (avatars.length) state.builtinAvatars = avatars;
  else if (!state.builtinAvatars.length) state.builtinAvatars = DEFAULT_BUILTIN_AVATARS;
  if (payload.upload && payload.upload.max_bytes) state.profileUploadLimit = Number(payload.upload.max_bytes) || state.profileUploadLimit;
  const normalized = {
    display_name: String(profile.display_name || '').trim(),
    username: String(profile.username || '').trim(),
    display_label: String(profile.display_label || '').trim(),
    avatar_url: safeAvatarUrl(profile.avatar_url),
    avatar_kind: profile.avatar_kind || (String(profile.avatar_url || '').startsWith('/media/avatars/') ? 'upload' : 'builtin'),
  };
  normalized.display_label = userProfileLabel(normalized);
  state.userProfile = normalized;
  state.profileSelectedAvatarUrl = normalized.avatar_url;

  const topbarImg = $('topbarAvatarImg');
  const previewImg = $('profileAvatarPreview');
  if (topbarImg) topbarImg.src = normalized.avatar_url;
  if (previewImg) previewImg.src = normalized.avatar_url;
  const topbarName = $('topbarProfileName');
  const previewName = $('profilePreviewName');
  if (topbarName) topbarName.textContent = normalized.display_label;
  if (previewName) previewName.textContent = normalized.display_label;
  const displayInput = $('profileDisplayNameInput');
  if (displayInput && document.activeElement !== displayInput) displayInput.value = normalized.display_name;
  const meta = $('profileAvatarMeta');
  if (meta) meta.textContent = normalized.avatar_kind === 'upload' ? '自定义上传头像' : '内置头像';
  renderBuiltinAvatarGrid();
}

function selectUserProfileAvatar(url) {
  state.profileSelectedAvatarUrl = safeAvatarUrl(url);
  if (state.userProfile) {
    state.userProfile.avatar_url = state.profileSelectedAvatarUrl;
    state.userProfile.avatar_kind = state.profileSelectedAvatarUrl.startsWith('/media/avatars/') ? 'upload' : 'builtin';
  }
  const previewImg = $('profileAvatarPreview');
  if (previewImg) previewImg.src = state.profileSelectedAvatarUrl;
  const meta = $('profileAvatarMeta');
  if (meta) meta.textContent = state.profileSelectedAvatarUrl.startsWith('/media/avatars/') ? '自定义上传头像' : '内置头像';
  renderBuiltinAvatarGrid();
}

async function saveUserProfileFromUi(event) {
  if (event) event.preventDefault();
  const displayName = $('profileDisplayNameInput') ? $('profileDisplayNameInput').value.trim() : '';
  const avatarUrl = safeAvatarUrl(state.profileSelectedAvatarUrl || (state.userProfile && state.userProfile.avatar_url));
  setUserProfileStatus('正在保存资料...', 'busy');
  try {
    const data = await api('/api/user-profile', {
      method: 'POST',
      body: JSON.stringify({ display_name: displayName, avatar_url: avatarUrl }),
    });
    renderUserProfile(data);
    setUserProfileStatus('资料已保存。', 'ok');
    log('用户资料已保存', { display_name: displayName, avatar_url: avatarUrl });
  } catch (error) {
    setUserProfileStatus(`保存失败：${error.message}`, 'error');
    log('用户资料保存失败', { error: error.message });
  }
}

async function uploadUserAvatarFromUi() {
  const input = $('profileAvatarFileInput');
  const file = input && input.files ? input.files[0] : null;
  if (!file) {
    setUserProfileStatus('请选择头像图片。', 'error');
    return;
  }
  if (file.size > state.profileUploadLimit) {
    setUserProfileStatus(`头像不能超过 ${Math.round(state.profileUploadLimit / 1024 / 1024)}MB。`, 'error');
    return;
  }
  const allowedTypes = new Set(['image/png', 'image/jpeg', 'image/webp', 'image/gif']);
  if (file.type && !allowedTypes.has(file.type)) {
    setUserProfileStatus('只支持 PNG、JPG、WEBP 或 GIF。', 'error');
    return;
  }
  const formData = new FormData();
  formData.append('file', file);
  const displayName = $('profileDisplayNameInput') ? $('profileDisplayNameInput').value.trim() : '';
  formData.append('display_name', displayName);
  setUserProfileStatus('正在上传头像...', 'busy');
  try {
    const response = await fetch('/api/user-profile/avatar', {
      method: 'POST',
      headers: authHeaders(),
      body: formData,
    });
    const payload = await response.json();
    if (response.status === 401 && webAuthEnabled()) {
      clearWebAuthToken();
      showWebAuthOverlay('请先登录');
    }
    if (!payload.ok) {
      const error = new Error(payload.error || `HTTP ${response.status}`);
      error.status = response.status;
      throw error;
    }
    renderUserProfile(payload.data);
    if (input) input.value = '';
    setUserProfileStatus('头像已上传。', 'ok');
    log('用户头像已上传', { avatar_url: payload.data && payload.data.profile && payload.data.profile.avatar_url });
  } catch (error) {
    setUserProfileStatus(`上传失败：${error.message}`, 'error');
    log('用户头像上传失败', { error: error.message });
  }
}

function savedWebAuthTokenInfo() {
  const persistentToken = localStorage.getItem(WEB_AUTH_TOKEN_KEY) || '';
  if (persistentToken) return { token: persistentToken, remember: true };
  const sessionToken = sessionStorage.getItem(WEB_AUTH_SESSION_TOKEN_KEY) || '';
  if (sessionToken) return { token: sessionToken, remember: false };
  return { token: state.webAuthToken || '', remember: savedWebAuthRememberPreference() };
}

function savedWebAuthToken() {
  return savedWebAuthTokenInfo().token;
}

function savedWebAuthRememberPreference() {
  return localStorage.getItem(WEB_AUTH_REMEMBER_KEY) !== '0';
}

function setWebAuthToken(token, options = {}) {
  const remember = options.remember !== false;
  state.webAuthToken = String(token || '');
  if (state.webAuthToken) {
    if (remember) {
      localStorage.setItem(WEB_AUTH_TOKEN_KEY, state.webAuthToken);
      localStorage.setItem(WEB_AUTH_REMEMBER_KEY, '1');
      sessionStorage.removeItem(WEB_AUTH_SESSION_TOKEN_KEY);
    } else {
      sessionStorage.setItem(WEB_AUTH_SESSION_TOKEN_KEY, state.webAuthToken);
      localStorage.removeItem(WEB_AUTH_TOKEN_KEY);
      localStorage.setItem(WEB_AUTH_REMEMBER_KEY, '0');
    }
  } else {
    localStorage.removeItem(WEB_AUTH_TOKEN_KEY);
    sessionStorage.removeItem(WEB_AUTH_SESSION_TOKEN_KEY);
  }
}

function clearWebAuthToken() {
  setWebAuthToken('');
}

function setWebAuthLoginStatus(message = '', stateName = 'info') {
  const status = $('webAuthLoginStatus');
  if (!status) return;
  status.textContent = message || '';
  status.dataset.state = stateName || 'info';
  status.classList.toggle('visible', !!message);
}

function setWebAuthLoginBusy(busy) {
  const button = $('webAuthLoginBtn');
  if (!button) return;
  button.disabled = !!busy;
  button.classList.toggle('is-loading', !!busy);
}

function setupRequiresAdminRegistration() {
  const setupChoice = $('setupEnableWebAuth');
  if (setupChoice) return !!setupChoice.checked;
  const auth = state.serverAccess && state.serverAccess.web_auth ? state.serverAccess.web_auth : null;
  return !(auth && auth.configured);
}

function apiEndpointById(id) {
  return API_ENDPOINTS.find((item) => item.id === id) || API_ENDPOINTS[0];
}

function isQuoteEndpoint(endpoint) {
  return !!endpoint && (endpoint.group || '') === 'data' && (endpoint.id.includes('quote') || endpoint.id === 'full_tick');
}

function isDownloadEndpoint(endpoint) {
  return !!endpoint && ['history_download', 'financial_download', 'qmt_python_runtime_download'].includes(endpoint.id);
}

function isExportEndpoint(endpoint) {
  return !!endpoint && endpoint.id === 'data_export';
}

function isTaskProgressEndpoint(endpoint) {
  return isDownloadEndpoint(endpoint) || isExportEndpoint(endpoint);
}

function isQuoteSubscriptionEndpoint(endpoint) {
  return !!endpoint && ['quote_latency', 'quote_subscribe_whole', 'quote_subscribe_single', 'quote_unsubscribe'].includes(endpoint.id);
}

function endpointHasChannelField(endpoint) {
  return !!endpoint && (endpoint.fields || []).some((field) => {
    const meta = API_FIELD_META[field] || {};
    const name = meta.param || field;
    return name === 'channel';
  });
}

function returnFromBindingQmtGuide() {
  const overlay = $('bindingQmtGuideOverlay');
  const values = state.bindingQmtGuideValues || {};
  const context = state.bindingQmtGuideContext || 'binding';
  if (!overlay || !values.account_id) return;
  overlay.classList.add('hidden');
  overlay.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('binding-dialog-open');
  state.bindingQmtGuideCheckToken += 1;
  setBindingQmtGuideCheckBusy(false);
  state.bindingQmtGuideContext = '';
  if (context === 'onboarding') {
    state.accountId = values.account_id;
    state.accountType = normalizeAccountType(values.account_type || state.accountType);
    state.accountKey = values.account_key || state.accountKey;
    state.onboardingBindingValues = { ...values };
    state.onboardingBindingFlowContext = 'onboarding';
    state.onboardingBindingFlowReturnTarget = '';
    state.onboardingBindingFlowActive = false;
    state.onboardingBridgeCheckInFlight = false;
    state.onboardingBridgeCheckToken += 1;
    state.onboardingStep = 'config';
    showOnboardingModal({ force: true });
    setOnboardingStatus('onboardingConfigStatus', '已返回账号配置，可修改后重新保存。', 'warn');
    return;
  }
  openBindingDialog({
    accountKey: values.account_key || '',
    accountId: values.account_id,
    accountType: values.account_type,
    qmtDir: values.qmt_dir,
    qmtTradeDir: values.qmt_trade_dir,
    mode: values.mode,
    dataProvider: values.data_provider !== false,
    marketRoutingEnabled: !!(values.marketRoutingEnabled || values.market_routing_enabled),
    marketBridges: values.marketBridges || values.market_bridges || {},
    qmtAutoLogin: values.qmt_auto_login,
    qmtStrategy: values.qmt_strategy,
  });
}

function apiEndpointChannel(endpoint) {
  if (!endpoint || endpoint.method === 'WS' || endpoint.method === 'DOC') return '';
  if (endpoint.id === 'callbacks') return '';
  if (isDownloadEndpoint(endpoint) || isQuoteSubscriptionEndpoint(endpoint)) return 'normal';
  if (isExportEndpoint(endpoint) || (endpoint.group || '') === 'trade') return 'trade';
  return endpointHasChannelField(endpoint) ? selectedChannel() : '';
}

function applyApiEndpointChannel(endpoint, params) {
  const channel = apiEndpointChannel(endpoint);
  if (channel) params.channel = channel;
}

function apiGroupForEndpoint(endpointId) {
  const endpoint = apiEndpointById(endpointId);
  return endpoint.group || 'trade';
}

function saveApiOpenGroups() {
  localStorage.setItem(API_OPEN_GROUPS_KEY, JSON.stringify([...state.apiOpenGroups]));
}

function allApiGroups() {
  return API_GROUPS.flatMap(group => [group, ...(group.children || [])]);
}

function apiGroupHasEndpoint(group, endpoint) {
  return group.id === (endpoint.group || 'trade') ||
    (group.children || []).some(child => child.id === endpoint.group);
}

function loadApiOpenGroups() {
  try {
    const raw = localStorage.getItem(API_OPEN_GROUPS_KEY);
    if (raw !== null) {
      const saved = JSON.parse(raw);
      const validGroups = new Set(allApiGroups().map((group) => group.id));
      state.apiOpenGroups = new Set(saved.filter((id) => validGroups.has(id)));
    } else {
      state.apiOpenGroups = new Set();
    }
  } catch (error) {
    state.apiOpenGroups = new Set();
  }
}

function renderApiDocs(endpointId = state.apiEndpointId, options = {}) {
  const list = $('apiEndpointList');
  const form = $('apiForm');
  if (!list || !form) return;
  const endpoint = apiEndpointById(endpointId);
  const previousEndpointId = state.apiEndpointId;
  state.apiEndpointId = endpoint.id;
  if (previousEndpointId !== endpoint.id) state.apiDebugRequestSeq += 1;
  if (options.ensureGroupOpen) {
    state.apiOpenGroups.add(endpoint.group || 'trade');
    API_GROUPS.filter(group => apiGroupHasEndpoint(group, endpoint)).forEach(group => state.apiOpenGroups.add(group.id));
  }
  saveApiOpenGroups();
  list.innerHTML = '';
  const groupsToggle = $('apiGroupsToggleBtn');
  if (groupsToggle) {
    const groups = allApiGroups().filter(group => API_ENDPOINTS.some(item => apiGroupHasEndpoint(group, item)));
    const allOpen = groups.length > 0 && groups.every(group => state.apiOpenGroups.has(group.id));
    groupsToggle.textContent = allOpen ? '全部收起' : '全部展开';
    groupsToggle.onclick = () => {
      const expand = !groups.every(group => state.apiOpenGroups.has(group.id));
      state.apiOpenGroups = expand ? new Set(groups.map(group => group.id)) : new Set();
      saveApiOpenGroups();
      list.querySelectorAll('.api-group').forEach(wrap => {
        wrap.classList.toggle('open', expand);
        wrap.querySelector('.api-group-body').hidden = !expand;
        const header = wrap.querySelector('.api-group-head');
        header.setAttribute('aria-expanded', String(expand));
        header.lastElementChild.textContent = expand ? '▾' : '▸';
      });
      groupsToggle.textContent = expand ? '全部收起' : '全部展开';
    };
  }
  const appendGroup = (group, parent) => {
    const groupEndpoints = API_ENDPOINTS.filter((item) => (item.group || 'trade') === group.id);
    if (!API_ENDPOINTS.some(item => apiGroupHasEndpoint(group, item))) return;
    const open = state.apiOpenGroups.has(group.id);
    const wrap = document.createElement('div');
    wrap.className = `api-group${parent === list ? '' : ' api-subgroup'}${open ? ' open' : ''}${apiGroupHasEndpoint(group, endpoint) ? ' active' : ''}`;
    const header = document.createElement('button');
    header.type = 'button';
    header.className = 'api-group-head';
    header.dataset.apiGroup = group.id;
    header.setAttribute('aria-expanded', open ? 'true' : 'false');
    header.innerHTML = `<span>${esc(group.title)}</span><span>${open ? '▾' : '▸'}</span>`;
    wrap.appendChild(header);
    const body = document.createElement('div');
    body.className = 'api-group-body';
    if (!open) body.hidden = true;
    (group.children || []).forEach(child => appendGroup(child, body));
    groupEndpoints.forEach((item) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = `api-endpoint${item.id === endpoint.id ? ' active' : ''}`;
      button.dataset.endpointId = item.id;
      button.innerHTML = `<span class="api-method">${esc(item.sdkEntry || item.nativeEntry ? 'SDK' : item.method)}</span><span class="api-endpoint-label"><span>${esc(item.title)}</span>${item.functionName ? `<code>${esc(item.functionName)}</code>` : ''}</span>`;
      body.appendChild(button);
    });
    wrap.appendChild(body);
    parent.appendChild(wrap);
  };
  API_GROUPS.forEach(group => appendGroup(group, list));
  $('apiTitle').textContent = endpoint.functionName ? `${endpoint.title} · ${endpoint.functionName}` : endpoint.title;
  $('apiDesc').textContent = endpoint.desc;
  $('apiRoute').textContent = endpoint.nativeEntry ? `Python SDK ${endpoint.path}` : endpoint.sdkEntry && endpoint.id !== 'async_order_example'
    ? `Python SDK cfquant.cftrader.CfQuantTrader.${endpoint.sdkEntry.name}`
    : `${endpoint.method} ${endpoint.path}`;
  $('apiHttpPreview').classList.toggle('hidden', endpoint.method === 'DOC');
  document.querySelector('.api-settings-tip').classList.toggle('hidden', endpoint.method === 'DOC');
  form.innerHTML = endpoint.fields.map((fieldName) => apiFieldHtml(fieldName)).join('');
  if (endpoint.method !== 'DOC') {
    const actions = document.createElement('div');
    actions.className = 'api-form-actions field wide';
    const submitLabel = endpoint.method === 'WS' ? '连接 WebSocket' : endpoint.sdkEntry
      ? (endpoint.sdkEntry.name.startsWith('cancel_order_stock_batch') ? '测试撤单' : '测试下单')
      : '发送请求';
    actions.innerHTML = `<button class="primary api-submit-btn" type="submit" data-default-label="${esc(submitLabel)}"><span class="button-spinner" aria-hidden="true"></span><span class="api-submit-label">${esc(submitLabel)}</span></button><button id="apiResetBtn" type="button">重置参数</button>`;
    if (['market_data', 'market_data_ex'].includes(endpoint.id)) {
      const alternate = apiEndpointById(endpoint.id === 'market_data' ? 'market_data_ex' : 'market_data');
      actions.insertAdjacentHTML('beforeend', `<button type="button" data-market-variant="${esc(alternate.id)}">切换到 ${esc(alternate.functionName)}</button>`);
    }
    form.appendChild(actions);
    setApiDefaults(endpoint);
  }
  renderApiDocDetail(endpoint);
  updateQuoteLivePanel(endpoint);
  updateDownloadProgressPanel(endpoint);
  renderApiResponseLatency(null, endpoint);
  updateApiRequestPreview();
}

function switchMarketDataEndpoint(endpointId) {
  const variants = ['market_data', 'market_data_ex'];
  if (state.apiDebugBusy || !variants.includes(state.apiEndpointId) || !variants.includes(endpointId)) return;
  const form = $('apiForm');
  const values = Array.from(form.elements).filter(element => element.name && element.tagName !== 'BUTTON')
    .map(element => ({ name: element.name, value: element.value }));
  renderApiDocs(endpointId, { ensureGroupOpen: true });
  values.forEach(({ name, value }) => {
    const field = form.elements.namedItem(name);
    if (field) field.value = value;
  });
  $('apiResponseBox').textContent = '';
  window.CfquantApiTester?.setResponse($('apiResponseBox'), null);
  updateApiRequestPreview();
}

function updateQuoteLivePanel(endpoint) {
  const panel = $('quoteLivePanel');
  if (!panel) return;
  const show = isQuoteEndpoint(endpoint);
  if (state.quoteSubscribeId && state.quoteLatencyMode !== (endpoint.id === 'quote_latency')) {
    stopQuoteLive();
  }
  panel.classList.toggle('hidden', !show);
  if (!show) {
    stopQuoteLive();
    return;
  }
  renderQuoteLiveTable();
}

function updateDownloadProgressPanel(endpoint) {
  const panel = $('downloadProgressPanel');
  if (!panel) return;
  const show = isTaskProgressEndpoint(endpoint) || !!state.downloadJobId;
  panel.classList.toggle('hidden', !show);
  if (show) renderDownloadProgress();
}

function newDownloadJobId(endpointId) {
  return `${endpointId || 'download'}_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`;
}

function clearTaskProgressTimer() {
  if (!state.downloadProgressTimer) return;
  window.clearInterval(state.downloadProgressTimer);
  state.downloadProgressTimer = null;
}

function closeDownloadSocket() {
  if (!state.downloadSocket) return;
  try {
    state.downloadSocket.close();
  } catch (error) {
    // ignore stale sockets
  }
  state.downloadSocket = null;
}

function beginDownloadProgress(jobId, requestBody = {}, endpoint = apiEndpointById(state.apiEndpointId)) {
  closeDownloadSocket();
  clearTaskProgressTimer();
  state.taskProgressKind = 'download';
  state.downloadJobId = String(jobId || '');
  state.downloadJobStatus = 'connecting';
  state.downloadEvents = [];
  state.downloadStartedAt = Date.now();
  state.downloadRequestDoneAt = 0;
  updateDownloadProgressPanel(endpoint);
  renderDownloadProgress();
  if (!state.downloadJobId) return;

  const params = new URLSearchParams();
  params.set('event_prefix', DOWNLOAD_EVENT_PREFIX);
  params.set('job_id', state.downloadJobId);
  if (requestBody.bridge_id) params.set('bridge_id', requestBody.bridge_id);
  if (requestBody.account_id) params.set('account_id', requestBody.account_id);
  if (requestBody.account_type) params.set('account_type', requestBody.account_type);
  if (requestBody.account_key) params.set('account_key', requestBody.account_key);
  const url = apiWsUrl(`/ws/callbacks?${params.toString()}`);
  const socket = new WebSocket(url);
  state.downloadSocket = socket;
  socket.onopen = () => {
    if (state.downloadSocket !== socket) return;
    state.downloadJobStatus = 'waiting';
    renderDownloadProgress();
  };
  socket.onmessage = (event) => {
    if (state.downloadSocket !== socket) return;
    try {
      handleDownloadSocketPayload(JSON.parse(event.data));
    } catch (error) {
      appendDownloadEvent({
        event: 'download:raw',
        data: { raw: event.data },
        received_at: Date.now() / 1000,
      });
    }
  };
  socket.onerror = () => {
    if (state.downloadSocket !== socket) return;
    state.downloadJobStatus = 'socket_error';
    renderDownloadProgress();
  };
  socket.onclose = () => {
    if (state.downloadSocket !== socket) return;
    state.downloadSocket = null;
    if (!downloadStatusIsTerminal(state.downloadJobStatus)) {
      state.downloadJobStatus = 'socket_closed';
      renderDownloadProgress();
    }
  };
}

function beginExportProgress(jobId, requestBody = {}, endpoint = apiEndpointById(state.apiEndpointId)) {
  closeDownloadSocket();
  clearTaskProgressTimer();
  state.taskProgressKind = 'export';
  state.downloadJobId = String(jobId || '');
  state.downloadJobStatus = 'running';
  state.downloadEvents = [{
    event: 'xttrader:export_progress',
    meta: {
      job_id: state.downloadJobId,
      stage: 'running',
      task_kind: 'export',
      bridge_id: requestBody.bridge_id || selectedBridge(),
      account_id: requestBody.account_id || '',
    },
    data: {
      percent: 8,
      message: '导出请求已提交，等待 QMT 返回结果。',
    },
    received_at: Date.now() / 1000,
  }];
  state.downloadStartedAt = Date.now();
  state.downloadRequestDoneAt = 0;
  updateDownloadProgressPanel(endpoint);
  renderDownloadProgress();
  state.downloadProgressTimer = window.setInterval(() => {
    if (downloadStatusIsTerminal(state.downloadJobStatus)) {
      clearTaskProgressTimer();
      return;
    }
    const latest = state.downloadEvents[0];
    if (!latest || !latest.data) return;
    const current = Number(latest.data.percent || 0);
    latest.data.percent = Math.min(92, current + Math.max(1, Math.round((92 - current) * 0.08)));
    latest.data.message = 'QMT 正在导出数据，页面会在完成后自动更新。';
    latest.received_at = Date.now() / 1000;
    renderDownloadProgress();
  }, 900);
}

function handleDownloadSocketPayload(payload) {
  if (!payload || payload.type === 'hello') {
    renderDownloadProgress();
    return;
  }
  if (payload.type === 'history' && Array.isArray(payload.events)) {
    payload.events.forEach((event) => appendDownloadEvent(event));
    return;
  }
  if (payload.type === 'callback' && payload.event) {
    appendDownloadEvent(payload.event);
  }
}

function appendDownloadEvent(event) {
  if (!event || typeof event !== 'object') return;
  const jobId = downloadEventJobId(event);
  if (state.downloadJobId && jobId && jobId !== state.downloadJobId) return;
  const eventKey = downloadEventKey(event);
  if (eventKey && state.downloadEvents.some((row) => downloadEventKey(row) === eventKey)) return;
  state.downloadEvents.unshift(event);
  state.downloadEvents = state.downloadEvents.slice(0, DOWNLOAD_EVENT_LIMIT);
  const stage = downloadEventStage(event);
  if (stage === 'error' || stage === 'failed' || stage === 'fail') {
    state.downloadJobStatus = 'error';
  } else if (['done', 'finished', 'complete', 'completed', 'success', 'request_done'].includes(stage)) {
    state.downloadJobStatus = 'done';
    state.downloadRequestDoneAt = Date.now();
  } else {
    state.downloadJobStatus = 'running';
  }
  renderDownloadProgress();
}

function downloadEventKey(event) {
  if (!event || typeof event !== 'object') return '';
  if (event.seq !== undefined && event.seq !== null) return `seq:${event.seq}`;
  const meta = event.meta && typeof event.meta === 'object' ? event.meta : {};
  const data = event.data && typeof event.data === 'object' && !Array.isArray(event.data) ? event.data : {};
  return [
    event.event || '',
    meta.job_id || data.job_id || '',
    meta.stage || data.stage || '',
    event.received_at || '',
  ].join('|');
}

async function refreshDownloadProgressEvents(source = {}) {
  if (!state.downloadJobId) return;
  const params = new URLSearchParams();
  params.set('event_prefix', DOWNLOAD_EVENT_PREFIX);
  params.set('job_id', state.downloadJobId);
  const data = source && source.data && typeof source.data === 'object' ? source.data : source;
  const bridgeId = data.bridge_id || selectedBridge();
  const accountId = data.account_id || '';
  if (bridgeId) params.set('bridge_id', bridgeId);
  if (accountId) params.set('account_id', accountId);
  const payload = await api(`/api/callbacks?${params.toString()}`);
  (payload.events || []).forEach((event) => appendDownloadEvent(event));
}

function finishDownloadRequest(payload, error = null) {
  if (!state.downloadJobId) return;
  state.downloadRequestDoneAt = Date.now();
  if (error) {
    state.downloadJobStatus = 'error';
    appendDownloadEvent({
      event: 'xtdata:download_progress',
      meta: { job_id: state.downloadJobId, stage: 'error' },
      data: { error: error.message },
      received_at: Date.now() / 1000,
    });
    return;
  }
  if (!state.downloadEvents.length || !downloadStatusIsTerminal(state.downloadJobStatus)) {
    state.downloadJobStatus = payload && payload.ok === false ? 'error' : 'request_done';
    renderDownloadProgress();
  }
  refreshDownloadProgressEvents(payload && payload.data ? payload.data : {})
    .catch((pollError) => log('下载进度拉取失败', { error: pollError.message }));
}

function finishExportProgress(payload, error = null) {
  if (!state.downloadJobId) return;
  clearTaskProgressTimer();
  state.downloadRequestDoneAt = Date.now();
  appendDownloadEvent({
    event: 'xttrader:export_progress',
    meta: {
      job_id: state.downloadJobId,
      stage: error || (payload && payload.ok === false) ? 'error' : 'done',
      task_kind: 'export',
    },
    data: error ? {
      percent: 100,
      error: error.message,
    } : {
      percent: 100,
      message: '导出请求已返回，结果已写入 QMT 侧指定目录。',
    },
    received_at: Date.now() / 1000,
  });
}

function clearDownloadProgress() {
  closeDownloadSocket();
  clearTaskProgressTimer();
  state.downloadJobId = '';
  state.downloadJobStatus = 'idle';
  state.downloadEvents = [];
  state.downloadStartedAt = 0;
  state.downloadRequestDoneAt = 0;
  state.taskProgressKind = 'download';
  renderDownloadProgress();
  updateDownloadProgressPanel(apiEndpointById(state.apiEndpointId));
}

function downloadStatusIsTerminal(status) {
  return ['done', 'error'].includes(String(status || ''));
}

function downloadEventJobId(event) {
  const meta = event && event.meta && typeof event.meta === 'object' ? event.meta : {};
  const data = event && event.data && typeof event.data === 'object' && !Array.isArray(event.data) ? event.data : {};
  return String(event.job_id || event.download_job_id || meta.job_id || meta.download_job_id || data.job_id || data.download_job_id || '');
}

function downloadEventStage(event) {
  const meta = event && event.meta && typeof event.meta === 'object' ? event.meta : {};
  const data = event && event.data && typeof event.data === 'object' && !Array.isArray(event.data) ? event.data : {};
  return String(meta.stage || data.stage || data.status || data.progress_status || event.event || '').trim().toLowerCase();
}

function downloadEventPercent(event) {
  const meta = event && event.meta && typeof event.meta === 'object' ? event.meta : {};
  const data = event && event.data && typeof event.data === 'object' && !Array.isArray(event.data) ? event.data : {};
  const direct = [
    data.percent,
    data.percentage,
    data.progress,
    data.rate,
    data.finished_percent,
    meta.percent,
    meta.progress,
  ].find((value) => value !== undefined && value !== null && value !== '');
  if (direct !== undefined) {
    const number = Number(String(direct).replace('%', ''));
    if (Number.isFinite(number)) return Math.max(0, Math.min(100, number <= 1 ? number * 100 : number));
  }
  const done = Number(data.done ?? data.finished ?? data.current ?? data.completed ?? data.downloaded);
  const total = Number(data.total ?? data.count ?? data.all ?? data.task_count);
  if (Number.isFinite(done) && Number.isFinite(total) && total > 0) {
    return Math.max(0, Math.min(100, (done / total) * 100));
  }
  const stage = downloadEventStage(event);
  if (['done', 'finished', 'complete', 'completed', 'success', 'request_done'].includes(stage)) return 100;
  return null;
}

function downloadEventSummary(event) {
  const meta = event && event.meta && typeof event.meta === 'object' ? event.meta : {};
  const data = event && event.data !== undefined ? event.data : {};
  const parts = [];
  const stage = downloadEventStage(event);
  if (stage) parts.push(stage);
  if (meta.download_kind) parts.push(meta.download_kind);
  if (meta.stock_code) parts.push(meta.stock_code);
  if (Array.isArray(meta.stock_list) && meta.stock_list.length) parts.push(meta.stock_list.slice(0, 3).join(','));
  if (Array.isArray(meta.table_list) && meta.table_list.length) parts.push(meta.table_list.slice(0, 3).join(','));
  if (data && typeof data === 'object' && !Array.isArray(data)) {
    const message = data.message || data.msg || data.error || data.status_msg || '';
    if (message) parts.push(message);
  }
  if (!parts.length) {
    try {
      parts.push(JSON.stringify(data).slice(0, 160));
    } catch (error) {
      parts.push(String(data).slice(0, 160));
    }
  }
  return parts.filter(Boolean).join(' / ');
}

function downloadStatusText() {
  if (state.taskProgressKind === 'export') {
    const map = {
      idle: '未开始',
      running: '导出中',
      request_done: '导出请求已返回',
      done: '导出已完成',
      error: '导出失败',
      socket_error: '进度连接错误',
      socket_closed: '进度连接已断开',
    };
    return map[state.downloadJobStatus] || state.downloadJobStatus || '未开始';
  }
  const map = {
    idle: '未开始',
    connecting: '正在连接进度回调',
    waiting: '等待 QMT 回调',
    running: '下载中',
    request_done: '请求已返回，等待底层进度回调',
    done: '已完成或底层请求已返回',
    error: '失败',
    socket_error: '进度连接错误',
    socket_closed: '进度连接已断开',
  };
  return map[state.downloadJobStatus] || state.downloadJobStatus || '未开始';
}

function renderDownloadProgress() {
  const panel = $('downloadProgressPanel');
  if (!panel) return;
  const progressTitle = panel.querySelector('.download-progress-head h3');
  const status = $('downloadProgressStatus');
  const job = $('downloadProgressJob');
  const meta = $('downloadProgressMeta');
  const bar = $('downloadProgressBar');
  const eventsBox = $('downloadProgressEvents');
  const isExport = state.taskProgressKind === 'export';
  const latest = state.downloadEvents[0] || null;
  const percent = latest ? downloadEventPercent(latest) : null;
  if (progressTitle) progressTitle.textContent = isExport ? '导出进度' : '任务进度';
  if (status) status.textContent = downloadStatusText();
  if (job) job.textContent = state.downloadJobId || '--';
  if (bar) {
    bar.style.width = percent === null ? '0%' : `${percent.toFixed(0)}%`;
    bar.classList.toggle('is-indeterminate', percent === null && ['connecting', 'waiting', 'running', 'request_done'].includes(state.downloadJobStatus));
    bar.classList.toggle('is-done', state.downloadJobStatus === 'done');
    bar.classList.toggle('is-error', state.downloadJobStatus === 'error');
  }
  if (meta) {
    const elapsed = state.downloadStartedAt ? `${((Date.now() - state.downloadStartedAt) / 1000).toFixed(1)}s` : '--';
    const percentText = percent === null ? '未返回百分比' : `${percent.toFixed(0)}%`;
    meta.textContent = `耗时 ${elapsed}，事件 ${state.downloadEvents.length} 条，进度 ${percentText}`;
  }
  if (eventsBox) {
    eventsBox.innerHTML = state.downloadEvents.slice(0, 8).map((event) => {
      const time = event.received_at ? new Date(Number(event.received_at) * 1000).toLocaleTimeString('zh-CN', { hour12: false }) : nowText();
      return `<div><span>${esc(time)}</span><strong>${esc(downloadEventSummary(event))}</strong></div>`;
    }).join('') || `<div><span>--</span><strong>${isExport ? '等待导出任务开始' : '暂无下载回调'}</strong></div>`;
  }
}

function resetQuoteLive(subscribeId = '', options = {}) {
  if (state.quoteRenderTimer) {
    clearTimeout(state.quoteRenderTimer);
    state.quoteRenderTimer = null;
  }
  state.quoteRows.clear();
  resetQuoteLatencyView();
  state.quoteSeq = 0;
  state.quoteEventCount = 0;
  state.quoteSocketLogCount = 0;
  state.quoteSocketMessageCount = 0;
  state.quoteSubscribeId = String(subscribeId || '');
  state.quoteLiveActive = !!(options.active && subscribeId);
  state.quoteConnectionText = subscribeId
    ? (state.quoteLiveActive ? `连接中 #${subscribeId}` : `已订阅，未推送 #${subscribeId}`)
    : '未订阅';
  renderQuoteLiveTable();
}

async function copyDocumentCode(button, code) {
  const label = button.textContent;
  try {
    await navigator.clipboard.writeText(code);
    button.textContent = '已复制';
  } catch {
    button.textContent = '复制失败，请选择代码复制';
  }
  setTimeout(() => { button.textContent = label; }, 1500);
}

function renderApiDocDetail(endpoint) {
  const box = $('apiDocDetail');
  if (!box) return;
  if (endpoint.sdkEntry || endpoint.nativeEntry || endpoint.notificationEntry) {
    const entry = endpoint.sdkEntry || endpoint.nativeEntry || endpoint.notificationEntry;
    const native = Boolean(endpoint.nativeEntry);
    const nativeSession = native ? window.CFQUANT_QMT_INNER_API : null;
    const algorithm = entry.operation === 'algorithm';
    const httpExample = entry.http ? `${entry.http.method} ${entry.http.path}\nContent-Type: application/json\nX-API-Key: YOUR_API_KEY\n\n${JSON.stringify(entry.http.body, null, 2)}` : '';
    box.innerHTML = `
      <div class="api-doc-extra">
        <h3>${native ? '大 QMT 内置接口 · QmtInnerApi' : algorithm ? 'cftrader 算法交易接口' : 'cfquant 独立 Python SDK 接口'}</h3>
        <p>${esc(entry.usage)}</p><p>${esc(entry.note)}</p>
        <button type="button" data-api-sdk-tutorial>${algorithm ? 'Python API 参考' : '教程与可复制示例'}</button>
        ${native ? `<a href="${esc(entry.source)}" target="_blank" rel="noopener noreferrer">大 QMT 官方文档</a><p>通过外部 Python 调用；本页展示接口说明和示例。</p>` : ''}
        ${algorithm ? '<button type="button" data-api-algorithm-guide>算法交易完整教程</button>' : ''}
        <pre class="guide-code" tabindex="0"><code>${esc(entry.signature)}</code></pre>
        ${native && entry.nativeSignature ? `<h4>QMT 原生原型</h4><pre class="guide-code" tabindex="0"><code>${esc(entry.nativeSignature)}</code></pre>` : ''}
      </div>
      ${nativeSession?.sessionHelp ? `<div class="api-doc-extra" data-qmt-session-params><h3>账号路由参数 · QmtInnerApi</h3><p>${esc(nativeSession.sessionHelp)}</p>${entry.name === 'QmtInnerApi' ? '' : apiDocTable(nativeSession.sessionParameters.map(p => [p.name, `${p.help} 默认值：${p.default}`]))}</div>` : ''}
      <div><h3>调用参数</h3>${apiDocTable(entry.parameters.map(p => [p.name, `${p.help} 默认值：${p.default}`]))}</div>
      <div><h3>返回值与状态</h3>${apiDocTable(entry.resultRows)}</div>
      ${entry.orderFields.length ? `<div class="api-doc-extra"><h3>orders 逐笔字段</h3>${apiDocTable(entry.orderFields.map(p => [p.name, `${p.help} 默认值：${p.default}`]))}</div>` : ''}
      <div class="api-doc-extra"><h3>${esc(entry.exampleTitle || 'Python 调用示例')}</h3><p>${esc(entry.resultHelp)}</p><button type="button" data-api-copy-example="python">复制 Python 示例</button><pre class="guide-code" data-language="python" tabindex="0"><code>${esc(entry.example)}</code></pre></div>
      ${algorithm ? `<div class="api-doc-extra"><h3>HTTP 请求示例</h3><p>服务地址默认是 http://127.0.0.1:8765；将账号、API Key 和任务参数替换为自己的配置。返回结构见本接口的返回值说明。</p><button type="button" data-api-copy-example="http">复制 HTTP 示例</button><pre class="guide-code" data-language="http" tabindex="0"><code>${esc(httpExample)}</code></pre></div>` : ''}`;
    box.querySelector('[data-api-sdk-tutorial]').addEventListener('click', () => {
      setView('tutorial');
      window.CfquantPythonReference.open(entry.id);
    });
    box.querySelector('[data-api-algorithm-guide]')?.addEventListener('click', () => {
      setView('tutorial');
      setTutorialTopic('algorithm');
    });
    box.querySelectorAll('[data-api-copy-example]').forEach(button => {
      button.addEventListener('click', () => copyDocumentCode(button,
        button.dataset.apiCopyExample === 'http' ? httpExample : entry.example));
    });
    return;
  }
  if (endpoint.id === 'xttrader_compat') {
    box.innerHTML = xttraderCompatDocHtml();
    return;
  }
  if (endpoint.id === 'transport_mode') {
    box.innerHTML = `
      <div class="api-doc-extra">
        <h3>模式说明</h3>
        <p>默认极致模式由系统部署 <code>CFQUANT_LITE.py</code> 自包含策略。高级模式使用两个独立 QMT，可选 ctypes 或 socket；保存绑定后自动部署对应角色。</p>
        <p>高级模式普通端负责行情与账户回调，交易端负责委托、撤单和账户查询。两端分别准备执行器并检测登录与通道状态，一端在线不能代替另一端。</p>
      </div>
      <div class="api-doc-extra">
        <h3>返回字段</h3>
        ${apiDocTable(API_RETURN_DOCS.transport_mode)}
      </div>`;
    return;
  }
  if (endpoint.id === 'pipe_hub') {
    box.innerHTML = `
      <div class="api-doc-extra">
        <h3>说明</h3>
        <p>PipeHub 承接 QMT 命名管道桥与中心 A 之间的请求、响应和回调，适用于极致模式及 ctypes 高级模式。外部 SDK 通过 TCP 连接中心 A。</p>
        <p>排查时结合中心服务、绑定的托管策略和实际通道状态；socket 高级模式直接使用 TCP 桥。</p>
      </div>
      <div class="api-doc-extra">
        <h3>返回字段</h3>
        ${apiDocTable(API_RETURN_DOCS.pipe_hub)}
      </div>`;
    return;
  }
  const paramRows = [];
  const seen = new Set();
  endpoint.fields.forEach((fieldName) => {
    const meta = API_FIELD_META[fieldName] || {};
    const name = meta.param || fieldName;
    if (seen.has(name)) return;
    seen.add(name);
    paramRows.push([name, API_PARAM_DOCS[name] || API_PARAM_DOCS[fieldName] || meta.label || name]);
  });
  Object.keys(endpoint.defaults || {}).forEach((name) => {
    if (seen.has(name)) return;
    seen.add(name);
    paramRows.push([name, API_PARAM_DOCS[name] || name]);
  });
  const returnRows = API_RETURN_DOCS[endpoint.id] || [['ok', '请求是否成功'], ['data', '返回数据']];
  box.innerHTML = `
    <div>
      <h3>参数说明</h3>
      ${apiDocTable(paramRows)}
    </div>
    <div>
      <h3>返回字段</h3>
      ${apiDocTable(returnRows)}
    </div>
    ${endpoint.id === 'ws_callbacks' ? wsCallbackDocHtml() : ''}
    ${endpoint.id === 'ws_quotes' ? wsQuoteDocHtml() : ''}`;
}

function apiDocTable(rows) {
  if (!rows.length) return '<div class="metric-note">无参数</div>';
  return `<table><thead><tr><th>字段</th><th>说明</th></tr></thead><tbody>${rows.map(([name, desc]) => `<tr><td><code>${esc(name)}</code></td><td>${esc(desc)}</td></tr>`).join('')}</tbody></table>`;
}

function wsCallbackDocHtml() {
  return `
    <div class="api-doc-extra">
      <h3>连接说明</h3>
      <p>连接成功后会先收到 <code>hello</code> 消息。后续 QMT 有委托、成交、资金、持仓等回调时，会收到 <code>callback</code> 消息。</p>
      <p>只填写 <code>account_id</code> 时，后端会按账号配置自动找到内部通道。启用 API Key 后，浏览器 WebSocket 会通过 <code>apikey</code> 查询参数传入。</p>
    </div>
    <div class="api-doc-extra">
      <h3>事件类型</h3>
      ${apiDocTable(WS_CALLBACK_EVENT_DOCS)}
    </div>
    <div class="api-doc-extra">
      <h3>data 常见字段</h3>
      ${apiDocTable(WS_CALLBACK_DATA_DOCS)}
    </div>
    <div class="api-doc-extra">
      <h3>消息示例</h3>
      <pre class="guide-code">${esc(JSON.stringify(WS_CALLBACK_EXAMPLE, null, 2))}</pre>
    </div>`;
}

function wsQuoteDocHtml() {
  return `
    <div class="api-doc-extra">
      <h3>接收说明</h3>
      <p>先调用订阅全推行情或订阅单股行情接口获取 <code>subscribe_id</code>，再点击实时行情里的“连接推送”。</p>
      <p>网页调试端不会自动连接行情 WebSocket，也不允许空 <code>subscribe_id</code> 接收全部行情，避免全推行情长时间压垮浏览器。</p>
      <p>程序化调用仍可直接连接 <code>/ws/quotes</code>；浏览器页面只保留少量连接日志，实时表格按固定频率批量刷新。</p>
    </div>`;
}

function xttraderCompatDocHtml() {
  const traderImplementedRows = [
    ['生命周期/连接', 'start、stop、connect、run_forever、register_callback'],
    ['账号订阅', 'subscribe、unsubscribe'],
    ['股票交易', 'order_stock、order_stock_async'],
    ['股票撤单', 'cancel_order_stock、cancel_order_stock_async'],
    ['股票查询', 'query_stock_asset、query_stock_orders、query_stock_order、query_stock_trades、query_stock_positions、query_stock_position'],
    ['交易回调', 'XtQuantTraderCallback 原版 14 个公开回调方法已补齐'],
  ];
  const traderPartialRows = [
    ['系统编号撤单', 'cancel_order_stock_sysid、cancel_order_stock_sysid_async 已接入，底层复用当前 QMT cancel 能力，仍需真实系统编号验证。'],
    ['综合资金/持仓', 'query_com_fund、query_com_position 已映射到 QMT 交易明细，字段结构可能与原生 xtquant 不完全一致。'],
    ['非交易 async', '部分 async 方法当前是同步请求完成后触发 callback，并返回本地 seq，不完全等价原生异步队列。'],
  ];
  const traderExposedRows = [
    ['账号信息', 'query_account_info、query_account_infos、query_account_status 及 async 入口'],
    ['信用业务', 'query_credit_detail、query_credit_subjects、query_credit_slo_code、query_credit_assure、query_stk_compacts 及 async 入口'],
    ['新股申购', 'query_ipo_data、query_new_purchase_limit 及 async 入口'],
    ['银证/划转', 'query_bank_info、query_bank_amount、bank_transfer_in/out、fund_transfer、secu_transfer、CTP 内转'],
    ['数据/SMT', 'query_data、export_data、sync_transaction_from_external、SMT 查询和 async 入口'],
  ];
  const dataImplementedRows = [
    ['行情查询', 'get_market_data、get_market_data_ex、get_full_tick、get_local_data'],
    ['行情订阅', 'subscribe_quote、subscribe_quote2、subscribe_whole_quote、unsubscribe_quote'],
    ['历史下载/财务校验', 'download_history_data、download_history_data2；财务按官方脚本能力通过 get_financial_data、get_raw_financial_data 读取本地已下载数据'],
    ['基础资料', 'get_instrument_detail、get_stock_list_in_sector、get_trading_dates'],
    ['证券/合约基础', 'is_stock、is_fund、is_future、get_stock_type、get_stock_name、get_open_date、get_contract_expire_date、get_contract_multiplier'],
    ['ETF/期权/因子', 'get_ETF_list、get_etf_list、get_option_detail_data、get_option_list、get_option_undl、get_option_undl_data、get_weight_in_index、get_turnover_rate、get_his_st_data、get_his_index_data、get_factor_data'],
    ['运行/客户端', 'get_client、run；额外提供 configure 用于配置 cfquant 客户端'],
  ];
  const dataConditionalRows = [
    ['交易日历/交易时段', 'get_trading_calendar、get_trading_period、get_kline_trading_period、get_all_trading_periods、get_period_list 已补同名条件入口；当前 QMT 暴露对应 callable 时可直接转发。'],
    ['板块维护', 'create_sector、add_sector、remove_sector、reset_sector、remove_stock_from_sector 已补同名条件入口；实际可用性取决于 QMT 策略环境权限和 callable。'],
    ['公式系统', 'create_formula、call_formula、subscribe_formula、unsubscribe_formula、get_formula_result 已补同名条件入口；订阅类 callback 会通过 cfquant 事件通道转发。'],
    ['L2 行情', '已接入六类 Level2 周期查询、原生订阅回调与退订，get_l2_quote/get_l2_order/get_l2_transaction 使用大 QMT 扩展行情查询；仍需对应数据权限。千档入口单独依赖原生 callable，不能以一档队列替代。'],
    ['下载类补充', 'download_sector_data、download_index_weight、download_history_contracts、download_holiday_data、download_etf_info、download_cb_data、download_his_st_data、download_metatable_data、download_tabular_data 已补同名条件入口。'],
    ['外部/表格数据', 'get_tabular_data、push_custom_data 已补同名条件入口；read_feather、write_feather 属于本地文件工具，暂不放入 QMT 桥接主链路。'],
  ];
  const dataWebRows = [
    ['实时行情', 'POST /api/data/full-tick、POST /api/data/market、POST /api/data/market-ex'],
    ['基础资料', 'POST /api/data/instrument、POST /api/data/sector'],
    ['历史下载/财务读取', 'POST /api/data/history/download、POST /api/data/financial、POST /api/data/financial/download'],
    ['订阅推送', 'POST /api/quotes/whole/subscribe、POST /api/quotes/subscribe、POST /api/quotes/unsubscribe、GET /api/quotes/latest、WS /ws/quotes'],
  ];
  const dataMissingRows = [
    ['行情服务器连接管理', 'connect、disconnect、reconnect、get_quote_server_status、watch_quote_server_status 属于 MiniQMT 客户端连接控制，不等价于大 QMT 策略桥接；当前用 cfquant.status / Web 状态页表达桥接状态。'],
    ['本地数据目录/文件工具', 'get_data_dir、read_feather、write_feather 属于 MiniQMT 本地目录或文件工具语义，不应强行映射到 QMT 运行端；后续可作为独立本地工具补充。'],
  ];
  return `
    <div class="api-doc-extra xt-compat-doc">
      <section>
        <h3>总体进度</h3>
        <p><code>xttrader</code> 已补齐原版 75 个公开方法的同名入口，签名已对齐；已补齐 <code>XtQuantTraderCallback</code> 原版 14 个公开回调方法。</p>
        <p><code>xtdata</code> 原版函数数量较多，cfquant 当前分为三类处理：核心行情/交易数据已实装；部分边缘能力已补同名条件入口；MiniQMT 客户端连接管理和本地文件工具不放进 QMT 桥接主链路。</p>
      </section>
      <section>
        <h3>xttrader 已平替</h3>
        ${apiDocTable(traderImplementedRows)}
      </section>
      <section>
        <h3>xttrader 部分平替</h3>
        ${apiDocTable(traderPartialRows)}
      </section>
      <section>
        <h3>xttrader 兼容入口</h3>
        ${apiDocTable(traderExposedRows)}
      </section>
      <section>
        <h3>xtdata 已平替/已覆盖</h3>
        ${apiDocTable(dataImplementedRows)}
      </section>
      <section>
        <h3>xtdata Web 已开放</h3>
        ${apiDocTable(dataWebRows)}
      </section>
      <section>
        <h3>xtdata 条件平替</h3>
        ${apiDocTable(dataConditionalRows)}
      </section>
      <section>
        <h3>xtdata 不建议强行平替</h3>
        ${apiDocTable(dataMissingRows)}
      </section>
      <section>
        <h3>当前兼容文档</h3>
        <p><code>docs/xtquant原版接口适配清单.md</code></p>
        <p><code>docs/大QMT内置接口.md</code></p>
      </section>
    </div>`;
}

let managedAccessKeys = [];
let managedAccessAccounts = [];
let accessAuditOffset = 0;
let accessAuditTotal = 0;

function accessKeyMessage(text) { $('accessKeyMessage').textContent = text; }
function accessTime(value) { return value ? new Date(value * 1000).toLocaleString() : '尚未使用'; }

function clearAccessKeySecret() {
  $('accessKeySecret').value = '';
  $('accessKeySecret').type = 'password';
  $('showAccessKeySecretBtn').textContent = '显示';
  $('accessKeySecretPanel').hidden = true;
}

function renderAccessAccountChoices(selected = []) {
  const all = $('accessKeyAllAccounts').checked;
  $('accessKeyAccounts').innerHTML = managedAccessAccounts.length ? managedAccessAccounts.map(row =>
    `<label class="checkbox-field"><input type="checkbox" data-access-account="${esc(row.account_key)}" ${selected.includes(row.account_key) ? 'checked' : ''} ${all ? 'disabled' : ''}><span>${row.name ? esc(row.name) + ' · ' : ''}${esc(row.account_id)} · ${esc(row.account_type)} · ${esc(row.bridge_id)}</span></label>`
  ).join('') : '<p class="metric-note">尚无可授权账号，请先完成绑定。</p>';
}

function editAccessKey(key = null) {
  clearAccessKeySecret();
  $('accessKeyForm').reset();
  $('accessKeyId').value = key?.id || '';
  $('accessKeyName').value = key?.name || '';
  $('accessKeyQuery').checked = key ? key.permissions.includes('query') : true;
  $('accessKeyTrade').checked = key ? key.permissions.includes('trade') : false;
  $('accessKeyAllAccounts').checked = !!key?.all_accounts;
  $('accessKeyEnabled').checked = key ? key.enabled : true;
  $('accessKeyPerMinute').value = key?.limits.requests_per_minute || 60;
  $('accessKeyPerSecond').value = key?.limits.requests_per_second || 5;
  $('accessKeyTrades').value = key?.limits.trades_per_minute || 10;
  $('saveAccessKeyBtn').textContent = key ? '保存修改' : '创建 Key';
  renderAccessAccountChoices(key?.account_keys || []);
}

async function refreshAccessKeys() {
  const data = await api('/api/access-keys');
  managedAccessKeys = data.items || [];
  managedAccessAccounts = data.accounts || [];
  clearAccessKeySecret();
  const selected = [...document.querySelectorAll('[data-access-account]:checked')].map(input => input.dataset.accessAccount);
  renderAccessAccountChoices(selected);
  $('accessKeyRows').innerHTML = managedAccessKeys.length ? managedAccessKeys.map(key => {
    const accounts = key.all_accounts ? '全部账号（含后续新增）' : key.account_keys.join('\n');
    return `<tr><td><strong>${esc(key.name)}</strong><br><code>${esc(key.masked)}</code></td>
      <td>${key.permissions.map(p => p === 'query' ? '查询' : '交易').join(' / ')}<div class="access-key-account-summary">${esc(accounts)}</div></td>
      <td>${key.limits.requests_per_minute} 次/分钟<br>${key.limits.requests_per_second} 次/秒<br>交易 ${key.limits.trades_per_minute} 笔/分钟</td>
      <td>${key.enabled ? '已启用' : '已停用'}<br>${esc(accessTime(key.last_used_at))}</td>
      <td><div class="access-key-actions">${[['edit','编辑'],['reveal','查看 Key'],['toggle',key.enabled ? '停用' : '启用'],['audit','记录'],['delete','删除']].map(([action,label]) => `<button type="button" data-access-key-action="${action}" data-key-id="${esc(key.id)}">${label}</button>`).join('')}</div></td></tr>`;
  }).join('') : '<tr><td colspan="5">尚未创建独立 Key，默认不会向 AI 开放交易。</td></tr>';
  const filter = $('accessAuditKeyFilter');
  const current = filter.value;
  filter.innerHTML = '<option value="">全部 Key（含已删除）</option>' + managedAccessKeys.map(key => `<option value="${esc(key.id)}">${esc(key.name)}</option>`).join('');
  if (current && !managedAccessKeys.some(key => key.id === current)) filter.add(new Option(`历史 Key ${current}`, current));
  filter.value = current;
}

async function refreshAccessAudit(reset = false) {
  if (reset) accessAuditOffset = 0;
  const params = new URLSearchParams({key_id: $('accessAuditKeyFilter').value, offset: String(accessAuditOffset), limit: '30'});
  const data = await api(`/api/access-keys/audit?${params}`);
  accessAuditTotal = data.total || 0;
  const labels = {succeeded: '接口成功', denied: '已拒绝', failed: '执行失败', pending: '待核查 / 执行中'};
  $('accessAuditRows').innerHTML = data.items.length ? data.items.map(item => `<tr>
    <td>${esc(accessTime(item.at))}<br>${esc(item.ip)}</td><td>${esc(item.key_name)}<br><code>${esc(item.key_id)}</code><div class="access-key-account-summary">${esc(item.accounts.join('\n') || '—')}</div></td>
    <td>${esc(item.action)}<br><code>${esc(item.method)} ${esc(item.path)}</code></td>
    <td>${esc(labels[item.outcome] || item.outcome)} · ${esc(String(item.status || '—'))}<br>${esc(item.code || '')}
    <details><summary>参数与结果</summary><pre>${esc(JSON.stringify({parameters:item.parameters, result:item.result, completed_at:item.completed_at}, null, 2))}</pre></details></td></tr>`).join('') : '<tr><td colspan="4">暂无审计记录。</td></tr>';
  $('accessAuditStatus').textContent = `共 ${accessAuditTotal} 条，本页 ${accessAuditTotal ? accessAuditOffset + 1 : 0}–${Math.min(accessAuditOffset + data.items.length, accessAuditTotal)}`;
  $('previousAccessAuditBtn').disabled = accessAuditOffset === 0;
  $('nextAccessAuditBtn').disabled = accessAuditOffset + 30 >= accessAuditTotal;
}

async function saveManagedAccessKey(event) {
  event.preventDefault();
  const permissions = [];
  if ($('accessKeyQuery').checked) permissions.push('query');
  if ($('accessKeyTrade').checked) permissions.push('trade');
  const accounts = [...document.querySelectorAll('[data-access-account]:checked')].map(input => input.dataset.accessAccount);
  if (!permissions.length) return accessKeyMessage('请至少选择查询或交易权限。');
  if (!$('accessKeyAllAccounts').checked && !accounts.length) return accessKeyMessage('请选择可访问账号，或明确授权全部账号。');
  const body = {id: $('accessKeyId').value, name: $('accessKeyName').value.trim(), permissions,
    account_keys: accounts, all_accounts: $('accessKeyAllAccounts').checked, enabled: $('accessKeyEnabled').checked,
    limits: {requests_per_minute: Number($('accessKeyPerMinute').value), requests_per_second: Number($('accessKeyPerSecond').value), trades_per_minute: Number($('accessKeyTrades').value)}};
  if (!body.name) return accessKeyMessage('请填写 Key 名称。');
  const button = $('saveAccessKeyBtn');
  button.disabled = true;
  try {
    await api('/api/access-keys', {method:'POST', body:JSON.stringify(body)});
    editAccessKey();
    await refreshAccessKeys();
    await refreshAccessAudit(true);
    accessKeyMessage(body.id ? 'Key 配置已保存，即刻生效。' : 'Key 已创建。点击列表中的“查看 Key”获取密钥。');
  } catch (error) { accessKeyMessage(error.message); }
  finally { button.disabled = false; }
}

async function handleManagedAccessKey(event) {
  const button = event.target.closest('[data-access-key-action]');
  if (!button) return;
  const key = managedAccessKeys.find(item => item.id === button.dataset.keyId);
  if (!key) return;
  const action = button.dataset.accessKeyAction;
  button.disabled = true;
  try {
    if (action === 'edit') {
      editAccessKey(key);
      $('accessKeyName').focus();
      accessKeyMessage(`正在编辑：${key.name}`);
    } else if (action === 'reveal') {
      clearAccessKeySecret();
      const data = await api('/api/access-keys/reveal', {method:'POST', body:JSON.stringify({id:key.id})});
      $('accessKeySecret').value = data.api_key;
      $('accessKeySecretLabel').textContent = `${key.name} · Key 明文`;
      $('accessKeySecretPanel').hidden = false;
      $('accessKeySecretPanel').scrollIntoView({block:'nearest'});
      await refreshAccessAudit(true);
    } else if (action === 'audit') {
      $('accessAuditKeyFilter').value = key.id;
      const disclosure = $('accessAuditKeyFilter').closest('details');
      if (disclosure) disclosure.open = true;
      await refreshAccessAudit(true);
      $('accessAuditKeyFilter').focus({ preventScroll: true });
      $('accessAuditStatus').scrollIntoView({block:'nearest'});
    } else {
      if (action === 'delete' && !window.confirm(`删除“${key.name}”后，此 Key 将立即失效，操作历史保留。确定删除？`)) return;
      const path = action === 'delete' ? '/api/access-keys/delete' : '/api/access-keys';
      const body = action === 'delete' ? {id:key.id} : {id:key.id, enabled:!key.enabled};
      await api(path, {method:'POST', body:JSON.stringify(body)});
      if ($('accessKeyId').value === key.id) editAccessKey();
      await refreshAccessKeys();
      await refreshAccessAudit(true);
      accessKeyMessage(action === 'delete' ? 'Key 已删除，审计记录已保留。' : 'Key 状态已更新。');
    }
  } catch (error) { accessKeyMessage(error.message); }
  finally { button.disabled = false; }
}

function wireManagedAccessKeys() {
  $('openAiAccessKeys').addEventListener('click', () => {
    if (state.tutorialReaderSession) closeTutorialReader();
    setView('settings');
    setSettingsTab('api-key');
  });
  $('accessKeyForm').addEventListener('submit', saveManagedAccessKey);
  $('resetAccessKeyBtn').addEventListener('click', () => editAccessKey());
  $('refreshAccessKeysBtn').addEventListener('click', () => refreshAccessKeys().catch(error => accessKeyMessage(error.message)));
  $('accessKeyRows').addEventListener('click', handleManagedAccessKey);
  $('accessKeyAllAccounts').addEventListener('change', () => {
    document.querySelectorAll('[data-access-account]').forEach(input => { input.disabled = $('accessKeyAllAccounts').checked; });
  });
  $('showAccessKeySecretBtn').addEventListener('click', () => {
    const show = $('accessKeySecret').type === 'password';
    $('accessKeySecret').type = show ? 'text' : 'password';
    $('showAccessKeySecretBtn').textContent = show ? '隐藏' : '显示';
  });
  $('copyAccessKeySecretBtn').addEventListener('click', async () => {
    try { await copyTextWithFallback($('accessKeySecret').value); accessKeyMessage('Key 已复制。'); }
    catch { accessKeyMessage('复制失败，请手动复制。'); }
  });
  $('hideAccessKeySecretBtn').addEventListener('click', clearAccessKeySecret);
  $('refreshAccessAuditBtn').addEventListener('click', () => refreshAccessAudit(true).catch(error => accessKeyMessage(error.message)));
  $('accessAuditKeyFilter').addEventListener('change', () => refreshAccessAudit(true).catch(error => accessKeyMessage(error.message)));
  $('previousAccessAuditBtn').addEventListener('click', () => { accessAuditOffset = Math.max(0, accessAuditOffset - 30); refreshAccessAudit().catch(error => accessKeyMessage(error.message)); });
  $('nextAccessAuditBtn').addEventListener('click', () => { accessAuditOffset += 30; refreshAccessAudit().catch(error => accessKeyMessage(error.message)); });
}

function renderApiKeyStatus(info) {
  const input = $('apiKeyInput');
  const status = $('apiKeyStatus');
  if (!input || !status) return;
  if (info && Object.prototype.hasOwnProperty.call(info, 'api_key')) {
    state.apiKey = info.api_key || '';
  }
  if (state.apiKey) {
    input.value = state.apiKey;
  }
  if (info && info.enabled) {
    status.textContent = `已启用 ${info.masked || ''}`;
  } else {
    status.textContent = '未启用';
  }
}

async function saveApiKey(options = {}) {
  const input = $('apiKeyInput');
  const body = options.generate ? { generate: true } : { api_key: input.value.trim() };
  const data = await api('/api/apikey', { method: 'POST', body: JSON.stringify(body) });
  const apiKey = data.api_key || body.api_key || '';
  state.apiKey = apiKey;
  if (apiKey) {
    input.value = apiKey;
  } else {
    input.value = '';
  }
  renderApiKeyStatus(data);
  updateApiRequestPreview();
  log(options.generate ? 'API Key 已随机生成' : 'API Key 已保存', { enabled: !!apiKey });
}

function toggleApiKeyVisible() {
  const input = $('apiKeyInput');
  const button = $('toggleApiKeyBtn');
  const visible = input.type === 'text';
  input.type = visible ? 'password' : 'text';
  button.textContent = visible ? '显示' : '隐藏';
}

async function copyApiKey() {
  const value = $('apiKeyInput').value.trim();
  if (!value) {
    log('API Key 为空，无法复制');
    return;
  }
  await navigator.clipboard.writeText(value);
  log('API Key 已复制');
}

function renderServerAccessLegacy(info) {
  state.serverAccess = info || {};
  const allowRemote = !!state.serverAccess.allow_remote;
  const configuredHost = state.serverAccess.configured_host || (allowRemote ? '0.0.0.0' : '127.0.0.1');
  const boundHost = state.serverAccess.bound_host || configuredHost;
  const boundPort = state.serverAccess.bound_port || window.location.port || '';
  const statusParts = [
    `当前监听 ${boundHost}${boundPort ? `:${boundPort}` : ''}`,
    allowRemote ? '已允许外部 IP 访问' : '仅本机 127.0.0.1 访问',
  ];
  if (state.serverAccess.requires_restart) {
    statusParts.push('重启 Web 服务后生效');
  }

  const overviewToggle = $('allowRemoteAccess');
  if (overviewToggle) overviewToggle.checked = allowRemote;
  const apiToggle = $('allowApiRemoteAccess');
  if (apiToggle) apiToggle.checked = allowRemote;
  const overviewStatus = $('serverAccessStatus');
  if (overviewStatus) overviewStatus.textContent = statusParts.join('；');
  const apiStatus = $('apiServerStatus');
  if (apiStatus) apiStatus.textContent = statusParts.join('；');

  const baseInput = $('apiBaseUrlInput');
  if (baseInput && !baseInput.value.trim()) {
    baseInput.value = apiBaseUrlForPage(state.serverAccess.api_base_url || window.location.origin);
  } else if (baseInput && baseInput.value.trim()) {
    const effectiveBaseUrl = apiBaseUrlForPage(baseInput.value);
    if (effectiveBaseUrl !== normalizeApiBaseUrl(baseInput.value)) baseInput.value = effectiveBaseUrl;
  }
  updateApiRequestPreview();
}

async function saveServerAccessFromUiLegacy(source = 'api') {
  const allowToggle = source === 'overview' ? $('allowRemoteAccess') : $('allowApiRemoteAccess');
  const allowRemote = !!(allowToggle && allowToggle.checked);
  const baseInput = $('apiBaseUrlInput');
  let apiBaseUrl = '';
  if (baseInput) {
    const normalized = normalizeApiBaseUrl(baseInput.value);
    baseInput.value = normalized;
    apiBaseUrl = normalized;
  }
  const data = await api('/api/server-access', {
    method: 'POST',
    body: JSON.stringify({ allow_remote: allowRemote, api_base_url: apiBaseUrl }),
  });
  renderServerAccess(data);
  log('访问设置已保存', { allow_remote: !!data.allow_remote, api_base_url: data.api_base_url || '', requires_restart: !!data.requires_restart });
}

function setServerAccessStatus(message = '', level = '') {
  const status = $('apiServerStatus');
  if (!status) return;
  status.textContent = message;
  status.classList.remove('is-ok', 'is-error', 'is-busy');
  if (level) status.classList.add(`is-${level}`);
}

function setServerAccessBusy(busy, mode = 'save') {
  const activeId = mode === 'reload' ? 'reloadWebServerBtn' : 'saveApiServerBtn';
  ['saveApiServerBtn', 'reloadWebServerBtn'].forEach((id) => {
    const button = $(id);
    if (!button) return;
    if (!button.dataset.idleText) button.dataset.idleText = button.textContent;
    button.disabled = !!busy;
    if (button.id === activeId) {
      button.textContent = busy
        ? (mode === 'reload' ? '正在重载...' : '正在保存...')
        : button.dataset.idleText;
    } else if (!busy) {
      button.textContent = button.dataset.idleText;
    }
  });
}

function renderServerAccess(info) {
  state.serverAccess = info || {};
  const allowRemote = !!state.serverAccess.allow_remote;
  const configuredHost = state.serverAccess.configured_host || (allowRemote ? '0.0.0.0' : '127.0.0.1');
  const boundHost = state.serverAccess.bound_host || configuredHost;
  const configuredPort = state.serverAccess.configured_port || state.serverAccess.web_port || 8765;
  const boundPort = state.serverAccess.bound_port || window.location.port || configuredPort;
  const domains = state.serverAccess.allowed_domains || [];
  const authEnabled = !!state.serverAccess.web_auth_enabled;
  const restartRequired = !!(state.serverAccess.requires_restart || state.serverAccess.restart_required);
  const statusParts = [
    `当前监听 ${boundHost}${boundPort ? `:${boundPort}` : ''}`,
    `配置端口 ${configuredPort}`,
    allowRemote ? '外网访问已开启' : '仅本机访问',
    domains.length ? `白名单 ${domains.join(',')}` : '未设置白名单',
    authEnabled ? '网页登录已启用' : '网页登录未启用',
  ];
  if (restartRequired) statusParts.push('需要重载');

  const listenText = `${boundHost}${boundPort ? `:${boundPort}` : ''}`;
  const scopeText = allowRemote ? '允许外网访问' : '仅本机访问';
  const authText = authEnabled ? '已启用' : '未启用';
  const currentListenValue = $('webCurrentListenValue');
  if (currentListenValue) currentListenValue.textContent = listenText;
  const configuredPortValue = $('webConfiguredPortValue');
  if (configuredPortValue) configuredPortValue.textContent = String(configuredPort);
  const accessScopeValue = $('webAccessScopeValue');
  if (accessScopeValue) accessScopeValue.textContent = domains.length ? `${scopeText}，${domains.length} 条白名单` : scopeText;
  const authStateValue = $('webAuthStateValue');
  if (authStateValue) authStateValue.textContent = authText;
  const logoutBtn = $('webAuthLogoutBtn');
  if (logoutBtn) logoutBtn.classList.toggle('hidden', !authEnabled);

  const overviewToggle = $('allowRemoteAccess');
  if (overviewToggle) overviewToggle.checked = allowRemote;
  const apiToggle = $('allowApiRemoteAccess');
  if (apiToggle) apiToggle.checked = allowRemote;
  const portInput = $('webPortInput');
  if (portInput) portInput.value = configuredPort;
  const domainsInput = $('webAllowedDomainsInput');
  if (domainsInput) domainsInput.value = state.serverAccess.allowed_domains_text || domains.join(',');
  const authToggle = $('webAuthEnabledInput');
  if (authToggle) authToggle.checked = authEnabled;
  const usernameInput = $('webAuthUsernameInput');
  if (usernameInput) {
    usernameInput.value = state.serverAccess.web_auth_username || (state.serverAccess.web_auth && state.serverAccess.web_auth.username) || '';
  }
  const passwordInput = $('webAuthPasswordInput');
  if (passwordInput && !passwordInput.matches(':focus')) passwordInput.value = '';
  const passwordFilePath = $('webAuthPasswordFilePath');
  if (passwordFilePath) {
    passwordFilePath.textContent = String(
      state.serverAccess.web_auth_password_file
      || (state.serverAccess.web_auth && state.serverAccess.web_auth.password_file)
      || '重置后生成'
    ).trim();
  }

  const overviewStatus = $('serverAccessStatus');
  if (overviewStatus) overviewStatus.textContent = statusParts.join('；');
  const apiStatus = $('apiServerStatus');
  if (apiStatus && !apiStatus.textContent) {
    setServerAccessStatus(statusParts.join('；'));
  }

  const baseInput = $('apiBaseUrlInput');
  if (baseInput && !baseInput.value.trim()) {
    const currentUrl = state.serverAccess.api_base_url || state.serverAccess.local_url || window.location.origin;
    baseInput.value = apiBaseUrlForPage(currentUrl);
  } else if (baseInput && baseInput.value.trim()) {
    const effectiveBaseUrl = apiBaseUrlForPage(baseInput.value);
    if (effectiveBaseUrl !== normalizeApiBaseUrl(baseInput.value)) baseInput.value = effectiveBaseUrl;
  }
  if (!authEnabled) {
    clearWebAuthToken();
    hideWebAuthOverlay();
  }
  updateApiRequestPreview();
}

function renderTransport(info) {
  const transport = (info && info.transport) || info || {};
  const nextMode = transport.mode || info && info.mode;
  if (nextMode) {
    state.transportMode = normalizeTransportMode(nextMode);
  }
  if (!state.transportMode) {
    state.transportMode = 'ctypes';
  }
  const currentMode = normalizeTransportMode(state.transportMode);
  syncTopStatusDisplay();
  const label = transport.label || transportModeLabel(currentMode);
  const detailLabel = transport.detail_label || transportModeDetailLabel(currentMode);
  const summary = transport.summary || {};
  const transportStatus = $('transportStatus');
  if (transportStatus) {
    const pipeStatus = state.pipeHubStatus && state.pipeHubStatus.status;
    const pipeReady = !!(
      state.pipeHubStatus
      && state.pipeHubStatus.running
      && pipeStatus
      && pipeStatus.qmt_connected
    );
    const advancedReady = !!(
      state.bridgeStatus
      && (
        (state.bridgeStatus.modes
          && state.bridgeStatus.modes.socket
          && state.bridgeStatus.modes.socket.ready)
        || (
          state.bridgeStatus.normal
          && state.bridgeStatus.normal.online
          && state.bridgeStatus.trade
          && state.bridgeStatus.trade.online
        )
      )
    );
    const ctypesReady = !!(
      (state.bridgeStatus
        && state.bridgeStatus.modes
        && state.bridgeStatus.modes.ctypes
        && state.bridgeStatus.modes.ctypes.ready)
      || pipeReady
    );
    const online = isCtypesTransportMode(activeAccountMode()) ? ctypesReady : advancedReady;
    setStatus('transportStatus', online, `${label}：${detailLabel}\n${summary.request_scope || ''}`);
    const labelNode = $('transportStatusLabel');
    if (labelNode) labelNode.textContent = isCtypesTransportMode(currentMode) ? `${transportModeLabel(currentMode, true)}端` : '高级模式';
  }
  const tcpLabel = $('tcpStatusLabel');
  if (tcpLabel) tcpLabel.textContent = 'A TCP（库通信）';
  syncTransportChannelControls();
  refreshTestsIfVisible();
}

function syncTopStatusDisplay() {
  const universal = isCtypesTransportMode(activeAccountMode()) && !isAdvancedTransportMode(activeAccountMode());
  ['tcpStatus', 'normalStatus', 'tradeStatus'].forEach((id) => {
    const node = $(id);
    if (node) node.style.display = universal && id !== 'tcpStatus' ? 'none' : '';
  });
}

function syncTransportChannelControls() {
  const mode = activeAccountMode();
  const universal = isCtypesTransportMode(mode);
  const tcp = normalizeTransportMode(mode) === 'socket';
  const modeLabel = transportModeLabel(mode);
  const query = $('queryChannel');
  const trade = $('tradeChannel');
  [query, trade].forEach((node) => {
    if (!node) return;
    node.disabled = universal || tcp;
    node.title = isAdvancedTransportMode(mode)
      ? '高级模式行情与回调走普通端，下单、撤单和账户查询走交易端'
      : universal
      ? `${modeLabel}由 ctypes 单桥自动路由`
      : '高级模式交易和账户查询固定走交易端；下载和行情订阅固定走普通 QMT';
  });
  if (universal) {
    if (query) query.value = 'normal';
    if (trade) trade.value = 'trade';
  } else if (tcp) {
    if (query) query.value = 'trade';
    if (trade) trade.value = 'trade';
  }
}

function renderPipeHub(info) {
  state.pipeHubStatus = info || null;
}

async function saveServerAccessFromUi(source = 'api', options = {}) {
  const mode = options.reload ? 'reload' : 'save';
  const allowToggle = source === 'overview' ? $('allowRemoteAccess') : $('allowApiRemoteAccess');
  const allowRemote = !!(allowToggle && allowToggle.checked);
  const portInput = $('webPortInput');
  const configuredPort = Number(portInput && portInput.value ? portInput.value : 8765);
  if (!Number.isInteger(configuredPort) || configuredPort < 1 || configuredPort > 65535) {
    setServerAccessStatus('保存失败：网页端口必须是 1 到 65535。', 'error');
    if (portInput) portInput.focus();
    log('网页端口无效', { port: portInput ? portInput.value : '' });
    return;
  }
  const baseInput = $('apiBaseUrlInput');
  let apiBaseUrl = '';
  if (baseInput) {
    const normalized = normalizeApiBaseUrl(baseInput.value);
    baseInput.value = normalized;
    apiBaseUrl = normalized;
  }
  const authEnabled = !!($('webAuthEnabledInput') && $('webAuthEnabledInput').checked);
  const authUsername = $('webAuthUsernameInput') ? $('webAuthUsernameInput').value.trim() : '';
  const authPassword = $('webAuthPasswordInput') ? $('webAuthPasswordInput').value : '';
  const authConfigured = !!(state.serverAccess && state.serverAccess.web_auth && state.serverAccess.web_auth.configured);
  if (authEnabled && !authConfigured && !authPassword) {
    setServerAccessStatus('保存失败：首次启用网页登录需要填写密码。', 'error');
    const passwordInput = $('webAuthPasswordInput');
    if (passwordInput) passwordInput.focus();
    log('首次启用网页登录需要填写密码');
    return;
  }
  const previousAuthEnabled = !!(state.serverAccess && state.serverAccess.web_auth_enabled);
  const previousAuthUsername = state.serverAccess ? (state.serverAccess.web_auth_username || '') : '';
  const authChanged = previousAuthEnabled !== authEnabled || (authEnabled && authUsername && authUsername !== previousAuthUsername) || !!authPassword;
  const body = {
    allow_remote: allowRemote,
    api_base_url: apiBaseUrl,
    web_port: configuredPort,
    allowed_domains: $('webAllowedDomainsInput') ? $('webAllowedDomainsInput').value.trim() : '',
    web_auth_enabled: authEnabled,
    web_auth_username: authUsername,
    web_auth_password: authPassword,
    reload: !!options.reload,
  };
  setServerAccessBusy(true, mode);
  setServerAccessStatus(options.reload ? '正在保存设置并重载 Web 服务...' : '正在保存设置...', 'busy');
  try {
    const data = await api('/api/server-access', {
      method: 'POST',
      body: JSON.stringify(body),
    });
    if ($('webAuthPasswordInput')) $('webAuthPasswordInput').value = '';
    if (authChanged) clearWebAuthToken();
    renderServerAccess(data);
    const reloadInfo = data.reload || null;
    if (reloadInfo) {
      const nextUrl = reloadInfo.next_url || data.next_url || '';
      setServerAccessStatus(nextUrl ? `已保存，Web 正在重载；当前页面会等待服务恢复后跳转到 ${nextUrl}` : '已保存，Web 正在重载；当前页面会等待服务恢复。', 'busy');
    } else {
      const restartText = data.requires_restart || data.restart_required ? '，端口或监听地址变更需重载后生效。' : '。';
      setServerAccessStatus(`已保存${restartText}`, 'ok');
    }
    log(reloadInfo ? '访问设置已保存，Web 正在重载' : '访问设置已保存', {
      allow_remote: !!data.allow_remote,
      web_port: data.web_port || data.configured_port,
      requires_restart: !!data.requires_restart,
    });
    if (reloadInfo) {
      const result = await waitForProjectReloadHealth(reloadInfo);
      if (result.ok) {
        const targetUrl = nextUrl || window.location.href;
        setServerAccessStatus(targetUrl ? `Web 已恢复，正在跳转到 ${targetUrl}` : 'Web 已恢复，正在刷新页面。', 'ok');
        setTimeout(() => {
          window.location.replace(projectReloadNavigateUrl(targetUrl));
        }, 500);
      } else {
        const reason = result.error ? `，最后一次错误：${result.error}` : '';
        setServerAccessStatus(`已保存，但 Web 重载未确认${reason}。请重新打开 ${nextUrl || '当前地址'}；如仍无法恢复，请运行 restart_cfquant.bat。`, 'error');
      }
      return;
    }
    if (authEnabled && authChanged) {
      showWebAuthOverlay('请使用当前账号密码登录');
    }
  } catch (error) {
    setServerAccessStatus(`保存失败：${error.message}`, 'error');
    log(options.reload ? 'Web 重载失败' : '访问设置保存失败', { error: error.message });
  } finally {
    setServerAccessBusy(false, mode);
  }
}

async function resetWebAuthPasswordFromUi() {
  const confirmed = window.confirm(
    '确认重置 Web 管理员密码吗？旧密码和所有现有登录会话会立即失效，新密码将写入项目目录的文本文件。'
  );
  if (!confirmed) return;
  const button = $('resetWebAuthPasswordBtn');
  const status = $('webAuthResetStatus');
  if (button) {
    button.disabled = true;
    button.textContent = '正在生成...';
  }
  if (status) status.textContent = '正在生成新密码...';
  try {
    const data = await api('/api/web-auth/reset-password', {
      method: 'POST',
      body: JSON.stringify({}),
    });
    const passwordFile = String(data.password_file || '').trim();
    if (!passwordFile) throw new Error('服务端未返回密码文件路径');
    if (status) status.textContent = `密码已重置，请打开：${passwordFile}`;
    setServerAccessStatus(`密码已重置，请打开密码文件查看新密码：${passwordFile}`, 'ok');
    state.serverAccess = {
      ...(state.serverAccess || {}),
      web_auth_enabled: true,
      web_auth_username: data.username || (state.serverAccess && state.serverAccess.web_auth_username) || 'admin',
      web_auth_password_file: passwordFile,
    };
    const passwordFilePath = $('webAuthPasswordFilePath');
    if (passwordFilePath) passwordFilePath.textContent = passwordFile;
    clearWebAuthToken();
    state.webAuthStatus = null;
    showWebAuthOverlay(`密码已重置，请打开以下文件查看新密码：${passwordFile}`);
  } catch (error) {
    if (status) status.textContent = `重置失败：${error.message}`;
    setServerAccessStatus(`密码重置失败：${error.message}`, 'error');
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = '重置密码并生成文件';
    }
  }
}

async function refreshTransport() {
  try {
    const data = await api('/api/transport');
    const pipeHub = await api('/api/pipe-hub').catch(() => null);
    renderPipeHub(pipeHub);
    renderTransport(data);
    return data;
  } catch (error) {
    setStatus('transportStatus', false, error.message);
    return null;
  }
}

function showWebAuthOverlay(message = '') {
  const overlay = $('webAuthOverlay');
  if (!overlay) return;
  overlay.classList.remove('hidden');
  overlay.scrollTop = 0;
  window.scrollTo({ top: 0, left: 0 });
  setWebAuthLoginBusy(false);
  setWebAuthLoginStatus(message, message ? 'info' : 'info');
  const userInput = $('webAuthLoginUserInput');
  if (userInput && !userInput.value) {
    userInput.value = state.serverAccess && state.serverAccess.web_auth_username ? state.serverAccess.web_auth_username : '';
  }
  const passwordInput = $('webAuthLoginPasswordInput');
  if (passwordInput) passwordInput.value = '';
  if (userInput) userInput.focus();
}

function hideWebAuthOverlay() {
  const overlay = $('webAuthOverlay');
  if (overlay) overlay.classList.add('hidden');
}

async function logoutWebAuth() {
  try {
    await api('/api/web-auth/logout', { method: 'POST', body: '{}' });
  } catch (error) {
    log('网页登录退出失败', { error: error.message });
  } finally {
    clearWebAuthToken();
    state.webAuthStatus = null;
    showWebAuthOverlay('已退出登录');
  }
}

async function loginWebAuth(event) {
  if (event) event.preventDefault();
  const username = $('webAuthLoginUserInput') ? $('webAuthLoginUserInput').value.trim() : '';
  const password = $('webAuthLoginPasswordInput') ? $('webAuthLoginPasswordInput').value : '';
  const remember = true;
  if (!username) {
    setWebAuthLoginStatus('请输入管理员账号', 'error');
    const input = $('webAuthLoginUserInput');
    if (input) input.focus();
    return;
  }
  if (!password) {
    setWebAuthLoginStatus('请输入管理员密码', 'error');
    const input = $('webAuthLoginPasswordInput');
    if (input) input.focus();
    return;
  }
  setWebAuthLoginBusy(true);
  setWebAuthLoginStatus('正在校验账号密码...', 'info');
  try {
    const response = await fetch('/api/web-auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password, remember }),
    });
    const payload = await response.json();
    if (!payload.ok) throw new Error(payload.error || `HTTP ${response.status}`);
    const persistent = payload.data.remember !== false;
    setWebAuthToken(payload.data.token || '', { remember: persistent });
    state.webAuthStatus = payload.data;
    setWebAuthLoginStatus('登录成功，正在进入控制台...', 'ok');
    hideWebAuthOverlay();
    await loadConfig();
    await continueAfterConfig();
    log('网页登录成功', { username: payload.data.username || username, remember: persistent });
  } catch (error) {
    clearWebAuthToken();
    setWebAuthLoginStatus(error.message, 'error');
  } finally {
    setWebAuthLoginBusy(false);
  }
}

function syncPythonEnvironmentField(prefix) {
  const mode = $(`${prefix}PythonEnvironmentMode`);
  const input = $(`${prefix}PythonExecutable`);
  if (!mode || !input) return;
  const custom = mode.value === 'custom';
  input.classList.toggle('hidden', !custom);
  input.disabled = !custom;
  if (prefix === 'settings') {
    input.closest('.field').hidden = !custom;
    $('savePythonEnvironmentBtn').textContent = custom ? '保存并安装 SDK' : '保存安装设置';
  }
  if (custom) input.required = true;
  else input.required = false;
}

function showSetupOverlay(message = '') {
  const overlay = $('setupOverlay');
  if (!overlay) return;
  overlay.classList.remove('hidden');
  const accountInput = $('setupAccountId');
  const accountTypeInput = $('setupAccountType');
  const qmtDirInput = $('setupQmtDir');
  const qmtTradeDirInput = $('setupQmtTradeDir');
  const modeInput = $('setupMode');
  const pythonModeInput = $('setupPythonEnvironmentMode');
  const pythonExecutableInput = $('setupPythonExecutable');
  const adminFields = $('setupAdminFields');
  const adminUsernameInput = $('setupAdminUsername');
  const adminPasswordInput = $('setupAdminPassword');
  const adminPasswordConfirmInput = $('setupAdminPasswordConfirm');
  const adminRequired = setupRequiresAdminRegistration();
  const setup = state.setup || {};
  const defaultKey = setup.default_account_key || state.defaultAccountKey || setup.default_account_id;
  const defaultConfig = setup.account_configs && setup.account_configs[defaultKey];
  if (adminFields) adminFields.classList.toggle('hidden', !adminRequired);
  if (adminUsernameInput && adminRequired && !adminUsernameInput.value) {
    adminUsernameInput.value = (state.serverAccess && state.serverAccess.web_auth_username) || 'admin';
  }
  if (adminPasswordInput) adminPasswordInput.value = '';
  if (adminPasswordConfirmInput) adminPasswordConfirmInput.value = '';
  if (accountTypeInput) {
    accountTypeInput.value = normalizeAccountType(setup.default_account_type || state.defaultAccountType || (defaultConfig && defaultConfig.account_type) || 'STOCK');
  }
  if (qmtDirInput && !qmtDirInput.value) {
    qmtDirInput.value = qmtDeploymentPath(setup.default_qmt_dir || (defaultConfig && defaultConfig.qmt_dir) || '');
  }
  if (modeInput) modeInput.value = (defaultConfig && defaultConfig.mode) || DEFAULT_BINDING_MODE;
  const pythonEnvironment = setup.python_environment || {};
  if (pythonModeInput) pythonModeInput.value = pythonEnvironment.mode || 'default';
  if (pythonExecutableInput && !pythonExecutableInput.value) pythonExecutableInput.value = pythonEnvironment.configured_executable || '';
  syncPythonEnvironmentField('setup');
  if (qmtTradeDirInput && !qmtTradeDirInput.value) {
    qmtTradeDirInput.value = qmtDeploymentPath(setup.default_qmt_trade_dir || (defaultConfig && defaultConfig.qmt_trade_dir) || '');
  }
  if ($('setupQmtAutoLogin')) {
    $('setupQmtAutoLogin').checked = defaultQmtAutoLoginSettings(defaultConfig && defaultConfig.account_id ? defaultConfig.qmt_auto_login : undefined).enabled;
    fillQmtLoginCredentials('setup', defaultQmtAutoLoginSettings(defaultConfig?.account_id ? (defaultConfig.qmt_auto_login || {}) : undefined), qmtDirInput ? qmtDirInput.value : '', (defaultConfig || {}).account_key);
  }
  fillQmtStrategySettings('setup', defaultConfig && defaultConfig.account_id ? (defaultConfig.qmt_strategy || { enabled: false }) : undefined);
  syncAdvancedQmtDirField('setupQmtTradeDir', modeInput && modeInput.value);
  updateSetupSteps('config');
  const status = $('setupStatus');
  if (status) status.textContent = message;
  overlay.scrollTop = 0;
  const card = overlay.querySelector('.setup-card');
  if (card) card.scrollTop = 0;
  const focusTarget = [
    adminRequired ? adminUsernameInput : null,
    accountInput,
    qmtDirInput,
  ].find((input) => input && !input.value.trim()) || accountInput;
  if (focusTarget) window.requestAnimationFrame(() => focusTarget.focus());
}

function clearOnboardingAutoShown() {
  for (let index = localStorage.length - 1; index >= 0; index -= 1) {
    const key = localStorage.key(index);
    if (key && key.indexOf('cfquant.onboarding_auto_shown') === 0) {
      localStorage.removeItem(key);
    }
  }
}

function onboardingAutoShownKey() {
  const setup = state.setup || {};
  const accountId = setup.default_account_id || state.defaultAccountId || state.accountId || 'default';
  const accountType = normalizeAccountType(setup.default_account_type || state.defaultAccountType || state.accountType || 'STOCK');
  const mode = setup.default_mode || activeAccountMode() || 'ctypes';
  return `${ONBOARDING_AUTO_SHOWN_KEY}.${accountType}.${accountId}.${mode}`;
}

function updateSetupSteps(activeStep) {
  const order = ['config', 'identity', 'qmt'];
  const activeIndex = Math.max(0, order.indexOf(activeStep));
  document.querySelectorAll('[data-setup-step]').forEach((node) => {
    const index = order.indexOf(node.dataset.setupStep);
    node.classList.toggle('done', index >= 0 && index < activeIndex);
    node.classList.toggle('active', index === activeIndex);
  });
}

function hideSetupOverlay() {
  resetQmtLoginPassword('setup');
  const overlay = $('setupOverlay');
  if (overlay) overlay.classList.add('hidden');
}

async function submitSetupForm(event) {
  if (event) event.preventDefault();
  const form = $('setupForm');
  if (form.dataset.saving === 'true') return;
  const status = $('setupStatus');
  const adminRequired = setupRequiresAdminRegistration();
  const body = {
    account_id: $('setupAccountId') ? $('setupAccountId').value.trim() : '',
    account_type: $('setupAccountType') ? $('setupAccountType').value : 'STOCK',
    qmt_dir: $('setupQmtDir') ? qmtDeploymentPath($('setupQmtDir').value) : '',
    qmt_trade_dir: $('setupQmtTradeDir') ? qmtDeploymentPath($('setupQmtTradeDir').value) : '',
    mode: $('setupMode') ? $('setupMode').value : DEFAULT_BINDING_MODE,
    python_environment: {
      mode: $('setupPythonEnvironmentMode') ? $('setupPythonEnvironmentMode').value : 'default',
      python_executable: $('setupPythonExecutable') ? $('setupPythonExecutable').value.trim() : '',
    },
    qmt_strategy: readQmtStrategySettings('setup'),
    web_auth_enabled: !!($('setupEnableWebAuth') && $('setupEnableWebAuth').checked),
  };
  if (body.python_environment.mode === 'custom' && !body.python_environment.python_executable) {
    if (status) status.textContent = '请输入指定 Python 解释器路径';
    const input = $('setupPythonExecutable');
    if (input) input.focus();
    return;
  }
  body.qmt_auto_login = { enabled: !!($('setupQmtAutoLogin') && $('setupQmtAutoLogin').checked), auto_fill_credentials: qmtAutoFillCredentials('setup'), restart_times: ['09:00'] };
  const setupAutoUpdate = $('setupQmtAutoUpdate');
  if (setupAutoUpdate?.checked || setupAutoUpdate?.dataset.configured === 'true') {
    body.qmt_auto_login.auto_update = !!setupAutoUpdate.checked;
  }
  if (body.qmt_auto_login.auto_fill_credentials && $('setupQmtLoginAccount') && $('setupQmtLoginAccount').value.trim()) body.qmt_auto_login.login_account = $('setupQmtLoginAccount').value.trim();
  if (body.qmt_auto_login.enabled && body.qmt_auto_login.auto_fill_credentials && enteredQmtLoginPassword('setup')) body.qmt_auto_login.password = enteredQmtLoginPassword('setup');
  const qmtLoginError = qmtLoginValidationError('setup', body.qmt_auto_login, body.qmt_dir);
  if (qmtLoginError) {
    if (status) status.textContent = qmtLoginError;
    return;
  }
  if (adminRequired) {
    const adminUsername = $('setupAdminUsername') ? $('setupAdminUsername').value.trim() : '';
    const adminPassword = $('setupAdminPassword') ? $('setupAdminPassword').value : '';
    const adminPasswordConfirm = $('setupAdminPasswordConfirm') ? $('setupAdminPasswordConfirm').value : '';
    if (!adminUsername) {
      if (status) status.textContent = '管理员账号不能为空';
      const input = $('setupAdminUsername');
      if (input) input.focus();
      return;
    }
    if (!adminPassword) {
      if (status) status.textContent = '管理员密码不能为空';
      const input = $('setupAdminPassword');
      if (input) input.focus();
      return;
    }
    if (adminPassword.length < 6) {
      if (status) status.textContent = '管理员密码至少 6 位';
      const input = $('setupAdminPassword');
      if (input) input.focus();
      return;
    }
    if (adminPassword !== adminPasswordConfirm) {
      if (status) status.textContent = '两次输入的管理员密码不一致';
      const input = $('setupAdminPasswordConfirm');
      if (input) input.focus();
      return;
    }
    body.admin_username = adminUsername;
    body.admin_password = adminPassword;
    body.admin_password_confirm = adminPasswordConfirm;
  }
  if (!body.account_id) {
    if (status) status.textContent = '账号不能为空';
    const input = $('setupAccountId');
    if (input) input.focus();
    return;
  }
  if (isAdvancedTransportMode(body.mode)) {
    if (!body.qmt_dir || !body.qmt_trade_dir) {
      if (status) status.textContent = '请填写两个 QMT 目录';
      const input = body.qmt_dir ? $('setupQmtTradeDir') : $('setupQmtDir');
      if (input) input.focus();
      return;
    }
    if (qmtDirsAreSame(body.qmt_dir, body.qmt_trade_dir)) {
      if (status) status.textContent = '两个 QMT 目录不能相同';
      const input = $('setupQmtTradeDir');
      if (input) input.focus();
      return;
    }
  }
  form.dataset.saving = 'true';
  const submitButton = form.querySelector('[type="submit"]');
  if (submitButton) submitButton.disabled = true;
  try {
    const processTargets = [
      { label: 'QMT', path: body.qmt_dir },
      ...(isAdvancedTransportMode(body.mode)
        ? [{ label: '交易端 QMT', path: body.qmt_trade_dir }] : []),
    ].filter((item) => item.path);
    if (status) status.textContent = '正在检测 QMT...';
    const confirmation = await ensureBindingQmtStopped(processTargets, { failOnError: true, deferStop: true });
    if (!confirmation) {
      if (status) status.textContent = '已取消保存';
      return;
    }
    body.auto_close_qmt = !!confirmation.auto_close_qmt;
    if (status) status.textContent = '正在保存...';
    updateSetupSteps('identity');
    const data = await api('/api/setup/initialize', {
      method: 'POST',
      body: JSON.stringify(body),
    });
    if (body.qmt_auto_login.password && !(data.account && data.account.qmt_auto_login && data.account.qmt_auto_login.password_saved)) {
      throw new Error('当前后端未保存 QMT 登录密码，请重启项目后重新保存。');
    }
    delete body.qmt_auto_login.password;
    resetQmtLoginPassword('setup');
    updateSetupSteps('qmt');
    state.setup = data.setup || null;
    state.accountPairs = data.account_pairs || {};
    state.accountConfigs = data.account_configs || {};
    state.bridges = data.bridges || state.bridges;
    if (data.web_auth && data.web_auth.token) {
      const persistent = data.web_auth.remember !== false;
      setWebAuthToken(data.web_auth.token, { remember: persistent });
      state.webAuthStatus = data.web_auth;
    }
    if (data.server_access) {
      renderServerAccess(data.server_access);
    }
    await loadConfig();
    hideSetupOverlay();
    await restartBindingQmtProcessesAfterSave();
    await startAuthenticatedApp();
    localStorage.setItem(onboardingAutoShownKey(), '1');
    showBindingQmtGuide({
      account_id: body.account_id,
      account_type: body.account_type,
      qmt_dir: body.qmt_dir,
      qmt_trade_dir: body.qmt_trade_dir,
      mode: body.mode,
      qmt_strategy: body.qmt_strategy,
      qmt_auto_login: body.qmt_auto_login,
    }, data.qmt_core_deploy, { context: 'onboarding', qmtAutoLogin: data.qmt_auto_login, qmtStrategyDeploy: data.qmt_strategy_deploy });
    if (qmtCoreDeployHasIssues(data.qmt_core_deploy)) {
      setView('bindings');
      setBindingNotice(qmtCoreDeploySummaryText(data.qmt_core_deploy) || 'cfquant 核心包自动同步失败，请检查 QMT 目录和权限。', 'warn', { autoHide: false });
    }
    log('初始化配置已保存', {
      account_id: body.account_id,
      account_type: body.account_type,
      mode: body.mode,
      qmt_dir_configured: !!body.qmt_dir,
      qmt_trade_dir_configured: !!body.qmt_trade_dir,
      admin_registered: adminRequired,
      qmt_core_deploy: data.qmt_core_deploy ? qmtCoreDeployLogPayload(data.qmt_core_deploy) : null,
      bridge_identity: data.qmt_bridge_identity || null,
    });
  } catch (error) {
    updateSetupSteps('config');
    if (status) status.textContent = error.message;
    log('初始化配置保存失败', { error: error.message });
  } finally {
    delete form.dataset.saving;
    if (body.qmt_auto_login) delete body.qmt_auto_login.password;
    resetQmtLoginPassword('setup');
    if (submitButton) submitButton.disabled = false;
  }
}

async function reinitializeSetup() {
  if (!window.confirm('重新初始化会清空账号运行配置，需要重新输入默认账号、QMT目录和模式。确认继续吗？')) {
    return;
  }
  try {
    await api('/api/setup/reset', { method: 'POST', body: '{}' });
    clearOnboardingAutoShown();
    clearAccountConfigCache();
    window.location.reload();
  } catch (error) {
    log('重新初始化失败', { error: error.message });
  }
}

async function continueAfterConfig() {
  hideSetupOverlay();
  await startAuthenticatedApp();
  if (state.currentView === 'tests') {
    renderTestsView();
  }
  if (!Object.values(state.accountConfigs || {}).some(row => row && row.account_id)) {
    setView('bindings');
    if ($('bindingDialogOverlay')?.classList.contains('hidden')) openBindingDialog();
  }
}

async function ensureWebAuth() {
  if (!webAuthEnabled()) {
    clearWebAuthToken();
    hideWebAuthOverlay();
    return true;
  }
  const savedTokenInfo = savedWebAuthTokenInfo();
  const savedToken = savedTokenInfo.token;
  if (savedToken) {
    setWebAuthToken(savedToken, { remember: savedTokenInfo.remember });
  }
  try {
    state.webAuthStatus = await api('/api/web-auth/status');
    hideWebAuthOverlay();
    return true;
  } catch (error) {
    clearWebAuthToken();
    showWebAuthOverlay('登录已失效');
    return false;
  }
}

function renderLogCleanup(info) {
  state.logCleanup = info || {};
  const managed = !!state.logCleanup.managed_by_desktop;
  $('logCleanupForm')?.querySelectorAll('input, button, select').forEach(control => { control.disabled = managed; });
  if (managed) {
    const policy = state.logCleanup.policy || {};
    const label = policy.mode === 'forever' ? '永久保存' : policy.mode === 'size' ? `容量上限 ${(policy.max_bytes / 1024 / 1024).toFixed(0)} MB` : `保留 ${policy.days} 天`;
    if ($('logCleanupStatus')) $('logCleanupStatus').textContent = `桌面端统一管理：${label}。请在 EXE 的“设置 → 数据与日志”修改或清理。`;
    return;
  }
  const enabled = !!state.logCleanup.qmt_userdata_log_cleanup_enabled;
  const toggle = $('cleanupQmtUserdataLogs');
  if (toggle) toggle.checked = enabled;
  const status = $('logCleanupStatus');
  if (!status) return;
  const retentionDays = state.logCleanup.retention_days || 30;
  if ($('logRetentionDays')) $('logRetentionDays').value = retentionDays;
  const parts = [
    `本地保留 ${retentionDays} 天`,
    enabled ? 'QMT 清理已启用' : 'QMT 清理未启用',
  ];
  const last = state.logCleanup.last_result;
  if (last && last.finished_at_text) {
    parts.push(`上次 ${last.finished_at_text}`);
  }
  status.textContent = parts.join('，');
}

function renderQmtLogLanguage(info) {
  state.qmtLogLanguage = info || {};
  const language = state.qmtLogLanguage.language || 'zh';
  const enabled = state.qmtLogLanguage.enabled !== false;
  const toggle = $('qmtLogEnabled');
  if (toggle) toggle.checked = enabled;
  const select = $('qmtLogLanguageSelect');
  if (select) select.value = language;
  const status = $('qmtLogLanguageStatus');
  if (status) status.textContent = `当前：${enabled ? '日志开启' : '日志关闭'}，${language === 'en' ? 'English' : '中文'}`;
}

async function saveQmtLogLanguageFromUi() {
  const select = $('qmtLogLanguageSelect');
  const toggle = $('qmtLogEnabled');
  const language = select ? select.value : 'zh';
  const data = await api('/api/qmt-log-language', {
    method: 'POST',
    body: JSON.stringify({ language, enabled: !!(toggle && toggle.checked) }),
  });
  renderQmtLogLanguage(data);
  log('QMT 日志设置已保存', {
    language: data.language,
    enabled: data.enabled,
    dispatch_results: data.dispatch_results || [],
  });
}

async function saveLogCleanupFromUi() {
  const toggle = $('cleanupQmtUserdataLogs');
  const data = await api('/api/log-cleanup', {
    method: 'POST',
    body: JSON.stringify({ qmt_userdata_log_cleanup_enabled: !!(toggle && toggle.checked), retention_days: Number($('logRetentionDays').value) }),
  });
  renderLogCleanup(data);
  log('日志清理设置已保存', { qmt_userdata_log_cleanup_enabled: !!data.qmt_userdata_log_cleanup_enabled });
}

async function runLogCleanupFromUi() {
  const toggle = $('cleanupQmtUserdataLogs');
  const data = await api('/api/log-cleanup/run', {
    method: 'POST',
    body: JSON.stringify({ qmt_userdata_log_cleanup_enabled: !!(toggle && toggle.checked) }),
  });
  const status = await api('/api/log-cleanup');
  renderLogCleanup(status);
  log('日志清理已执行', data);
}

function updateLayoutText(layout) {
  if (layout === 'nested') return '旧嵌套目录';
  if (layout === 'single') return '当前单层目录';
  return '';
}

function setUpdateControlsBusy(busy = state.updateBusy) {
  state.updateBusy = !!busy;
  const ready = !!(state.updateStatus && state.updateStatus.ready);
  const backups = state.updateStatus && Array.isArray(state.updateStatus.backups) ? state.updateStatus.backups : [];
  const actionIds = ['runGithubUpdateBtn', 'uploadZipUpdateBtn'];
  actionIds.forEach((id) => {
    const button = $(id);
    if (button) button.disabled = state.updateBusy || !ready;
  });
  const refreshButton = $('refreshUpdateStatusBtn');
  if (refreshButton) refreshButton.disabled = state.updateBusy;
  const rollbackButton = $('rollbackUpdateBtn');
  if (rollbackButton) rollbackButton.disabled = state.updateBusy || !ready || !backups.length;
}

function setProjectUpdateControlsBusy(busy = state.projectUpdateBusy) {
  state.projectUpdateBusy = !!busy;
  const ready = !!(state.projectUpdateStatus && state.projectUpdateStatus.ready);
  const backups = state.projectUpdateStatus && Array.isArray(state.projectUpdateStatus.backups)
    ? state.projectUpdateStatus.backups
    : [];
  const operation = state.projectUpdateStatus && state.projectUpdateStatus.operation
    ? state.projectUpdateStatus.operation
    : {};
  const controlsBusy = state.projectUpdateBusy || !!operation.busy;
  ['runProjectGithubUpdateBtn', 'uploadProjectZipUpdateBtn'].forEach((id) => {
    const button = $(id);
    if (button) button.disabled = controlsBusy || !ready;
  });
  const refreshButton = $('refreshProjectUpdateStatusBtn');
  if (refreshButton) refreshButton.disabled = controlsBusy;
  const rollbackButton = $('rollbackProjectUpdateBtn');
  if (rollbackButton) rollbackButton.disabled = controlsBusy || !ready || !backups.length;
  renderProjectVersion(state.versionInfo);
}

function qmtUpdateProgressSteps(kind) {
  if (kind.startsWith('project-')) {
    const transfer = kind === 'project-upload'
      ? [{ key: 'upload', label: '上传更新包', percent: 12 }, { key: 'extract', label: '解压更新包', percent: 38 }]
      : kind === 'project-rollback' ? []
      : [{ key: 'download', label: '下载更新包', percent: 12 }, { key: 'verify', label: '校验更新包', percent: 34 },
        { key: 'extract', label: '解压更新包', percent: 38 }];
    return [
      { key: 'prepare', label: '准备更新并暂停 QMT', percent: 0 }, ...transfer,
      { key: 'backup', label: '创建回退备份', percent: 48 },
      { key: kind === 'project-rollback' ? 'restore' : 'install', label: kind === 'project-rollback' ? '恢复版本文件' : '安装版本文件', percent: 62 },
      { key: 'deploy', label: '同步 QMT 核心与策略', percent: 84 },
      { key: 'restart', label: '恢复服务与 QMT', percent: 94 },
      { key: 'done', label: '完成', percent: 100 },
    ];
  }
  if (kind === 'upload') {
    return [
      { key: 'prepare', label: '确认更新目标', percent: 8 },
      { key: 'upload', label: '上传源码 zip', percent: 42 },
      { key: 'extract', label: '解压更新包', percent: 48 },
      { key: 'backup', label: '备份当前 QMT 核心包', percent: 58 },
      { key: 'install', label: '替换 cfquant 核心包', percent: 82 },
      { key: 'refresh', label: '刷新更新状态', percent: 94 },
      { key: 'done', label: '更新完成', percent: 100 },
    ];
  }
  if (kind === 'rollback') {
    return [
      { key: 'prepare', label: '确认回滚目标', percent: 12 },
      { key: 'backup', label: '备份当前 QMT 核心包', percent: 36 },
      { key: 'restore', label: '恢复选中备份', percent: 76 },
      { key: 'refresh', label: '刷新更新状态', percent: 94 },
      { key: 'done', label: '回滚完成', percent: 100 },
    ];
  }
  return [
    { key: 'prepare', label: '确认更新目标', percent: 8 },
    { key: 'download', label: '连接官网并下载源码', percent: 38 },
    { key: 'verify', label: '校验更新包', percent: 42 },
    { key: 'extract', label: '解压更新包', percent: 48 },
    { key: 'backup', label: '备份当前 QMT 核心包', percent: 58 },
    { key: 'install', label: '替换 cfquant 核心包', percent: 82 },
    { key: 'refresh', label: '刷新更新状态', percent: 94 },
    { key: 'done', label: '更新完成', percent: 100 },
  ];
}

function clearQmtUpdateProgressTimer() {
  if (state.qmtUpdateProgressTimer) {
    window.clearInterval(state.qmtUpdateProgressTimer);
    state.qmtUpdateProgressTimer = null;
  }
}

function renderQmtUpdateProgress() {
  const progress = state.qmtUpdateProgress;
  const overlay = $('qmtUpdateProgressOverlay');
  if (!overlay) return;
  overlay.classList.toggle('hidden', !progress);
  overlay.classList.toggle('is-running', !!progress && progress.status === 'running');
  overlay.classList.toggle('is-done', !!progress && progress.status === 'done');
  overlay.classList.toggle('is-failed', !!progress && progress.status === 'error');
  overlay.setAttribute('aria-hidden', progress ? 'false' : 'true');
  if (!progress) return;
  const title = $('qmtUpdateProgressTitle');
  const percentText = $('qmtUpdateProgressPercent');
  const bar = $('qmtUpdateProgressBar');
  const detail = $('qmtUpdateProgressDetail');
  const stepsBox = $('qmtUpdateProgressSteps');
  const closeBtn = $('qmtUpdateProgressCloseBtn');
  const closeBottomBtn = $('qmtUpdateProgressCloseBottomBtn');
  if (title) title.textContent = progress.title || '系统更新进度';
  const measured = progress.phaseProgress;
  const indeterminate = progress.status === 'running' && measured == null;
  if (percentText) percentText.textContent = progress.status === 'done' ? '100%' :
    (progress.status === 'error' ? '未完成' : measured != null ? `当前阶段 ${Math.round(measured)}%` : '处理中');
  if (bar) {
    bar.style.width = `${progress.status === 'done' ? 100 : measured != null ? measured : 30}%`;
    bar.classList.toggle('indeterminate', indeterminate);
    bar.classList.toggle('failed', progress.status === 'error');
    bar.classList.toggle('done', progress.status === 'done');
  }
  if (detail) detail.textContent = progress.detail || '';
  const metrics = $('qmtUpdateProgressMetrics');
  if (metrics) metrics.textContent = progress.metrics || '';
  const source = $('qmtUpdateProgressSource');
  if (source) source.textContent = progress.source ? `下载来源：${progress.source}${progress.fallbackReason ? '（官网连接或下载失败，已自动切换）' : ''}` : '';
  const elapsed = $('qmtUpdateProgressElapsed');
  if (elapsed) elapsed.textContent = `已用时 ${Math.floor(((progress.finishedAt || Date.now()) - progress.startedAt) / 1000)} 秒`;
  if (stepsBox) {
    const currentIndex = progress.stepIndex || 0;
    stepsBox.innerHTML = (progress.steps || []).map((step, index) => {
      const cls = index < currentIndex ? 'done' : (index === currentIndex ? 'active' : '');
      return `<li class="${cls}"><span>${index + 1}</span><strong>${esc(step.label)}</strong></li>`;
    }).join('');
  }
  const canClose = progress.status === 'done' || progress.status === 'error';
  [closeBtn, closeBottomBtn].forEach((button) => {
    if (button) button.disabled = !canClose;
  });
}

function openQmtUpdateProgress(kind, title, detail) {
  clearQmtUpdateProgressTimer();
  forceCloseVersionPopover();
  const steps = qmtUpdateProgressSteps(kind);
  state.qmtUpdateProgress = {
    kind,
    title: title || '系统更新进度',
    detail: detail || '',
    status: 'running',
    stepIndex: 0,
    percent: steps[0] ? steps[0].percent : 0,
    steps,
    startedAt: Date.now(),
    phaseProgress: null,
  };
  renderQmtUpdateProgress();
  state.qmtUpdateProgressTimer = window.setInterval(() => {
    const progress = state.qmtUpdateProgress;
    if (!progress || progress.status !== 'running') return;
    renderQmtUpdateProgress();
  }, 1000);
}

function setQmtUpdateProgressStep(stepKey, detail, percent) {
  const progress = state.qmtUpdateProgress;
  if (!progress || progress.status !== 'running') return false;
  const index = (progress.steps || []).findIndex((step) => step.key === stepKey);
  if (index >= 0 && index < progress.stepIndex) return false;
  if (index > progress.stepIndex) {
    progress.phaseProgress = null;
    progress.metrics = '';
  }
  if (index >= 0) progress.stepIndex = index;
  if (detail) progress.detail = detail;
  if (percent !== undefined && percent !== null) {
    progress.percent = Math.max(progress.percent || 0, Math.min(100, Number(percent) || 0));
  } else if (index >= 0) {
    progress.percent = Math.max(progress.percent || 0, progress.steps[index].percent);
  }
  renderQmtUpdateProgress();
  return true;
}

function finishQmtUpdateProgress(payload, detail) {
  const progress = state.qmtUpdateProgress;
  if (!progress) return;
  if (payload && (payload.update_completed === false || payload.qmt_core_deploy?.summary?.ok === false)) {
    failQmtUpdateProgress(new Error(payload.qmt_core_deploy?.summary?.message || '部分 QMT 更新未完成，请查看更新结果并重试失败项目'));
    return;
  }
  clearQmtUpdateProgressTimer();
  progress.status = 'done';
  progress.finishedAt = Date.now();
  progress.stepIndex = Math.max(0, (progress.steps || []).length - 1);
  progress.percent = 100;
  const version = payload && payload.current_version ? `，当前版本 ${payload.current_version}` : '';
  progress.detail = detail || `操作完成${version}。请按页面提示重启 QMT 入口脚本。`;
  renderQmtUpdateProgress();
}

function failQmtUpdateProgress(error) {
  const progress = state.qmtUpdateProgress;
  if (!progress) return;
  clearQmtUpdateProgressTimer();
  progress.status = 'error';
  progress.finishedAt = Date.now();
  progress.detail = `操作失败：${error && error.message ? error.message : error}`;
  progress.percent = Math.max(progress.percent || 0, 12);
  renderQmtUpdateProgress();
}

function closeQmtUpdateProgress() {
  const progress = state.qmtUpdateProgress;
  if (progress && progress.status === 'running') return;
  clearQmtUpdateProgressTimer();
  state.qmtUpdateProgress = null;
  renderQmtUpdateProgress();
}

function syncUpdateResultDetails(box, payload) {
  const details = box && box.closest ? box.closest('.update-result-details') : null;
  if (details) details.open = !!payload;
}

function renderUpdateResult(payload) {
  const box = $('updateResultBox');
  if (!box) return;
  renderUpdateNotice('updateNoticeBox', payload, { forceQmtRestart: true, autoQmtManaged: true });
  box.textContent = payload ? JSON.stringify(payload, null, 2) : '';
  syncUpdateResultDetails(box, payload);
}

function renderProjectUpdateResult(payload) {
  const box = $('projectUpdateResultBox');
  if (!box) return;
  renderUpdateNotice('projectUpdateNoticeBox', payload, { forceQmtRestart: true, autoQmtManaged: true });
  box.textContent = payload ? JSON.stringify(payload, null, 2) : '';
  syncUpdateResultDetails(box, payload);
}

function buildUpdateNoticeLines(payload, options = {}) {
  if (!payload) return [];
  const deploy = payload.qmt_core_deploy || {};
  const deploySummary = deploy.summary || {};
  const editableInstall = payload.editable_install || {};
  const restart = payload.qmt_restart_required || {};
  const entry = payload.entry_manual_update || restart.entry_manual_update || {};
  const backup = payload.backup || null;
  const rollbackBackup = payload.rollback_backup || null;
  const restartRequired = !!restart.required || !!options.forceQmtRestart;
  const entryRequired = !!entry.required && !options.autoQmtManaged;
  if (!restartRequired && !entryRequired && !backup && !rollbackBackup) return [];
  const lines = [];
  if (backup) {
    lines.push({
      strong: '更新前回退点已创建',
      text: `当前版本已备份为 ${backup.version || backup.name || '可回退版本'}，发生问题时可在更新管理中恢复。`,
    });
  } else if (rollbackBackup) {
    lines.push({
      strong: '回滚前版本已备份',
      text: `回滚前的当前版本已保存为 ${rollbackBackup.version || rollbackBackup.name || '可回退版本'}，可用于再次恢复。`,
    });
  }
  if (deploySummary.error_count || deploySummary.identity_error_count || deploySummary.ok === false) {
    lines.push({
      strong: '部分 QMT 目录同步失败',
      text: deploySummary.message || '请展开执行结果，检查失败目录及文件权限后重新更新。',
    });
  } else if (deploySummary.target_count) {
    lines.push({
      strong: '核心同步完成',
      text: `最新 cfquant 核心已同步到 ${deploySummary.target_count} 个已绑定 QMT 目录。`,
    });
  }
  if (editableInstall.attempted) {
    const dependencyWarning = editableInstallDependencyWarning(editableInstall);
    lines.push({
      strong: editableInstall.ok
        ? (dependencyWarning ? 'Python SDK 已更新，依赖待处理' : 'Python SDK 已更新')
        : 'Python SDK 更新异常',
      text: editableInstallSummaryText(payload),
    });
  }
  if (restartRequired) {
    lines.push({
      strong: '请登录 QMT',
      text: '新程序已启动，请登录对应的 QMT；如果已经登录可以忽略此提示。',
    });
  }
  if (entryRequired) {
    const files = Array.isArray(entry.entry_files) && entry.entry_files.length
      ? `涉及入口：${entry.entry_files.join('、')}`
      : '涉及 QMT 入口脚本';
    lines.push({
      strong: '入口文件需要手动更新',
      text: `${entry.message || 'QMT 入口文件需要手动更新后再启动。'} ${files}`,
    });
  } else if (restartRequired) {
    lines.push({
      strong: '入口文件',
      text: '本次未检测到入口脚本变更。如果版本说明提到入口文件变化，请手动更新 QMT 里的加密入口文件后再启动。',
    });
  }
  return lines;
}

function buildUpdateNoticeModel(payload, options = {}) {
  const lines = buildUpdateNoticeLines(payload, options);
  if (!lines.length) return null;
  const editableInstall = payload.editable_install || {};
  const restart = payload.qmt_restart_required || {};
  const entry = payload.entry_manual_update || restart.entry_manual_update || {};
  const entryFiles = Array.isArray(entry.entry_files) ? entry.entry_files.filter(Boolean) : [];
  const version = payload.current_version || payload.version || '';
  const targetDir = payload.python_dir || payload.target_dir || '';
  const restartRequired = !!restart.required || !!options.forceQmtRestart;
  const entryRequired = !!entry.required && !options.autoQmtManaged;
  const backupOnly = !restartRequired && !entryRequired;
  const modeFiles = entry.mode_files && typeof entry.mode_files === 'object' ? entry.mode_files : {};
  const steps = backupOnly
    ? ['回到更新管理确认回退点已显示。']
    : entryRequired
    ? [
      '停止 QMT 里正在运行的 cfquant 入口脚本。',
      `手动更新入口文件${entryFiles.length ? `：${entryFiles.join('、')}` : '。'}`,
      '重新启动对应 QMT 入口脚本，让新代码重新加载。',
      '回到网页刷新状态，确认通道在线。',
    ]
    : [
      '新程序启动后，请登录对应的 QMT。',
      '如果 QMT 已经登录，可以忽略登录提示。',
      '回到网页刷新状态，确认通道在线。',
    ];
  return {
    title: backupOnly ? '版本回退点已创建' : (entryRequired ? 'QMT 入口文件需要手动更新' : '更新完成，请登录 QMT'),
    subtitle: backupOnly
      ? '当前项目版本已经保存，可在更新管理中选择该回退点恢复。'
      : entryRequired
      ? '本次更新涉及 QMT 入口脚本。由于入口文件通常是加密文件，需要手动替换后再启动。'
      : '新程序和绑定目录中的核心文件已经更新，QMT 已完成启动检查；请登录 QMT，已登录可忽略。',
    lines,
    steps,
    version,
    targetDir,
    bridgeId: payload.bridge_id || '',
    restartRequired,
    entryRequired,
    entryFiles,
    modeFiles,
    editableInstall,
  };
}

function renderUpdateNoticeCard(model, options = {}) {
  if (!model) return '';
  const meta = [
    model.version ? `版本 ${model.version}` : '',
    model.bridgeId ? `桥接 ${model.bridgeId}` : '',
    model.editableInstall && model.editableInstall.attempted
      ? (model.editableInstall.ok
        ? `源码安装 ${model.editableInstall.installed_version || '已刷新'}${editableInstallDependencyWarning(model.editableInstall) ? '，依赖待处理' : ''}`
        : '源码安装失败')
      : '',
  ].filter(Boolean);
  const entryText = model.entryFiles.length ? `入口：${model.entryFiles.join('、')}` : '';
  const compactClass = options.compact ? ' compact' : '';
  const primaryLine = model.entryRequired
    ? (model.lines.find((line) => line.strong.includes('入口')) || model.lines[0] || null)
    : (model.lines[0] || null);
  const secondaryLine = primaryLine
    ? model.lines.find((line) => line !== primaryLine && line.strong !== primaryLine.strong)
    : null;
  return `
    <div class="update-notice-card${compactClass}">
      <div class="update-notice-head">
        <div>
          <strong>${esc(model.title)}</strong>
          <span>${esc(primaryLine ? primaryLine.text : model.subtitle)}</span>
        </div>
        <em>${esc(model.entryRequired ? '需手动处理' : (model.restartRequired ? '需重启' : '已保存'))}</em>
      </div>
      ${meta.length ? `<div class="update-notice-meta">${meta.map((item) => `<span>${esc(item)}</span>`).join('')}</div>` : ''}
      ${(secondaryLine || entryText) ? `<div class="update-notice-mode-files">
        ${secondaryLine ? `<span><strong>${esc(secondaryLine.strong)}</strong>${esc(secondaryLine.text)}</span>` : ''}
        ${entryText ? `<span>${esc(entryText)}</span>` : ''}
      </div>` : ''}
    </div>`;
}

function renderUpdateNotice(boxId, payload, options = {}) {
  const box = $(boxId);
  if (!box) return;
  const model = buildUpdateNoticeModel(payload, options);
  box.classList.toggle('hidden', !model);
  box.innerHTML = model ? renderUpdateNoticeCard(model, { compact: true }) : '';
}

function renderUpdateRestartNoticeModal() {
  const overlay = $('updateRestartNoticeOverlay');
  if (!overlay) return;
  const model = state.updateRestartNotice;
  overlay.classList.toggle('hidden', !model);
  overlay.setAttribute('aria-hidden', model ? 'false' : 'true');
  if (!model) return;
  const title = $('updateRestartNoticeTitle');
  const summary = $('updateRestartNoticeSummary');
  const body = $('updateRestartNoticeBody');
  if (title) title.textContent = model.title;
  if (summary) summary.textContent = model.subtitle;
  if (body) body.innerHTML = renderUpdateNoticeCard(model);
  const countdown = $('updateRestartNoticeCountdown');
  if (countdown && state.updateRestartNoticeDeadline) {
    countdown.textContent = `此提示将在 ${Math.max(0, Math.ceil((state.updateRestartNoticeDeadline - Date.now()) / 1000))} 秒后自动关闭`;
  }
}

function openUpdateRestartNotice(payload, options = {}) {
  const model = buildUpdateNoticeModel(payload, options);
  if (!model) return false;
  const key = [model.version, model.title, model.targetDir, model.entryFiles.join('|')].join('::');
  if (state.updateRestartNotice && state.updateRestartNotice.key === key) return true;
  model.key = key;
  state.updateRestartNotice = model;
  if (state.updateRestartNoticeTimer) window.clearInterval(state.updateRestartNoticeTimer);
  state.updateRestartNoticeDeadline = Date.now() + 60000;
  state.updateRestartNoticeTimer = window.setInterval(() => {
    if (!state.updateRestartNotice) return;
    renderUpdateRestartNoticeModal();
    if (Date.now() >= state.updateRestartNoticeDeadline) closeUpdateRestartNotice();
  }, 1000);
  renderUpdateRestartNoticeModal();
  const closeBtn = $('updateRestartNoticeCloseBottomBtn') || $('updateRestartNoticeCloseBtn');
  if (closeBtn) window.setTimeout(() => closeBtn.focus(), 0);
  return true;
}

function closeUpdateRestartNotice() {
  if (state.updateRestartNoticeTimer) window.clearInterval(state.updateRestartNoticeTimer);
  state.updateRestartNoticeTimer = null;
  state.updateRestartNoticeDeadline = 0;
  state.updateRestartNotice = null;
  renderUpdateRestartNoticeModal();
}

function wireUpdateRestartNotice() {
  ['updateRestartNoticeCloseBtn', 'updateRestartNoticeCloseBottomBtn'].forEach((id) => {
    const button = $(id);
    if (button) button.addEventListener('click', closeUpdateRestartNotice);
  });
  const settingsBtn = $('updateRestartNoticeSettingsBtn');
  if (settingsBtn) {
    settingsBtn.addEventListener('click', () => {
      closeUpdateRestartNotice();
      setView('settings');
      setSettingsTab('update');
    });
  }
  const overlay = $('updateRestartNoticeOverlay');
  if (overlay) {
    overlay.addEventListener('click', (event) => {
      if (event.target === overlay) closeUpdateRestartNotice();
    });
  }
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && state.updateRestartNotice) closeUpdateRestartNotice();
  });
}

function wireUpdateConfirm() {
  const overlay = $('updateConfirmOverlay');
  if (!overlay) return;
  $('updateConfirmAcceptBtn').addEventListener('click', () => closeUpdateConfirm(true));
  $('updateConfirmCancelBtn').addEventListener('click', () => closeUpdateConfirm(false));
  overlay.addEventListener('click', (event) => { if (event.target === overlay) closeUpdateConfirm(false); });
}

function alertUpdateNotice(payload, options = {}) {
  options = { ...options, autoQmtManaged: true };
  const lines = buildUpdateNoticeLines(payload, options);
  if (!lines.length) return;
  const key = [payload && (payload.current_version || payload.version || ''), options.forceQmtRestart ? 'restart' : '', payload && payload.python_dir || ''].join('::');
  if (state.lastUpdateNoticeKey === key) return;
  state.lastUpdateNoticeKey = key;
  if (openUpdateRestartNotice(payload, options)) return;
  window.alert(lines.map((line) => `${line.strong}\n${line.text}`).join('\n\n'));
}

function updateVersionLabel(info) {
  if (!info) return '--';
  const parts = [];
  if (info.version) parts.push(`版本 ${info.version}`);
  if (info.short_commit) parts.push(`commit ${info.short_commit}`);
  if (info.updated_at_text) parts.push(info.updated_at_text);
  return parts.length ? parts.join(' / ') : '--';
}

function updateCompareText(value) {
  if (value === true) return '一致';
  if (value === false) return '可更新';
  return '无法判断';
}

function updateCompareClass(value) {
  if (value === true) return 'match';
  if (value === false) return 'diff';
  return 'unknown';
}

function remoteUpdateSourceLabel(remote = {}) {
  const source = String(remote.source || '').toLowerCase();
  if (source.includes('cfquant') || source.includes('official')) return '官网版本';
  if (source.includes('github') || remote.repo_url) return 'GitHub 版本';
  return '远端版本';
}

function remoteUpdateDetail(remote = {}, fallback = DEFAULT_UPDATE_REPO_URL) {
  if (remote.error) return `获取失败：${remote.error}`;
  const source = String(remote.source || '').toLowerCase();
  const base = source.includes('cfquant') || remote.download_url
    ? (remote.site_url || DEFAULT_OFFICIAL_SITE_URL)
    : (remote.repo_url || fallback);
  const suffix = remote.ref && !source.includes('cfquant') ? `#${remote.ref}` : '';
  const checked = remote.checked_at_text ? ` / ${remote.checked_at_text}` : '';
  const cached = remote.cached ? ' / 缓存' : '';
  const fallbackNote = remote.fallback_error && source.includes('github') ? ` / 官网失败后回退：${remote.fallback_error}` : '';
  return `${base || '--'}${suffix}${checked}${cached}${fallbackNote}`;
}

function renderUpdateVersionInfo(data) {
  const box = $('updateVersionInfo');
  if (!box) return;
  if (!data) {
    box.innerHTML = '<div class="update-version-empty">等待刷新</div>';
    return;
  }
  const version = data && data.version_status ? data.version_status : {};
  const current = version.current || {};
  const remote = version.remote || {};
  const report = (data && (data.runtime_report || data.qmt_saved_report))
    || current.runtime_report
    || current.qmt_saved_report
    || {};
  const runtimeReported = Boolean((data && data.runtime_reported) || current.runtime_reported || (report.reported && report.version));
  const runtimeVersion = (data && data.runtime_version) || current.runtime_version || (report.reported ? report.version : '') || '';
  const latestQmtVersion = (data && data.latest_qmt_core_version)
    || current.latest_qmt_core_version
    || current.qmt_builtin_version
    || qmtKnownVersion(data || {}, report);
  const fileVersion = (data && data.file_version) || current.file_version || '';
  const qmtComparison = version.qmt_version_comparison
    || version.saved_qmt_comparison
    || version.runtime_comparison
    || (version.matches_remote === true ? 'same' : (version.matches_remote === false ? 'different' : 'unknown'));
  const compareClass = projectUpdateCompareClass(qmtComparison, remote.error);
  const qmtMainVersion = runtimeVersion || latestQmtVersion || fileVersion || '--';
  const qmtDetails = [
    runtimeVersion ? `运行 ${runtimeVersion}` : (runtimeReported ? '运行时为空' : '运行未上报'),
    latestQmtVersion && latestQmtVersion !== runtimeVersion ? `已知 ${latestQmtVersion}` : '',
    fileVersion && fileVersion !== runtimeVersion && fileVersion !== latestQmtVersion ? `磁盘 ${fileVersion}` : '',
  ].filter(Boolean).join(' / ');
  const compareSource = version.compare_source === 'qmt_runtime'
    ? '按运行时判断'
    : (latestQmtVersion ? '按最近已知版本判断' : '缺少 QMT 上报');
  box.innerHTML = `
    <div class="update-version-item">
      <span>当前 QMT</span>
      <strong>${esc(qmtMainVersion)}</strong>
      <small>${esc(qmtDetails)}</small>
    </div>
    <div class="update-version-item">
      <span>远端</span>
      <strong>${esc(updateVersionLabel(remote))}</strong>
      <small>${esc(remoteUpdateDetail(remote))}</small>
    </div>
    <div class="update-version-item update-version-compare ${compareClass}">
      <span>状态</span>
      <strong>${esc(projectUpdateCompareText(qmtComparison, remote.error))}</strong>
      <small>${esc(compareSource)}</small>
    </div>`;
}

function renderUpdateVersionInfoLegacy(data) {
  const box = $('updateVersionInfo');
  if (!box) return;
  const version = data && data.version_status ? data.version_status : {};
  const current = version.current || {};
  const remote = version.remote || {};
  const compareClass = updateCompareClass(version.matches_remote);
  const remoteDetail = remoteUpdateDetail(remote);
  box.innerHTML = `
    <div class="update-version-item">
      <span>当前版本</span>
      <strong>${esc(updateVersionLabel(current))}</strong>
      <small>${esc(current.source ? `来源：${current.source}` : '未检测到本地版本号或更新记录')}</small>
    </div>
    <div class="update-version-item">
      <span>${esc(remoteUpdateSourceLabel(remote))}</span>
      <strong>${esc(updateVersionLabel(remote))}</strong>
      <small>${esc(remoteDetail)}</small>
    </div>
    <div class="update-version-item update-version-compare ${compareClass}">
      <span>版本对比</span>
      <strong>${esc(updateCompareText(version.matches_remote))}</strong>
      <small>${version.matches_remote === false ? '远端有不同版本' : '优先基于官网包版本判断，回退时基于 commit 判断'}</small>
    </div>`;
}

function projectUpdateCompareText(value, remoteError = '') {
  if (value === 'same') return '一致';
  if (value === 'newer' || value === 'different') return '可更新';
  if (value === 'older') return '本地较新';
  if (remoteError) return '远端不可达';
  return '无法判断';
}

function projectUpdateCompareClass(value, remoteError = '') {
  if (remoteError) return 'unknown';
  if (value === 'same') return 'match';
  if (value === 'newer' || value === 'different') return 'diff';
  return 'unknown';
}

function renderProjectUpdateVersionInfo(data) {
  const box = $('projectUpdateVersionInfo');
  if (!box) return;
  if (!data) {
    box.innerHTML = '<div class="update-version-empty">等待刷新</div>';
    return;
  }
  const version = data && data.version_info ? data.version_info : {};
  const local = version.local || {};
  const remote = version.remote || {};
  const projectRemoteVersion = remote.core_version || remote.version || '--';
  const currentVersion = version.current_version || local.version || data && data.current_version || '--';
  const localDetail = local.matches_changelog === false
    ? `版本日志版本为 ${local.changelog_version || '--'}，与核心版本不一致`
    : `来源：${local.source || '本地项目'}`;
  const remoteDetail = remoteUpdateDetail(remote);
  const compareClass = projectUpdateCompareClass(version.comparison, remote.error);
  box.innerHTML = `
    <div class="update-version-item">
      <span>当前版本</span>
      <strong>${esc(currentVersion)}</strong>
      <small>${esc(localDetail)}</small>
    </div>
    <div class="update-version-item">
      <span>最新版本</span>
      <strong>${esc(projectRemoteVersion)}</strong>
      <small>${esc(remote.version || remote.error ? remoteDetail : '未检查远端版本')}</small>
    </div>
    <div class="update-version-item update-version-compare ${compareClass}">
      <span>状态</span>
      <strong>${esc(projectUpdateCompareText(version.comparison, remote.error))}</strong>
      <small>${remote.error ? '远端不可达' : '官网优先'}</small>
    </div>`;
}

function renderProjectUpdateStatus(data) {
  state.projectUpdateStatus = data || null;
  const status = $('projectUpdateStatus');
  const select = $('projectRollbackBackupSelect');
  const backupSummary = $('projectUpdateBackupSummary');
  const backups = data && Array.isArray(data.backups) ? data.backups : [];
  const operation = data && data.operation ? data.operation : {};
  const repoInput = $('projectUpdateRepoInput');
  const refInput = $('projectUpdateRefInput');
  const defaultRepo = (data && data.default_repo_url) || DEFAULT_UPDATE_REPO_URL;
  const defaultRef = (data && data.default_ref) || DEFAULT_UPDATE_REF;
  if (repoInput && !repoInput.value.trim()) repoInput.value = defaultRepo;
  if (refInput && !refInput.value.trim()) refInput.value = defaultRef;
  if (select) {
    select.innerHTML = backups.length
        ? backups.map((row) => {
          const version = row.version ? ` / ${row.version}` : '';
          const count = row.file_count ? ` / ${row.file_count} 文件` : '';
          const format = row.complete === false ? ' / 旧格式' : ' / 完整回退点';
          const label = `${row.created_at_text || row.name}${version}${count}${format}`;
          return `<option value="${esc(row.name)}">${esc(label)}</option>`;
        }).join('')
      : '<option value="">暂无项目备份</option>';
    select.disabled = !backups.length || !!operation.busy;
  }
  if (backupSummary) {
    if (!backups.length) {
      backupSummary.textContent = '暂无可回退版本';
      backupSummary.title = '';
    } else {
      const latest = backups[0];
      const latestVersion = latest.version || latest.name || '未知版本';
      const latestTime = latest.created_at_text || '时间未知';
      const formatText = latest.complete === false ? '旧格式备份' : '完整回退点';
      backupSummary.textContent = `已保留 ${backups.length} 个回退点 · 最近 ${latestVersion} · ${latestTime}`;
      backupSummary.title = `${formatText}，包含 ${latest.file_count || 0} 个项目文件`;
    }
  }
  if (status) {
    if (!data) {
      status.textContent = '未加载项目更新状态';
      status.title = '';
    } else {
      const version = data.version_info || {};
      const remote = version.remote || {};
      const compareText = version.comparison ? projectUpdateCompareText(version.comparison, remote.error) : '';
      const parts = [
        data.ready ? '可更新' : '未就绪',
        data.current_version ? `当前 ${data.current_version}` : '',
        compareText || '',
        `备份 ${backups.length}`,
      ].filter(Boolean);
      if (operation.busy) {
        parts.unshift(operation.message || '正在处理项目更新');
        if (operation.trade_locked) parts.unshift('网页交易已暂时锁定');
      }
      if (data.errors && data.errors.length) parts.push(`错误：${data.errors.join('；')}`);
      if (data.warnings && data.warnings.length) parts.push(`提示：${data.warnings.join('；')}`);
      status.textContent = parts.join(' · ');
      status.title = JSON.stringify(data, null, 2);
    }
  }
  renderProjectUpdateVersionInfo(data);
  setProjectUpdateControlsBusy(false);
}

function projectReloadHealthUrl(nextUrl) {
  const url = new URL('/api/health', nextUrl || window.location.href);
  url.searchParams.set('_cfquant_reload_probe', String(Date.now()));
  return url.toString();
}

function projectReloadNavigateUrl(nextUrl) {
  const url = new URL(nextUrl || window.location.href, window.location.href);
  url.searchParams.set('_cfquant_reload', String(Date.now()));
  return url.toString();
}

async function waitForProjectReloadHealth(reloadInfo, options = {}) {
  const nextUrl = reloadInfo && reloadInfo.next_url ? reloadInfo.next_url : window.location.href;
  const timeoutMs = Math.max(1000, Number(options.timeoutMs || 120000));
  const requestTimeoutMs = Math.max(500, Number(options.requestTimeoutMs || 4000));
  const pollIntervalMs = Math.max(100, Number(options.pollIntervalMs || 800));
  const initialDelayMs = Math.max(0, Number(options.initialDelayMs === undefined ? 1500 : options.initialDelayMs));
  const wait = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));
  const deadline = Date.now() + timeoutMs;
  let attempts = 0;
  let lastError = '';
  if (initialDelayMs) await wait(initialDelayMs);
  while (Date.now() < deadline) {
    attempts += 1;
    if (!options.quiet) setQmtUpdateProgressStep('restart', `Web 服务正在重启，正在第 ${attempts} 次确认服务恢复...`, 94);
    try {
      const controller = typeof AbortController === 'function' ? new AbortController() : null;
      const requestTimer = controller ? window.setTimeout(() => controller.abort(), requestTimeoutMs) : null;
      let response;
      try {
        response = await fetch(projectReloadHealthUrl(nextUrl), {
          cache: 'no-store',
          credentials: 'omit',
          headers: { 'Cache-Control': 'no-cache', Pragma: 'no-cache' },
          ...(controller ? { signal: controller.signal } : {}),
        });
      } finally {
        if (requestTimer) window.clearTimeout(requestTimer);
      }
      const payload = await response.json().catch(() => null);
      if (response.ok && payload && payload.ok && payload.data && payload.data.status === 'ok') {
        const health = payload.data;
        const verifyCenter = reloadInfo && reloadInfo.restart_scope === 'center';
        const expectedVersion = reloadInfo && reloadInfo.expected_core_version;
        if (health.ready === false || health.restart_required) {
          lastError = '中心服务尚未就绪或仍有旧版本进程';
        } else if (verifyCenter && (!health.boot_id || health.boot_id === reloadInfo.previous_boot_id)) {
          lastError = '尚未确认新的中心服务进程';
        } else if (verifyCenter && (!health.center_pid || health.center_pid === reloadInfo.previous_center_pid)) {
          lastError = '尚未确认 A 程序完成重启';
        } else if (expectedVersion && (health.running_core_version !== expectedVersion ||
                   health.running_center_version !== expectedVersion)) {
          lastError = '中心和业务进程的运行版本尚未与更新目标一致';
        } else if (reloadInfo && reloadInfo.expected_tcp_listener && (
                   !health.tcp_listener || !health.tcp_listener.connected ||
                   health.tcp_listener.bind_host !== reloadInfo.expected_tcp_listener.bind_host ||
                   Number(health.tcp_listener.port) !== Number(reloadInfo.expected_tcp_listener.port))) {
          lastError = '新中心的 TCP 监听地址或端口尚未与保存设置一致';
        } else {
          return { ok: true, attempts };
        }
      } else {
        lastError = payload && payload.error ? payload.error : `HTTP ${response.status}：中心服务尚未恢复`;
      }
    } catch (error) {
      lastError = error && error.message ? error.message : String(error);
    }
    await wait(pollIntervalMs);
  }
  return { ok: false, attempts, error: lastError };
}

async function handleProjectReload(reloadInfo, message, payload = null, options = {}) {
  if (!reloadInfo) return { reloaded: false, skipped: true };
  const nextUrl = reloadInfo.next_url || window.location.href;
  log(message || 'Web 正在重启', { next_url: nextUrl });
  setQmtUpdateProgressStep('restart', 'Web 服务正在重启，请保持当前页面打开；恢复后会自动刷新。', 94);
  const result = await waitForProjectReloadHealth(reloadInfo, options);
  if (result.ok) {
    try {
      await restartUpdatedQmtProcesses();
    } catch (error) {
      failQmtUpdateProgress(error);
      return { reloaded: true, qmt_started: false, error: error.message };
    }
    finishQmtUpdateProgress(payload || {}, 'Web 服务已恢复，已检查绑定 QMT，正在刷新当前页面...');
    log('Web 服务重启完成', { next_url: nextUrl, attempts: result.attempts });
    if (options.navigate !== false) {
      window.setTimeout(() => {
        window.location.replace(projectReloadNavigateUrl(nextUrl));
      }, Math.max(0, Number(options.navigateDelayMs === undefined ? 500 : options.navigateDelayMs)));
    }
    return { reloaded: true, attempts: result.attempts };
  }
  const reason = result.error ? `，最后一次错误：${result.error}` : '';
  failQmtUpdateProgress(new Error(`Web 服务重启未确认${reason}。请重新打开 ${nextUrl}；如仍无法恢复，请运行 restart_cfquant.bat。`));
  log('Web 服务重启未确认', { next_url: nextUrl, attempts: result.attempts, error: result.error || '' });
  return { reloaded: false, attempts: result.attempts, error: result.error || '' };
}

function projectReloadProgressText(data, actionText) {
  const reloadInfo = data && data.reload;
  const version = data && data.current_version ? `，当前版本 ${data.current_version}` : '';
  const deploy = data && data.qmt_core_deploy ? data.qmt_core_deploy : {};
  const summary = deploy.summary || {};
  const deployText = summary.message ? ` ${summary.message}。` : '';
  const editableText = editableInstallSummaryText(data);
  const installText = editableText ? ` ${editableText}。` : '';
  if (reloadInfo) return `${actionText}${version}。${installText}${deployText} Web 服务正在重启，页面会保持打开并在服务恢复后自动刷新；请随后完全退出并重启 QMT。`;
  return `${actionText}${version}。${installText}${deployText} 请完全退出并重启 QMT 加载新版本。`;
}

function uploadProjectUpdateZip(formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/project-updates/upload');
    Object.entries(authHeaders()).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') xhr.setRequestHeader(key, value);
    });
    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable || typeof onProgress !== 'function') return;
      onProgress(event.loaded, event.total);
    };
    xhr.onload = () => {
      let payload = null;
      try {
        payload = JSON.parse(xhr.responseText || '{}');
      } catch (error) {
        reject(new Error(`项目更新接口返回无法解析：${error.message}`));
        return;
      }
      if (xhr.status === 401 && webAuthEnabled()) {
        clearWebAuthToken();
        showWebAuthOverlay('请先登录');
      }
      if (!payload.ok) {
        reject(new Error((payload && payload.error) || `HTTP ${xhr.status}`));
        return;
      }
      resolve(payload.data);
    };
    xhr.onerror = () => reject(new Error('上传项目 zip 更新请求失败'));
    xhr.onabort = () => reject(new Error('上传项目 zip 更新请求已中断'));
    xhr.send(formData);
  });
}

async function refreshProjectUpdateStatus(options = {}) {
  const status = $('projectUpdateStatus');
  if (status) status.textContent = '正在检查项目更新状态...';
  const repoInput = $('projectUpdateRepoInput');
  const refInput = $('projectUpdateRefInput');
  const repoUrl = (repoInput && repoInput.value.trim()) || DEFAULT_UPDATE_REPO_URL;
  const ref = (refInput && refInput.value.trim()) || DEFAULT_UPDATE_REF;
  const remote = options.remote !== false;
  const data = await api(`/api/project-updates/status?repo_url=${encodeURIComponent(repoUrl)}&ref=${encodeURIComponent(ref)}&remote=${remote ? '1' : '0'}`);
  renderProjectUpdateStatus(data);
  if (options.log !== false) {
    log('Web 项目更新状态已刷新', {
      ready: !!data.ready,
      target_dir: data.target_dir || '',
      version: data.current_version || '',
    });
  }
  return data;
}

async function refreshProjectUpdateStatusQuietly() {
  try {
    await refreshProjectUpdateStatus({ remote: false, log: false });
  } catch (error) {
    log('更新失败后的回退点状态刷新失败', { error: error.message });
  }
}

function updateAutoCloseQmtEnabled() {
  const checkbox = $('updateAutoCloseQmt');
  return !!(checkbox && checkbox.checked);
}

function showUpdateConfirm(message, title = '确认更新', accept = '确认更新') {
  const overlay = $('updateConfirmOverlay');
  if (!overlay) return Promise.resolve(window.confirm(message));
  $('updateConfirmTitle').textContent = title;
  $('updateConfirmMessage').textContent = message;
  $('updateConfirmAcceptBtn').textContent = accept;
  overlay.classList.remove('hidden');
  overlay.setAttribute('aria-hidden', 'false');
  document.body.classList.add('binding-dialog-open');
  return new Promise((resolve) => { state.updateConfirmResolver = resolve; });
}

function closeUpdateConfirm(result) {
  const overlay = $('updateConfirmOverlay');
  if (overlay) { overlay.classList.add('hidden'); overlay.setAttribute('aria-hidden', 'true'); }
  document.body.classList.remove('binding-dialog-open');
  const resolver = state.updateConfirmResolver;
  state.updateConfirmResolver = null;
  if (resolver) resolver(!!result);
}

function updateQmtProcessTargets() {
  const rows = state.accountConfigs && typeof state.accountConfigs === 'object'
    ? Object.values(state.accountConfigs) : [];
  const targets = [];
  const seen = new Set();
  rows.forEach((row) => {
    if (!row || row.enabled === false) return;
    const values = [
      ['QMT', row.qmt_dir || row.python_dir],
      ['交易端 QMT', row.qmt_trade_dir || row.trade_qmt_dir || row.advanced_qmt_dir],
    ];
    const bridges = row.market_bridges && typeof row.market_bridges === 'object'
      ? Object.entries(row.market_bridges) : [];
    bridges.forEach(([market, route]) => {
      if (route && route.enabled !== false) values.push([`${market} QMT`, route.qmt_dir || route.python_dir]);
    });
    values.forEach(([label, value]) => {
      const path = qmtDeploymentPath(value || '');
      const key = path.toLowerCase();
      if (path && !seen.has(key)) { seen.add(key); targets.push({ label, path }); }
    });
  });
  return targets;
}

async function ensureUpdateQmtStopped() {
  const targets = updateQmtProcessTargets();
  if (!targets.length) return true;
  const results = await checkBindingQmtProcesses(targets);
  if (!results.some((item) => item.running)) return true;
  const stopped = await showBindingQmtProcessPrompt(results, { purpose: 'update' });
  // Updating must leave QMT stopped so its files and imported strategies can
  // be replaced safely; do not carry binding's auto-restart state into update.
  state.updateQmtRestartTargets = stopped
    ? results.filter((item) => item.running && item.qmt_dir).map((item) => ({ label: item.label || 'QMT', qmt_dir: item.qmt_dir }))
    : [];
  state.bindingQmtRestartTargets = [];
  return !!stopped;
}

async function restartUpdatedQmtProcesses() {
  const targets = (state.updateQmtRestartTargets && state.updateQmtRestartTargets.length)
    ? state.updateQmtRestartTargets
    : updateQmtProcessTargets().map((item) => ({ label: item.label || 'QMT', qmt_dir: item.path }));
  state.updateQmtRestartTargets = [];
  if (!targets.length) return null;
  setQmtUpdateProgressStep('restart', 'Web 服务已恢复，正在检查并重新启动已绑定 QMT...', 97);
  try {
    const data = await api('/api/qmt/processes/start', {
      method: 'POST',
      body: JSON.stringify({ targets }),
    });
    const failed = (data.targets || []).filter((item) => !(item.after && item.after.running));
    setQmtUpdateProgressStep('restart', failed.length
      ? `QMT 自动启动未完成：${failed.map((item) => item.qmt_dir).join('、')}`
      : `已确认 ${targets.length} 个绑定 QMT 启动`, 99);
    if (failed.length) throw new Error(`QMT 启动未完成，请检查：${failed.map((item) => item.qmt_dir).join('、')}`);
    return data;
  } catch (error) {
    setQmtUpdateProgressStep('restart', `QMT 自动启动失败：${error.message}`, 97);
    log('更新后 QMT 自动启动失败', { error: error.message, targets });
    throw error;
  }
}

function applyProjectUpdateOperation(operation, progress = state.qmtUpdateProgress) {
  if (!progress || progress !== state.qmtUpdateProgress || progress.status !== 'running' || !operation.busy) return;
  if (operation.started_at && operation.started_at * 1000 < progress.startedAt - 1000) return;
  if (progress.operationId && operation.operation_id !== progress.operationId) return;
  if (operation.revision != null && progress.operationRevision != null && operation.revision <= progress.operationRevision) return;
  progress.operationId = operation.operation_id;
  progress.operationRevision = operation.revision;
  const phase = String(operation.phase || 'preparing');
  const steps = { preparing: 'prepare', check: 'prepare', stopping_qmt: 'prepare', waiting_trade_requests: 'backup',
    download: 'download', verify: 'verify', extract: 'extract', backup: 'backup', install: 'install',
    deploy: 'deploy', restart: 'restart', restore: progress.kind === 'project-rollback' ? 'restore' : 'install' };
  if (!steps[phase] || !setQmtUpdateProgressStep(steps[phase], operation.message)) return;
  progress.source = operation.source || progress.source;
  progress.fallbackReason = operation.fallback_reason || progress.fallbackReason;
  const bytes = Number(operation.completed_bytes);
  const totalBytes = Number(operation.total_bytes);
  if (Number.isFinite(bytes) && operation.completed_bytes != null) {
    const mb = (value) => `${(value / 1048576).toFixed(2)} MB`;
    progress.metrics = `已下载 ${mb(bytes)}${totalBytes > 0 ? ` / ${mb(totalBytes)}` : '（总大小未知）'}`;
    if (operation.bytes_per_second > 0) progress.metrics += ` · ${mb(operation.bytes_per_second)}/秒`;
    progress.phaseProgress = totalBytes > 0 ? Math.min(100, bytes / totalBytes * 100) : null;
  } else if (operation.completed_files != null) {
    const count = Number(operation.completed_files), total = Number(operation.total_files);
    progress.metrics = `已处理 ${count}${total >= 0 ? ` / ${total}` : ''} 个文件或目录`;
    progress.phaseProgress = total > 0 ? Math.min(100, count / total * 100) : null;
  } else {
    progress.metrics = '';
    progress.phaseProgress = null;
  }
  renderQmtUpdateProgress();
}

function startProjectUpdateOperationMonitor() {
  const progress = state.qmtUpdateProgress;
  let stopped = false, timer = null;
  const poll = async () => {
    try {
      const operation = await api('/api/project-updates/progress');
      if (!stopped) applyProjectUpdateOperation(operation || {}, progress);
    } catch (error) {
      if (!stopped && progress === state.qmtUpdateProgress && progress.status === 'running') {
        progress.metrics = '进度连接暂时中断，正在重新连接；更新结果仍在等待确认';
        renderQmtUpdateProgress();
      }
    } finally {
      if (!stopped) timer = window.setTimeout(poll, 600);
    }
  };
  poll();
  return () => { stopped = true; window.clearTimeout(timer); };
}

async function runProjectGithubUpdateFromUi(options = {}) {
  const repoInput = $('projectUpdateRepoInput');
  const refInput = $('projectUpdateRefInput');
  const repoUrl = (repoInput && repoInput.value.trim())
    || (state.projectUpdateStatus && state.projectUpdateStatus.default_repo_url)
    || DEFAULT_UPDATE_REPO_URL;
  const ref = (refInput && refInput.value.trim())
    || (state.projectUpdateStatus && state.projectUpdateStatus.default_ref)
    || DEFAULT_UPDATE_REF;
  if (repoInput && !repoInput.value.trim()) repoInput.value = repoUrl;
  if (refInput && !refInput.value.trim()) refInput.value = ref;
  if (!repoUrl) {
    log('官网和 GitHub 回退源均不可用，无法更新版本');
    return;
  }
  const versionInfo = state.versionInfo || {};
  const remoteInfo = versionInfo.remote || {};
  let confirmText = '确认更新到官网最新版本？更新前会先创建完整回退点，更新期间网页新委托会暂时锁定；系统会先关闭已绑定且正在运行的 QMT，并确认当前不在交易时段。本次会同时更新控制台、本地服务和已绑定 QMT 核心，完成后需要完全退出并重启 QMT。';
  if (versionInfo.comparison === 'older') {
    confirmText = '当前版本显示比官网版本更新，继续会先创建完整回退点，再用官网当前版本覆盖完整项目和已绑定 QMT 核心。更新期间网页新委托会暂时锁定；系统会先关闭已绑定且正在运行的 QMT。确认继续？';
  } else if (remoteInfo.error) {
    confirmText = `当前版本探测失败：${remoteInfo.error}\n仍要尝试从官网优先源更新完整版本吗？更新前会先创建完整回退点，更新期间网页新委托会暂时锁定；系统会先关闭已绑定且正在运行的 QMT。`;
  }
  const confirmed = await showUpdateConfirm(confirmText, '确认完整版本更新', '开始更新');
  if (!confirmed) return;
  openQmtUpdateProgress(
    'project-official',
    '完整版本更新',
    '正在准备更新完整版本并同步已绑定 QMT 目录...'
  );
  state.versionUpdateBusy = true;
  setProjectUpdateControlsBusy(true);
  renderProjectVersion(state.versionInfo);
  let stopOperationMonitor = null;
  try {
    stopOperationMonitor = startProjectUpdateOperationMonitor();
    setQmtUpdateProgressStep('download', '正在连接官网并下载完整版本包...');
    const data = await api('/api/project-updates/official', {
      method: 'POST',
      body: JSON.stringify({ site_url: DEFAULT_OFFICIAL_SITE_URL, repo_url: repoUrl, ref, reload: true, auto_close_qmt: true }),
    });
    setQmtUpdateProgressStep('restart', data.reload ? '完整版本和 QMT 核心已处理，正在准备重启服务...' : '完整版本已处理，正在刷新页面状态...');
    renderProjectUpdateResult(data);
    alertUpdateNotice(data, { forceQmtRestart: true });
    log('完整版本已从官网优先更新', {
      version: data.current_version || '',
      copied_files: data.copied_files || 0,
      qmt_core_deploy: data.qmt_core_deploy || null,
      source: options.source || 'settings',
    });
    stopOperationMonitor();
    if (data.reload) {
      await handleProjectReload(data.reload, '版本已更新，正在重启本地服务', data);
    } else {
      finishQmtUpdateProgress(data, projectReloadProgressText(data, '版本更新完成'));
    }
  } catch (error) {
    if (typeof stopOperationMonitor === 'function') stopOperationMonitor();
    failQmtUpdateProgress(error);
    await refreshProjectUpdateStatusQuietly();
    throw error;
  } finally {
    state.versionUpdateBusy = false;
    setProjectUpdateControlsBusy(false);
    renderProjectVersion(state.versionInfo);
  }
}

async function uploadProjectZipUpdateFromUi() {
  const input = $('projectUpdateZipInput');
  const file = input && input.files && input.files[0];
  if (!file) {
    log('未选择完整版本 zip 文件，无法更新');
    return;
  }
  const confirmed = await showUpdateConfirm('确认使用该 zip 更新完整版本？更新前会先创建完整回退点，更新期间网页新委托会暂时锁定；系统会先关闭已绑定且正在运行的 QMT，并在非交易时段操作。完成后会重启中心 A 及业务进程。', '确认完整版本更新', '上传并更新');
  if (!confirmed) return;
  const formData = new FormData();
  formData.append('reload', '1');
  formData.append('auto_close_qmt', '1');
  formData.append('file', file, file.name);
  openQmtUpdateProgress(
    'project-upload',
    '完整版本 zip 更新',
    `正在上传完整版本 zip：${file.name}`
  );
  state.versionUpdateBusy = true;
  setProjectUpdateControlsBusy(true);
  renderProjectVersion(state.versionInfo);
  const stopOperationMonitor = startProjectUpdateOperationMonitor();
  try {
    const data = await uploadProjectUpdateZip(formData, (loaded, total) => {
      const uploadPercent = total > 0 ? Math.round((loaded / total) * 100) : 0;
      const mapped = 8 + Math.min(34, Math.round(uploadPercent * 0.34));
      setQmtUpdateProgressStep('upload', `正在上传完整版本 zip：${uploadPercent}%`, mapped);
    });
    stopOperationMonitor();
    setQmtUpdateProgressStep('restart', data.reload ? '完整版本和 QMT 核心已处理，正在准备重启服务...' : '完整版本已处理，正在刷新页面状态...');
    renderProjectUpdateResult(data);
    alertUpdateNotice(data, { forceQmtRestart: true });
    log('完整版本已通过 zip 更新', {
      version: data.current_version || '',
      copied_files: data.copied_files || 0,
      qmt_core_deploy: data.qmt_core_deploy || null,
    });
    if (data.reload) {
      await handleProjectReload(data.reload, '完整版本 zip 更新完成，正在重启本地服务', data);
    } else {
      finishQmtUpdateProgress(data, projectReloadProgressText(data, '完整版本 zip 更新完成'));
    }
  } catch (error) {
    failQmtUpdateProgress(error);
    await refreshProjectUpdateStatusQuietly();
    throw error;
  } finally {
    stopOperationMonitor();
    state.versionUpdateBusy = false;
    setProjectUpdateControlsBusy(false);
    renderProjectVersion(state.versionInfo);
  }
}

async function rollbackProjectUpdateFromUi() {
  const select = $('projectRollbackBackupSelect');
  const backup = select ? select.value : '';
  if (!backup) {
    log('没有可回滚的项目备份');
    return;
  }
  const selected = state.projectUpdateStatus && Array.isArray(state.projectUpdateStatus.backups)
    ? state.projectUpdateStatus.backups.find((row) => row.name === backup)
    : null;
  const selectedVersion = selected && (selected.version || selected.name)
    ? (selected.version || selected.name)
    : backup;
  const selectedTime = selected && selected.created_at_text ? `（${selected.created_at_text}）` : '';
  const selectedWarning = selected && selected.complete === false
    ? '\n该备份为旧格式，可能只能恢复备份清单中的文件。'
    : '';
  const confirmed = await showUpdateConfirm(`确认回滚完整版本到 ${selectedVersion}${selectedTime}？回滚前会先备份当前版本，回滚期间网页新委托会暂时锁定，完成后会重启中心 A 及业务进程。${selectedWarning}`, '确认版本回滚', '开始回滚');
  if (!confirmed) return;
  openQmtUpdateProgress(
    'project-rollback',
    '完整版本回滚',
    `正在回滚完整版本到备份 ${backup}`
  );
  state.versionUpdateBusy = true;
  setProjectUpdateControlsBusy(true);
  renderProjectVersion(state.versionInfo);
  const stopOperationMonitor = startProjectUpdateOperationMonitor();
  try {
    setQmtUpdateProgressStep('restore', '正在备份当前版本并恢复选中备份...');
    const data = await api('/api/project-updates/rollback', {
      method: 'POST',
      body: JSON.stringify({ backup, reload: true, auto_close_qmt: true }),
    });
    stopOperationMonitor();
    setQmtUpdateProgressStep('restart', data.reload ? '完整版本与 QMT 核心已回滚，正在准备重启服务...' : '完整版本已回滚，正在刷新页面状态...');
    renderProjectUpdateResult(data);
    alertUpdateNotice(data, { forceQmtRestart: true });
    log('完整版本已回滚', { version: data.current_version || '', backup, qmt_core_deploy: data.qmt_core_deploy || null });
    if (data.reload) {
      await handleProjectReload(data.reload, '完整版本已回滚，正在重启本地服务', data);
    } else {
      finishQmtUpdateProgress(data, projectReloadProgressText(data, '完整版本回滚完成'));
    }
  } catch (error) {
    failQmtUpdateProgress(error);
    await refreshProjectUpdateStatusQuietly();
    throw error;
  } finally {
    stopOperationMonitor();
    state.versionUpdateBusy = false;
    setProjectUpdateControlsBusy(false);
    renderProjectVersion(state.versionInfo);
  }
}

function renderUpdateStatus(data) {
  state.updateStatus = data || null;
  const status = $('updateStatus');
  const select = $('rollbackBackupSelect');
  const backups = data && Array.isArray(data.backups) ? data.backups : [];
  const repoInput = $('updateRepoInput');
  const refInput = $('updateRefInput');
  const defaultRepo = (data && data.default_repo_url) || DEFAULT_UPDATE_REPO_URL;
  const defaultRef = (data && data.default_ref) || DEFAULT_UPDATE_REF;
  if (repoInput && !repoInput.value.trim()) repoInput.value = defaultRepo;
  if (refInput && !refInput.value.trim()) refInput.value = defaultRef;
  if (select) {
    select.innerHTML = backups.length
      ? backups.map((row) => {
          const version = row.version ? ` / ${row.version}` : '';
          const label = `${row.created_at_text || row.name}${version}`;
          return `<option value="${esc(row.name)}">${esc(label)}</option>`;
        }).join('')
      : '<option value="">暂无备份</option>';
    select.disabled = !backups.length;
  }
  if (status) {
    if (!data) {
      status.textContent = '未加载更新状态';
      status.title = '';
    } else {
      const qmtCompare = data.version_status && data.version_status.qmt_version_comparison
        ? projectUpdateCompareText(data.version_status.qmt_version_comparison, (data.version_status.remote || {}).error)
        : '';
      const parts = [
        `${selectedAccount() || data.bridge_name || data.bridge_id || selectedBridge()}：${data.ready ? '可更新' : '未就绪'}`,
      ];
      if (data.advanced_mode) {
        parts.push(data.qmt_trade_dir ? '高级模式' : '缺少第二个 QMT 目录');
      }
      if (data.current_version) parts.push(`运行时 ${data.current_version}`);
      else parts.push(data.runtime_reported ? '运行时为空' : '运行未上报');
      if (qmtCompare) parts.push(qmtCompare);
      parts.push(`备份 ${backups.length}`);
      if (data.errors && data.errors.length) parts.push(`错误：${data.errors.join('；')}`);
      if (data.warnings && data.warnings.length) parts.push(`提示：${data.warnings.join('；')}`);
      status.textContent = parts.join(' · ');
      status.title = JSON.stringify(data, null, 2);
    }
  }
  renderUpdateVersionInfo(data);
  setUpdateControlsBusy(false);
}

async function refreshUpdateStatus(options = {}) {
  const status = $('updateStatus');
  if (status) status.textContent = '正在检查更新状态...';
  const repoInput = $('updateRepoInput');
  const refInput = $('updateRefInput');
  const repoUrl = (repoInput && repoInput.value.trim()) || DEFAULT_UPDATE_REPO_URL;
  const ref = (refInput && refInput.value.trim()) || DEFAULT_UPDATE_REF;
  const data = await api(`/api/updates/status?bridge_id=${encodeURIComponent(selectedBridge())}&repo_url=${encodeURIComponent(repoUrl)}&ref=${encodeURIComponent(ref)}`);
  renderUpdateStatus(data);
  if (options.log !== false) {
    log('更新状态已刷新', { bridge_id: data.bridge_id, ready: !!data.ready, python_dir: data.python_dir || '' });
  }
  return data;
}

function uploadQmtCoreZip(formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/updates/upload');
    Object.entries(authHeaders()).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') xhr.setRequestHeader(key, value);
    });
    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable || typeof onProgress !== 'function') return;
      onProgress(event.loaded, event.total);
    };
    xhr.onload = () => {
      let payload = null;
      try {
        payload = JSON.parse(xhr.responseText || '{}');
      } catch (error) {
        reject(new Error(`更新接口返回无法解析：${error.message}`));
        return;
      }
      if (xhr.status === 401 && webAuthEnabled()) {
        clearWebAuthToken();
        showWebAuthOverlay('请先登录');
      }
      if (!payload.ok) {
        reject(new Error((payload && payload.error) || `HTTP ${xhr.status}`));
        return;
      }
      resolve(payload.data);
    };
    xhr.onerror = () => reject(new Error('上传 zip 更新请求失败'));
    xhr.onabort = () => reject(new Error('上传 zip 更新请求已中断'));
    xhr.send(formData);
  });
}

async function runGithubUpdateFromUi() {
  const repoInput = $('updateRepoInput');
  const refInput = $('updateRefInput');
  const repoUrl = (repoInput && repoInput.value.trim()) || (state.updateStatus && state.updateStatus.default_repo_url) || DEFAULT_UPDATE_REPO_URL;
  const ref = (refInput && refInput.value.trim()) || (state.updateStatus && state.updateStatus.default_ref) || DEFAULT_UPDATE_REF;
  if (repoInput && !repoInput.value.trim()) repoInput.value = repoUrl;
  if (refInput && !refInput.value.trim()) refInput.value = ref;
  if (!repoUrl) {
    log('官网和 GitHub 回退源均不可用，无法更新');
    return;
  }
  const confirmed = await showUpdateConfirm('确认从官网优先源更新当前账号 QMT 目录中的核心代码？官网不可用时会回退 GitHub，更新完成后会检查并启动 QMT。', '确认 QMT 核心更新', '开始更新');
  if (!confirmed) return;
  openQmtUpdateProgress(
    'official',
    'QMT 核心更新',
    `正在从官网优先源更新 ${selectedAccount() || selectedBridge()} 的 QMT 核心包`
  );
  setUpdateControlsBusy(true);
  const stopOperationMonitor = startProjectUpdateOperationMonitor();
  try {
    setQmtUpdateProgressStep('download', '正在连接官网并下载源码包...');
    const data = await api('/api/updates/official', {
      method: 'POST',
      body: JSON.stringify({ bridge_id: selectedBridge(), site_url: DEFAULT_OFFICIAL_SITE_URL, repo_url: repoUrl, ref, auto_close_qmt: true }),
    });
    stopOperationMonitor();
    await restartUpdatedQmtProcesses();
    setQmtUpdateProgressStep('refresh', '核心包已替换，正在刷新更新状态...');
    renderUpdateResult(data);
    alertUpdateNotice(data, { forceQmtRestart: true });
    try {
      await refreshUpdateStatus({ log: false });
    } catch (refreshError) {
      log('核心更新后刷新状态失败', { error: refreshError.message });
    }
    finishQmtUpdateProgress(data);
    log('核心代码已从官网优先源更新', { bridge_id: data.bridge_id, version: data.current_version || '' });
  } catch (error) {
    failQmtUpdateProgress(error);
    throw error;
  } finally {
    stopOperationMonitor();
    setUpdateControlsBusy(false);
  }
}

async function uploadZipUpdateFromUi() {
  const input = $('updateZipInput');
  const file = input && input.files && input.files[0];
  if (!file) {
    log('未选择 zip 文件，无法更新');
    return;
  }
  const confirmed = await showUpdateConfirm('确认上传 zip 并更新当前账号 QMT 目录中的核心代码？更新完成后会检查并启动 QMT。', '确认 QMT 核心更新', '上传并更新');
  if (!confirmed) return;
  const formData = new FormData();
  formData.append('bridge_id', selectedBridge());
  formData.append('auto_close_qmt', '1');
  formData.append('file', file, file.name);
  openQmtUpdateProgress(
    'upload',
    'QMT 核心 zip 更新',
    `正在上传 ${file.name}，目标 ${selectedAccount() || selectedBridge()} 的 QMT 核心包`
  );
  setUpdateControlsBusy(true);
  const stopOperationMonitor = startProjectUpdateOperationMonitor();
  try {
    const data = await uploadQmtCoreZip(formData, (loaded, total) => {
      const uploadPercent = total > 0 ? Math.round((loaded / total) * 100) : 0;
      const mapped = 8 + Math.min(34, Math.round(uploadPercent * 0.34));
      setQmtUpdateProgressStep('upload', `正在上传源码 zip：${uploadPercent}%`, mapped);
    });
    stopOperationMonitor();
    await restartUpdatedQmtProcesses();
    setQmtUpdateProgressStep('refresh', '核心包已替换，正在刷新更新状态...');
    renderUpdateResult(data);
    alertUpdateNotice(data, { forceQmtRestart: true });
    try {
      await refreshUpdateStatus({ log: false });
    } catch (refreshError) {
      log('zip 更新后刷新状态失败', { error: refreshError.message });
    }
    finishQmtUpdateProgress(data);
    log('核心代码已通过 zip 更新', { bridge_id: data.bridge_id, version: data.current_version || '' });
  } catch (error) {
    failQmtUpdateProgress(error);
    throw error;
  } finally {
    stopOperationMonitor();
    setUpdateControlsBusy(false);
  }
}

async function rollbackUpdateFromUi() {
  const select = $('rollbackBackupSelect');
  const backup = select ? select.value : '';
  if (!backup) {
    log('没有可回滚的备份');
    return;
  }
  const confirmed = await showUpdateConfirm(`确认回滚到备份 ${backup}？回滚完成后会检查并启动 QMT。`, '确认 QMT 核心回滚', '开始回滚');
  if (!confirmed) return;
  openQmtUpdateProgress(
    'rollback',
    'QMT 核心回滚',
    `正在回滚 ${selectedAccount() || selectedBridge()} 到备份 ${backup}`
  );
  setUpdateControlsBusy(true);
  try {
    setQmtUpdateProgressStep('restore', '正在备份当前核心并恢复选中备份...');
    const data = await api('/api/updates/rollback', {
      method: 'POST',
      body: JSON.stringify({ bridge_id: selectedBridge(), backup }),
    });
    setQmtUpdateProgressStep('refresh', '核心包已回滚，正在刷新更新状态...');
    renderUpdateResult(data);
    alertUpdateNotice(data, { forceQmtRestart: true });
    try {
      await refreshUpdateStatus({ log: false });
    } catch (refreshError) {
      log('核心回滚后刷新状态失败', { error: refreshError.message });
    }
    finishQmtUpdateProgress(data, `回滚完成，当前版本 ${data.current_version || '--'}。请按页面提示重启 QMT 入口脚本。`);
    log('核心代码已回滚', { bridge_id: data.bridge_id, version: data.current_version || '' });
  } catch (error) {
    failQmtUpdateProgress(error);
    throw error;
  } finally {
    setUpdateControlsBusy(false);
  }
}

function apiFieldHtml(fieldName) {
  const meta = API_FIELD_META[fieldName] || { label: fieldName, type: 'text' };
  const name = meta.param || fieldName;
  const wide = meta.wide ? ' wide' : '';
  const accountField = ['side', 'credit_order_action', 'order_action'].includes(fieldName)
    ? ` data-api-account-field="${esc(fieldName)}"`
    : '';
  if (meta.type === 'checkbox') {
    return `<label class="field${wide} api-checkbox"><input type="checkbox" name="${esc(name)}" data-field="${esc(fieldName)}"><span>${esc(meta.label)}</span></label>`;
  }
  if (meta.type === 'bridge') {
    const options = Object.keys(state.bridges || {}).map((id) => `<option value="${esc(id)}">${esc((state.bridges[id] || {}).name || id)}</option>`).join('');
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}">${options}</select></label>`;
  }
  if (meta.type === 'channel') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}"><option value="normal">普通 QMT 请求</option><option value="trade">交易端请求</option></select></label>`;
  }
  if (meta.type === 'fixed_channel') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><input name="${esc(name)}" data-field="${esc(fieldName)}" type="text" value="normal" readonly><small>极致模式由单 QMT 推送；高级模式全推由普通端推送</small></label>`;
  }
  if (meta.type === 'trade_channel') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}"><option value="trade">交易端请求</option><option value="normal">普通 QMT 请求</option></select></label>`;
  }
  if (meta.type === 'financial_mode') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}"><option value="filled">填充数据</option><option value="raw">原始数据</option></select></label>`;
  }
  if (meta.type === 'transport_mode') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}"><option value="ctypes">通用模式（ctypes 单桥）</option><option value="lite">极致模式（纯 ctypes 自包含）</option><option value="socket">高级模式（两个 QMT）</option></select></label>`;
  }
  if (meta.type === 'qmt_runtime') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}"><option value="py312">py3.12（QMT 2.1.33.0+）</option><option value="py36">py3.6（旧版/默认）</option></select></label>`;
  }
  if (meta.type === 'account_type') {
    const options = ACCOUNT_TYPE_OPTIONS
      .map((item) => `<option value="${esc(item.value)}">${esc(item.label)}</option>`)
      .join('');
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}">${options}</select></label>`;
  }
  if (meta.type === 'credit_query_action') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}"><option value="detail">信用明细</option><option value="subjects">可融券标的</option><option value="slo_code">可融券代码</option><option value="assure">担保品信息</option><option value="compacts">合约负债</option></select></label>`;
  }
  if (meta.type === 'credit_order_action') {
    const options = CREDIT_ORDER_ACTIONS.map((item) => `<option value="${esc(item.value)}">${esc(item.label)}</option>`).join('');
    return `<label class="field${wide}"${accountField}><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}">${options}</select></label>`;
  }
  if (meta.type === 'order_action') {
    const options = derivativeActionsForAccountType('FUTURE')
      .map((item) => `<option value="${esc(item.value)}">${esc(item.label)}</option>`)
      .join('');
    return `<label class="field${wide}"${accountField}><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}">${options}</select></label>`;
  }
  if (meta.type === 'price_type') {
    const options = PRICE_TYPE_OPTIONS
      .map((item) => `<option value="${esc(item.value)}">${esc(item.label)}</option>`)
      .join('');
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}">${options}</select></label>`;
  }
  if (meta.type === 'report_type') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}"><option value="announce_time">公告日期</option><option value="report_time">报告期</option></select></label>`;
  }
  if (meta.type === 'side') {
    return `<label class="field${wide}"${accountField}><span>${esc(meta.label)}</span><select name="${esc(name)}" data-field="${esc(fieldName)}"><option value="buy">买入</option><option value="sell">卖出</option></select></label>`;
  }
  if (meta.type === 'textarea') {
    return `<label class="field${wide}"><span>${esc(meta.label)}</span><textarea name="${esc(name)}" data-field="${esc(fieldName)}" class="code-textarea" placeholder="${esc(meta.placeholder || '')}"></textarea></label>`;
  }
  const inputType = meta.type === 'number' ? 'number' : 'text';
  const step = meta.step ? ` step="${esc(meta.step)}"` : '';
  return `<label class="field${wide}"><span>${esc(meta.label)}</span><input name="${esc(name)}" data-field="${esc(fieldName)}" type="${inputType}"${step} placeholder="${esc(meta.placeholder || '')}" autocomplete="off"></label>`;
}

function apiFieldElement(form, fieldName) {
  if (!form) return null;
  return form.querySelector(`[data-field="${fieldName}"]`) || form.elements[fieldName] || null;
}

function apiAccountTypeFromForm(endpoint, form) {
  const field = apiFieldElement(form, 'account_type');
  return normalizeAccountType(
    (field && field.value)
    || (endpoint && endpoint.defaults && endpoint.defaults.account_type)
    || selectedAccountType()
    || 'STOCK'
  );
}

function fillApiDerivativeOrderSelect(select, accountType) {
  if (!select) return;
  const actions = derivativeActionsForAccountType(accountType);
  const current = String(select.value || '').trim();
  select.innerHTML = actions
    .map((item) => `<option value="${esc(item.value)}">${esc(item.label)}</option>`)
    .join('');
  const valid = actions.some((item) => item.value === current);
  select.value = valid ? current : (actions[0] ? actions[0].value : '');
  select.dataset.accountType = normalizeAccountType(accountType);
}

function syncApiAccountFields(endpoint, form = $('apiForm')) {
  if (!form || !endpoint || endpoint.method === 'DOC') return;
  const accountType = apiAccountTypeFromForm(endpoint, form);
  const isCredit = accountType === 'CREDIT';
  const isDerivative = isDerivativeAccountType(accountType);
  const visibility = {
    side: accountType === 'STOCK',
    credit_order_action: isCredit,
    order_action: isDerivative,
  };
  Object.entries(visibility).forEach(([fieldName, visible]) => {
    const wrapper = form.querySelector(`[data-api-account-field="${fieldName}"]`);
    if (!wrapper) return;
    wrapper.classList.toggle('hidden', !visible);
    const field = apiFieldElement(form, fieldName);
    if (!field) return;
    if (fieldName === 'credit_order_action' && visible) {
      fillCreditOrderSelect(field);
      if (!field.value) field.value = 'credit_buy';
    }
    if (fieldName === 'order_action' && visible) {
      fillApiDerivativeOrderSelect(field, accountType);
    }
  });
}

function isApiSingleOrderEndpoint(endpoint) {
  return !!(endpoint && [
    'order',
    'async_order',
    'credit_order',
    'future_order',
    'future_option_order',
    'stock_option_order',
  ].includes(endpoint.id));
}

function apiOrderConfirmationFromBody(endpoint, body = {}) {
  if (!isApiSingleOrderEndpoint(endpoint)) return '';
  const accountType = normalizeAccountType(body.account_type || 'STOCK');
  let action = body.side;
  if (accountType === 'CREDIT') {
    action = body.credit_action || body.credit_business || body.action;
    if (!action) action = 'credit_buy';
  } else if (isDerivativeAccountType(accountType)) {
    action = body.order_action || body.future_action || body.future_business
      || body.stock_option_action || body.future_option_action || body.option_action;
    if (!action) action = derivativeDefaultOrderAction(accountType, body.side);
  }
  const code = normalizeStockCode(body.stock_code);
  const volume = Number(body.volume);
  const price = Number(body.price);
  const priceType = Number(body.price_type || FIX_PRICE);
  if (!action || !code || !Number.isFinite(volume) || volume <= 0
      || !Number.isFinite(price) || (priceType === FIX_PRICE && price <= 0)) return '';
  return `${String(action).trim().toUpperCase()} ${code} ${Math.trunc(volume)} @ ${price.toFixed(3)}`;
}

function updateApiOrderConfirmation(endpoint, form, request) {
  if (!isApiSingleOrderEndpoint(endpoint) || !form) return;
  const field = apiFieldElement(form, 'confirm_text');
  if (!field) return;
  const expected = apiOrderConfirmationFromBody(endpoint, request && request.body);
  field.readOnly = true;
  field.placeholder = expected || '填写代码、价格和数量后自动生成';
  field.value = expected;
  field.dataset.generatedConfirmation = expected;
  let hint = field.parentElement && field.parentElement.querySelector('small');
  if (!hint) {
    hint = document.createElement('small');
    field.after(hint);
  }
  hint.textContent = expected
    ? `确认文本将自动生成：${expected}`
    : '填写代码、价格和数量后自动生成确认文本';
}

function setApiDefaults(endpoint, form = $('apiForm')) {
  if (!form) return;
  const endpointChannel = apiEndpointChannel(endpoint);
  const values = {
    bridge_id: selectedBridge(),
    account_id: selectedAccount(),
    account_type: selectedAccountType(),
    account_key: selectedAccountKey(),
    qmt_dir: selectedAccountInfo().config?.qmt_dir || '',
    qmt_runtime: 'py312',
    qmt_runtime_restart: true,
    channel: endpointChannel || selectedChannel(),
    whole_quote_channel: 'normal',
    trade_channel: endpointChannel || selectedTradeChannel(),
    transport_mode: state.transportMode,
    side: 'buy',
    price_type: '11',
    since: '0',
    limit: '50',
    markets: 'SH,SZ,BJ',
    quote_subscribe_id: state.quoteSubscribeId || '',
    ...(endpoint.defaults || {}),
  };
  Array.from(form.elements).forEach((element) => {
    const fieldName = element.dataset ? element.dataset.field : '';
    if (!fieldName) return;
    if (values[fieldName] !== undefined) {
      if (element.type === 'checkbox') element.checked = values[fieldName] === true;
      else element.value = values[fieldName];
    } else if (values[element.name] !== undefined) {
      element.value = values[element.name];
    }
    if (fieldName === 'channel' || fieldName === 'trade_channel') {
      const locked = !!endpointChannel;
      element.disabled = locked;
      element.title = locked ? '该接口按后端路由规则固定通道' : '';
    }
  });
  syncApiAccountFields(endpoint, form);
}

function currentApiRequest(endpoint = apiEndpointById(state.apiEndpointId), form = $('apiForm')) {
  if (endpoint.method === 'DOC') {
    return {
      method: 'DOC',
      url: endpoint.path,
      headers: {},
      body: null,
    };
  }
  syncApiAccountFields(endpoint, form);
  const params = { ...(endpoint.defaults || {}) };
  if (endpoint.python_method) params.python_method = endpoint.python_method;
  Array.from(form.elements).forEach((element) => {
    if (!element.name || element.tagName === 'BUTTON') return;
    if (element.closest('.field')?.classList.contains('hidden')) return;
    params[element.name] = element.type === 'checkbox' ? element.checked : element.value;
  });
  if (params.account_id && params.account_type && !params.account_key) {
    const currentAccountId = selectedAccount();
    const currentAccountType = selectedAccountType();
    if (String(params.account_id) === currentAccountId && normalizeAccountType(params.account_type) === currentAccountType) {
      params.account_key = selectedAccountKey();
    }
  }
  applyApiEndpointChannel(endpoint, params);
  if (endpoint.sdkEntry?.name.startsWith('cancel_order_stock_batch')) {
    try {
      params.cancels = params.cancels_json ? JSON.parse(params.cancels_json) : [];
      delete params.cancels_json;
    } catch (error) {
      params.cancels = [];
      params.cancels_json_error = error.message;
    }
  } else if (endpoint.sdkEntry?.name.includes('batch') || ['batch_order', 'credit_batch_order', 'future_batch_order', 'future_option_batch_order', 'stock_option_batch_order'].includes(endpoint.id)) {
    try {
      params.orders = params.orders_json ? JSON.parse(params.orders_json) : [];
      delete params.orders_json;
    } catch (error) {
      params.orders = [];
      params.orders_json_error = error.message;
    }
  }
  delete params.credit_order_action;
  if (['quote_subscribe_whole', 'quote_latency'].includes(endpoint.id)) {
    params.channel = 'normal';
    params.markets = String(params.markets ?? 'SH,SZ,BJ')
      .split(/[,，]/)
      .map((item) => item.trim())
      .filter(Boolean);
  }
  if (endpoint.id === 'data_export') {
    try {
      params.user_param = params.user_param_json ? JSON.parse(params.user_param_json) : {};
      delete params.user_param_json;
    } catch (error) {
      params.user_param = {};
      params.user_param_json_error = error.message;
    }
  }
  ['code_list', 'stock_list', 'field_list'].forEach((name) => {
    if (params[name] !== undefined && typeof params[name] === 'string') {
      params[name] = params[name].split(',').map((item) => item.trim()).filter(Boolean);
    }
  });
  ['fields', 'table'].forEach((name) => {
    if (params[name] !== undefined && typeof params[name] === 'string' && params[name].includes(',')) {
      params[name] = params[name].split(',').map((item) => item.trim()).filter(Boolean);
    }
  });
  ['count', 'timeout', 'price_type', 'price', 'volume', 'order_type', 'order_volume'].forEach((name) => {
    if (params[name] !== undefined && params[name] !== '') params[name] = Number(params[name]);
  });
  ['fill_data', 'iscomplete'].forEach((name) => {
    if (params[name] !== undefined && params[name] !== '') params[name] = ['1', 'true', 'yes', 'on'].includes(String(params[name]).toLowerCase());
  });
  if (isApiSingleOrderEndpoint(endpoint)) {
    const generatedConfirmation = apiOrderConfirmationFromBody(endpoint, params);
    const confirmationField = apiFieldElement(form, 'confirm_text');
    if (confirmationField && confirmationField.readOnly) confirmationField.value = generatedConfirmation;
    if (confirmationField && confirmationField.readOnly) params.confirm_text = generatedConfirmation;
  }
  if (params.incrementally === '') delete params.incrementally;
  if (endpoint.method === 'WS') {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== '') query.set(key, value);
    });
    return {
      method: endpoint.method,
      endpointId: endpoint.id,
      url: apiWsUrl(`${endpoint.path}${query.toString() ? `?${query.toString()}` : ''}`, { preferApiKey: true }),
      headers: {},
      body: null,
    };
  }
  if (endpoint.method === 'GET') {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== '') query.set(key, value);
    });
    return {
      method: endpoint.method,
      endpointId: endpoint.id,
      url: apiUrl(`${endpoint.path}${query.toString() ? `?${query.toString()}` : ''}`),
      headers: apiPreviewHeaders(),
      body: null,
    };
  }
  return {
    method: endpoint.method,
    endpointId: endpoint.id,
    url: apiUrl(endpoint.path),
    headers: apiPreviewHeaders(),
    body: params,
  };
}

function apiPreviewHeaders() {
  return apiDebugAuthHeaders({ masked: true });
}

function apiDebugAuthHeaders(options = {}) {
  const masked = !!options.masked;
  if (state.apiKey) {
    return { 'X-API-Key': masked ? maskApiKey(state.apiKey) : state.apiKey };
  }
  if (webAuthEnabled() && state.webAuthToken) {
    return { 'X-CFQUANT-WEB-TOKEN': masked ? maskApiKey(state.webAuthToken) : state.webAuthToken };
  }
  return {};
}

function maskApiKey(value) {
  value = String(value || '');
  if (!value) return '';
  if (value.length <= 8) return '*'.repeat(value.length);
  return `${value.slice(0, 4)}${'*'.repeat(value.length - 8)}${value.slice(-4)}`;
}

function updateApiRequestPreview() {
  const endpoint = apiEndpointById(state.apiEndpointId);
  let request = currentApiRequest(endpoint);
  updateApiOrderConfirmation(endpoint, $('apiForm'), request);
  request = currentApiRequest(endpoint);
  $('apiRequestPreview').textContent = JSON.stringify(request, null, 2);
  updateSdkConfirmation(endpoint, $('apiForm'), request);
}

function sdkConfirmation(request) {
  return `CFTRADER ${request.body?.account_id || ''} ${request.body?.cancels?.length || request.body?.orders?.length || 1}`;
}

function updateSdkConfirmation(endpoint, form, request) {
  if (!endpoint.sdkEntry) return;
  const field = form.elements.confirm_text;
  if (field) {
    field.placeholder = sdkConfirmation(request);
    let hint = field.parentElement.querySelector('small');
    if (!hint) { hint = document.createElement('small'); field.after(hint); }
    hint.textContent = `将向所选账号提交交易请求。确认文本：${sdkConfirmation(request)}`;
  }
}

function apiTestValidation(endpoint, request) {
  if (request.body?.orders_json_error || request.body?.cancels_json_error || request.body?.user_param_json_error) {
    return request.body.orders_json_error || request.body.cancels_json_error || request.body.user_param_json_error;
  }
  const orderConfirmation = apiOrderConfirmationFromBody(endpoint, request.body);
  if (orderConfirmation && request.body?.confirm_text?.trim() !== orderConfirmation) return `操作确认不匹配，请输入：${orderConfirmation}`;
  if (endpoint.sdkEntry && request.body?.confirm_text?.trim() !== sdkConfirmation(request)) return `操作确认不匹配，请输入：${sdkConfirmation(request)}`;
  return '';
}

function apiDebugTimeoutMs(request) {
  let seconds = 0;
  if (request && request.body && request.body.timeout !== undefined && request.body.timeout !== '') {
    seconds = Number(request.body.timeout);
  }
  if (!seconds && request && request.url) {
    try {
      const parsed = new URL(request.url);
      seconds = Number(parsed.searchParams.get('timeout') || 0);
    } catch (error) {
      seconds = 0;
    }
  }
  if (!Number.isFinite(seconds) || seconds <= 0) return API_DEBUG_TIMEOUT_MS;
  return Math.max(8000, Math.min(120000, Math.round((seconds + 6) * 1000)));
}

function setApiDebugBusy(busy, label = '') {
  state.apiDebugBusy = !!busy;
  const form = $('apiForm');
  if (!form) return;
  const submit = form.querySelector('button[type="submit"]');
  const reset = $('apiResetBtn');
  if (submit) {
    const defaultLabel = submit.dataset.defaultLabel || submit.textContent || '发送请求';
    submit.disabled = !!busy;
    submit.classList.toggle('is-loading', !!busy);
    const labelNode = submit.querySelector('.api-submit-label');
    if (labelNode) labelNode.textContent = busy ? (label || '请求中') : defaultLabel;
  }
  if (reset) reset.disabled = !!busy;
  const marketVariant = form.querySelector('[data-market-variant]');
  if (marketVariant) marketVariant.disabled = !!busy;
  if ($('apiClearResultBtn')) $('apiClearResultBtn').disabled = !!busy;
}

function apiDebugElapsedMs(startedAt) {
  return Math.round(Math.max(0, performance.now() - startedAt));
}

function toLatencyMs(value) {
  const latency = Number(value);
  return Number.isFinite(latency) && latency >= 0 ? latency : null;
}

function formatLatencyMs(value) {
  const latency = toLatencyMs(value);
  if (latency === null) return '--';
  if (latency >= 1000) return `${(latency / 1000).toFixed(2)} s`;
  if (latency >= 100) return `${latency.toFixed(0)} ms`;
  if (latency >= 10) return `${latency.toFixed(1)} ms`;
  return `${latency.toFixed(2)} ms`;
}

function apiResponseLatency(payload, endpoint) {
  const data = payload && typeof payload === 'object' && !Array.isArray(payload)
    ? payload.data
    : null;
  const accountQueryIds = new Set(['asset', 'positions', 'orders', 'trades']);
  const isAccountQuery = !!(endpoint && accountQueryIds.has(endpoint.id));
  const section = isAccountQuery && data && typeof data === 'object'
    ? data[endpoint.id]
    : null;
  const sectionLatency = toLatencyMs(section && typeof section === 'object'
    ? (section.refresh_latency_ms !== undefined ? section.refresh_latency_ms : section.latency_ms)
    : undefined);
  const cacheResponseLatency = toLatencyMs(data && data.cache && data.cache.response_latency_ms);
  if (isAccountQuery && (cacheResponseLatency !== null || sectionLatency !== null)) {
    return {
      latency: cacheResponseLatency !== null ? cacheResponseLatency : sectionLatency,
      source: cacheResponseLatency !== null ? '本次接口响应耗时' : `${endpoint.title}查询耗时`,
      refreshLatency: sectionLatency,
      cached: !!(section && section.cached),
      force: !!(data && data.cache && data.cache.force),
      cacheAgeMs: toLatencyMs(section && section.cache_age_ms),
    };
  }
  const topLevelLatency = toLatencyMs(data && typeof data === 'object' ? data.latency_ms : undefined);
  if (topLevelLatency !== null) {
    return {
      latency: topLevelLatency,
      source: '服务端处理耗时',
      cached: false,
    };
  }
  return null;
}

function apiMarketTimingDetails(payload) {
  const timing = payload?.data?.timing || payload?.timing;
  if (!timing) return [];
  const qmt = timing.qmt || {};
  const details = [];
  const add = (label, value) => {
    if (toLatencyMs(value) !== null) details.push(`${label} ${formatLatencyMs(value)}`);
  };
  if (qmt.available) {
    add('QMT 排队', qmt.queue_ms);
    add('QMT 原生取数', qmt.native_ms);
    add('兼容格式转换', qmt.convert_ms);
    add('QMT 结果编码', qmt.encode_ms);
    add('其中 JSON 编码', qmt.json_encode_ms);
    if (qmt.fallback_used) details.push('旧行情接口已回退到扩展接口');
  } else {
    const reasons = {
      no_response: 'QMT 耗时未取得（未收到回包）',
      bridge_timing_unavailable: 'QMT 耗时未取得（桥接脚本未提供）',
      local_data_source: '本次使用本地数据源',
    };
    details.push(reasons[qmt.reason] || 'QMT 耗时未取得');
  }
  add('RPC 等待（含 QMT 处理）', timing.rpc?.wait_ms);
  add('客户端结果解码', timing.rpc?.decode_ms);
  add('客户端 JSON 解析（计入 RPC 等待）', timing.rpc?.json_decode_ms);
  add('Web 结果转换', timing.web?.result_convert_ms);
  add('Web JSON 编码', timing.web?.json_encode_ms);
  if (timing.attempts?.length > 1) details.push(`共 ${timing.attempts.length} 次尝试，阶段耗时为最后一次`);
  return details;
}

function renderApiResponseLatency(payload, endpoint, clientElapsedMs = null) {
  if ($('apiResultSummary')) $('apiResultSummary').innerHTML = payload
    ? (window.CfquantApiTester?.resultSummary(payload, clientElapsedMs) || '') : '';
  const panel = $('apiResponseLatency');
  const labelNode = $('apiResponseLatencyLabel');
  const valueNode = $('apiResponseLatencyValue');
  const metaNode = $('apiResponseLatencyMeta');
  if (!panel || !labelNode || !valueNode || !metaNode) return;
  const group = endpoint && (endpoint.group || '');
  const supportsLatency = endpoint && ['data', 'trade', 'cftrader'].includes(group) && endpoint.method !== 'WS';
  const metrics = supportsLatency ? apiResponseLatency(payload, endpoint) : null;
  const clientElapsed = toLatencyMs(clientElapsedMs);
  if (!supportsLatency || (!metrics && clientElapsed === null)) {
    panel.classList.add('hidden');
    labelNode.textContent = '接口耗时';
    valueNode.textContent = '--';
    metaNode.textContent = '';
    return;
  }
  panel.classList.remove('hidden');
  labelNode.textContent = group === 'data' ? '数据接口耗时' : '交易接口耗时';
  if (metrics) {
    const cacheHit = metrics.cached && !metrics.force;
    valueNode.textContent = formatLatencyMs(metrics.latency);
    const details = [metrics.source];
    if (metrics.force) {
      details.push('本次强制刷新');
    } else if (metrics.cached) {
      details.push('来自账户缓存');
    }
    if (cacheHit && metrics.refreshLatency !== null && Math.abs(metrics.refreshLatency - metrics.latency) > 0.01) {
      details.push(`后台刷新 ${formatLatencyMs(metrics.refreshLatency)}`);
    }
    if (cacheHit && metrics.cacheAgeMs !== null) {
      details.push(`缓存年龄 ${formatLatencyMs(metrics.cacheAgeMs)}`);
    }
    if (clientElapsed !== null) details.push(`页面往返 ${formatLatencyMs(clientElapsed)}`);
    if (payload?.data?.timing) details[0] = '服务端路由与 RPC 耗时';
    metaNode.textContent = details.concat(apiMarketTimingDetails(payload)).join(' · ');
  } else {
    valueNode.textContent = formatLatencyMs(clientElapsed);
    metaNode.textContent = ['页面往返耗时，服务端未返回 latency_ms', ...apiMarketTimingDetails(payload)].join(' · ');
  }
}

// Bound traversal before pretty-printing: minute history can contain millions
// of cells. A scrollable <pre> still lays out every line on the main thread.
function apiDebugPreview(payload) {
  let remaining = 24000;
  let nodes = 1500;
  let truncated = false;
  const omitted = () => { truncated = true; return '[已省略]'; };
  function visit(value, depth) {
    if (--nodes < 0 || remaining <= 0 || depth > 12) return omitted();
    if (value === null || typeof value !== 'object') {
      if (typeof value === 'string' && value.length > Math.min(4000, remaining)) {
        value = value.slice(0, Math.min(4000, remaining)) + '…[已省略]';
        truncated = true;
      }
      remaining -= (JSON.stringify(value) || '').length;
      return value;
    }
    const array = Array.isArray(value);
    const result = array ? [] : Object.create(null);
    let count = 0;
    remaining -= 4 + depth * 4;
    for (const key in value) {
      if (!Object.prototype.hasOwnProperty.call(value, key)) continue;
      if (count >= 100 || nodes <= 0 || remaining <= key.length * 6 + 32 + depth * 2) {
        truncated = true;
        break;
      }
      remaining -= (array ? 0 : JSON.stringify(key).length) + 4 + depth * 2;
      const child = visit(value[key], depth + 1);
      if (array) result.push(child);
      else result[key] = child;
      count += 1;
    }
    return result;
  }
  return { value: visit(payload, 0), truncated };
}

function apiDebugOutput(payload, request, startedAt, extra = {}) {
  const debug = {
    endpoint: request.endpointId || state.apiEndpointId,
    method: request.method,
    elapsed_ms: apiDebugElapsedMs(startedAt),
    ...extra,
  };
  const preview = apiDebugPreview(payload);
  if (preview.truncated) {
    debug.response_preview = '仅显示部分预览，完整响应未被修改。请点击“下载完整结果”查看全部数据，或缩小 count / 时间范围。';
  }
  if (typeof payload === 'string') {
    return `${preview.value}\n\n调试信息：${JSON.stringify(debug)}`;
  }
  const output = { debug, ...preview.value };
  output.debug = debug;
  return JSON.stringify(output, null, 2);
}

function isCurrentApiDebugRequest(seq, endpoint) {
  return seq === state.apiDebugRequestSeq && endpoint && state.apiEndpointId === endpoint.id;
}

async function sendApiDebugRequest(event) {
  event.preventDefault();
  if (state.apiDebugBusy) return;
  const request = currentApiRequest();
  const endpoint = apiEndpointById(state.apiEndpointId);
  const requestSeq = ++state.apiDebugRequestSeq;
  window.CfquantApiTester?.setResponse($('apiResponseBox'), null);
  renderApiResponseLatency(null, endpoint);
  if (request.method === 'DOC') {
    return;
  }
  if (request.method === 'WS') {
    if (request.endpointId === 'ws_quotes') {
      const subscribeId = String(($('apiForm').elements.subscribe_id || {}).value || state.quoteSubscribeId || '').trim();
      if (!subscribeId) {
        $('apiResponseBox').textContent = JSON.stringify({
          ok: false,
          error: '网页调试不允许空订阅 ID 接收全部行情。请先订阅行情获取 subscribe_id，再连接推送。',
        }, null, 2);
        return;
      }
      state.quoteSubscribeId = subscribeId;
      connectQuoteWebSocket(subscribeId);
      return;
    }
    connectApiWebSocket(request);
    return;
  }
  const validationError = apiTestValidation(endpoint, request);
  if (validationError) {
    $('apiResponseBox').textContent = JSON.stringify({ ok: false, error: validationError }, null, 2);
    return;
  }
  const startedAt = performance.now();
  const timeoutMs = apiDebugTimeoutMs(request);
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);
  setApiDebugBusy(true, request.method === 'WS' ? '连接中' : '请求中');
  if (isDownloadEndpoint(endpoint)) {
    request.body = request.body || {};
    request.body.job_id = request.body.job_id || newDownloadJobId(endpoint.id);
    beginDownloadProgress(request.body.job_id, request.body, endpoint);
    $('apiRequestPreview').textContent = JSON.stringify(request, null, 2);
    $('apiResponseBox').textContent = `请求中...\n已开始监听下载进度 job_id=${request.body.job_id}\n前端调试超时 ${Math.round(timeoutMs / 1000)} 秒`;
  } else if (isExportEndpoint(endpoint)) {
    request.body = request.body || {};
    request.body.job_id = request.body.job_id || newDownloadJobId(endpoint.id);
    beginExportProgress(request.body.job_id, request.body, endpoint);
    $('apiRequestPreview').textContent = JSON.stringify(request, null, 2);
    $('apiResponseBox').textContent = `导出中...\n任务 ID=${request.body.job_id}\n结果会写入 QMT 侧 result_path 指定目录。\n前端调试超时 ${Math.round(timeoutMs / 1000)} 秒`;
  } else {
    $('apiResponseBox').textContent = `请求中...\n前端调试超时 ${Math.round(timeoutMs / 1000)} 秒`;
  }
  try {
    if (['quote_latency', 'quote_subscribe_whole', 'quote_subscribe_single'].includes(endpoint.id)) {
      await stopQuoteLive();
    }
    const response = await fetch(request.url, {
      method: request.method,
      headers: {
        'Content-Type': 'application/json',
        ...apiDebugAuthHeaders(),
      },
      body: request.body ? JSON.stringify(request.body) : undefined,
      signal: controller.signal,
    });
    const text = await response.text();
    let payload;
    try {
      payload = JSON.parse(text);
    } catch (error) {
      payload = text;
    }
    if (!isCurrentApiDebugRequest(requestSeq, endpoint)) return;
    window.CfquantApiTester?.setResponse($('apiResponseBox'), text);
    const jsonTiming = response.headers.get('Server-Timing')?.match(/(?:^|,)\s*web_json;dur=([\d.]+)/);
    const timing = payload?.data?.timing || payload?.timing;
    if (jsonTiming && timing) {
      timing.web = { ...(timing.web || {}), json_encode_ms: Number(jsonTiming[1]) };
    }
    renderApiResponseLatency(payload, endpoint, apiDebugElapsedMs(startedAt));
    $('apiResponseBox').textContent = apiDebugOutput(payload, request, startedAt, { http_status: response.status });
    handleApiDebugPayload(payload, request);
    if (isDownloadEndpoint(endpoint)) {
      finishDownloadRequest(payload);
    } else if (isExportEndpoint(endpoint)) {
      finishExportProgress(payload, payload && payload.ok === false ? new Error(payload.error || '导出失败') : null);
    }
  } catch (error) {
    const aborted = error && error.name === 'AbortError';
    let message = aborted
      ? `前端调试超时 ${Math.round(timeoutMs / 1000)} 秒，后端或 QMT 可能仍在处理。请先检查绑定状态里的 SH/SZ 子桥是否在线，再缩小调试接口范围或调大 timeout。`
      : error.message;
    if (endpoint.sdkEntry) message = `${aborted ? '等待超时，服务端或 QMT 可能仍在处理。' : message} 交易请求结果待确认，请先核对委托与回调，避免重复提交。`;
    if (!isCurrentApiDebugRequest(requestSeq, endpoint)) return;
    renderApiResponseLatency(null, endpoint, apiDebugElapsedMs(startedAt));
    $('apiResponseBox').textContent = apiDebugOutput({ ok: false, error: message }, request, startedAt, { aborted });
    if (isDownloadEndpoint(endpoint)) {
      finishDownloadRequest(null, error);
    } else if (isExportEndpoint(endpoint)) {
      finishExportProgress(null, error);
    }
  } finally {
    window.clearTimeout(timeoutId);
    setApiDebugBusy(false);
  }
}

function handleApiDebugPayload(payload, request = null) {
  if (!payload || !payload.ok || !payload.data) return;
  const endpoint = apiEndpointById(state.apiEndpointId);
  if (['quote_latency', 'quote_subscribe_whole', 'quote_subscribe_single'].includes(endpoint.id)) {
    const subscribeId = payload.data.subscribe_id || '';
    if (subscribeId) {
      resetQuoteLive(subscribeId, { active: false });
      state.quoteLatencyMode = endpoint.id === 'quote_latency';
      state.quoteLatencyWindow = [];
      state.quoteSubscriptionRequest = request && ['quote_latency', 'quote_subscribe_whole'].includes(endpoint.id)
        ? { url: request.url, body: JSON.parse(JSON.stringify(request.body || {})), subscribeId: String(subscribeId) } : null;
      state.quoteSourceText = quoteSourceText(payload.data);
      renderQuoteLiveTable();
      const field = $('apiForm').elements.subscribe_id;
      if (field) field.value = subscribeId;
      $('apiResponseBox').textContent = `${JSON.stringify(payload, null, 2)}\n\n已获取订阅 ID。网页端不会自动连接全推行情，请点击“连接推送”后再查看实时行情。`;
    }
  }
  if (endpoint.id === 'quote_latest') {
    (payload.data.events || []).forEach((event) => handleQuoteEvent(event, { force: true }));
    scheduleQuoteRender(true);
  }
  if (endpoint.id === 'quote_unsubscribe') {
    stopQuoteLive({ unsubscribe: false });
  }
  if (isDownloadEndpoint(endpoint)) {
    const jobId = payload.data.job_id || state.downloadJobId || '';
    if (jobId) {
      state.downloadJobId = String(jobId);
      renderDownloadProgress();
      $('apiResponseBox').textContent = `${JSON.stringify(payload, null, 2)}\n\n已开始监听下载进度，job_id=${jobId}`;
    }
  }
}

function quoteSourceText(data) {
  return data?.bridge_id ? `${data.source_reused ? '复用共享行情源' : '行情源'}：${data.bridge_id}` : '';
}

function closeApiSocket() {
  if (!state.apiSocket) return;
  try {
    state.apiSocket.close();
  } catch (error) {
    // ignore stale sockets
  }
  state.apiSocket = null;
}

function stopQuoteLive(options = {}) {
  const subscribeId = String(state.quoteSubscribeId || '');
  const sharedOnly = !!state.quoteSubscriptionRequest;
  const unsubscribePath = state.quoteLatencyMode ? '/api/diagnostics/quotes/unsubscribe' : '/api/quotes/unsubscribe';
  const shouldUnsubscribe = !!subscribeId && options.unsubscribe !== false;
  state.quoteConnectGeneration += 1;
  state.quoteSubscriptionRequest = null;
  state.quoteSourceText = '';
  closeApiSocket();
  if (state.quoteRenderTimer) {
    clearTimeout(state.quoteRenderTimer);
    state.quoteRenderTimer = null;
  }
  state.quoteRows.clear();
  resetQuoteLatencyView();
  state.quoteLatencyMode = false;
  state.quoteSeq = 0;
  state.quoteEventCount = 0;
  state.quoteSocketLogCount = 0;
  state.quoteSocketMessageCount = 0;
  state.quoteSubscribeId = '';
  state.quoteLiveActive = false;
  state.quoteConnectionText = '未订阅';
  renderQuoteLiveTable();
  if (!shouldUnsubscribe) return;
  const body = {
    bridge_id: selectedBridge(),
    channel: 'normal',
    subscribe_id: subscribeId,
  };
  if (sharedOnly) body.shared_only = true;
  if (options.beacon && navigator.sendBeacon) {
    try {
      const authQuery = authQueryString();
      const url = apiUrl(`${unsubscribePath}${authQuery ? `?${authQuery}` : ''}`);
      const blob = new Blob([JSON.stringify(body)], { type: 'application/json' });
      navigator.sendBeacon(url, blob);
      return;
    } catch (error) {
      // fall through to fetch
    }
  }
  return fetch(apiUrl(unsubscribePath), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders(),
    },
    body: JSON.stringify(body),
    keepalive: !!options.beacon,
  }).catch((error) => log('行情订阅释放失败', { subscribe_id: subscribeId, error: error.message }));
}

async function connectQuoteWebSocket(subscribeId = '') {
  subscribeId = String(subscribeId || state.quoteSubscribeId || '').trim();
  if (!subscribeId) {
    $('apiResponseBox').textContent = JSON.stringify({
      ok: false,
      error: '请先订阅行情获取 subscribe_id，再连接网页实时推送。',
    }, null, 2);
    return;
  }
  if (state.quoteLiveActive) return;
  const generation = ++state.quoteConnectGeneration;
  const subscriptionRequest = state.quoteSubscriptionRequest?.subscribeId === subscribeId
    ? state.quoteSubscriptionRequest : null;
  state.quoteSubscriptionRequest = subscriptionRequest;
  const diagnostic = state.quoteLatencyMode;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 20000);
  closeApiSocket();
  state.quoteSubscribeId = subscribeId;
  state.quoteLiveActive = true;
  state.quoteSocketLogCount = 0;
  state.quoteSocketMessageCount = 0;
  state.quoteConnectionText = `连接中 #${subscribeId}`;
  renderQuoteLiveTable();
  try {
    if (subscriptionRequest) {
      // The server reclaims viewers without a socket after eight seconds.
      // Renew the lease (or recreate an expired one) on the explicit connect.
      const response = await fetch(subscriptionRequest.url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...apiDebugAuthHeaders() },
        body: JSON.stringify({ ...subscriptionRequest.body, resume_subscribe_id: subscribeId }),
        signal: controller.signal,
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok || !payload.data?.subscribe_id) {
        throw new Error(payload.error || '恢复行情订阅失败，请重新订阅');
      }
      subscribeId = String(payload.data.subscribe_id);
      if (generation !== state.quoteConnectGeneration) {
        // Stop/switch may happen while QMT is acknowledging this request.
        if (state.quoteSubscribeId !== subscribeId) {
          await fetch(apiUrl(diagnostic ? '/api/diagnostics/quotes/unsubscribe' : '/api/quotes/unsubscribe'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', ...apiDebugAuthHeaders() },
            body: JSON.stringify({ subscribe_id: subscribeId, shared_only: true }),
            signal: controller.signal,
          });
        }
        return;
      }
      if (subscribeId !== state.quoteSubscribeId) resetQuoteLive(subscribeId, { active: true });
      subscriptionRequest.subscribeId = subscribeId;
      state.quoteSourceText = quoteSourceText(payload.data);
      const field = $('apiForm').elements.subscribe_id;
      if (field) field.value = subscribeId;
    }
    const params = new URLSearchParams({ subscribe_id: subscribeId });
    connectApiWebSocket({
      method: 'WS', endpointId: 'ws_quotes', quoteStream: true,
      url: apiWsUrl(`${diagnostic ? '/ws/diagnostics/quotes' : '/ws/quotes'}?${params}`),
    });
  } catch (error) {
    if (generation !== state.quoteConnectGeneration) return;
    state.quoteLiveActive = false;
    state.quoteConnectionText = '连接失败';
    $('apiResponseBox').textContent = controller.signal.aborted
      ? '恢复行情订阅超时，请重试连接推送。' : error.message;
    renderQuoteLiveTable();
  } finally {
    window.clearTimeout(timer);
  }
}

function connectApiWebSocket(request) {
  if (state.apiSocket) {
    try {
      state.apiSocket.close();
    } catch (error) {
      // ignore stale sockets
    }
  }
  $('apiResponseBox').textContent = `连接中...\n${request.url}`;
  const socket = new WebSocket(request.url);
  state.apiSocket = socket;
  const append = (message, options = {}) => {
    const box = $('apiResponseBox');
    if (!options.force && request.quoteStream) {
      if (state.quoteSocketLogCount >= QUOTE_RESPONSE_LOG_LIMIT) return;
      state.quoteSocketLogCount += 1;
    }
    box.textContent = `${box.textContent}\n${message}`;
    if (box.textContent.length > 20000) {
      box.textContent = box.textContent.slice(-20000);
    }
    box.scrollTop = box.scrollHeight;
  };
  socket.onopen = () => {
    if (state.apiSocket !== socket) return;
    state.quoteConnectionText = state.quoteLiveActive ? '已连接' : '未订阅';
    renderQuoteLiveTable();
    append('WebSocket 已连接');
  };
  socket.onmessage = (event) => {
    if (state.apiSocket !== socket) return;
    try {
      const payload = JSON.parse(event.data);
      if (payload.type === 'quote' && payload.event && state.quoteLiveActive) {
        state.quoteSocketMessageCount += 1;
        handleQuoteEvent(payload.event);
        if (request.quoteStream && state.quoteSocketMessageCount % 200 === 0) {
          append(`已接收 ${state.quoteSocketMessageCount} 条行情推送，实时表格按 ${QUOTE_RENDER_INTERVAL_MS}ms 限频刷新。`);
        }
        if (request.quoteStream) return;
      }
      append(JSON.stringify(payload, null, 2));
    } catch (error) {
      append(event.data);
    }
  };
  socket.onerror = () => {
    if (state.apiSocket !== socket) return;
    state.quoteConnectionText = '连接错误';
    if (request.quoteStream) state.quoteLiveActive = false;
    renderQuoteLiveTable();
    append('WebSocket 连接错误');
  };
  socket.onclose = () => {
    if (state.apiSocket !== socket) return;
    if (request.quoteStream) state.quoteLiveActive = false;
    state.quoteConnectionText = request.quoteStream && state.quoteSubscribeId ? '已断开' : '未订阅';
    state.apiSocket = null;
    renderQuoteLiveTable();
    append('WebSocket 已关闭');
  };
}

function handleQuoteEvent(event, options = {}) {
  if (!state.quoteLiveActive && !options.force) return;
  if (state.quoteSubscribeId && String(event.subscribe_id || '') !== String(state.quoteSubscribeId)) return;
  if (event.latency && event.seq && Number(event.seq) <= state.quoteSeq) return;
  if (event.latency && state.quoteLatencyPaused) {
    if (!state.quoteLatencyPending || Number(event.seq || 0) >= Number(state.quoteLatencyPending.seq || 0)) {
      state.quoteLatencyPending = event;
    }
    return;
  }
  const panel = $('quoteLivePanel');
  if (panel) panel.classList.remove('hidden');
  state.quoteEventCount += 1;
  state.quoteSeq = Math.max(state.quoteSeq, Number(event.seq || state.quoteSeq || 0));
  if (event.latency) {
    state.quoteLatencyBatch = event;
    // Keep only small timing records in the rolling window, not 120 full-market batches.
    state.quoteLatencyWindow.push({ internal_latency_ms: event.latency.internal_latency_ms });
    if (state.quoteLatencyWindow.length > 120) state.quoteLatencyWindow.shift();
    state.quoteRows.clear();
    const samples = new Map((event.latency.samples || []).map(sample => [sample.code, sample]));
    Object.entries(event.data || {}).forEach(([code, value]) => {
      if (value && typeof value === 'object' && !Array.isArray(value)) {
        upsertQuoteRow(code, value, event, samples.get(code));
      }
    });
    scheduleQuoteRender(!!options.force);
    return;
  }
  const data = event.data || {};
  if (data && typeof data === 'object' && !Array.isArray(data)) {
    Object.entries(data).slice(0, QUOTE_EVENT_PROCESS_LIMIT).forEach(([code, value]) => {
      if (value && typeof value === 'object' && !Array.isArray(value)) {
        upsertQuoteRow(code, value, event);
      }
    });
    if (!Object.keys(data).length) {
      upsertQuoteRow(event.subscribe_id || '--', data, event);
    }
  } else {
    upsertQuoteRow(event.subscribe_id || '--', { value: data }, event);
  }
  scheduleQuoteRender(!!options.force);
}

function upsertQuoteRow(code, quote, event, latency = null) {
  const normalized = {
    code,
    updatedAt: Date.now(),
    price: quote.lastPrice ?? quote.last_price ?? quote.price ?? quote.close ?? quote.now ?? quote.value ?? '',
    pct: quote.ratio ?? quote.pct_chg ?? quote.changeRatio ?? quote.change_ratio ?? quote['涨跌幅'] ?? '',
    volume: quote.volume ?? quote.vol ?? quote['成交量'] ?? '',
    time: event.latency ? ''
      : formatQuoteTime(quote.time ?? quote.timetag ?? quote.datetime ?? quote.updateTime ?? quote.update_time, event),
    quoteAt: latency?.quote_at_ms,
    raw: quote,
    quoteLatency: latency?.quote_latency_ms,
    qmtQuoteLatency: latency?.qmt_quote_latency_ms,
    internalLatency: event.latency?.internal_latency_ms,
    qmtPrepare: event.latency?.qmt_prepare_ms,
    quoteTimeRaw: latency?.quote_time_raw,
    qmtCallbackAt: event.latency?.qmt_callback_at_ms,
    qmtPushAt: event.latency?.qmt_push_at_ms,
    receivedAt: event.latency?.received_at_ms,
  };
  state.quoteRows.set(String(code), normalized);
  if (!event.latency) trimQuoteRows();
}

function resetQuoteLatencyView() {
  state.quoteLatencyWindow = [];
  state.quoteLatencyBatch = null;
  state.quoteLatencyPending = null;
  state.quoteLatencyPaused = false;
  state.quoteLatencyPage = 1;
  state.quoteLatencyFilter = '';
  const filter = $('quoteLatencyFilter');
  if (filter) filter.value = '';
}

function filteredQuoteLatencyRows() {
  const filter = state.quoteLatencyFilter.trim().toUpperCase();
  const rows = Array.from(state.quoteRows.values()).filter(row => !filter || row.code.toUpperCase().includes(filter));
  const key = state.quoteLatencySort;
  return rows.sort((a, b) => {
    if (key !== 'code') {
      const av = a[key], bv = b[key];
      const aValid = typeof av === 'number' && Number.isFinite(av);
      const bValid = typeof bv === 'number' && Number.isFinite(bv);
      if (aValid !== bValid) return aValid ? -1 : 1;
      if (aValid && av !== bv) return bv - av;
    }
    return a.code < b.code ? -1 : a.code > b.code ? 1 : 0;
  });
}

function exportQuoteLatency(format) {
  const batch = state.quoteLatencyBatch;
  if (!batch) return;
  let content;
  if (format === 'csv') {
    const report = batch.latency;
    const fields = ['code', 'last_price', 'volume', 'quote_at_ms', 'qmt_callback_at_ms', 'qmt_push_at_ms',
      'received_at_ms', 'qmt_quote_latency_ms', 'quote_latency_ms', 'internal_latency_ms', 'qmt_prepare_ms', 'qmt_encode_ms', 'quote_json'];
    const cell = value => `"${String(value ?? '').replace(/"/g, '""')}"`;
    const rows = filteredQuoteLatencyRows().map(row => [row.code, row.price, row.volume, row.quoteAt, row.qmtCallbackAt,
      row.qmtPushAt, row.receivedAt, row.qmtQuoteLatency, row.quoteLatency, row.internalLatency, row.qmtPrepare,
      report.qmt_encode_ms, JSON.stringify(row.raw)].map(cell).join(','));
    content = '\ufeff' + [fields.join(','), ...rows].join('\r\n');
  } else {
    content = JSON.stringify(batch);
  }
  const url = URL.createObjectURL(new Blob([content], { type: format === 'csv' ? 'text/csv;charset=utf-8' : 'application/json;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = `cfquant-quotes-${batch.subscribe_id}-${batch.seq}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function trimQuoteRows(maxRows = 80) {
  if (state.quoteRows.size <= maxRows) return;
  const keep = Array.from(state.quoteRows.entries())
    .sort((a, b) => (b[1].updatedAt || 0) - (a[1].updatedAt || 0))
    .slice(0, maxRows);
  state.quoteRows = new Map(keep);
}

function renderQuoteLiveTable() {
  const body = $('quoteLiveBody');
  const status = $('quoteLiveStatus');
  if (!body) return;
  const diagnostic = state.quoteLatencyMode || state.apiEndpointId === 'quote_latency';
  document.querySelectorAll('[data-quote-latency]').forEach(node => node.classList.toggle('hidden', !diagnostic));
  const summary = $('quoteLatencySummary');
  if (summary && diagnostic) {
    const reports = state.quoteLatencyWindow;
    const internal = reports.map(report => report.internal_latency_ms);
    const last = state.quoteLatencyBatch?.latency;
    summary.textContent = last
      ? `本批全部 ${last.code_count} 只 · 行情到 QMT ${quoteLatencySummary(last.summary?.qmt_quote_latency)} · 行情到程序 ${quoteLatencySummary(last.summary?.quote_latency)} · cfquant 内部 ${latencyCell(last.internal_latency_ms)}（最近 ${reports.length} 批：${quoteLatencyStats(internal)}） · QMT 准备 ${latencyCell(last.qmt_prepare_ms)} · QMT 编码 ${latencyCell(last.qmt_encode_ms)}${last.qmt_encoding === 'compatible_json' ? '（兼容模式）' : ''} · 外部统计 ${latencyCell(last.analysis_ms)} · 接收于 ${last.received_at_ms ? new Date(last.received_at_ms).toLocaleString() : '--'}`
      : '等待全推数据；无行情变化时不会产生新测量。';
  }
  const allRows = diagnostic ? filteredQuoteLatencyRows() : Array.from(state.quoteRows.values())
    .sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
  const pages = Math.max(1, Math.ceil(allRows.length / state.quoteLatencyPageSize));
  state.quoteLatencyPage = Math.max(1, Math.min(pages, state.quoteLatencyPage));
  const offset = diagnostic ? (state.quoteLatencyPage - 1) * state.quoteLatencyPageSize : 0;
  const rows = allRows.slice(offset, offset + (diagnostic ? state.quoteLatencyPageSize : 80));
  if (diagnostic) {
    $('quoteLatencyPageInfo').textContent = `第 ${state.quoteLatencyPage} / ${pages} 页 · 匹配 ${allRows.length} / 本批 ${state.quoteRows.size} 只`;
    $('quoteLatencyPrev').disabled = state.quoteLatencyPage <= 1;
    $('quoteLatencyNext').disabled = state.quoteLatencyPage >= pages;
    $('quoteLatencyPause').textContent = state.quoteLatencyPaused ? '恢复刷新' : '暂停刷新';
    $('quoteLatencyPause').disabled = !state.quoteLatencyBatch;
    $('quoteLatencyExportJson').disabled = !state.quoteLatencyBatch;
    $('quoteLatencyExportCsv').disabled = !state.quoteLatencyBatch;
  }
  body.innerHTML = rows.map((row) => `<tr>
    <td>${esc(row.code)}</td>
    <td class="num">${plain(row.price)}</td>
    <td class="num ${signedClass(row.pct)}">${plain(row.pct)}</td>
    <td class="num">${plain(row.volume)}</td>
    <td>${plain(diagnostic ? (row.quoteAt != null ? formatQuoteTime(row.quoteAt, state.quoteLatencyBatch) : '--') : row.time)}</td>
    ${diagnostic ? `<td class="num" title="原始行情时间：${esc(row.quoteTimeRaw ?? '缺失或无法解析')}；QMT 回调入口：${esc(row.qmtCallbackAt ?? '--')}（Unix 毫秒）">${latencyCell(row.qmtQuoteLatency)}</td><td class="num" title="原始行情时间：${esc(row.quoteTimeRaw ?? '缺失或无法解析')}">${latencyCell(row.quoteLatency)}</td><td class="num" title="QMT 发送前：${esc(row.qmtPushAt ?? '--')}；程序接收：${esc(row.receivedAt ?? '--')}（Unix 毫秒）">${latencyCell(row.internalLatency)}</td><td class="num">${latencyCell(row.qmtPrepare)}</td>` : ''}
  </tr>`).join('') || `<tr><td colspan="${diagnostic ? 9 : 5}">${diagnostic && state.quoteLatencyBatch ? '没有匹配的证券代码' : '等待行情推送'}</td></tr>`;
  if (status) {
    const subText = state.quoteSubscribeId ? ` #${state.quoteSubscribeId}` : '';
    status.textContent = `${state.quoteConnectionText}${state.quoteConnectionText.includes('#') ? '' : subText} · ${diagnostic ? '已展示 ' : ''}${state.quoteEventCount || 0} 批推送 · ${rows.length} 条${diagnostic ? ` / 本批 ${state.quoteRows.size} 只${state.quoteLatencyPaused ? ' · 已暂停刷新' : ''}` : ''} / seq ${state.quoteSeq || 0}`;
    if (state.quoteSourceText) status.textContent += ` · ${state.quoteSourceText}`;
  }
  const connectBtn = $('quoteConnectBtn');
  const stopBtn = $('quoteStopBtn');
  if (connectBtn) connectBtn.disabled = !state.quoteSubscribeId || state.quoteLiveActive;
  if (stopBtn) stopBtn.disabled = !state.quoteSubscribeId && !state.quoteLiveActive;
}

function latencyCell(value) {
  return typeof value === 'number' && Number.isFinite(value) ? `${value.toFixed(3)} ms` : '--';
}

function quoteLatencySummary(stats) {
  if (!stats?.count) return '--（无有效时间）';
  return `均值 ${latencyCell(stats.avg_ms)} / P95 ${latencyCell(stats.p95_ms)} / 最小 ${latencyCell(stats.min_ms)} / 最大 ${latencyCell(stats.max_ms)}（${stats.count} 只有效）`;
}

function quoteLatencyStats(values) {
  const sorted = values.filter(value => typeof value === 'number' && Number.isFinite(value)).sort((a, b) => a - b);
  if (!sorted.length) return '--';
  const avg = sorted.reduce((sum, value) => sum + value, 0) / sorted.length;
  return `均值 ${latencyCell(avg)} / P95 ${latencyCell(sorted[Math.ceil(sorted.length * 0.95) - 1])} / 最小 ${latencyCell(sorted[0])} / 最大 ${latencyCell(sorted[sorted.length - 1])}`;
}

function scheduleQuoteRender(force = false) {
  if (force) {
    if (state.quoteRenderTimer) {
      clearTimeout(state.quoteRenderTimer);
      state.quoteRenderTimer = null;
    }
    renderQuoteLiveTable();
    return;
  }
  if (state.quoteRenderTimer) return;
  state.quoteRenderTimer = setTimeout(() => {
    state.quoteRenderTimer = null;
    renderQuoteLiveTable();
  }, QUOTE_RENDER_INTERVAL_MS);
}

let viewNavigation = 0;
function setView(view, monitorAuthorized = false) {
  if (view !== 'settings') clearAccessKeySecret();
  // The API test workbench replaced the old documentation shortcut. Redirect
  // persisted links and bookmarks so existing sessions land on the new entry.
  if (view === 'docs') view = 'api';
  if (!document.querySelector(`.nav-item[data-view="${view}"]`)) {
    view = 'overview';
  }
  const navigation = ++viewNavigation;
  if (view === 'monitor' && !monitorAuthorized) {
    window.CfquantMonitor.enter(() => {
      if (navigation === viewNavigation) setView('monitor', true);
    });
    return;
  }
  if (view !== 'monitor') window.CfquantMonitor?.cancelEntry();
  const leavingApi = state.currentView === 'api' && view !== 'api';
  if (leavingApi) {
    stopQuoteLive();
  }
  state.currentView = view;
  syncActivityLogContext();
  if (state.appStarted) refreshVisibleAccountCache();
  refreshVisibleOrderCache();
  localStorage.setItem('cfquant.view', view);
  document.body.dataset.view = view;
  const titleMap = {
    overview: '首页',
    trade: '交易下单',
    orders: '委托查询',
    status: '运行状态',
    monitor: '交易监控',
    bindings: '账号绑定',
    callbacks: '回调事件',
    api: '接口测试',
    tests: '测试示例',
    settings: '系统设置',
    tutorial: '使用教程',
  };
  $('viewTitle').textContent = titleMap[view] || view;
  document.querySelectorAll('.nav-item').forEach((node) => {
    const active = node.dataset.view === view;
    node.classList.toggle('active', active);
    if (active) node.setAttribute('aria-current', 'page');
    else node.removeAttribute('aria-current');
  });
  document.querySelectorAll('.nav-section').forEach((section) => {
    section.classList.toggle('current', !!section.querySelector('.nav-item.active'));
  });
  const activeNavigation = document.querySelector('.sidebar .nav-item.active');
  $('viewCategory').textContent = activeNavigation?.dataset.navCategory || activeNavigation?.closest('.nav-section')?.querySelector('.nav-section-title')?.textContent || '工作台';
  window.CfquantNavigation?.revealActive();
  document.querySelectorAll('.view-panel').forEach((node) => {
    node.classList.toggle('hidden', !node.classList.contains(`view-${view}`));
  });
  syncHomeToolbar();
  if (view === 'settings') {
    setSettingsTab(state.settingsTab || localStorage.getItem(SETTINGS_TAB_KEY) || 'tcp-listener', false);
  }
  if (state.appStarted && view === 'status') {
    refreshStatus().catch((error) => log('状态刷新失败', { error: error.message }));
  }
  if (state.appStarted && view === 'bindings') {
    renderCachedBindingStatuses();
    refreshVisibleBindings();
  }
  if (state.appStarted && view === 'callbacks') {
    connectOrderCallbackSocket();
    refreshCallbacks().catch((error) => log('回调刷新失败', { error: error.message }));
  }
  if (view === 'tests') {
    renderTestsView();
  }
  if (view === 'tutorial') {
    renderActiveTutorialMermaid();
  }
}

function syncHomeToolbar() {
  const home = state.currentView === 'overview';
  const toolbar = document.querySelector('.toolbar');
  const toolbarHidden = ['bindings', 'tests', 'docs', 'monitor'].includes(state.currentView);
  if (toolbar) toolbar.style.display = toolbarHidden ? 'none' : '';
  const bridgeField = $('bridgeField');
  if (bridgeField) bridgeField.style.display = 'none';
  [
    'queryChannelField',
    'tradeChannelField',
    'refreshBtn',
    'autoRefreshField',
  ].forEach((id) => {
    const node = $(id);
    if (node) node.style.display = home ? 'none' : '';
  });
}

function setDataTab(name, shouldRefresh = true) {
  if (!document.querySelector(`.data-tab[data-tab="${name}"]`)) {
    name = 'positions';
  }
  localStorage.setItem('cfquant.trade_tab', name);
  document.querySelectorAll('.data-tab').forEach((item) => {
    item.classList.toggle('active', item.dataset.tab === name);
  });
  document.querySelectorAll('.tab-pane').forEach((pane) => {
    pane.classList.toggle('active', pane.dataset.pane === name);
  });
  if (shouldRefresh && name === 'trades') {
    refreshAccount('trades').catch((error) => logRequestError('成交刷新失败', error));
  }
  if (shouldRefresh && name === 'orders') {
    refreshAccount('orders').catch((error) => logRequestError('委托刷新失败', error));
  }
}

function normalizeAccountType(value = 'STOCK') {
  const text = String(value || 'STOCK').trim().toUpperCase();
  if (['1', 'FUTURE', 'FUTURE_ACCOUNT'].includes(text)) return 'FUTURE';
  if (['3', 'CREDIT', 'CREDIT_ACCOUNT', 'MARGIN', 'MARGIN_TRADING'].includes(text)) return 'CREDIT';
  if (['5', 'FUTURE_OPTION', 'FUTURE_OPTION_ACCOUNT', 'FUTUREOPTION'].includes(text)) return 'FUTURE_OPTION';
  if (['7', 'HGT', 'HUGANGTONG', 'HUGANGTONG_ACCOUNT'].includes(text)) return 'HUGANGTONG';
  if (['11', 'SGT', 'SHENGANGTONG', 'SHENGANGTONG_ACCOUNT'].includes(text)) return 'SHENGANGTONG';
  if (['6', 'STOCK_OPTION', 'STOCK_OPTION_ACCOUNT', 'STOCKOPTION', 'OPTION'].includes(text)) return 'STOCK_OPTION';
  return 'STOCK';
}

function accountTypeLabel(value = 'STOCK') {
  const accountType = normalizeAccountType(value);
  return ACCOUNT_TYPE_LABELS[accountType] || accountType;
}

function creditOrderActionMeta(value = '', side = 'buy') {
  let action = String(value || '').trim().toLowerCase();
  if (!action) action = String(side || '').trim().toLowerCase() === 'sell' ? 'credit_sell' : 'credit_buy';
  if (!action.startsWith('credit_')) action = `credit_${action}`;
  return CREDIT_ORDER_ACTION_MAP.get(action) || CREDIT_ORDER_ACTION_MAP.get('credit_buy');
}

function fillCreditOrderSelect(select) {
  if (!select || select.dataset.loaded === '1') return;
  select.innerHTML = CREDIT_ORDER_ACTIONS
    .map((item) => `<option value="${esc(item.value)}">${esc(item.label)}</option>`)
    .join('');
  select.dataset.loaded = '1';
}

function isDerivativeAccountType(value = 'STOCK') {
  return DERIVATIVE_ACCOUNT_TYPES.has(normalizeAccountType(value));
}

function derivativeActionsForAccountType(value = 'FUTURE') {
  return DERIVATIVE_ORDER_ACTIONS_BY_ACCOUNT_TYPE[normalizeAccountType(value)] || [];
}

function derivativeDefaultOrderAction(accountType = 'FUTURE', side = 'buy') {
  accountType = normalizeAccountType(accountType);
  const actions = derivativeActionsForAccountType(accountType);
  const wantedSide = String(side || '').trim().toLowerCase();
  return (actions.find((item) => item.side === wantedSide) || actions[0] || {}).value || '';
}

function derivativeOrderActionMeta(accountType = 'FUTURE', value = '', side = 'buy') {
  accountType = normalizeAccountType(accountType);
  const actions = derivativeActionsForAccountType(accountType);
  const map = DERIVATIVE_ORDER_ACTION_MAPS[accountType] || new Map();
  let action = String(value || '').trim().toLowerCase();
  if (!action) action = derivativeDefaultOrderAction(accountType, side);
  return map.get(action) || actions[0] || { value: '', label: '', side: '' };
}

function fillDerivativeOrderSelect(select, accountType = 'FUTURE') {
  if (!select) return;
  accountType = normalizeAccountType(accountType);
  if (select.dataset.loaded === '1' && select.dataset.accountType === accountType) return;
  select.innerHTML = derivativeActionsForAccountType(accountType)
    .map((item) => {
      const orderType = item.qmt_order_type !== undefined
        ? `${item.order_type}->${item.qmt_order_type}`
        : String(item.order_type);
      return `<option value="${esc(item.value)}">${esc(item.label)} (${esc(orderType)})</option>`;
    })
    .join('');
  select.dataset.loaded = '1';
  select.dataset.accountType = accountType;
}

function setTradeTabSide(side) {
  const value = String(side || 'buy').trim().toLowerCase() === 'sell' ? 'sell' : 'buy';
  document.querySelectorAll('.trade-tab').forEach((tab) => {
    tab.classList.toggle('active', tab.dataset.side === value);
  });
}

function syncCreditOrderControls() {
  const accountType = normalizeAccountType(state.accountType || 'STOCK');
  const credit = accountType === 'CREDIT';
  const derivative = isDerivativeAccountType(accountType);
  const orderForm = $('orderForm');
  const orderField = $('creditOrderActionField');
  const derivativeField = $('derivativeOrderActionField');
  const batchForm = $('batchOrderForm');
  const batchField = $('batchCreditOrderActionField');
  const batchDerivativeField = $('batchDerivativeOrderActionField');
  const orderFieldWasHidden = orderField && orderField.classList.contains('hidden');
  const derivativeFieldWasHidden = derivativeField && derivativeField.classList.contains('hidden');

  if (orderForm && orderForm.credit_action) {
    fillCreditOrderSelect(orderForm.credit_action);
    if (!orderForm.credit_action.value || (credit && orderFieldWasHidden)) {
      orderForm.credit_action.value = orderForm.side.value === 'sell' ? 'credit_sell' : 'credit_buy';
    }
    if (credit) {
      const action = creditOrderActionMeta(orderForm.credit_action.value, orderForm.side.value);
      orderForm.side.value = action.side;
      setTradeTabSide(action.side);
    }
  }
  if (orderField) orderField.classList.toggle('hidden', !credit);

  if (orderForm && orderForm.order_action) {
    const previousType = orderForm.order_action.dataset.accountType || '';
    fillDerivativeOrderSelect(orderForm.order_action, accountType);
    if (!orderForm.order_action.value || previousType !== accountType || (derivative && derivativeFieldWasHidden)) {
      orderForm.order_action.value = derivativeDefaultOrderAction(accountType, orderForm.side.value);
    }
    if (derivative) {
      const action = derivativeOrderActionMeta(accountType, orderForm.order_action.value, orderForm.side.value);
      if (action.side) {
        orderForm.side.value = action.side;
        setTradeTabSide(action.side);
      }
    }
  }
  if (derivativeField) derivativeField.classList.toggle('hidden', !derivative);

  if (batchForm && batchForm.credit_action) {
    fillCreditOrderSelect(batchForm.credit_action);
    if (!batchForm.credit_action.value) batchForm.credit_action.value = 'credit_buy';
  }
  if (batchField) batchField.classList.toggle('hidden', !credit);

  if (batchForm && batchForm.order_action) {
    const previousType = batchForm.order_action.dataset.accountType || '';
    fillDerivativeOrderSelect(batchForm.order_action, accountType);
    if (!batchForm.order_action.value || previousType !== accountType) {
      batchForm.order_action.value = derivativeDefaultOrderAction(accountType, orderForm ? orderForm.side.value : 'buy');
    }
  }
  if (batchDerivativeField) batchDerivativeField.classList.toggle('hidden', !derivative);

  if (orderForm) {
    const expected = buildOrderConfirmation(orderForm);
    if ($('orderHint')) $('orderHint').textContent = expected;
    if (orderForm.confirm_text && (!orderForm.confirm_text.value || orderForm.confirm_text.value === state.lastOrderConfirm)) {
      orderForm.confirm_text.value = expected;
    }
    state.lastOrderConfirm = expected;
  }
  if (batchForm) updateBatchOrderHint();
}

function makeAccountKey(accountId, accountType = 'STOCK', bridgeId = 'default') {
  const id = String(accountId || '').trim();
  if (!id) return '';
  return `${String(bridgeId || 'default').trim()}:${normalizeAccountType(accountType)}:${id}`;
}

function accountConfigKey(rawKey, config = {}) {
  return String((config && config.account_key) || rawKey || '').trim()
    || makeAccountKey(config.account_id, config.account_type, config.bridge_id || state.defaultBridgeId || 'default');
}

function configBool(value, defaultValue = false) {
  if (typeof value === 'boolean') return value;
  if (value === null || value === undefined) return !!defaultValue;
  const text = String(value).trim().toLowerCase();
  if (!text) return !!defaultValue;
  if (['1', 'true', 'yes', 'y', 'on', 'enable', 'enabled', 'open'].includes(text)) return true;
  if (['0', 'false', 'no', 'n', 'off', 'disable', 'disabled', 'closed', 'close'].includes(text)) return false;
  return !!defaultValue;
}

function accountConfigEnabled(config = {}) {
  if (!config || typeof config !== 'object') return true;
  return configBool(config.enabled, true);
}

function accountPairDisplayName(accountKey, accountId = '', accountType = 'STOCK', bridgeId = '') {
  accountKey = String(accountKey || '').trim();
  accountId = String(accountId || '').trim();
  accountType = normalizeAccountType(accountType || 'STOCK');
  bridgeId = String(bridgeId || state.defaultBridgeId || 'default').trim();
  const pairs = state.accountPairs || {};
  const directKeys = [accountKey, makeAccountKey(accountId, accountType, bridgeId), accountId].filter(Boolean);
  for (const key of directKeys) {
    const pair = pairs[key];
    if (pair && typeof pair === 'object') {
      const name = String(pair.display_name || pair.account_name || '').trim();
      if (name) return name;
    }
  }
  for (const [rawKey, pair] of Object.entries(pairs)) {
    if (!pair || typeof pair !== 'object') continue;
    const pairAccountType = normalizeAccountType(pair.account_type || 'STOCK');
    const pairBridgeId = String(pair.bridge_id || state.defaultBridgeId || 'default').trim();
    const pairAccountId = String(pair.account_id || rawKey || '').trim();
    const pairKey = accountConfigKey(rawKey, pair);
    const sameKey = accountKey && pairKey === accountKey;
    const sameAccount = accountId && pairAccountId === accountId && pairAccountType === accountType && (!bridgeId || pairBridgeId === bridgeId);
    if (sameKey || sameAccount) {
      const name = String(pair.display_name || pair.account_name || '').trim();
      if (name) return name;
    }
  }
  return '';
}

function looksLikeQmtAccountUnitKey(value) {
  const text = String(value || '').trim();
  return !!(text && text.includes('____') && (text.match(/____/g) || []).length >= 4);
}

function marketPositionAccountPayload(value) {
  const text = String(value || '').trim();
  const key = looksLikeQmtAccountUnitKey(text) ? text : '';
  return {
    position_account_key: key,
    query_account_key: key,
    account_unit_key: key,
    position_account_id: text,
    query_account_id: text,
  };
}

function marketPositionAccountValue(route = {}) {
  return String(
    route.position_account_key
    || route.query_account_key
    || route.account_unit_key
    || route.qmt_account_key
    || route.market_account_key
    || route.position_account_id
    || route.query_account_id
    || ''
  ).trim();
}

function normalizeMarketRoutes(config = {}) {
  const raw = config && typeof config === 'object'
    ? (config.market_bridges || config.market_routes || {})
    : {};
  const routes = {};
  ['SH', 'SZ'].forEach((market) => {
    const row = (raw && (raw[market] || raw[market.toLowerCase()])) || {};
    if (row && typeof row === 'object') {
      const positionAccountKey = String(
        row.position_account_key
        || row.query_account_key
        || row.account_unit_key
        || row.qmt_account_key
        || row.market_account_key
        || row.market_position_account_key
        || row.market_query_account_key
        || row.sub_account_key
        || row.child_account_key
        || ''
      ).trim();
      const positionAccountId = String(
        row.position_account_id
        || row.query_account_id
        || row.account_query_id
        || row.market_query_account_id
        || row.shareholder_account_id
        || row.stock_holder_account_id
        || row.stockholder_account_id
        || row.secu_account
        || ''
      ).trim();
      const accountKey = positionAccountKey || (looksLikeQmtAccountUnitKey(positionAccountId) ? positionAccountId : '');
      routes[market] = {
        market,
        bridge_id: String(row.bridge_id || row.id || '').trim(),
        qmt_dir: String(row.qmt_dir || row.python_dir || config.qmt_dir || config.qmtDir || '').trim(),
        position_account_key: accountKey,
        query_account_key: accountKey,
        account_unit_key: accountKey,
        position_account_id: positionAccountId,
        query_account_id: positionAccountId,
        enabled: configBool(row.enabled, true),
      };
    } else {
      routes[market] = {
        market,
        bridge_id: '',
        qmt_dir: String(config.qmt_dir || config.qmtDir || '').trim(),
        position_account_key: '',
        query_account_key: '',
        account_unit_key: '',
        position_account_id: '',
        query_account_id: '',
        enabled: true,
      };
    }
  });
  return routes;
}

function isMarketRoutingEnabled(config = {}) {
  if (!config || typeof config !== 'object') return false;
  if (Object.prototype.hasOwnProperty.call(config, 'market_routing_enabled')) {
    return configBool(config.market_routing_enabled, false);
  }
  // Legacy rows can omit the switch. Only explicit market routes imply it;
  // the shared main directory is not evidence of independent centers.
  const routes = config.market_bridges || config.market_routes || {};
  return ['SH', 'SZ'].some(market => {
    const route = routes[market] || routes[market.toLowerCase()];
    return route && typeof route === 'object' && (route.bridge_id || route.id || route.qmt_dir || route.python_dir);
  });
}

function marketRouteSummary(config = {}) {
  if (!isMarketRoutingEnabled(config)) return '';
  const routes = normalizeMarketRoutes(config);
  return ['SH', 'SZ'].map((market) => {
    const route = routes[market] || {};
    const queryAccount = route.position_account_key
      ? ` / 查询Key: ${route.position_account_key}`
      : (route.position_account_id ? ` / 查询账号: ${route.position_account_id}` : '');
    return `${market}: ${route.bridge_id || '自动'}${route.qmt_dir ? ` / ${route.qmt_dir}` : ''}${queryAccount}`;
  }).join(' | ');
}

function mergeSavedAccountDisplayName({ accountKey, accountId, accountType = 'STOCK', bridgeId = '', displayName = '', account = null, qmtDir = '', qmtTradeDir = '', mode = 'ctypes', dataProvider = false, enabled = true, marketRoutingEnabled = false, marketBridges = null }) {
  accountId = String(accountId || (account && account.account_id) || '').trim();
  accountType = normalizeAccountType(accountType || (account && account.account_type) || 'STOCK');
  bridgeId = String(bridgeId || (account && account.bridge_id) || state.defaultBridgeId || 'default').trim();
  accountKey = String(accountKey || (account && account.account_key) || makeAccountKey(accountId, accountType, bridgeId)).trim();
  displayName = String(displayName == null ? ((account && (account.display_name || account.account_name)) || '') : displayName).trim();
  if (!accountId || !accountKey) return;

  const currentConfigs = state.accountConfigs || {};
  const currentConfig = currentConfigs[accountKey] || {};
  const accountEnabled = account && Object.prototype.hasOwnProperty.call(account, 'enabled')
    ? accountConfigEnabled(account)
    : (Object.prototype.hasOwnProperty.call(currentConfig, 'enabled') ? accountConfigEnabled(currentConfig) : configBool(enabled, true));
  state.accountConfigs = {
    ...currentConfigs,
    [accountKey]: {
      ...currentConfig,
      ...(account && typeof account === 'object' ? account : {}),
      account_key: accountKey,
      account_id: accountId,
      account_type: accountType,
      bridge_id: bridgeId,
      display_name: displayName,
      qmt_dir: (account && account.qmt_dir) || currentConfig.qmt_dir || qmtDir || '',
      qmt_trade_dir: (account && account.qmt_trade_dir) || currentConfig.qmt_trade_dir || qmtTradeDir || '',
      mode: (account && account.mode) || currentConfig.mode || mode || 'ctypes',
      enabled: accountEnabled,
      data_provider: (account && Object.prototype.hasOwnProperty.call(account, 'data_provider'))
        ? !!account.data_provider
        : (Object.prototype.hasOwnProperty.call(currentConfig, 'data_provider') ? !!currentConfig.data_provider : !!dataProvider),
      market_routing_enabled: (account && Object.prototype.hasOwnProperty.call(account, 'market_routing_enabled'))
        ? !!account.market_routing_enabled
        : (Object.prototype.hasOwnProperty.call(currentConfig, 'market_routing_enabled') ? !!currentConfig.market_routing_enabled : !!marketRoutingEnabled),
      market_bridges: (account && account.market_bridges)
        || marketBridges
        || currentConfig.market_bridges
        || {},
    },
  };

  const currentPairs = state.accountPairs || {};
  const currentPair = currentPairs[accountKey] && typeof currentPairs[accountKey] === 'object' ? currentPairs[accountKey] : {};
  state.accountPairs = {
    ...currentPairs,
    [accountKey]: {
      ...currentPair,
      account_key: accountKey,
      account_id: accountId,
      account_type: accountType,
      bridge_id: bridgeId,
      display_name: displayName,
      enabled: accountEnabled,
      market_routing_enabled: (account && Object.prototype.hasOwnProperty.call(account, 'market_routing_enabled'))
        ? !!account.market_routing_enabled
        : !!marketRoutingEnabled,
      market_bridges: (account && account.market_bridges) || marketBridges || currentPair.market_bridges || {},
    },
  };
}

function findAccountConfigByKey(accountKey) {
  accountKey = String(accountKey || '').trim();
  if (!accountKey) return null;
  const direct = state.accountConfigs && state.accountConfigs[accountKey];
  if (direct) return direct;
  return accountConfigEntries().find((item) => item.accountKey === accountKey)?.config || null;
}

function findAccountEntryById(accountId, accountType = '') {
  accountId = String(accountId || '').trim();
  const wantedType = accountType ? normalizeAccountType(accountType) : '';
  return accountConfigEntries().find(({ accountId: id, accountType: type }) => (
    id === accountId && (!wantedType || type === wantedType)
  )) || null;
}

function selectedAccountInfo() {
  const select = $('accountInput');
  const selectedKey = String((select && select.value) || state.accountKey || '').trim();
  const config = findAccountConfigByKey(selectedKey);
  if (config) {
    const accountType = normalizeAccountType(config.account_type || 'STOCK');
    const bridgeId = config.bridge_id || state.defaultBridgeId || 'default';
    return {
      accountKey: accountConfigKey(selectedKey, config),
      accountId: String(config.account_id || '').trim(),
      accountType,
      bridgeId,
      config,
    };
  }
  const fallbackId = String(state.accountId || state.defaultAccountId || '').trim();
  const fallbackType = normalizeAccountType(state.accountType || state.defaultAccountType || 'STOCK');
  const fallbackBridge = state.bridgeId || state.defaultBridgeId || 'default';
  return {
    accountKey: selectedKey || makeAccountKey(fallbackId, fallbackType, fallbackBridge),
    accountId: fallbackId,
    accountType: fallbackType,
    bridgeId: fallbackBridge,
    config: null,
  };
}

function loadAccountPairs() {
  const pairs = {};
  Object.entries(state.accountPairs || {}).forEach(([rawKey, pair]) => {
    if (pair && typeof pair === 'object') {
      const key = accountConfigKey(rawKey, pair);
      pairs[key] = pair.bridge_id;
      if (pair.account_id && !pairs[pair.account_id]) pairs[pair.account_id] = pair.bridge_id;
    } else {
      pairs[rawKey] = pair;
    }
  });
  if (Object.keys(pairs).length) return pairs;
  try {
    const value = JSON.parse(localStorage.getItem(ACCOUNT_PAIR_KEY) || '{}');
    return value && typeof value === 'object' ? value : {};
  } catch (error) {
    return {};
  }
}

function bindingEntriesFromState() {
  const configEntries = accountConfigEntries().map((item) => ({ ...item, kind: 'pair' }));
  const known = new Set(configEntries.map((item) => item.accountKey));
  const pairEntries = accountPairEntries()
    .filter((item) => !known.has(item.accountKey))
    .map((item) => ({
      ...item,
      kind: 'pair',
      config: {
        account_id: item.accountId,
        account_type: item.accountType,
        account_key: item.accountKey,
        bridge_id: item.bridgeId,
        display_name: item.displayName || '',
        enabled: item.enabled,
      },
    }));
  return [...configEntries, ...pairEntries].filter((item) => item.accountId);
}

function saveAccountConfigCache(data = {}) {
  const setup = data.setup || state.setup || {};
  const hasOwn = (object, key) => Object.prototype.hasOwnProperty.call(object || {}, key);
  const cache = {
    saved_at: Date.now(),
    default_account_id: hasOwn(data, 'default_account_id')
      ? (data.default_account_id || '')
      : (hasOwn(setup, 'default_account_id') ? (setup.default_account_id || '') : (state.defaultAccountId || '')),
    default_account_type: normalizeAccountType(
      hasOwn(data, 'default_account_type')
        ? data.default_account_type
        : (hasOwn(setup, 'default_account_type') ? setup.default_account_type : state.defaultAccountType) || 'STOCK',
    ),
    default_account_key: hasOwn(data, 'default_account_key')
      ? (data.default_account_key || '')
      : (hasOwn(setup, 'default_account_key') ? (setup.default_account_key || '') : (state.defaultAccountKey || '')),
    default_bridge_id: data.default_bridge_id || state.defaultBridgeId || 'default',
    bridges: data.bridges || state.bridges || {},
    account_pairs: data.account_pairs || state.accountPairs || {},
    account_configs: data.account_configs || state.accountConfigs || {},
    binding_status_snapshot: data.binding_status_snapshot || state.bindingStatusSnapshot || null,
    setup: data.setup || state.setup || null,
  };
  try {
    localStorage.setItem(ACCOUNT_CONFIG_CACHE_KEY, JSON.stringify(cache));
  } catch (error) {
    log('账号配置缓存保存失败', { error: error.message });
  }
}

function loadAccountConfigCache() {
  try {
    const cache = JSON.parse(localStorage.getItem(ACCOUNT_CONFIG_CACHE_KEY) || '{}');
    return cache && typeof cache === 'object' ? cache : null;
  } catch (error) {
    return null;
  }
}

function clearAccountConfigCache() {
  localStorage.removeItem(ACCOUNT_CONFIG_CACHE_KEY);
}

function hydrateAccountConfigFromCache() {
  const cache = loadAccountConfigCache();
  if (!cache || !cache.account_configs) return false;
  state.defaultAccountId = Object.prototype.hasOwnProperty.call(cache, 'default_account_id') ? (cache.default_account_id || '') : (state.defaultAccountId || '');
  state.defaultAccountType = normalizeAccountType(cache.default_account_type || state.defaultAccountType || 'STOCK');
  state.defaultAccountKey = Object.prototype.hasOwnProperty.call(cache, 'default_account_key') ? (cache.default_account_key || '') : (state.defaultAccountKey || '');
  state.defaultBridgeId = cache.default_bridge_id || state.defaultBridgeId || 'default';
  state.bridges = cache.bridges || state.bridges || {};
  state.accountPairs = cache.account_pairs || state.accountPairs || {};
  state.accountConfigs = cache.account_configs || state.accountConfigs || {};
  state.bindingStatusSnapshot = cache.binding_status_snapshot || state.bindingStatusSnapshot || null;
  state.setup = cache.setup || state.setup || null;
  return true;
}

function accountPairEntries() {
  return Object.entries(state.accountPairs || {})
    .map(([rawKey, pair]) => {
      const bridgeId = pair && typeof pair === 'object' ? pair.bridge_id : pair;
      const accountId = pair && typeof pair === 'object' ? pair.account_id : rawKey;
      const accountType = normalizeAccountType(pair && typeof pair === 'object' ? pair.account_type : 'STOCK');
      const displayName = pair && typeof pair === 'object' ? String(pair.display_name || pair.account_name || '').trim() : '';
      const enabled = pair && typeof pair === 'object' ? accountConfigEnabled(pair) : true;
      const accountKey = pair && typeof pair === 'object'
        ? accountConfigKey(rawKey, pair)
        : makeAccountKey(accountId, accountType, bridgeId);
      return {
        accountKey,
        accountId: String(accountId || '').trim(),
        accountType,
        bridgeId: String(bridgeId || '').trim(),
        displayName,
        enabled,
      };
    })
    .filter((item) => item.accountId && item.bridgeId);
}

function accountConfigEntries() {
  return Object.entries(state.accountConfigs || {})
    .map(([rawKey, config]) => {
      const row = config && typeof config === 'object' ? config : {};
      const accountType = normalizeAccountType(row.account_type || 'STOCK');
      const bridgeId = row.bridge_id || state.defaultBridgeId || 'default';
      const accountId = String(row.account_id || rawKey || '').trim();
      const accountKey = accountConfigKey(rawKey, row);
      const pairDisplayName = accountPairDisplayName(accountKey, accountId, accountType, bridgeId);
      const displayName = String(row.display_name || row.account_name || pairDisplayName || '').trim();
      return {
        accountKey,
        accountId,
        accountType,
        bridgeId,
        displayName,
        enabled: accountConfigEnabled(row),
        config: displayName && !row.display_name ? { ...row, display_name: displayName } : row,
      };
    })
    .filter((item) => item.accountId);
}

function activeAccountMode() {
  const info = selectedAccountInfo();
  const config = info.config;
  fillQmtStrategySettings('binding', config ? (config.qmt_strategy || { enabled: false }) : undefined);
  return state.accountRouteMode
    || (config && config.mode)
    || state.transportMode
    || 'ctypes';
}

function preferredAccountMode() {
  const info = selectedAccountInfo();
  const config = info.config;
  return (config && config.mode)
    || state.transportMode
    || 'ctypes';
}

function shouldUseTcpStatus() {
  return preferredAccountMode() === 'socket';
}

function bridgeIdForAccount(accountId, accountType = state.accountType) {
  accountId = String(accountId || '').trim();
  const entry = findAccountEntryById(accountId, accountType);
  const config = entry ? entry.config : null;
  const pairBridge = entry ? entry.bridgeId : (accountId ? loadAccountPairs()[accountId] : '');
  return (config && config.bridge_id)
    || pairBridge
    || state.defaultBridgeId
    || 'default';
}

async function saveAccountConfigRequest(body) {
  try {
    return await api('/api/account-config', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  } catch (error) {
    if (error.status !== 404 && error.message !== 'not found') {
      throw error;
    }
    const legacyBridgeId = bridgeIdForAccount(body.account_id, body.account_type || 'STOCK') || state.defaultBridgeId || 'default';
    const data = await api('/api/account-pairs', {
      method: 'POST',
      body: JSON.stringify({
        account_id: body.account_id,
        account_type: body.account_type || 'STOCK',
        account_key: body.account_key || '',
        bridge_id: legacyBridgeId,
        display_name: body.display_name || '',
      }),
    });
    log('当前 Web 后端未加载账号配置接口，已按旧账号绑定保存；重启 Web 后可保存 QMT 目录、模式和共享行情源', {
      account_id: body.account_id,
      bridge_id: legacyBridgeId,
    });
    return {
      ...data,
      account: data.account || {
        account_id: body.account_id,
        account_type: body.account_type || 'STOCK',
        account_key: body.account_key || makeAccountKey(body.account_id, body.account_type || 'STOCK', legacyBridgeId),
        bridge_id: legacyBridgeId,
        display_name: body.display_name || '',
        qmt_dir: body.qmt_dir || '',
        qmt_trade_dir: body.qmt_trade_dir || '',
        mode: body.mode || 'ctypes',
        data_provider: !!body.data_provider,
        enabled: configBool(body.enabled, true),
      },
      account_pairs: data.account_pairs || state.accountPairs || {},
      account_configs: data.account_configs || state.accountConfigs || {},
      bridges: data.bridges || state.bridges || {},
      setup: data.setup || state.setup,
      legacy_fallback: true,
    };
  }
}

async function deleteAccountConfigRequest(accountId, accountType = 'STOCK', accountKey = '') {
  try {
    return await api('/api/account-config/delete', {
      method: 'POST',
      body: JSON.stringify({ account_id: accountId, account_type: accountType, account_key: accountKey }),
    });
  } catch (error) {
    if (error.status !== 404 && error.message !== 'not found') {
      throw error;
    }
    const data = await api('/api/account-pairs/delete', {
      method: 'POST',
      body: JSON.stringify({ account_id: accountId, account_type: accountType, account_key: accountKey }),
    });
    log('当前 Web 后端未加载账号配置删除接口，已按旧账号绑定删除；重启 Web 后完整配置删除会生效', {
      account_id: accountId,
    });
    const nextConfigs = { ...(state.accountConfigs || {}) };
    delete nextConfigs[accountKey || accountId];
    return {
      ...data,
      account_pairs: data.account_pairs || {},
      account_configs: data.account_configs || nextConfigs,
      setup: data.setup || state.setup,
      legacy_fallback: true,
    };
  }
}

async function updateAccountConfigCoreRequest(body) {
  return api('/api/account-config/update-core', {
    method: 'POST',
    body: JSON.stringify(body || {}),
  });
}

function applyAccountConfigPayload(data = {}) {
  if (data.account_pairs) state.accountPairs = data.account_pairs;
  if (data.account_configs) state.accountConfigs = data.account_configs;
  if (data.bridges) state.bridges = data.bridges;
  if (data.setup) {
    state.setup = data.setup;
    state.defaultAccountId = data.setup.default_account_id || '';
    state.defaultAccountType = normalizeAccountType(data.setup.default_account_type || 'STOCK');
    state.defaultAccountKey = data.setup.default_account_key || '';
    state.defaultBridgeId = data.setup.default_bridge_id || state.defaultBridgeId || 'default';
  }
}

function bindingActionConfig(accountId, accountType = 'STOCK', accountKey = '') {
  accountId = String(accountId || '').trim();
  accountType = normalizeAccountType(accountType || 'STOCK');
  return findAccountConfigByKey(accountKey)
    || (findAccountEntryById(accountId, accountType) || {}).config
    || {};
}

function bindingConfigSavePayload(accountId, bridgeId, accountType = 'STOCK', accountKey = '', enabled = true) {
  const config = bindingActionConfig(accountId, accountType, accountKey);
  const normalizedType = normalizeAccountType(accountType || config.account_type || 'STOCK');
  const normalizedBridge = String(bridgeId || config.bridge_id || state.defaultBridgeId || 'default').trim();
  const normalizedId = String(accountId || config.account_id || '').trim();
  const normalizedKey = String(accountKey || accountConfigKey('', config) || makeAccountKey(normalizedId, normalizedType, normalizedBridge)).trim();
  const nextEnabled = configBool(enabled, true);
  return {
    account_id: normalizedId,
    account_type: normalizedType,
    account_key: normalizedKey,
    bridge_id: normalizedBridge || undefined,
    display_name: String(config.display_name || config.account_name || '').trim(),
    qmt_dir: String(config.qmt_dir || config.python_dir || '').trim(),
    qmt_trade_dir: accountConfigQmtTradeDir(config),
    mode: config.mode || 'ctypes',
    data_provider: nextEnabled ? !!config.data_provider : false,
    enabled: nextEnabled,
    market_routing_enabled: isMarketRoutingEnabled(config),
    market_bridges: normalizeMarketRoutes(config),
    auto_deploy_qmt_core: false,
  };
}

function setBindingActionBusy(accountId, bridgeId, accountType = 'STOCK', accountKey = '', action = '', busy = true) {
  const key = bindingVerifyKey(accountId, bridgeId, accountType, accountKey);
  state.bindingActionBusyKey = busy ? key : '';
  state.bindingActionBusyType = busy ? action : '';
  renderCachedBindingStatuses();
}

async function setBindingEnabled(accountId, bridgeId, accountType = 'STOCK', accountKey = '', enabled = true) {
  if (state.bindingActionBusyKey) return;
  const payload = bindingConfigSavePayload(accountId, bridgeId, accountType, accountKey, enabled);
  if (!payload.account_id && !payload.account_key) {
    setBindingNotice('账号配置缺少账号标识，无法切换启用状态。', 'error', { autoHide: false });
    return;
  }
  const action = enabled ? 'enable' : 'disable';
  setBindingActionBusy(payload.account_id || accountId, payload.bridge_id || bridgeId, payload.account_type, payload.account_key, action, true);
  setBindingNotice(enabled ? '正在启用绑定账号...' : '正在禁用绑定账号...', 'busy', { autoHide: false });
  try {
    const data = await saveAccountConfigRequest(payload);
    applyAccountConfigPayload(data);
    if (!enabled && state.accountKey === payload.account_key) {
      state.accountKey = '';
      state.accountId = '';
    }
    renderBridgeSelect(state.bridges);
    renderAccountPairs();
    syncBindingForm();
    renderCachedBindingStatuses();
    saveAccountConfigCache(data);
    refreshTestsIfVisible();
    try {
      await refreshBindingStatuses();
    } catch (error) {
      log('绑定状态刷新失败', { error: error.message });
    }
    setBindingNotice(enabled ? '绑定账号已启用。' : '绑定账号已禁用，不再参与路由和自动验证。', 'success');
    log(enabled ? '绑定账号已启用' : '绑定账号已禁用', {
      account_id: payload.account_id,
      account_type: payload.account_type,
      account_key: payload.account_key,
    });
  } catch (error) {
    setBindingNotice(`${enabled ? '启用' : '禁用'}失败：${error.message}`, 'error', { autoHide: false });
    log('绑定账号启用状态切换失败', { account_id: payload.account_id, error: error.message });
  } finally {
    setBindingActionBusy(payload.account_id || accountId, payload.bridge_id || bridgeId, payload.account_type, payload.account_key, action, false);
  }
}

async function setBindingDataProvider(accountId, bridgeId, accountType = 'STOCK', accountKey = '') {
  if (state.bindingActionBusyKey) return;
  const config = bindingActionConfig(accountId, accountType, accountKey);
  if (config && Object.keys(config).length && !accountConfigEnabled(config)) {
    setBindingNotice('该绑定账号已禁用，不能设为共享行情源。', 'warn');
    return;
  }
  const payload = {
    account_id: String(accountId || config.account_id || '').trim(),
    account_type: normalizeAccountType(accountType || config.account_type || 'STOCK'),
    account_key: String(accountKey || accountConfigKey('', config) || '').trim(),
    bridge_id: String(bridgeId || config.bridge_id || state.defaultBridgeId || 'default').trim() || undefined,
  };
  if (!payload.account_id && !payload.account_key) {
    setBindingNotice('账号配置缺少账号标识，无法切换共享行情源。', 'error', { autoHide: false });
    return;
  }
  setBindingActionBusy(payload.account_id || accountId, payload.bridge_id || bridgeId, payload.account_type, payload.account_key, 'set-data-provider', true);
  setBindingNotice('正在切换共享行情源...', 'busy', { autoHide: false });
  try {
    const data = await api('/api/setup/data-provider', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    applyAccountConfigPayload(data);
    renderBridgeSelect(state.bridges);
    renderAccountSelect();
    renderAccountPairs();
    syncBindingForm();
    renderCachedBindingStatuses();
    saveAccountConfigCache(data);
    refreshTestsIfVisible();
    try {
      await refreshBindingStatuses();
    } catch (error) {
      log('绑定状态刷新失败', { error: error.message });
    }
    refreshStatus().catch((error) => log('路由状态刷新失败', { error: error.message }));
    setBindingNotice(`共享行情源已切换为 ${payload.account_id || payload.account_key}。如订阅仍离线，请确认该 QMT 内托管策略已启动。`, 'success');
    log('共享行情源已切换', {
      account_id: payload.account_id,
      account_type: payload.account_type,
      account_key: payload.account_key,
      bridge_id: payload.bridge_id || '',
    });
  } catch (error) {
    setBindingNotice(`切换共享行情源失败：${error.message}`, 'error', { autoHide: false });
    log('共享行情源切换失败', { account_id: payload.account_id, account_key: payload.account_key, error: error.message });
  } finally {
    setBindingActionBusy(payload.account_id || accountId, payload.bridge_id || bridgeId, payload.account_type, payload.account_key, 'set-data-provider', false);
  }
}

async function updateBindingCfquant(accountId, bridgeId, accountType = 'STOCK', accountKey = '') {
  if (state.bindingActionBusyKey) return;
  const config = bindingActionConfig(accountId, accountType, accountKey);
  const payload = {
    account_id: String(accountId || config.account_id || '').trim(),
    account_type: normalizeAccountType(accountType || config.account_type || 'STOCK'),
    account_key: String(accountKey || accountConfigKey('', config) || '').trim(),
    bridge_id: String(bridgeId || config.bridge_id || '').trim() || undefined,
  };
  if (!payload.account_id && !payload.account_key) {
    setBindingNotice('账号配置缺少账号标识，无法更新 cfquant。', 'error', { autoHide: false });
    return;
  }
  setBindingActionBusy(payload.account_id || accountId, payload.bridge_id || bridgeId, payload.account_type, payload.account_key, 'update-core', true);
  setBindingNotice('正在复制最新 cfquant 核心到绑定的 QMT 目录...', 'busy', { autoHide: false });
  try {
    const data = await updateAccountConfigCoreRequest(payload);
    applyAccountConfigPayload(data);
    renderBridgeSelect(state.bridges);
    renderAccountPairs();
    renderCachedBindingStatuses();
    saveAccountConfigCache(data);
    refreshTestsIfVisible();
    const deployIssue = qmtCoreDeployHasIssues(data.qmt_core_deploy);
    const identityIssue = !!(data.qmt_bridge_identity && data.qmt_bridge_identity.error);
    const message = qmtCoreDeploySummaryText(data.qmt_core_deploy) || 'cfquant 核心更新请求已完成。';
    setBindingNotice(identityIssue ? `${message}，身份配置写入失败：${data.qmt_bridge_identity.error}` : message, deployIssue || identityIssue ? 'warn' : 'success');
    log('绑定账号 cfquant 核心已更新', {
      account_id: payload.account_id,
      account_type: payload.account_type,
      account_key: payload.account_key,
      qmt_core_deploy: qmtCoreDeployLogPayload(data.qmt_core_deploy),
      qmt_bridge_identity: data.qmt_bridge_identity || null,
    });
    try {
      await refreshBindingStatuses();
    } catch (error) {
      log('绑定状态刷新失败', { error: error.message });
    }
  } catch (error) {
    setBindingNotice(`更新 cfquant 失败：${error.message}`, 'error', { autoHide: false });
    log('绑定账号 cfquant 更新失败', { account_id: payload.account_id, error: error.message });
  } finally {
    setBindingActionBusy(payload.account_id || accountId, payload.bridge_id || bridgeId, payload.account_type, payload.account_key, 'update-core', false);
  }
}

function renderAccountSelect(defaultAccountId = state.defaultAccountId) {
  const select = $('accountInput');
  if (!select) return;
  const current = String(state.accountKey || select.value || '').trim();
  const accountMap = new Map();
  const defaultId = String(defaultAccountId || '').trim();
  const defaultKey = String(state.defaultAccountKey || '').trim();
  const defaultBridgeId = state.defaultBridgeId || 'default';
  const defaultStoredConfig = defaultKey && state.accountConfigs ? state.accountConfigs[defaultKey] : null;
  const defaultStoredPair = defaultKey && state.accountPairs ? state.accountPairs[defaultKey] : null;
  const defaultEnabled = accountConfigEnabled(defaultStoredConfig || defaultStoredPair || {});

  if (defaultId && defaultEnabled) {
    const key = defaultKey || makeAccountKey(defaultId, state.defaultAccountType || 'STOCK', defaultBridgeId);
    accountMap.set(key, {
      accountId: defaultId,
      accountType: normalizeAccountType(state.defaultAccountType || 'STOCK'),
      bridgeId: loadAccountPairs()[key] || loadAccountPairs()[defaultId] || defaultBridgeId,
      defaultAccount: true,
    });
  }
  accountPairEntries().forEach(({ accountKey, accountId, accountType, bridgeId, displayName, enabled }) => {
    if (!enabled) return;
    accountMap.set(accountKey, {
      accountId,
      accountType,
      bridgeId,
      defaultAccount: accountKey === defaultKey || (!defaultKey && accountId === defaultId),
      name: displayName,
    });
  });
  accountConfigEntries().forEach(({ accountKey, accountId, accountType, displayName, config, enabled }) => {
    if (!enabled) return;
    accountMap.set(accountKey, {
      accountId,
      accountType,
      bridgeId: config.bridge_id || loadAccountPairs()[accountKey] || loadAccountPairs()[accountId] || defaultBridgeId,
      defaultAccount: accountKey === defaultKey || (!defaultKey && accountId === defaultId),
      mode: config.mode || 'ctypes',
      provider: !!config.data_provider,
      marketRouting: isMarketRoutingEnabled(config),
      name: displayName,
    });
  });
  const options = Array.from(accountMap.entries()).map(([accountKey, info]) => {
    const modeLabel = transportModeLabel(info.mode, true);
    const providerLabel = info.provider ? '，数据源' : '';
    const typeLabel = accountTypeLabel(info.accountType);
    const bridgeName = (state.bridges && state.bridges[info.bridgeId] && state.bridges[info.bridgeId].name) || info.bridgeId || 'default';
    const suffix = info.defaultAccount
      ? `（默认，${typeLabel}，${modeLabel}${providerLabel}，${bridgeName}）`
      : `（${typeLabel}，${modeLabel}${providerLabel}，${bridgeName}）`;
    const label = info.name || info.accountId;
    return `<option value="${plain(accountKey)}">${plain(`${label} / ${info.accountId} ${suffix}`)}</option>`;
  }).join('');

  select.innerHTML = options || '<option value="">暂无可用账号</option>';
  const selected = accountMap.has(current)
    ? current
    : (defaultKey && accountMap.has(defaultKey) ? defaultKey : (accountMap.keys().next().value || ''));
  select.value = selected;
  const info = accountMap.get(selected) || {};
  state.accountKey = selected;
  state.accountId = info.accountId || '';
  state.accountType = normalizeAccountType(info.accountType || 'STOCK');
  state.accountRouteMode = (info && info.mode) || state.transportMode || 'ctypes';
  state.accountRouteFallback = false;
  syncCreditOrderControls();
}

function saveAccountPairs(pairs) {
  localStorage.setItem(ACCOUNT_PAIR_KEY, JSON.stringify(pairs || {}));
}

function bridgeOptionExists(bridgeId) {
  const select = $('bridgeSelect');
  if (!select) return false;
  return Array.from(select.options).some((option) => option.value === bridgeId);
}

function renderAccountPairs() {
  const overviewList = $('accountPairList');
  const bindingList = $('bindingAccountConfigList');
  const configEntries = accountConfigEntries().map(({ accountKey, accountId, accountType, bridgeId, config }) => ({
    accountKey,
    accountId,
    accountType,
    bridgeId: config.bridge_id || bridgeId,
    config,
  }));
  const seen = new Set(configEntries.map((item) => item.accountKey));
  const legacyEntries = accountPairEntries()
    .filter(({ accountKey }) => !seen.has(accountKey))
    .map(({ accountKey, accountId, accountType, bridgeId, enabled }) => ({
      accountKey,
      accountId,
      accountType,
      bridgeId,
      config: { account_key: accountKey, account_id: accountId, account_type: accountType, bridge_id: bridgeId, mode: 'ctypes', qmt_dir: '', data_provider: false, enabled },
    }));
  const entries = [...configEntries, ...legacyEntries].filter((item) => item.accountId);
  renderAccountSelect();
  $('accountPairCount').textContent = `${entries.length} 个账号`;
  if (overviewList) overviewList.innerHTML = '';
  if (bindingList) bindingList.innerHTML = '';
  if (!entries.length) {
    const empty = document.createElement('div');
    empty.className = 'metric-note';
    empty.textContent = '暂无账号配置';
    if (overviewList) overviewList.appendChild(empty.cloneNode(true));
    if (bindingList) bindingList.appendChild(empty);
    return;
  }
  entries.forEach(({ accountKey, accountId, accountType, bridgeId, config }) => {
    const enabled = accountConfigEnabled(config);
    const isProvider = enabled && !!config.data_provider;
    const row = document.createElement('div');
    row.className = 'pair-row';
    if (!enabled) row.classList.add('is-disabled');
    const label = document.createElement('span');
    const modeLabel = transportModeLabel(config.mode);
    const providerLabel = isProvider ? ' / 共享行情源' : '';
    const enabledLabel = enabled ? '' : ' / 已禁用';
    const bridgeName = (state.bridges && state.bridges[bridgeId] && state.bridges[bridgeId].name) || bridgeId || 'default';
    label.textContent = `${accountId} / ${accountTypeLabel(accountType)} / ${bridgeName} / ${modeLabel}${providerLabel}${enabledLabel}`;
    const useBtn = document.createElement('button');
    useBtn.type = 'button';
    useBtn.textContent = '使用';
    useBtn.disabled = !enabled;
    useBtn.dataset.accountKey = accountKey;
    useBtn.dataset.accountId = accountId;
    useBtn.dataset.accountType = accountType;
    useBtn.dataset.bridgeId = bridgeId;
    const providerBtn = document.createElement('button');
    providerBtn.type = 'button';
    providerBtn.textContent = isProvider ? '行情源' : '设为行情源';
    providerBtn.disabled = !enabled || isProvider;
    providerBtn.dataset.action = 'set-data-provider';
    providerBtn.dataset.accountKey = accountKey;
    providerBtn.dataset.accountId = accountId;
    providerBtn.dataset.accountType = accountType;
    providerBtn.dataset.bridgeId = bridgeId;
    row.appendChild(label);
    row.appendChild(useBtn);
    row.appendChild(providerBtn);
    if (overviewList) overviewList.appendChild(row);

    if (bindingList) {
      const configRow = document.createElement('div');
      configRow.className = 'config-row';
      if (!enabled) configRow.classList.add('is-disabled');
      const info = document.createElement('div');
      info.className = 'config-info';
      const strong = document.createElement('strong');
      strong.textContent = `${accountId} / ${accountTypeLabel(accountType)}`;
      const summary = document.createElement('div');
      summary.className = 'config-summary';
      const modeLine = document.createElement('small');
      modeLine.textContent = `模式：${modeLabel}${providerLabel}`;
      if (!enabled) modeLine.textContent += ' / 已禁用';
      const dirLine = document.createElement('small');
      dirLine.textContent = config.qmt_dir
        ? `QMT 核心目录：${config.qmt_dir}`
        : 'QMT 核心目录未填写，自动同步和自动更新不可用';
      summary.appendChild(modeLine);
      summary.appendChild(dirLine);
      const marketSummary = marketRouteSummary(config);
      if (marketSummary) {
        const marketLine = document.createElement('small');
        marketLine.textContent = `市场路由：${marketSummary}`;
        summary.appendChild(marketLine);
      }
      info.appendChild(strong);
      info.appendChild(summary);
      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.textContent = '编辑';
      editBtn.dataset.accountKey = accountKey;
      editBtn.dataset.accountId = accountId;
      editBtn.dataset.accountType = accountType;
      editBtn.dataset.bridgeId = bridgeId;
      const providerBtn = document.createElement('button');
      providerBtn.type = 'button';
      providerBtn.textContent = isProvider ? '共享行情源' : '设为行情源';
      providerBtn.disabled = !enabled || isProvider;
      providerBtn.dataset.action = 'set-data-provider';
      providerBtn.dataset.accountKey = accountKey;
      providerBtn.dataset.accountId = accountId;
      providerBtn.dataset.accountType = accountType;
      providerBtn.dataset.bridgeId = bridgeId;
      const deleteBtn = document.createElement('button');
      deleteBtn.type = 'button';
      deleteBtn.textContent = '删除';
      deleteBtn.dataset.accountKey = accountKey;
      deleteBtn.dataset.accountId = accountId;
      deleteBtn.dataset.accountType = accountType;
      deleteBtn.dataset.bridgeId = bridgeId;
      deleteBtn.dataset.action = 'delete-account';
      configRow.appendChild(info);
      configRow.appendChild(providerBtn);
      configRow.appendChild(editBtn);
      configRow.appendChild(deleteBtn);
      bindingList.appendChild(configRow);
    }
  });
}

function renderBindingEmptyRows() {
  syncBindingAccountSelection();
  const body = $('bindingStatusBody');
  const overviewBody = $('overviewBindingBody');
  if (body) {
    body.innerHTML = `<tr class="binding-empty-row"><td colspan="9">
      <div class="binding-empty">
        <strong>暂无账号绑定</strong>
        <span>添加账号后，这里会显示绑定信息、运行状态和验证入口。</span>
        <button class="primary" type="button" data-binding-action="add">添加绑定</button>
      </div>
    </td></tr>`;
  }
  if (overviewBody) overviewBody.innerHTML = '<tr><td colspan="5">暂无账号配置</td></tr>';
  if ($('overviewBindingCount')) $('overviewBindingCount').textContent = '0 组';
  if ($('bindingCount')) $('bindingCount').textContent = '0 个绑定';
  renderPairVerification(null);
}

function renderBindingRows(rows) {
  const revision = state.bindingAccountRevision;
  syncBindingAccountSelection();
  if (revision !== state.bindingAccountRevision && state.appStarted && shouldPollBindingStatuses()) {
    refreshBindingAccount();
  }
  const body = $('bindingStatusBody');
  const overviewBody = $('overviewBindingBody');
  if (body) {
    const html = rows.map(({ item, status, error, pending, stale }) => bindingStatusRowHtml(item, status, error, true, { pending, stale })).join('');
    if (body.dataset.renderedHtml !== html) {
      body.innerHTML = html;
      body.dataset.renderedHtml = html;
    }
    if ($('bindingCount')) $('bindingCount').textContent = `${rows.length} 个绑定`;
  }
  if (overviewBody) {
    const overviewRows = rows.filter(({ item }) => item.kind === 'pair');
    overviewBody.innerHTML = overviewRows.length
      ? overviewRows.map(({ item, status, error, pending, stale }) => bindingStatusRowHtml(item, status, error, false, { pending, stale })).join('')
      : '<tr><td colspan="5">暂无账号配置</td></tr>';
    if ($('overviewBindingCount')) $('overviewBindingCount').textContent = `${overviewRows.length} 组`;
  }
}

function renderCachedBindingStatuses() {
  const entries = bindingEntriesFromState();
  if (!entries.length) {
    renderBindingEmptyRows();
    return [];
  }
  const snapshot = state.bindingStatusSnapshot || {};
  if (Array.isArray(snapshot.bindings)) {
    const statusByKey = new Map();
    const statusByIdentity = new Map();
    snapshot.bindings.forEach((row) => {
      const accountKey = String(row.account_key || '').trim();
      const identity = [
        String(row.bridge_id || '').trim(),
        normalizeAccountType(row.account_type || 'STOCK'),
        String(row.account_id || '').trim(),
      ].join('|');
      if (accountKey) statusByKey.set(accountKey, row);
      if (identity) statusByIdentity.set(identity, row);
    });
    const rows = entries.map((item) => {
      const identity = [
        String(item.bridgeId || '').trim(),
        normalizeAccountType(item.accountType || 'STOCK'),
        String(item.accountId || '').trim(),
      ].join('|');
      const row = statusByKey.get(item.accountKey) || statusByIdentity.get(identity);
      if (!row) return { item, status: null, error: null, pending: true };
      if (row.error) return { item, error: new Error(row.error) };
      return { item, status: row.status || null, stale: true };
    });
    renderBindingRows(rows);
    return rows;
  }
  const rows = entries.map((item) => ({ item, status: null, error: null, pending: true }));
  renderBindingRows(rows);
  return rows;
}

async function saveCurrentAccountPair() {
  const qmtVm = readBindingVmSettings();
  if (!qmtVm) return;
  const qmtProxy = readBindingQmtProxySettings();
  if (!qmtProxy) return;
  const accountId = selectedAccount();
  const accountType = selectedAccountType();
  const accountKey = selectedAccountKey();
  const form = $('bindingForm');
  const qmtDir = form && form.qmt_dir ? form.qmt_dir.value.trim() : '';
  const qmtTradeDir = form && form.qmt_trade_dir ? form.qmt_trade_dir.value.trim() : '';
  const mode = form && form.mode ? form.mode.value : DEFAULT_BINDING_MODE;
  const dataProvider = !!(form && form.data_provider && form.data_provider.checked);
  const enabled = !(form && form.enabled && !form.enabled.checked);
  const qmtAutoLoginSettings = readBindingQmtAutoLoginSettings(form);
  const qmtAutoLogin = qmtAutoLoginSettings.enabled;
  const qmtLoginError = qmtLoginValidationError('binding', qmtAutoLoginSettings, qmtDir);
  if (qmtLoginError) {
    revealBindingControl($('bindingQmtAutoLogin'));
    setBindingNotice(qmtLoginError, 'error', { autoHide: false });
    return;
  }
  const marketRoutingEnabled = !!(form && form.market_routing_enabled && form.market_routing_enabled.checked);
  const marketBridges = {
    SH: {
      bridge_id: form && form.market_sh_bridge_id ? form.market_sh_bridge_id.value.trim() : '',
      qmt_dir: form?.market_sh_qmt_dir?.value.trim() || qmtDir,
      ...marketPositionAccountPayload(form && form.market_sh_position_account_id ? form.market_sh_position_account_id.value : ''),
    },
    SZ: {
      bridge_id: form && form.market_sz_bridge_id ? form.market_sz_bridge_id.value.trim() : '',
      qmt_dir: form?.market_sz_qmt_dir?.value.trim() || qmtDir,
      ...marketPositionAccountPayload(form && form.market_sz_position_account_id ? form.market_sz_position_account_id.value : ''),
    },
  };
  if (!accountId) {
    setBindingNotice('请先选择或填写资金账号，再保存绑定。', 'error', { autoHide: false });
    log('账号为空，无法保存配对');
    return;
  }
  if (enabled && isAdvancedTransportMode(mode)) {
    if (!qmtDir || !qmtTradeDir) {
      setBindingNotice('高级模式必须填写普通端和极速交易端两个 QMT 核心目录。', 'error', { autoHide: false });
      return;
    }
    if (qmtDirsAreSame(qmtDir, qmtTradeDir)) {
      setBindingNotice('高级模式的两个 QMT 核心目录必须不同。', 'error', { autoHide: false });
      return;
    }
  }
  setBindingSaveBusy(true);
  setBindingNotice('正在保存账号绑定并刷新连接状态...', 'busy', { autoHide: false });
  try {
    const data = await saveAccountConfigRequest({
      account_id: accountId,
      account_type: accountType,
      account_key: accountKey,
      qmt_dir: qmtDir,
      qmt_trade_dir: qmtTradeDir,
      mode,
      data_provider: dataProvider,
      enabled,
      qmt_auto_login: qmtAutoLoginSettings,
      qmt_proxy: qmtProxy,
      qmt_vm: qmtVm,
      market_routing_enabled: marketRoutingEnabled,
      market_bridges: marketBridges,
    });
    if (qmtAutoLoginSettings.password && !(data.account && data.account.qmt_auto_login && data.account.qmt_auto_login.password_saved)) {
      throw new Error('当前后端未保存 QMT 登录密码，请重启项目后重新保存。');
    }
    verifySavedBindingVmSettings(data.account, qmtVm);
    state.accountPairs = data.account_pairs || {};
    state.accountConfigs = data.account_configs || state.accountConfigs;
    state.setup = data.setup || state.setup;
    state.defaultAccountId = (data.setup && data.setup.default_account_id) || state.defaultAccountId;
    state.bridges = data.bridges || state.bridges;
    const savedAccountKey = (data.account && data.account.account_key) || accountKey;
    if (enabled) {
      state.accountId = accountId;
      state.accountType = accountType;
      state.accountKey = savedAccountKey;
    } else if (state.accountKey === savedAccountKey || (state.accountId === accountId && state.accountType === accountType)) {
      state.accountId = '';
      state.accountKey = '';
    }
    renderBridgeSelect(state.bridges);
    renderAccountSelect();
    if (enabled) applyAccountPair(state.accountKey || accountId);
    syncBindingForm();
    renderAccountPairs();
    renderCachedBindingStatuses();
    saveAccountConfigCache(data);
    refreshTestsIfVisible();
    let refreshError = null;
    try {
      await refreshBindingStatuses();
    } catch (error) {
      refreshError = error;
      log('绑定状态刷新失败', { error: error.message });
    }
    const deployIssue = qmtCoreDeployHasIssues(data.qmt_core_deploy);
    const noticeLevel = refreshError || deployIssue || data.legacy_fallback || bindingMarketRouteHasMissingDir(marketRoutingEnabled, marketBridges) ? 'warn' : 'success';
    const noticeMessage = bindingSaveSummary({
      accountId,
      accountType,
      mode,
      qmtDir,
      qmtTradeDir,
      dataProvider,
      enabled,
      qmtAutoLogin,
      marketRoutingEnabled,
      marketBridges,
      legacyFallback: !!data.legacy_fallback,
      qmtCoreDeploy: data.qmt_core_deploy,
    });
    setBindingNotice(refreshError ? `${noticeMessage}，连接状态刷新失败：${refreshError.message}` : noticeMessage, noticeLevel);
    log('账号配置已保存', { account_id: accountId, account_type: accountType, mode, data_provider: dataProvider, qmt_dir_configured: !!qmtDir });
    showBindingQmtGuide({
      account_id: accountId,
      account_type: accountType,
      account_key: savedAccountKey,
      bridge_id: bridgeIdForAccount(accountId, accountType) || selectedBridge(),
      qmt_dir: qmtDir,
      qmt_trade_dir: qmtTradeDir,
      mode,
      enabled,
      marketRoutingEnabled,
      marketBridges,
    }, data.qmt_core_deploy, { context: 'binding', qmtAutoLogin: data.qmt_auto_login });
    if (data.qmt_core_deploy) {
      log('QMT 核心包自动同步已处理', qmtCoreDeployLogPayload(data.qmt_core_deploy));
    }
    if (data.qmt_bridge_identity) {
      log('ctypes 身份配置已处理', data.qmt_bridge_identity);
    }
    if (!qmtDir) log('QMT 核心目录未填写，该账号自动同步和自动更新不可用', { account_id: accountId, account_type: accountType });
  } catch (error) {
    setBindingNotice(`保存失败：${error.message}`, 'error', { autoHide: false });
    log('账号配置保存失败', { error: error.message });
  } finally {
    delete qmtAutoLoginSettings.password;
    resetQmtLoginPassword('binding');
    setBindingSaveBusy(false);
  }
}

async function removeCurrentAccountPair() {
  const accountId = selectedAccount();
  const accountType = selectedAccountType();
  const accountKey = selectedAccountKey();
  await removeBindingAccount(accountId, accountType, accountKey);
}

async function removeBindingAccount(accountId, accountType = 'STOCK', accountKey = '') {
  accountId = String(accountId || '').trim();
  accountType = normalizeAccountType(accountType || 'STOCK');
  accountKey = String(accountKey || '').trim();
  if (!accountId && !accountKey) return;
  const config = bindingActionConfig(accountId, accountType, accountKey);
  const displayName = String(config.display_name || config.account_name || '').trim();
  const details = [
    `资金账号：${accountId || config.account_id || accountKey}`,
    `账号类型：${accountTypeLabel(accountType)}`,
  ];
  if (config.bridge_id) details.push(`绑定通道：${config.bridge_id}`);
  const confirmed = window.confirm(`确认删除账号绑定${displayName ? `“${displayName}”` : ''}？\n\n${details.join('\n')}\n\n删除后将移除此账号的绑定配置。`);
  if (!confirmed) return;
  const data = await deleteAccountConfigRequest(accountId, accountType, accountKey);
  applyAccountConfigPayload(data);
  if ((accountKey && state.accountKey === accountKey) || (!accountKey && state.accountId === accountId && state.accountType === accountType)) {
    state.accountId = '';
    state.accountKey = '';
  }
  renderAccountPairs();
  if (!state.accountId) {
    state.accountId = state.defaultAccountId || '';
    state.accountType = state.defaultAccountType || 'STOCK';
    state.accountKey = state.defaultAccountKey || '';
    renderAccountSelect();
    applyAccountPair(state.accountKey || state.accountId);
    syncBindingForm();
  }
  renderCachedBindingStatuses();
  saveAccountConfigCache(data);
  await refreshBindingStatuses();
  refreshTestsIfVisible();
  log('账号配置已删除', { account_id: accountId, account_type: accountType });
}

function applyAccountPair(accountKeyOrId) {
  const value = String(accountKeyOrId || '').trim();
  if (!value) return false;
  const config = findAccountConfigByKey(value);
  const entry = config ? {
    accountKey: accountConfigKey(value, config),
    accountId: config.account_id,
    accountType: normalizeAccountType(config.account_type || 'STOCK'),
    bridgeId: config.bridge_id || state.defaultBridgeId || 'default',
  } : (findAccountEntryById(value, state.accountType) || null);
  const bridgeId = (entry && entry.bridgeId) || bridgeIdForAccount(value, entry && entry.accountType);
  const select = $('bridgeSelect');
  if (select && bridgeOptionExists(bridgeId)) {
    select.value = bridgeId;
  }
  if (entry) {
    state.accountKey = entry.accountKey || value;
    state.accountId = entry.accountId || value;
    state.accountType = normalizeAccountType(entry.accountType || 'STOCK');
  }
  selectedBridge();
  syncActivityLogContext();
  refreshTestsIfVisible();
  return !!entry || !!loadAccountPairs()[value];
}

function fillBindingWebhookSettings(settings = {}) {
  settings = settings || {};
  const panel = $('bindingWebhookSettings');
  panel.dataset.provider = settings.provider || 'wecom';
  panel.dataset.urlConfigured = settings.url_configured ? 'true' : 'false';
  panel.dataset.secretConfigured = settings.secret_configured ? 'true' : 'false';
  panel.dataset.clear = 'false';
  $('bindingWebhookSaveStatus').textContent = '';
  $('bindingWebhookSaveBtn').classList.toggle('hidden', !$('bindingForm').dataset.accountKey);
  $('bindingWebhookEnabled').checked = !!settings.enabled;
  $('bindingWebhookProvider').value = settings.provider || 'wecom';
  $('bindingWebhookUrl').value = '';
  $('bindingWebhookSecret').value = '';
  $('bindingWebhookClearSecret').checked = false;
  syncBindingWebhookSettings();
}

function syncBindingWebhookSettings() {
  const panel = $('bindingWebhookSettings');
  const enabled = $('bindingWebhookEnabled').checked;
  const provider = $('bindingWebhookProvider').value;
  const sameProvider = provider === panel.dataset.provider;
  const signing = ['dingtalk', 'feishu'].includes(provider);
  $('bindingWebhookFields').classList.toggle('hidden', !enabled);
  $('bindingWebhookSecretField').classList.toggle('hidden', !signing);
  $('bindingWebhookClearSecretField').classList.toggle('hidden', !signing || panel.dataset.secretConfigured !== 'true');
  $('bindingWebhookUrlHint').textContent = sameProvider && panel.dataset.urlConfigured === 'true'
    ? '已配置地址；留空保留，填写新地址可替换。' : '请填写此平台机器人的完整 Webhook 地址。';
  $('bindingWebhookSecretHint').textContent = sameProvider && panel.dataset.secretConfigured === 'true'
    ? '已配置密钥；地址不变时留空保留。更换地址后请重新填写。' : '机器人开启加签时填写；更换平台或地址后请重新填写。';
  $('bindingWebhookClearBtn').disabled = panel.dataset.urlConfigured !== 'true' && panel.dataset.secretConfigured !== 'true';
}

function readBindingWebhookSettings() {
  const panel = $('bindingWebhookSettings');
  const enabled = $('bindingWebhookEnabled').checked;
  if (!enabled) return panel.dataset.clear === 'true' ? { clear: true } : { enabled: false };
  const provider = $('bindingWebhookProvider').value;
  const url = $('bindingWebhookUrl').value.trim();
  const secret = $('bindingWebhookSecret').value.trim();
  if (!url && (panel.dataset.urlConfigured !== 'true' || provider !== panel.dataset.provider)) {
    setBindingNotice('请填写 Webhook 推送地址；更换平台时需重新填写。', 'error', { autoHide: false });
    revealBindingControl($('bindingWebhookUrl'));
    $('bindingWebhookUrl').focus();
    return null;
  }
  if (url) {
    try {
      const parsed = new URL(url);
      if (!['http:', 'https:'].includes(parsed.protocol) || parsed.username || parsed.password || parsed.hash || /\s/.test(url)) throw new Error();
    } catch (_) {
      revealBindingControl($('bindingWebhookUrl'));
      setBindingNotice('Webhook 地址格式无效，请填写完整的 HTTP(S) 地址。', 'error', { autoHide: false });
      return null;
    }
  }
  return { enabled, provider, ...(url ? { url } : {}), ...(secret ? { secret } : {}),
    clear_secret: $('bindingWebhookClearSecret').checked };
}

async function saveBindingWebhookSettings() {
  const form = $('bindingForm');
  const accountKey = form.dataset.accountKey;
  const settings = readBindingWebhookSettings();
  if (!settings || !accountKey) return;
  const config = findAccountConfigByKey(accountKey);
  if (!config || form.account_id.value.trim() !== config.account_id
      || normalizeAccountType(form.account_type.value) !== config.account_type) {
    setBindingNotice('账号身份已修改，请使用底部按钮保存完整绑定。', 'warn', { autoHide: false });
    return;
  }
  const button = $('bindingWebhookSaveBtn');
  button.disabled = true;
  $('bindingWebhookSaveStatus').textContent = '正在保存...';
  try {
    const result = await api('/api/account-config/webhook', { method: 'POST', body: JSON.stringify({
      account_key: accountKey, notification_webhook: settings,
    }) });
    if (!result.account?.notification_webhook) throw new Error('后端未保存推送配置，请重启 Web 服务后重试。');
    state.accountConfigs[accountKey] = result.account;
    if (form.dataset.accountKey === accountKey) {
      fillBindingWebhookSettings(result.account.notification_webhook);
      $('bindingWebhookSaveStatus').textContent = '已保存，立即生效。';
    }
  } catch (error) {
    if (form.dataset.accountKey === accountKey) $('bindingWebhookSaveStatus').textContent = `保存失败：${error.message}`;
  } finally {
    button.disabled = false;
  }
}

function setBindingQmtProxyOpen(open) {
  $('bindingQmtProxyBody')?.classList.toggle('hidden', !open);
  const button = $('bindingQmtProxyToggle');
  if (button) {
    button.setAttribute('aria-expanded', String(!!open));
    button.textContent = open ? '收起设置' : '展开设置';
  }
}

function fillBindingQmtProxySettings(settings = {}) {
  const value = settings || {};
  const enabled = value.enabled === true;
  if ($('bindingQmtProxyEnabled')) $('bindingQmtProxyEnabled').checked = enabled;
  if ($('bindingQmtProxyType')) $('bindingQmtProxyType').value = ['http', 'https', 'socks5', 'ssh'].includes(value.type) ? value.type : 'socks5';
  if ($('bindingQmtProxyHost')) $('bindingQmtProxyHost').value = value.host || '';
  if ($('bindingQmtProxyPort')) $('bindingQmtProxyPort').value = value.port || '';
  if ($('bindingQmtProxyUsername')) $('bindingQmtProxyUsername').value = value.username || '';
  if ($('bindingQmtProxyPassword')) {
    $('bindingQmtProxyPassword').value = '';
    $('bindingQmtProxyPassword').dataset.saved = value.password_saved ? 'true' : 'false';
  }
  if ($('bindingQmtProxyLocalPort')) $('bindingQmtProxyLocalPort').value = value.local_bind_port || 10800;
  if ($('bindingQmtProxyUdpPolicy')) $('bindingQmtProxyUdpPolicy').value = value.udp_policy === 'proxy' ? 'proxy' : 'direct';
  if ($('bindingQmtProxyBypass')) $('bindingQmtProxyBypass').value = (value.bypass || ['127.0.0.1', 'localhost', '::1']).join('\n');
  if ($('bindingQmtProxyClearPassword')) $('bindingQmtProxyClearPassword').checked = false;
  setBindingQmtProxyOpen(false);
  syncBindingQmtProxySettings();
}

function syncBindingQmtProxySettings() {
  const enabled = !!$('bindingQmtProxyEnabled')?.checked;
  const type = $('bindingQmtProxyType')?.value || 'socks5';
  if ($('bindingQmtProxySummary')) $('bindingQmtProxySummary').textContent = enabled ? `已启用 · ${type.toUpperCase()}` : '未启用';
  $('bindingQmtProxyFields')?.classList.toggle('hidden', !enabled);
  $('bindingQmtProxyLocalPortField')?.classList.toggle('hidden', type !== 'ssh');
  const udp = $('bindingQmtProxyUdpPolicy');
  if (udp) {
    const proxyOption = udp.querySelector('option[value="proxy"]');
    if (proxyOption) proxyOption.disabled = enabled && !['socks5', 'ssh'].includes(type);
    if (proxyOption?.disabled && udp.value === 'proxy') udp.value = 'direct';
  }
  const password = $('bindingQmtProxyPassword');
  const status = $('bindingQmtProxyStatus');
  if (status) {
    const saved = password?.dataset.saved === 'true';
    status.textContent = enabled
      ? `${type.toUpperCase()} 代理将在下次启动 QMT 时注入；${saved ? '代理密码已加密保存。' : '尚未保存代理密码。'}`
      : '代理关闭，QMT 将按本机网络配置连接。';
  }
}

function readBindingQmtProxySettings() {
  const enabled = !!$('bindingQmtProxyEnabled')?.checked;
  const type = $('bindingQmtProxyType')?.value || 'socks5';
  const host = String($('bindingQmtProxyHost')?.value || '').trim();
  const port = Number($('bindingQmtProxyPort')?.value || 0);
  const username = String($('bindingQmtProxyUsername')?.value || '').trim();
  const password = String($('bindingQmtProxyPassword')?.value || '');
  const localPort = Number($('bindingQmtProxyLocalPort')?.value || 10800);
  const udpPolicy = $('bindingQmtProxyUdpPolicy')?.value === 'proxy' ? 'proxy' : 'direct';
  const bypass = String($('bindingQmtProxyBypass')?.value || '')
    .split(/[\s,;]+/).map((item) => item.trim()).filter(Boolean);
  if (enabled && (!host || !Number.isInteger(port) || port < 1 || port > 65535)) {
    setBindingQmtProxyOpen(true);
    setBindingNotice('启用代理时请填写有效的代理主机和端口。', 'error', { autoHide: false });
    revealBindingControl($('bindingQmtProxyHost'));
    $('bindingQmtProxyHost')?.focus();
    return null;
  }
  if (enabled && type === 'ssh' && (!Number.isInteger(localPort) || localPort < 1 || localPort > 65535)) {
    setBindingQmtProxyOpen(true);
    setBindingNotice('SSH 本地 SOCKS 端口必须是 1–65535 的整数。', 'error', { autoHide: false });
    revealBindingControl($('bindingQmtProxyLocalPort'));
    $('bindingQmtProxyLocalPort')?.focus();
    return null;
  }
  if (enabled && udpPolicy === 'proxy' && !['socks5', 'ssh'].includes(type)) {
    setBindingQmtProxyOpen(true);
    setBindingNotice('HTTP/HTTPS 代理不能承载原生 UDP，请选择 UDP 直连或 SOCKS5。', 'error', { autoHide: false });
    return null;
  }
  return {
    enabled, type, host, port, username, bypass, udp_policy: udpPolicy,
    local_bind_port: localPort,
    ...(password ? { password } : {}),
    ...( $('bindingQmtProxyClearPassword')?.checked ? { clear_password: true } : {}),
  };
}

function syncBindingForm() {
  const form = $('bindingForm');
  if (!form) return;
  const info = selectedAccountInfo();
  form.account_id.value = info.accountId || '';
  form.dataset.accountKey = info.accountKey || '';
  form.dataset.bridgeId = info.bridgeId || '';
  if (form.account_type) form.account_type.value = normalizeAccountType(info.accountType || 'STOCK');
  const config = info.config;
  fillBindingRuntimeSettings(config ? (config.qmt_runtime || {}) : undefined);
  fillBindingVmSettings(config?.qmt_vm);
  fillBindingWebhookSettings(config?.notification_webhook);
  fillBindingQmtProxySettings(config?.qmt_proxy);
  if (form.display_name) form.display_name.value = config ? String(config.display_name || config.account_name || '') : '';
  if (form.qmt_dir) form.qmt_dir.value = qmtDeploymentPath(config && config.qmt_dir ? config.qmt_dir : '');
  if (form.mode) form.mode.value = config && config.mode ? config.mode : DEFAULT_BINDING_MODE;
  if (form.qmt_trade_dir) form.qmt_trade_dir.value = qmtDeploymentPath(config && config.qmt_trade_dir ? config.qmt_trade_dir : '');
  syncAdvancedQmtDirField('bindingQmtTradeDir', form.mode ? form.mode.value : DEFAULT_BINDING_MODE);
  if (form.data_provider) form.data_provider.checked = !!(config && config.data_provider);
  if (form.enabled) form.enabled.checked = config ? accountConfigEnabled(config) : true;
  const routes = normalizeMarketRoutes(config || {});
  if (form.market_routing_enabled) form.market_routing_enabled.checked = isMarketRoutingEnabled(config || {});
  if (form.market_sh_qmt_dir) form.market_sh_qmt_dir.value = routes.SH.qmt_dir && !qmtDirsAreSame(routes.SH.qmt_dir, form.qmt_dir.value) ? qmtDeploymentPath(routes.SH.qmt_dir) : '';
  if (form.market_sh_bridge_id) form.market_sh_bridge_id.value = routes.SH.bridge_id || '';
  if (form.market_sh_position_account_id) form.market_sh_position_account_id.value = marketPositionAccountValue(routes.SH);
  if (form.market_sz_qmt_dir) form.market_sz_qmt_dir.value = routes.SZ.qmt_dir && !qmtDirsAreSame(routes.SZ.qmt_dir, form.qmt_dir.value) ? qmtDeploymentPath(routes.SZ.qmt_dir) : '';
  if (form.market_sz_bridge_id) form.market_sz_bridge_id.value = routes.SZ.bridge_id || '';
  if (form.market_sz_position_account_id) form.market_sz_position_account_id.value = marketPositionAccountValue(routes.SZ);
  if (form.qmt_auto_login) {
    const settings = defaultQmtAutoLoginSettings(config ? (config.qmt_auto_login || {}) : undefined);
    form.qmt_auto_login.checked = settings.enabled;
    renderBindingQmtRestartTimes(settings.restart_times);
    fillBindingQmtLoginCredentials(settings);
    syncBindingQmtAutoLoginSettingsVisibility();
  }
}

function closeBindingDialog() {
  const overlay = $('bindingDialogOverlay');
  if (!overlay) return;
  closeHelpTooltips();
  if (state.bindingPythonRuntimeCheckTimer) {
    window.clearTimeout(state.bindingPythonRuntimeCheckTimer);
    state.bindingPythonRuntimeCheckTimer = null;
  }
  state.bindingPythonRuntimeCheckToken += 1;
  resetQmtLoginPassword('binding');
  $('bindingWebhookUrl').value = '';
  $('bindingWebhookSecret').value = '';
  overlay.classList.add('hidden');
  overlay.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('binding-dialog-open');
}

function fillBindingForm(values = {}) {
  const form = $('bindingForm');
  if (!form) return;
  form.dataset.accountKey = values.accountKey || '';
  form.dataset.bridgeId = values.bridgeId || '';
  fillQmtStrategySettings('binding', values.qmtStrategy);
  fillBindingRuntimeSettings(values.qmtRuntime);
  fillBindingVmSettings(values.qmtVm);
  fillBindingWebhookSettings(values.notificationWebhook);
  fillBindingQmtProxySettings(values.qmtProxy);
  if (form.display_name) form.display_name.value = values.displayName || '';
  form.account_id.value = values.accountId || '';
  if (form.account_type) form.account_type.value = normalizeAccountType(values.accountType || 'STOCK');
  if (form.qmt_dir) form.qmt_dir.value = qmtDeploymentPath(values.qmtDir || '');
  if (form.mode) form.mode.value = values.mode || DEFAULT_BINDING_MODE;
  if (form.qmt_trade_dir) form.qmt_trade_dir.value = qmtDeploymentPath(values.qmtTradeDir || '');
  syncAdvancedQmtDirField('bindingQmtTradeDir', form.mode ? form.mode.value : DEFAULT_BINDING_MODE);
  if (form.data_provider) form.data_provider.checked = !!values.dataProvider;
  if (form.enabled) form.enabled.checked = configBool(values.enabled, true);
  const routes = normalizeMarketRoutes({ market_bridges: values.marketBridges || {} });
  if (form.market_routing_enabled) form.market_routing_enabled.checked = !!values.marketRoutingEnabled;
  if (form.market_sh_qmt_dir) form.market_sh_qmt_dir.value = routes.SH.qmt_dir && !qmtDirsAreSame(routes.SH.qmt_dir, form.qmt_dir.value) ? qmtDeploymentPath(routes.SH.qmt_dir) : '';
  if (form.market_sh_bridge_id) form.market_sh_bridge_id.value = routes.SH.bridge_id || '';
  if (form.market_sh_position_account_id) form.market_sh_position_account_id.value = marketPositionAccountValue(routes.SH);
  if (form.market_sz_qmt_dir) form.market_sz_qmt_dir.value = routes.SZ.qmt_dir && !qmtDirsAreSame(routes.SZ.qmt_dir, form.qmt_dir.value) ? qmtDeploymentPath(routes.SZ.qmt_dir) : '';
  if (form.market_sz_bridge_id) form.market_sz_bridge_id.value = routes.SZ.bridge_id || '';
  if (form.market_sz_position_account_id) form.market_sz_position_account_id.value = marketPositionAccountValue(routes.SZ);
  if (form.qmt_auto_login) {
    const settings = defaultQmtAutoLoginSettings(values.qmtAutoLogin);
    form.qmt_auto_login.checked = settings.enabled;
    renderBindingQmtRestartTimes(settings.restart_times);
    fillBindingQmtLoginCredentials(settings);
    syncBindingQmtAutoLoginSettingsVisibility();
  }
  syncBindingAutomationSummary();
}

// Keep the original controls in the same form so saving and editing retain all values.
function syncBindingMarketDirectories() {
  const form = $('bindingForm');
  if (!form) return;
  for (const market of ['Sh', 'Sz']) {
    const input = $(`bindingMarket${market}QmtDir`);
    if (input) input.closest('.legacy-market-directory').hidden = !input.value.trim()
      || qmtDirsAreSame(input.value, form.qmt_dir.value);
  }
}

function bindingRequiredFields() {
  const form = $('bindingForm');
  const enabled = $('bindingEnabled').checked;
  const autoLogin = $('bindingQmtAutoLogin').checked;
  const credentials = autoLogin && qmtAutoFillCredentials('binding');
  const proxy = $('bindingQmtProxyEnabled').checked;
  const webhook = $('bindingWebhookEnabled').checked;
  const webhookPanel = $('bindingWebhookSettings');
  const savedWebhook = webhookPanel.dataset.urlConfigured === 'true'
    && $('bindingWebhookProvider').value === webhookPanel.dataset.provider;
  return {
    bindingDisplayName: true,
    bindingAccountId: true,
    bindingQmtDir: true,
    bindingQmtTradeDir: enabled && isAdvancedTransportMode(form.mode.value),
    bindingQmtLoginAccount: credentials,
    bindingQmtLoginPassword: credentials && !canReuseQmtLoginPassword('binding',
      $('bindingQmtLoginAccount').value.trim(), $('bindingQmtDir').value),
    bindingQmtTimerInterval: form.mode.value !== 'socket',
    bindingQmtProxyHost: proxy,
    bindingQmtProxyPort: proxy,
    bindingQmtProxyLocalPort: proxy && $('bindingQmtProxyType').value === 'ssh',
    bindingWebhookUrl: webhook && !savedWebhook,
    bindingMacAddress: $('bindingInjectMac').checked,
  };
}

function syncBindingFieldRequirements() {
  const form = $('bindingForm');
  if (!form) return;
  syncBindingMarketDirectories();
  const requiredFields = bindingRequiredFields();
  form.querySelectorAll('.field').forEach((field) => {
    const control = field.querySelector('input:not([type=checkbox]), select, textarea');
    const label = field.querySelector(':scope > span, :scope > label');
    if (!control || !label) return;
    const required = !control.disabled && (requiredFields[control.id] ?? (control.tagName === 'SELECT'));
    control.required = required;
    control.setAttribute('aria-required', String(required));
    let badge = label.querySelector('.binding-field-requirement');
    if (!badge) {
      badge = document.createElement('small');
      badge.className = 'binding-field-requirement';
      label.append(badge);
    }
    badge.textContent = required ? '必填' : '选填';
    badge.classList.toggle('is-required', required);
  });
}

function validateBindingFieldsAfterEdit() {
  $('bindingForm').querySelectorAll('[aria-invalid="true"]').forEach(control => {
    if (control.disabled || ((!control.required || control.value.trim()) && control.validity.valid)) {
      control.removeAttribute('aria-invalid');
      const hint = control.closest('.field')?.querySelector('.binding-field-error');
      if (hint) hint.textContent = '';
    }
  });
}

function validateBindingFields() {
  syncBindingFieldRequirements();
  const form = $('bindingForm');
  const errors = [];
  form.querySelectorAll('input:not([type=checkbox]), select, textarea').forEach((control) => {
    if (control.disabled) return;
    const missing = control.required && !control.value.trim();
    const invalid = missing || !control.validity.valid;
    control.setAttribute('aria-invalid', String(invalid));
    const field = control.closest('.field');
    let hint = field?.querySelector('.binding-field-error');
    const label = field?.querySelector(':scope > span, :scope > label');
    const name = label ? Array.from(label.childNodes).filter(node => node.nodeType === Node.TEXT_NODE)
      .map(node => node.textContent).join('').replace(/（.*?）/g, '').trim() : '此项';
    const message = missing ? `请填写${name}` : `请检查${name}的格式或取值范围`;
    if (invalid && field) {
      if (!hint) {
        hint = document.createElement('small');
        hint.className = 'binding-field-error';
        hint.id = `${control.id}-error`;
        field.append(hint);
        const describedBy = control.getAttribute('aria-describedby') || '';
        control.setAttribute('aria-describedby', `${describedBy} ${hint.id}`.trim());
      }
      hint.textContent = message;
    } else if (hint) hint.textContent = '';
    if (invalid) errors.push({ control, message });
  });
  if ($('bindingEnabled').checked && isAdvancedTransportMode(form.mode.value)
      && form.qmt_dir.value.trim() && form.qmt_trade_dir.value.trim()
      && qmtDirsAreSame(form.qmt_dir.value, form.qmt_trade_dir.value)) {
    form.qmt_trade_dir.setAttribute('aria-invalid', 'true');
    errors.push({ control: form.qmt_trade_dir, message: '普通端和交易端必须选择不同的 QMT 安装目录' });
  }
  if (form.mode.value === 'lite_advanced' && $('bindingMarketRoutingEnabled').checked) {
    errors.push({ control: $('bindingMarketRoutingEnabled'), message: 'ctypes 高级模式使用两个 QMT，请关闭同账号独立市场路由' });
  }
  if (!errors.length) return true;
  setBindingNotice(`有 ${errors.length} 项需要完善：${errors.map(error => error.message).join('；')}。`, 'error', { autoHide: false });
  revealBindingControl(errors[0].control);
  errors[0].control.scrollIntoView({ block: 'center' });
  errors[0].control.focus({ preventScroll: true });
  return false;
}

function initBindingNavigation() {
  const form = $('bindingForm');
  if (!form || $('bindingNavigation')) return;
  const children = Array.from(form.children);
  const groups = [
    ['account', '账号与环境', '在这里填写账号、QMT 目录和登录信息，并检查运行环境。'],
    ['login', '启动与登录', '设置 QMT 启动、登录方式和交易日重启时间。'],
    ['market', '独立市场', '同一 QMT 内按沪、深两地中心绑定两套策略，共用主 QMT 目录。'],
    ['proxy', 'QMT 网络代理', '按需为此绑定配置网络代理。'],
    ['runtime', '调度与日志', '调整调度间隔，或在排查问题时开启桥接日志。'],
    ['webhook', '消息推送', '配置此资金账号的默认消息推送。'],
    ['other', '其他设置', '虚拟机、MAC 与共享行情等辅助设置。'],
  ];
  const nav = document.createElement('nav');
  nav.id = 'bindingNavigation';
  nav.className = 'binding-navigation';
  nav.setAttribute('aria-label', '绑定配置');
  const main = document.createElement('div');
  main.className = 'binding-workspace';
  const extra = document.createElement('details');
  extra.className = 'binding-navigation-extra';
  const summary = document.createElement('summary');
  summary.textContent = '更多设置';
  extra.append(summary);
  const panels = {};
  groups.forEach(([key, title, description], index) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.bindingPage = key;
    button.textContent = title;
    button.setAttribute('aria-controls', `bindingPage-${key}`);
    button.addEventListener('click', () => selectBindingPage(key));
    (index === 0 ? nav : extra).append(button);
    const panel = document.createElement('section');
    panel.id = `bindingPage-${key}`;
    panel.className = 'binding-page';
    panel.hidden = true;
    const heading = document.createElement('header');
    heading.className = 'binding-page-heading';
    const label = document.createElement('h3');
    label.id = `bindingPageTitle-${key}`;
    label.textContent = title;
    const hint = document.createElement('p');
    hint.textContent = description;
    heading.append(label, hint);
    panel.setAttribute('aria-labelledby', label.id);
    panel.append(heading);
    panels[key] = panel;
    main.append(panel);
  });
  nav.append(extra);
  children.forEach((child) => {
    if (child.id === 'bindingSaveStatus' || child.classList.contains('binding-dialog-actions')) return;
    let key = 'account';
    if (child.id === 'bindingPythonRuntimePanel') key = 'account';
    else if (child.id.startsWith('bindingQmtAutoLogin') || child.id === 'bindingQmtDependencies'
      || child.querySelector('#bindingQmtAutoLogin') || child.classList.contains('qmt-login-prerequisite')) key = 'login';
    else if (child.id === 'bindingQmtProxySettings') key = 'proxy';
    else if (child.id === 'bindingRuntimeSettings') key = 'runtime';
    else if (child.id === 'bindingWebhookSettings') key = 'webhook';
    else if (child.classList.contains('market-routing-panel')) { key = 'market'; child.open = true; }
    else if (child.id === 'bindingVmSettings' || child.querySelector('#bindingDataProvider')
      || child.querySelector('#bindingEnabled')) key = 'other';
    else if (child.id === 'bindingStrategySettings') key = 'login';
    else if (child.classList.contains('binding-script-preview')) key = 'other';
    panels[key].append(child);
  });
  form.prepend(nav, main);
  const directoryField = $('bindingQmtDir').closest('.field');
  const modeField = $('bindingMode').closest('.field');
  modeField.classList.remove('wide');
  panels.account.insertBefore(modeField, directoryField);
  panels.account.insertBefore($('bindingAdvancedTransportField'), directoryField);
  panels.account.insertBefore($('bindingStrategyRunMode').closest('.field'), directoryField);
  panels.account.insertBefore($('bindingQmtLoginEnvironment').closest('.field'), directoryField);
  const runtimePanel = $('bindingPythonRuntimePanel');
  panels.account.append($('bindingQmtTradeDirField'));
  panels.account.append($('bindingQmtLoginAccount').closest('.field'),
    $('bindingQmtLoginPassword').closest('.field'));
  const automation = document.createElement('p');
  automation.id = 'bindingAutomationSummary';
  automation.className = 'binding-automation-summary wide';
  automation.setAttribute('role', 'status');
  panels.account.append(automation, runtimePanel);
  form.classList.add('binding-form-navigated');
  form.noValidate = true;
  const updateRequirements = () => {
    syncBindingFieldRequirements();
    syncBindingAutomationSummary();
    if (form.dataset.validationAttempted === 'true') validateBindingFieldsAfterEdit();
  };
  form.addEventListener('input', updateRequirements);
  form.addEventListener('change', updateRequirements);
  form.addEventListener('invalid', (event) => revealBindingControl(event.target), true);
  selectBindingPage('account');
}

function selectBindingPage(key) {
  // Existing help links and restored drafts used a separate environment page.
  if (key === 'environment') key = 'account';
  document.querySelectorAll('#bindingForm .binding-page').forEach((panel) => {
    panel.hidden = panel.id !== `bindingPage-${key}`;
  });
  document.querySelectorAll('#bindingNavigation button').forEach((button) => {
    const selected = button.dataset.bindingPage === key;
    if (selected) {
      button.setAttribute('aria-current', 'step');
      const extra = button.closest('details');
      if (extra) extra.open = true;
    } else button.removeAttribute('aria-current');
  });
}

function syncBindingAutomationSummary() {
  const node = $('bindingAutomationSummary');
  if (!node) return;
  const settings = readBindingQmtAutoLoginSettings();
  const enabled = ['自动导入并管理策略'];
  if (settings.enabled) {
    enabled.push('自动启动 QMT');
    if (settings.restart_times.length) enabled.push(`交易日 ${settings.restart_times.join('、')} 重启`);
  }
  if ($('bindingStrategyAutorun')?.checked) enabled.push('策略自动运行');
  node.textContent = `已启用：${enabled.join(' · ')}。启动时间等选项可在“更多设置”调整。`;
}

function revealBindingControl(control) {
  const panel = control?.closest('.binding-page');
  if (panel) selectBindingPage(panel.id.replace('bindingPage-', ''));
  if (control?.closest('#bindingQmtProxyBody')) {
    syncBindingQmtProxySettings();
    setBindingQmtProxyOpen(true);
  }
  if (control?.closest('#bindingVmSettingsBody')) setBindingVmSettingsOpen(true);
}

function openBindingDialog(options = {}) {
  initBindingNavigation();
  window.CfquantBindingDrafts?.onOpen();
  delete $('bindingForm').dataset.validationAttempted;
  $('bindingForm').querySelectorAll('[aria-invalid]').forEach(control => control.removeAttribute('aria-invalid'));
  $('bindingForm').querySelectorAll('.binding-field-error').forEach(hint => { hint.textContent = ''; });
  window.setTimeout(syncBindingFieldRequirements, 0);
  selectBindingPage('account');
  const extraSettings = document.querySelector('#bindingNavigation details');
  if (extraSettings) extraSettings.open = false;
  const overlay = $('bindingDialogOverlay');
  const form = $('bindingForm');
  if (!overlay || !form) return;
  const accountKey = String(options.accountKey || '').trim();
  const config = accountKey ? findAccountConfigByKey(accountKey) : null;
  const accountId = String(options.accountId || (config && config.account_id) || '').trim();
  const accountType = normalizeAccountType(options.accountType || (config && config.account_type) || 'STOCK');
  const bridgeId = String(options.bridgeId || (config && config.bridge_id) || '').trim();
  const displayName = String(options.displayName || (config && (config.display_name || config.account_name)) || '').trim();
  fillBindingForm({
    accountKey,
    accountId,
    accountType,
    bridgeId,
    displayName,
    qmtDir: config && config.qmt_dir ? config.qmt_dir : (options.qmtDir || ''),
    qmtTradeDir: config && config.qmt_trade_dir ? config.qmt_trade_dir : (options.qmtTradeDir || ''),
    mode: config && config.mode ? config.mode : (options.mode || DEFAULT_BINDING_MODE),
    dataProvider: config ? !!config.data_provider : (options.dataProvider !== undefined
      ? !!options.dataProvider
      : configBool(options.enabled, true) && !Object.values(state.accountConfigs || {}).some(row => row && row.account_id)),
    enabled: config ? accountConfigEnabled(config) : configBool(options.enabled, true),
    marketRoutingEnabled: config ? isMarketRoutingEnabled(config) : !!options.marketRoutingEnabled,
    marketBridges: config ? normalizeMarketRoutes(config) : (options.marketBridges || {}),
    qmtStrategy: config ? (config.qmt_strategy || { enabled: false }) : undefined,
    qmtAutoLogin: config ? config.qmt_auto_login : options.qmtAutoLogin,
    qmtRuntime: config ? (config.qmt_runtime || {}) : options.qmtRuntime,
    qmtVm: config ? config.qmt_vm : options.qmtVm,
    qmtProxy: config ? config.qmt_proxy : options.qmtProxy,
    notificationWebhook: config ? config.notification_webhook : undefined,
  });
  const editing = !!accountId;
  const title = $('bindingDialogTitle');
  const subtitle = $('bindingDialogSubtitle');
  const hint = $('bindingDialogHint');
  if (title) title.textContent = editing ? '编辑账号绑定' : '添加账号绑定';
  if (subtitle) {
    subtitle.textContent = editing
      ? `${displayName || accountId} / ${accountTypeLabel(accountType)}`
      : '填写账号名称、资金账号、账户类型、运行模式和 QMT 目录。';
  }
  if (hint) {
    hint.textContent = bridgeId ? `内部通道：${bridgeId}` : '保存后自动分配内部通道';
  }
  overlay.classList.remove('hidden');
  overlay.setAttribute('aria-hidden', 'false');
  document.body.classList.add('binding-dialog-open');
  state.bindingPythonRuntime = null;
  state.bindingPythonRuntimeChoice = '';
  state.bindingPythonRuntimeChoiceManual = false;
  state.bindingPythonRuntimeChoiceDirty = false;
  state.bindingPythonRuntimeContext = '';
  if (!state.bindingPythonRuntimeJobId) {
    state.bindingPythonRuntimeProgress = null;
  }
  renderBindingPythonRuntimeStatus();
  scheduleBindingPythonRuntimeCheck(0);
  if (state.bindingPythonRuntimeJobId) pollBindingPythonRuntimeJob(state.bindingPythonRuntimeJobId);
  form.dataset.displayOnlyEligible = config && accountKey ? 'true' : 'false';
  const markBindingChange = event => {
    if (event.target !== form.display_name) form.dataset.displayOnlyEligible = 'false';
  };
  form.oninput = markBindingChange;
  form.onchange = markBindingChange;
  form.onclick = event => {
    if (event.target.closest('#bindingWebhookClearBtn, #bindingQmtProxyClearPassword, #bindingQmtPasswordClear')) {
      form.dataset.displayOnlyEligible = 'false';
    }
  };
  window.setTimeout(() => form.account_id && form.account_id.focus(), 0);
}

function selectAccountPair(accountId, bridgeId, accountType = 'STOCK', accountKey = '') {
  if (accountId) {
    state.accountId = accountId;
    state.accountType = normalizeAccountType(accountType);
    state.accountKey = accountKey || makeAccountKey(accountId, state.accountType, bridgeId || state.defaultBridgeId || 'default');
    renderAccountSelect();
    selectedAccount();
    applyAccountPair(state.accountKey);
  }
  if (!accountId && bridgeId && $('bridgeSelect') && bridgeOptionExists(bridgeId)) {
    $('bridgeSelect').value = bridgeId;
    selectedBridge();
  }
  syncBindingForm();
  resetSelectionState();
  refreshTestsIfVisible();
  restartOrderCallbackSocket();
  refreshStatus().catch((error) => log('账号配置状态刷新失败', { error: error.message }));
  refreshAccount('asset,positions').catch((error) => logRequestError('账号配置资产刷新失败', error));
  refreshAccount('orders', { force: true, subscribe: false }).catch((error) => logRequestError('账号配置委托刷新失败', error));
  refreshAccount('trades').catch((error) => logRequestError('账号配置成交刷新失败', error));
}

function renderBridgeConfigList() {
  const list = $('bridgeConfigList');
  if (!list) return;
  const bridges = state.bridges || {};
  const envBridgeIds = new Set(Object.keys(state.envBridges || {}));
  list.innerHTML = '';
  Object.entries(bridges).forEach(([bridgeId, bridge]) => {
    const row = document.createElement('div');
    row.className = 'config-row';
    const label = document.createElement('div');
    label.className = 'config-info';
    const strong = document.createElement('strong');
    strong.textContent = `${plain(bridge.name || bridgeId)} (${plain(bridgeId)})`;
    label.appendChild(strong);
    const channels = bridge.channels || {};
    const summary = document.createElement('div');
    summary.className = 'config-summary';
    const normalLine = document.createElement('small');
    normalLine.textContent = `普通通道：${channels.normal || '--'}`;
    const tradeLine = document.createElement('small');
    tradeLine.textContent = `极速通道：${channels.trade || '--'}`;
    const normalDirLine = document.createElement('small');
    normalDirLine.textContent = bridge.python_dir ? `普通 QMT 目录：${bridge.python_dir}` : '普通 QMT 目录未设置';
    const tradeDirLine = document.createElement('small');
    tradeDirLine.textContent = bridge.python_dir ? `极速交易端目录：${bridge.python_dir}` : '极速交易端目录未设置';
    summary.appendChild(normalLine);
    summary.appendChild(tradeLine);
    summary.appendChild(normalDirLine);
    summary.appendChild(tradeDirLine);
    label.appendChild(summary);
    const editBtn = document.createElement('button');
    editBtn.type = 'button';
    editBtn.textContent = '编辑';
    editBtn.dataset.action = 'edit';
    editBtn.dataset.bridgeId = bridgeId;
    row.appendChild(label);
    row.appendChild(editBtn);
    if (!envBridgeIds.has(bridgeId)) {
      const deleteBtn = document.createElement('button');
      deleteBtn.type = 'button';
      deleteBtn.textContent = '删除';
      deleteBtn.dataset.action = 'delete';
      deleteBtn.dataset.bridgeId = bridgeId;
      row.appendChild(deleteBtn);
    }
    list.appendChild(row);
  });
}

function fillBridgeForm(bridgeId) {
  const bridge = (state.bridges || {})[bridgeId];
  if (!bridge) return;
  const form = $('bridgeForm');
  form.id.value = bridgeId;
  form.name.value = bridge.name || bridgeId;
  form.python_dir.value = bridge.python_dir || '';
}

async function submitBridgeForm(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const body = {
    id: form.id.value.trim(),
    name: form.name.value.trim(),
    python_dir: form.python_dir.value.trim(),
    channels: {},
  };
  try {
    const data = await api('/api/bridges', { method: 'POST', body: JSON.stringify(body) });
    if (data.bridges) state.bridges = data.bridges;
    renderBridgeConfigList();
    await refreshConfig();
    log('桥接端已保存', { bridge_id: body.id });
  } catch (error) {
    log('桥接端保存失败', { error: error.message });
  }
}

function bindingQmtProcessTargetsFromForm(form = $('bindingForm')) {
  if (!form) return [];
  const entries = [
    ['QMT', form.qmt_dir && form.qmt_dir.value],
    ['交易端 QMT', form.qmt_trade_dir && form.qmt_trade_dir.value],
    ['SH QMT', form.market_sh_qmt_dir && form.market_sh_qmt_dir.value],
    ['SZ QMT', form.market_sz_qmt_dir && form.market_sz_qmt_dir.value],
  ];
  const seen = new Set();
  return entries.map(([label, value]) => ({ label, path: qmtDeploymentPath(value || '') }))
    .filter((item) => item.path && !seen.has(item.path.toLowerCase()) && seen.add(item.path.toLowerCase()));
}

function renderBindingQmtProcessStatus(results = []) {
  const status = $('bindingQmtProcessStatus');
  const tradeStatus = $('bindingQmtTradeProcessStatus');
  const running = results.filter((item) => item.running);
  const errors = results.filter((item) => item.error);
  const text = results.length
    ? results.map((item) => {
      const prefix = item.label ? `${item.label}: ` : '';
      if (item.error) return `${prefix}无法定位 XtItClient.exe（${item.error}）`;
      if (item.running) return `${prefix}正在运行，PID ${item.pids.join(', ')}`;
      return `${prefix}未检测到运行中的 QMT`;
    }).join('；')
    : '输入目录后将检测对应 QMT 进程和 PID。';
  if (status) status.textContent = text;
  if (tradeStatus) tradeStatus.textContent = running.length ? `检测到运行中的 QMT：${running.map((item) => item.pids.join(', ')).join(', ')}` : '';
  return { running, errors };
}

async function checkBindingQmtProcesses(targets = bindingQmtProcessTargetsFromForm()) {
  const token = ++state.bindingQmtProcessCheckToken;
  state.bindingQmtProcessCheckInFlight = true;
  try {
    const results = await Promise.all(targets.map(async (target) => {
      try {
        const data = await api(`/api/qmt/processes?qmt_dir=${encodeURIComponent(target.path)}`);
        return { ...data, label: target.label };
      } catch (error) {
        return { qmt_dir: target.path, label: target.label, error: error.message, running: false, pids: [], processes: [] };
      }
    }));
    if (token === state.bindingQmtProcessCheckToken) renderBindingQmtProcessStatus(results);
    return results;
  } finally {
    if (token === state.bindingQmtProcessCheckToken) state.bindingQmtProcessCheckInFlight = false;
  }
}

function clearBindingQmtProcessAutoClose() {
  if (state.bindingQmtProcessAutoCloseTimer) clearTimeout(state.bindingQmtProcessAutoCloseTimer);
  if (state.bindingQmtProcessCountdownTimer) clearInterval(state.bindingQmtProcessCountdownTimer);
  state.bindingQmtProcessAutoCloseTimer = null;
  state.bindingQmtProcessCountdownTimer = null;
  state.bindingQmtProcessAutoCloseDeadline = 0;
}

function closeBindingQmtProcessPrompt(result) {
  clearBindingQmtProcessAutoClose();
  state.bindingQmtProcessStopping = false;
  state.bindingQmtProcessStatusOverride = false;
  const overlay = $('bindingQmtProcessOverlay');
  if (overlay) {
    overlay.classList.add('hidden');
    overlay.setAttribute('aria-hidden', 'true');
  }
  document.body.classList.remove('binding-dialog-open');
  const resolver = state.bindingQmtProcessResolver;
  state.bindingQmtProcessResolver = null;
  state.bindingQmtProcessPromptResults = [];
  if (resolver) resolver(result);
}

function showBindingQmtProcessPrompt(results, options = {}) {
  clearBindingQmtProcessAutoClose();
  state.bindingQmtProcessStopping = false;
  state.bindingQmtProcessDeferStop = !!options.deferStop;
  const overlay = $('bindingQmtProcessOverlay');
  const title = $('bindingQmtProcessTitle');
  const subtitle = overlay && overlay.querySelector('.binding-dialog-head span');
  const stopButton = $('bindingQmtProcessStopContinueBtn');
  const cancelButton = $('bindingQmtProcessCancelBtn');
  const status = $('bindingQmtProcessPromptStatus');
  if (!overlay) return Promise.resolve(false);
  const updating = options.purpose === 'update';
  if (title) title.textContent = updating ? '更新前检测到 QMT 正在运行' : '检测到 QMT 正在运行';
  if (subtitle) subtitle.textContent = updating
    ? '完整版本更新会替换 QMT 核心和托管策略，请先关闭对应目录的 QMT。'
    : '保存后统一部署并重启 QMT，该目录下所有账号和策略会短暂断开。';
  if (stopButton) stopButton.textContent = updating ? '关闭 QMT 并继续更新' : options.deferStop ? '保存并重启 QMT' : '关闭 QMT 并继续';
  if (cancelButton) cancelButton.textContent = updating ? '取消更新' : '取消保存';
  state.bindingQmtProcessPromptResults = results || [];
  const running = results.filter((item) => item.running);
  const renderCountdown = () => {
    if (!status || state.bindingQmtProcessStopping || state.bindingQmtProcessStatusOverride) return;
    const seconds = Math.max(0, Math.ceil((state.bindingQmtProcessAutoCloseDeadline - Date.now()) / 1000));
    const details = running.map((item) => {
      const accounts = (item.affected_accounts || []).map(row => `${row.display_name || row.account_id}（${row.account_type || 'STOCK'}）`).join('、');
      return `${item.label || 'QMT'} PID ${item.pids.join(', ')}${accounts ? `，受影响账号：${accounts}` : ''}`;
    }).join('；');
    status.textContent = `${details}${details ? '；' : ''}${seconds} 秒后${options.deferStop ? '自动保存并重启 QMT' : '自动关闭 QMT 并继续'}`;
  };
  state.bindingQmtProcessAutoCloseDeadline = Date.now() + 20000;
  renderCountdown();
  overlay.classList.remove('hidden');
  overlay.setAttribute('aria-hidden', 'false');
  document.body.classList.add('binding-dialog-open');
  state.bindingQmtProcessCountdownTimer = setInterval(renderCountdown, 1000);
  state.bindingQmtProcessAutoCloseTimer = setTimeout(() => {
    state.bindingQmtProcessAutoCloseTimer = null;
    stopBindingQmtProcessesAndContinue();
  }, 20000);
  return new Promise((resolve) => { state.bindingQmtProcessResolver = resolve; });
}

async function stopBindingQmtProcessesAndContinue() {
  if (state.bindingQmtProcessStopping) return;
  if (state.bindingQmtProcessDeferStop) {
    closeBindingQmtProcessPrompt({ auto_close_qmt: true });
    return;
  }
  state.bindingQmtProcessStopping = true;
  state.bindingQmtProcessStatusOverride = false;
  clearBindingQmtProcessAutoClose();
  const running = (state.bindingQmtProcessPromptResults || []).filter((item) => item.running && item.qmt_dir);
  const status = $('bindingQmtProcessPromptStatus');
  const button = $('bindingQmtProcessStopContinueBtn');
  if (!running.length) {
    closeBindingQmtProcessPrompt(true);
    return;
  }
  if (button) button.disabled = true;
  if (status) status.textContent = `正在关闭 QMT：PID ${running.flatMap((item) => item.pids || []).join(', ')}`;
  try {
    const data = await api('/api/qmt/processes/stop', {
      method: 'POST',
      body: JSON.stringify({ targets: running.map((item) => ({ qmt_dir: item.qmt_dir })) }),
    });
    const remaining = (data.targets || []).filter((item) => item.after && item.after.running);
    if (remaining.length) {
      state.bindingQmtProcessStopping = false;
      if (status) status.textContent = remaining.map((item) => `${item.qmt_dir}：仍在运行，PID ${(item.after.pids || []).join(', ')}`).join('；');
      return;
    }
    state.bindingQmtRestartTargets = running.map((item) => ({ label: item.label || 'QMT', qmt_dir: item.qmt_dir }));
    closeBindingQmtProcessPrompt({ stopped: true });
  } catch (error) {
    state.bindingQmtProcessStopping = false;
    if (status) status.textContent = `关闭 QMT 失败：${error.message}`;
  } finally {
    if (button) button.disabled = false;
  }
}

async function restartBindingQmtProcessesAfterSave() {
  const targets = state.bindingQmtRestartTargets || [];
  state.bindingQmtRestartTargets = [];
  if (!targets.length) return null;
  try {
    const data = await api('/api/qmt/processes/start', {
      method: 'POST',
      body: JSON.stringify({ targets }),
    });
    log('QMT 已自动重启', { targets: data.targets || [] });
    return data;
  } catch (error) {
    setBindingNotice(`绑定已保存，但 QMT 自动重启失败：${error.message}`, 'warn', { autoHide: false });
    log('QMT 自动重启失败', { error: error.message });
    return null;
  }
}

async function recheckBindingQmtProcesses() {
  state.bindingQmtProcessStatusOverride = true;
  const targets = (state.bindingQmtProcessPromptResults || []).map((item) => ({
    label: item.label, path: item.qmt_dir,
  })).filter((item) => item.path);
  const results = await checkBindingQmtProcesses(targets);
  if (results.some((item) => item.error)) {
    const status = $('bindingQmtProcessPromptStatus');
    if (status) status.textContent = results.filter((item) => item.error).map((item) => item.error).join('；');
    return;
  }
  if (results.some((item) => item.running)) {
    const status = $('bindingQmtProcessPromptStatus');
    if (status) status.textContent = results.filter((item) => item.running).map((item) => `${item.label || 'QMT'}：仍在运行，PID ${item.pids.join(', ')}`).join('；');
    return;
  }
  closeBindingQmtProcessPrompt(true);
}

async function ensureBindingQmtStopped(targets, options = {}) {
  const results = await checkBindingQmtProcesses(targets);
  const errors = results.filter((item) => item.error);
  if (errors.length && options.failOnError) throw new Error(`QMT 检测失败：${errors.map((item) => item.error).join('；')}`);
  if (!results.some((item) => item.running)) return true;
  return showBindingQmtProcessPrompt(results.map((item, index) => ({
    ...item, qmt_dir: item.qmt_dir || targets[index].path,
  })), options);
}

function bindingPythonRuntimeTargets() {
  const form = $('bindingForm');
  const accountId = form?.account_id?.value.trim() || '';
  const targets = [{ role: 'normal', label: '普通端', qmtDir: qmtDeploymentPath(form?.qmt_dir?.value || ''), accountId }];
  if (isAdvancedTransportMode(form?.mode?.value)) {
    targets.push({ role: 'trade', label: '交易端', qmtDir: qmtDeploymentPath(form?.qmt_trade_dir?.value || ''), accountId });
  }
  return targets;
}

function bindingPythonRuntimeTargetKey(target) {
  return JSON.stringify([target.qmtDir.replace(/\\/g, '/').replace(/\/$/, '').toLowerCase(), target.accountId]);
}

function storeBindingPythonRuntimeContext() {
  if (!state.bindingPythonRuntimeContext) return;
  const cached = reconcileBindingPythonRuntimeContext(state.bindingPythonRuntimeContext, {
    status: state.bindingPythonRuntime, choice: state.bindingPythonRuntimeChoice,
    manual: state.bindingPythonRuntimeChoiceManual,
    dirty: state.bindingPythonRuntimeChoiceDirty, deferred: state.bindingPythonRuntimeDeferred,
    error: state.bindingPythonRuntimeError,
  });
  state.bindingPythonRuntimeChoiceDirty = !!cached.dirty;
  state.bindingPythonRuntimeDeferred = !!cached.deferred;
  state.bindingPythonRuntimeContexts[state.bindingPythonRuntimeContext] = cached;
}

function restoreBindingPythonRuntimeContext(context) {
  storeBindingPythonRuntimeContext();
  const cached = state.bindingPythonRuntimeContexts[context] || {};
  state.bindingPythonRuntimeContext = context;
  state.bindingPythonRuntime = cached.status || null;
  state.bindingPythonRuntimeChoice = cached.choice || '';
  state.bindingPythonRuntimeChoiceManual = !!cached.manual;
  state.bindingPythonRuntimeChoiceDirty = !!cached.dirty;
  state.bindingPythonRuntimeDeferred = !!cached.deferred;
  state.bindingPythonRuntimeError = cached.error || null;
}

function bindingPythonRuntimeFormValues() {
  const targets = bindingPythonRuntimeTargets();
  const role = $('bindingPythonRuntimeTarget')?.value;
  return targets.find(target => target.role === role) || targets[0];
}

function renderBindingPythonRuntimeTargets() {
  const targets = bindingPythonRuntimeTargets();
  const selector = $('bindingPythonRuntimeTarget');
  $('bindingPythonRuntimeTargetField')?.classList.toggle('hidden', targets.length < 2);
  if (selector) selector.disabled = !!state.bindingPythonRuntimeJobId;
  const summary = $('bindingPythonRuntimeTargets');
  if (!summary) return;
  summary.hidden = targets.length < 2;
  summary.replaceChildren();
  targets.forEach(target => {
    const context = bindingPythonRuntimeTargetKey(target);
    const cached = context === state.bindingPythonRuntimeContext
      ? { status: state.bindingPythonRuntime, error: state.bindingPythonRuntimeError, dirty: state.bindingPythonRuntimeChoiceDirty }
      : state.bindingPythonRuntimeContexts[context] || {};
    const binding = bindingPythonRuntimeBinding(cached.status);
    const installed = Object.values(binding.runtimes || {}).some(runtime => runtime.installed);
    const message = state.bindingPythonRuntimeJobId && context === state.bindingPythonRuntimeJobContext ? '正在下载或配置运行库'
      : !target.qmtDir ? '未填写目录' : cached.error ? '检测失败，请选择此端重试'
      : cached.dirty ? '所选执行器尚未应用'
      : !cached.status ? '待检测' : binding.state === 'ready' && binding.runtimes?.[binding.selected_runtime]?.installed
        ? '已就绪' : installed ? '运行库已安装，需确认执行器配置' : '运行库未安装';
    const row = document.createElement('div');
    row.textContent = `${target.label}：${message} · ${target.qmtDir || '请填写目录'}`;
    summary.append(row);
  });
}

function bindingPythonRuntimeContextKey() {
  return bindingPythonRuntimeTargetKey(bindingPythonRuntimeFormValues());
}

function bindingPythonRuntimeName(runtime) {
  return runtime === 'py312' ? 'Python 3.12' : 'Python 3.6';
}

function closeBindingPythonRuntimeSocket() {
  if (state.bindingPythonRuntimeSocket) {
    try {
      state.bindingPythonRuntimeSocket.close();
    } catch (error) {
      // Ignore a stale socket while the binding dialog is being closed.
    }
  }
  state.bindingPythonRuntimeSocket = null;
}

function clearBindingPythonRuntimePoll() {
  if (state.bindingPythonRuntimePollTimer) {
    window.clearInterval(state.bindingPythonRuntimePollTimer);
    state.bindingPythonRuntimePollTimer = null;
  }
}

function bindingPythonRuntimeBinding(status = state.bindingPythonRuntime) {
  return status && status.binding ? status.binding : (status || {});
}

function preferredBindingPythonRuntime(status) {
  const binding = bindingPythonRuntimeBinding(status);
  if (['py36', 'py312'].includes(binding.pending_runtime)
      && (binding.pending_runtime === 'py36' || binding.py312_supported)) return binding.pending_runtime;
  if (binding.py312_supported && binding.runtimes?.py312?.installed) return 'py312';
  if (binding.runtimes?.py36?.installed) return 'py36';
  return binding.py312_supported ? 'py312' : 'py36';
}

function bindingPythonRuntimeSelection(status, runtime) {
  const binding = bindingPythonRuntimeBinding(status);
  const installed = !!binding.runtimes?.[runtime]?.installed;
  return {
    ready: installed && binding.selected_runtime === runtime && binding.state === 'ready'
      && (!binding.configured_runtime || binding.configured_runtime === runtime),
    installedBeforeLogin: installed && binding.state === 'account_config_missing' && !binding.config_exists,
  };
}

function reconcileBindingPythonRuntimeContext(context, cached) {
  if (!cached.status || cached.error
      || (state.bindingPythonRuntimeJobId && state.bindingPythonRuntimeJobContext === context)) return cached;
  const { ready, installedBeforeLogin } = bindingPythonRuntimeSelection(cached.status, cached.choice);
  // No account config can be switched before its first login. Match the
  // panel's save-first workflow for preinstalled libraries as well as downloads.
  if (ready || installedBeforeLogin) return { ...cached, dirty: false, deferred: installedBeforeLogin };
  if (cached.deferred && bindingPythonRuntimeBinding(cached.status).config_exists) {
    return { ...cached, dirty: true, deferred: false };
  }
  return cached;
}

function renderBindingPythonRuntimeProgress() {
  const wrap = $('bindingPythonRuntimeProgressWrap');
  const bar = $('bindingPythonRuntimeProgressBar');
  const meta = $('bindingPythonRuntimeProgressMeta');
  const text = $('bindingPythonRuntimeProgressText');
  const event = state.bindingPythonRuntimeProgress;
  if (!wrap || !bar || !meta || !text) return;
  if (!event || state.bindingPythonRuntimeJobContext !== bindingPythonRuntimeContextKey()) {
    wrap.classList.add('hidden');
    text.textContent = '';
    return;
  }
  wrap.classList.remove('hidden');
  const data = event.data && typeof event.data === 'object' ? event.data : event;
  const stage = downloadEventStage(event);
  const phase = ['done', 'error'].includes(stage) ? stage : data.phase || stage || 'progress';
  const phaseHasPercent = ['download', 'downloading', 'download_verified', 'installed'].includes(phase);
  const rawPercent = Number(data.percent);
  const percent = phase === 'done' ? 100 : (phaseHasPercent && Number.isFinite(rawPercent)
    ? Math.max(0, Math.min(100, rawPercent)) : null);
  const done = Number(data.bytes_done ?? data.done ?? 0);
  const total = Number(data.bytes_total ?? data.total ?? 0);
  const speed = Number(data.speed || 0);
  const eta = data.eta == null ? NaN : Number(data.eta);
  bar.style.width = percent === null ? '' : `${percent.toFixed(0)}%`;
  bar.classList.toggle('is-indeterminate', percent === null && !['installed', 'download_verified', 'done', 'error'].includes(phase));
  bar.classList.toggle('is-done', phase === 'done');
  bar.classList.toggle('is-error', phase === 'error');
  const bytes = total > 0 ? `，${(done / 1048576).toFixed(1)} / ${(total / 1048576).toFixed(1)} MB` : '';
  const speedText = speed > 0 ? `，${(speed / 1048576).toFixed(2)} MB/s` : '';
  const etaText = Number.isFinite(eta) && eta >= 0 ? `，剩余约 ${Math.ceil(eta)} 秒` : '';
  const phaseText = ({ queued: '排队中', download: '下载中', downloading: '下载中', download_verified: '下载校验完成',
    extract: '解压安装中', installing: '安装中', installed: '安装完成，等待切换', reusing: '使用已安装运行库',
    activating: '配置执行器', restarting: '重启 QMT', done: '已完成', error: '任务失败' })[phase] || '处理中';
  meta.textContent = `${phaseText}${percent === null ? '' : `，${percent.toFixed(0)}%`}${bytes}${speedText}${etaText}`;
  const deferred = state.bindingPythonRuntimeDeferred || !!data.result?.account_config_required;
  text.textContent = data.error || (phase === 'done'
    ? (deferred ? '运行库已安装，可以保存绑定；所选版本将在首次登录生成配置并正常退出后自动应用，再次启动时生效' : '执行器已配置，QMT 重启流程已完成')
    : phaseText);
}

function renderBindingPythonRuntimeStatus(status = state.bindingPythonRuntime, error = null) {
  if (state.bindingPythonRuntimeContext === bindingPythonRuntimeContextKey()) storeBindingPythonRuntimeContext();
  renderBindingPythonRuntimeTargets();
  const statusNode = $('bindingPythonRuntimeStatus');
  const hint = $('bindingPythonRuntimeHint');
  const button = $('bindingPythonRuntimeDownloadBtn');
  const select = $('bindingPythonRuntimeSelect');
  const choiceHint = $('bindingPythonRuntimeChoiceHint');
  if (!statusNode || !hint || !button || !select || !choiceHint) return;
  const { qmtDir, accountId } = bindingPythonRuntimeFormValues();
  const validContext = state.bindingPythonRuntimeContext === bindingPythonRuntimeContextKey();
  if (!validContext) status = null;
  error = error || (validContext && state.bindingPythonRuntimeError);
  const binding = bindingPythonRuntimeBinding(status);
  const detected = !!(status && binding.runtimes);
  const available = detected && binding.py312_supported ? ['py312', 'py36'] : ['py36'];
  const runtime = available.includes(state.bindingPythonRuntimeChoice)
    ? state.bindingPythonRuntimeChoice : preferredBindingPythonRuntime(status);
  const options = available.map(value => `<option value="${value}">${bindingPythonRuntimeName(value)}</option>`).join('');
  if (select.innerHTML !== options) select.innerHTML = options;
  select.value = runtime;
  const selected = binding.runtimes?.[runtime] || {};
  const running = !!state.bindingPythonRuntimeJobId;
  const checking = state.bindingPythonRuntimeChecking;
  select.disabled = !detected || checking || running || available.length === 1;
  const missingAccountConfig = binding.state === 'account_config_missing' && !binding.config_exists;
  const canApply = detected && !error && !!qmtDir && !!accountId
    && (binding.config_exists || missingAccountConfig)
    && binding.state !== 'account_config_unreadable';
  const { ready, installedBeforeLogin } = bindingPythonRuntimeSelection(status, runtime);
  button.disabled = !canApply || ready || installedBeforeLogin || checking || running;
  button.textContent = running ? 'Python 库任务进行中...' : (ready ? `${bindingPythonRuntimeName(runtime)} 已就绪`
    : missingAccountConfig ? (selected.installed ? `已安装 ${bindingPythonRuntimeName(runtime)}，登录后应用`
      : `下载 ${bindingPythonRuntimeName(runtime)}（登录后应用）`)
      : selected.installed ? `切换到 ${bindingPythonRuntimeName(runtime)} 并重启 QMT`
        : `下载并使用 ${bindingPythonRuntimeName(runtime)}`);
  choiceHint.textContent = '自动优先选择可用的 Python 3.12，否则使用 Python 3.6。需要安装或切换时，点击下方按钮应用。';
  if (error) {
    statusNode.textContent = `检测失败：${error.message || error}`;
    hint.textContent = '检测失败不会阻止保存绑定，请检查目录后重试。';
    select.disabled = true;
    renderBindingPythonRuntimeProgress();
    return;
  }
  if (!qmtDir) {
    statusNode.textContent = '填写 QMT 目录后自动检测版本和 Python 库。';
    hint.textContent = '仅读取本机文件，不会上传账号或目录。';
    renderBindingPythonRuntimeProgress();
    return;
  }
  if (checking || !detected) {
    statusNode.textContent = checking ? '正在检测 QMT 版本和本地 Python 库...' : '尚未完成版本检测';
    hint.textContent = '正在自动选择可用环境：优先 Python 3.12，不可用时使用 Python 3.6。';
    renderBindingPythonRuntimeProgress();
    return;
  }
  const versionText = binding.qmt_version ? `QMT ${binding.qmt_version}` : 'QMT 版本未知';
  if (binding.state === 'account_config_ambiguous') {
    statusNode.textContent = `${versionText}，资金账号对应多个 QMT 登录用户，无法唯一确定 Python 配置。`;
    choiceHint.textContent = '请确认实际使用的 QMT 登录用户；不会自动选择或修改其他用户的执行器。';
    renderBindingPythonRuntimeProgress();
    return;
  }
  const libraryText = selected.installed ? (ready ? '已安装并配置'
    : installedBeforeLogin ? '已安装，登录后应用' : '已安装，等待切换') : '尚未安装';
  statusNode.textContent = `${versionText}，所选 ${bindingPythonRuntimeName(runtime)}：${libraryText}。`;
  hint.textContent = binding.py312_supported ? '优先使用已安装的 Python 3.12；仅安装 Python 3.6 时自动沿用。均未安装时优先准备 Python 3.12。'
    : binding.qmt_version ? '此 QMT 仅提供 Python 3.6。' : '未识别到可靠的 QMT 版本，暂时仅提供 Python 3.6。';
  if (!canApply) {
    choiceHint.textContent = !accountId ? '填写账号后可配置执行器；请使用已在此 QMT 登录过的账号。'
      : '未找到可读的账号配置，请先在该 QMT 登录此账号一次，再重新检测。';
  } else if (missingAccountConfig) {
    choiceHint.textContent = installedBeforeLogin ? '运行库已安装，可以保存绑定；首次自动登录后会正常退出、应用所选 Python 版本并再次启动。手动登录时，请完成登录并正常退出，再从绑定页面启动。'
      : '账号尚未在此 QMT 登录，可先下载运行库；保存绑定后会记住所选版本，在首次登录生成配置后自动应用。';
  } else if (binding.selected_runtime) {
    choiceHint.textContent = `当前配置：${bindingPythonRuntimeName(binding.selected_runtime)}。`
      + (ready ? '已就绪。' : '点击下方按钮应用所选执行器，完成后会重启此 QMT。');
  }
  if (running && state.bindingPythonRuntimeJobContext !== bindingPythonRuntimeContextKey()) {
    choiceHint.textContent = '另一个 QMT 的 Python 库任务正在执行，请等待完成后再操作。';
  }
  renderBindingPythonRuntimeProgress();
}

function bindingPythonRuntimeProgressEvent(event) {
  if (!event || !state.bindingPythonRuntimeJobId || downloadEventJobId(event) !== state.bindingPythonRuntimeJobId) return;
  state.bindingPythonRuntimeProgress = event;
  const stage = downloadEventStage(event);
  if (stage === 'done') {
    clearBindingPythonRuntimePoll();
    closeBindingPythonRuntimeSocket();
    if (state.bindingPythonRuntimeJobContext === bindingPythonRuntimeContextKey()) {
      state.bindingPythonRuntimeChoice = state.bindingPythonRuntimeJobRuntime;
      state.bindingPythonRuntimeChoiceManual = true;
      state.bindingPythonRuntimeDeferred = !!event.data?.result?.account_config_required;
      state.bindingPythonRuntimeChoiceDirty = !state.bindingPythonRuntimeDeferred;
      // Completion is authoritative even if the following disk check is slow.
      const binding = bindingPythonRuntimeBinding();
      const runtime = state.bindingPythonRuntimeJobRuntime;
      if (event.data?.result?.installed?.installed && binding.runtimes?.[runtime]) {
        binding.runtimes[runtime].installed = true;
      }
    }
    state.bindingPythonRuntimeJobId = '';
    renderBindingPythonRuntimeStatus(state.bindingPythonRuntime);
    scheduleBindingPythonRuntimeCheck(250);
  } else if (['error', 'failed', 'fail'].includes(stage)) {
    clearBindingPythonRuntimePoll();
    closeBindingPythonRuntimeSocket();
    state.bindingPythonRuntimeJobId = '';
    renderBindingPythonRuntimeStatus(state.bindingPythonRuntime);
  } else {
    renderBindingPythonRuntimeStatus(state.bindingPythonRuntime);
  }
}

function handleBindingPythonRuntimeSocketPayload(payload) {
  if (!payload || payload.type === 'hello') return;
  if (payload.type === 'history' && Array.isArray(payload.events)) {
    payload.events.slice().reverse().forEach((event) => bindingPythonRuntimeProgressEvent(event));
  } else if (payload.type === 'callback' && payload.event) {
    bindingPythonRuntimeProgressEvent(payload.event);
  }
}

function startBindingPythonRuntimeSocket(jobId, body) {
  closeBindingPythonRuntimeSocket();
  const params = new URLSearchParams({ event_prefix: DOWNLOAD_EVENT_PREFIX, job_id: jobId });
  if (body.account_id) params.set('account_id', body.account_id);
  const socket = new WebSocket(apiWsUrl(`/ws/callbacks?${params.toString()}`));
  state.bindingPythonRuntimeSocket = socket;
  socket.onmessage = (event) => {
    if (state.bindingPythonRuntimeSocket !== socket) return;
    try {
      handleBindingPythonRuntimeSocketPayload(JSON.parse(event.data));
    } catch (error) {
      // The job polling fallback still reports progress if a proxy sends a non-JSON frame.
    }
  };
  socket.onclose = () => {
    if (state.bindingPythonRuntimeSocket === socket) state.bindingPythonRuntimeSocket = null;
  };
  socket.onerror = () => {
    if (state.bindingPythonRuntimeSocket === socket) state.bindingPythonRuntimeSocket = null;
  };
}

async function refreshBindingPythonRuntimeJob(jobId) {
  if (!jobId || state.bindingPythonRuntimeJobId !== jobId) return;
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 15000);
  try {
    const job = await api(`/api/qmt/python-runtime/jobs?job_id=${encodeURIComponent(jobId)}`, { signal: controller.signal });
    if (!job || state.bindingPythonRuntimeJobId !== jobId) return;
    const progress = job.progress || {};
    // Terminal state/result override stale installed/restarting progress.
    const stage = ['done', 'error'].includes(job.state) ? job.state : progress.phase || job.state;
    bindingPythonRuntimeProgressEvent({
      event: DOWNLOAD_CALLBACK_EVENT,
      meta: { job_id: jobId, stage },
      data: { ...progress, phase: stage,
        ...(job.state === 'done' ? { percent: 100, result: job.result || {} } : {}),
        ...(job.state === 'error' ? { error: job.error || 'QMT Python 库配置失败' } : {}) },
    });
  } catch (error) {
    if (state.bindingPythonRuntimeJobId !== jobId) return;
    if (error.status === 404) {
      bindingPythonRuntimeProgressEvent({ meta: { job_id: jobId, stage: 'error' },
        data: { phase: 'error', error: '下载任务记录已失效，请重新检测运行库；已安装时可直接应用，无需重新下载。' } });
      scheduleBindingPythonRuntimeCheck(0);
      return;
    }
    const text = $('bindingPythonRuntimeProgressText');
    if (text && state.bindingPythonRuntimeJobContext === bindingPythonRuntimeContextKey()) {
      text.textContent = `进度查询失败，将自动重试：${controller.signal.aborted ? '请求超时' : error.message}`;
    }
  } finally {
    window.clearTimeout(timeout);
  }
}

function pollBindingPythonRuntimeJob(jobId) {
  clearBindingPythonRuntimePoll();
  let inFlight = false;
  const poll = async () => {
    if (inFlight || state.bindingPythonRuntimeJobId !== jobId) return;
    inFlight = true;
    try { await refreshBindingPythonRuntimeJob(jobId); } finally { inFlight = false; }
  };
  state.bindingPythonRuntimePollTimer = window.setInterval(poll, 1000);
  poll();
}

async function refreshBindingPythonRuntime(options = {}) {
  const token = ++state.bindingPythonRuntimeCheckToken;
  const { qmtDir, accountId } = bindingPythonRuntimeFormValues();
  const context = bindingPythonRuntimeContextKey();
  if (state.bindingPythonRuntimeContext !== context) {
    restoreBindingPythonRuntimeContext(context);
  }
  state.bindingPythonRuntimeError = null;
  if (!qmtDir) {
    state.bindingPythonRuntime = null;
    state.bindingPythonRuntimeChecking = false;
    renderBindingPythonRuntimeStatus(null);
    return null;
  }
  state.bindingPythonRuntimeChecking = true;
  renderBindingPythonRuntimeStatus();
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 15000);
  try {
    const targets = bindingPythonRuntimeTargets().filter(target => target.qmtDir);
    const reports = await Promise.allSettled(targets.map(target => {
      const query = new URLSearchParams({ qmt_dir: target.qmtDir, account_id: target.accountId, runtime: 'py36', refresh: '0' });
      return api(`/api/qmt/python-runtime?${query.toString()}`, { signal: controller.signal });
    }));
    if (token !== state.bindingPythonRuntimeCheckToken || context !== bindingPythonRuntimeContextKey()) return null;
    let data, selectedError;
    reports.forEach((report, index) => {
      const key = bindingPythonRuntimeTargetKey(targets[index]);
      const cached = state.bindingPythonRuntimeContexts[key] || {};
      const status = report.status === 'fulfilled' ? report.value : null;
      const choice = cached.manual && cached.choice ? cached.choice : (status ? preferredBindingPythonRuntime(status) : '');
      state.bindingPythonRuntimeContexts[key] = reconcileBindingPythonRuntimeContext(key, { ...cached,
        status, choice, dirty: cached.dirty || (!!status && !cached.manual
          && !!bindingPythonRuntimeBinding(status).configured_runtime
          && choice !== bindingPythonRuntimeBinding(status).configured_runtime),
        error: report.status === 'rejected' ? report.reason : null });
      if (key === context) {
        if (report.status === 'fulfilled') data = report.value;
        else selectedError = report.reason;
      }
    });
    if (selectedError) throw selectedError;
    state.bindingPythonRuntime = data;
    const binding = bindingPythonRuntimeBinding(data);
    const available = binding.py312_supported ? ['py36', 'py312'] : ['py36'];
    if (state.bindingPythonRuntimeJobId && state.bindingPythonRuntimeJobContext === context
        && available.includes(state.bindingPythonRuntimeJobRuntime)) {
      state.bindingPythonRuntimeChoice = state.bindingPythonRuntimeJobRuntime;
      state.bindingPythonRuntimeChoiceDirty = true;
    } else if (!state.bindingPythonRuntimeChoiceManual || !available.includes(state.bindingPythonRuntimeChoice)) {
      state.bindingPythonRuntimeChoice = preferredBindingPythonRuntime(data);
      state.bindingPythonRuntimeChoiceDirty = !!binding.configured_runtime
        && binding.configured_runtime !== state.bindingPythonRuntimeChoice;
    }
    storeBindingPythonRuntimeContext();
    return data;
  } catch (error) {
    if (token === state.bindingPythonRuntimeCheckToken && context === bindingPythonRuntimeContextKey()) {
      state.bindingPythonRuntime = null;
      state.bindingPythonRuntimeError = controller.signal.aborted ? new Error('检测超时，请重试') : error;
    }
    if (options.throwOnError) throw error;
    return null;
  } finally {
    window.clearTimeout(timeout);
    if (token === state.bindingPythonRuntimeCheckToken && context === bindingPythonRuntimeContextKey()) {
      state.bindingPythonRuntimeChecking = false;
      renderBindingPythonRuntimeStatus();
    }
  }
}

function scheduleBindingPythonRuntimeCheck(delay = 350) {
  if (state.bindingPythonRuntimeCheckTimer) window.clearTimeout(state.bindingPythonRuntimeCheckTimer);
  state.bindingPythonRuntimeCheckToken += 1;
  const context = bindingPythonRuntimeContextKey();
  if (state.bindingPythonRuntimeContext !== context) {
    restoreBindingPythonRuntimeContext(context);
  }
  state.bindingPythonRuntimeChecking = !!bindingPythonRuntimeFormValues().qmtDir;
  renderBindingPythonRuntimeStatus();
  state.bindingPythonRuntimeCheckTimer = window.setTimeout(() => {
    state.bindingPythonRuntimeCheckTimer = null;
    refreshBindingPythonRuntime();
  }, delay);
}

async function downloadBindingPythonRuntime() {
  if (state.bindingPythonRuntimeJobId || state.bindingPythonRuntimeChecking) return;
  const { qmtDir, accountId } = bindingPythonRuntimeFormValues();
  if (!qmtDir) {
    renderBindingPythonRuntimeStatus(null, new Error('请先填写 QMT 目录'));
    return;
  }
  if (state.bindingPythonRuntimeContext !== bindingPythonRuntimeContextKey()) return;
  const binding = bindingPythonRuntimeBinding(state.bindingPythonRuntime);
  const runtime = state.bindingPythonRuntimeChoice;
  const missingAccountConfig = binding.state === 'account_config_missing' && !binding.config_exists;
  if (!binding.runtimes || (!binding.config_exists && !missingAccountConfig) || !accountId || !['py36', 'py312'].includes(runtime)
      || (runtime === 'py312' && !binding.py312_supported)) return;
  const jobId = `binding_qmt_python_${Date.now()}_${Math.random().toString(16).slice(2, 8)}`;
  const body = { job_id: jobId, qmt_dir: qmtDir, account_id: accountId, runtime, restart: true,
    reuse_installed: true, allow_missing_account_config: missingAccountConfig };
  state.bindingPythonRuntimeJobContext = bindingPythonRuntimeContextKey();
  state.bindingPythonRuntimeJobRuntime = runtime;
  state.bindingPythonRuntimeDeferred = false;
  state.bindingPythonRuntimeJobId = jobId;
  state.bindingPythonRuntimeProgress = {
    event: DOWNLOAD_CALLBACK_EVENT,
    meta: { job_id: jobId, stage: 'queued' },
    data: { phase: 'queued', message: '正在提交 QMT Python 库任务' },
  };
  renderBindingPythonRuntimeStatus(state.bindingPythonRuntime);
  try {
    await api('/api/qmt/python-runtime/download', { method: 'POST', body: JSON.stringify(body) });
    if (state.bindingPythonRuntimeJobId !== jobId) return;
    pollBindingPythonRuntimeJob(jobId);
    try {
      startBindingPythonRuntimeSocket(jobId, body);
    } catch (error) {
      // HTTP polling also works when the browser cannot create a socket.
      closeBindingPythonRuntimeSocket();
    }
  } catch (error) {
    clearBindingPythonRuntimePoll();
    closeBindingPythonRuntimeSocket();
    state.bindingPythonRuntimeJobId = '';
    state.bindingPythonRuntimeProgress = {
      event: DOWNLOAD_CALLBACK_EVENT,
      meta: { job_id: jobId, stage: 'error' },
      data: { phase: 'error', error: error.message },
    };
    renderBindingPythonRuntimeStatus(state.bindingPythonRuntime);
  }
}

async function submitBindingForm(event) {
  event.preventDefault();
  if (state.bindingQmtProcessResolver || state.bindingSaveBusy) return;
  const displayForm = event.currentTarget;
  if (displayForm.dataset.displayOnlyEligible === 'true' && displayForm.dataset.accountKey
      && displayForm.display_name.value.trim() && displayForm.display_name.validity.valid) {
    setBindingSaveBusy(true, '正在保存名称…');
    try {
      const data = await api('/api/account-config/display', {method:'POST', body:JSON.stringify({
        account_key:displayForm.dataset.accountKey, display_name:displayForm.display_name.value.trim(),
      })});
      state.accountConfigs = data.account_configs || state.accountConfigs;
      state.accountPairs = data.account_pairs || state.accountPairs;
      saveAccountConfigCache(data);
      renderAccountSelect(); renderAccountPairs(); renderCachedBindingStatuses();
      closeBindingDialog();
      setBindingNotice('账号名称已保存，无需重新绑定或重启 QMT。', 'success');
    } catch (error) {
      setBindingNotice(`保存失败：${error.message}`, 'error', {autoHide:false});
    } finally { setBindingSaveBusy(false); }
    return;
  }
  inheritSharedQmtLogin();
  event.currentTarget.dataset.validationAttempted = 'true';
  if (!validateBindingFields()) return;
  const notificationWebhook = readBindingWebhookSettings();
  if (!notificationWebhook) return;
  const qmtProxy = readBindingQmtProxySettings();
  if (!qmtProxy) return;
  const qmtVm = readBindingVmSettings();
  if (!qmtVm) return;
  const form = event.currentTarget;
  const accountId = form.account_id.value.trim();
  const displayName = form.display_name ? form.display_name.value.trim() : '';
  const accountType = normalizeAccountType(form.account_type ? form.account_type.value : 'STOCK');
  const qmtDir = form.qmt_dir ? qmtDeploymentPath(form.qmt_dir.value) : '';
  const qmtTradeDir = form.qmt_trade_dir ? qmtDeploymentPath(form.qmt_trade_dir.value) : '';
  const mode = form.mode ? form.mode.value : DEFAULT_BINDING_MODE;
  const qmtRuntime = readBindingRuntimeSettings(form);
  const runtimeTargets = bindingPythonRuntimeTargets();
  const runtimeJobInBinding = runtimeTargets.some(target => bindingPythonRuntimeTargetKey(target) === state.bindingPythonRuntimeJobContext);
  if (state.bindingPythonRuntimeJobId && runtimeJobInBinding) {
    await refreshBindingPythonRuntimeJob(state.bindingPythonRuntimeJobId);
    if (!state.bindingPythonRuntimeJobId) await refreshBindingPythonRuntime();
  }
  if (state.bindingPythonRuntimeJobId && runtimeJobInBinding) {
    setBindingNotice('Python 执行器正在配置，请等待任务完成后再保存绑定。', 'warn', { autoHide: false });
    return;
  }
  storeBindingPythonRuntimeContext();
  const pythonChoices = {};
  runtimeTargets.forEach(target => {
    const cached = state.bindingPythonRuntimeContexts[bindingPythonRuntimeTargetKey(target)];
    if (cached && !cached.error && bindingPythonRuntimeSelection(cached.status, cached.choice).installedBeforeLogin) {
      pythonChoices[target.role] = cached.choice;
    }
  });
  const pendingRuntime = runtimeTargets.find(target => state.bindingPythonRuntimeContexts[bindingPythonRuntimeTargetKey(target)]?.dirty);
  if (pendingRuntime) {
    $('bindingPythonRuntimeTarget').value = pendingRuntime.role;
    restoreBindingPythonRuntimeContext(bindingPythonRuntimeTargetKey(pendingRuntime));
    renderBindingPythonRuntimeStatus();
    const binding = bindingPythonRuntimeBinding();
    const choice = state.bindingPythonRuntimeChoice;
    const detail = binding.state === 'account_config_ambiguous'
      ? '资金账号对应多个 QMT 登录用户，请先确认目标用户的配置。'
      : !binding.runtimes?.[choice]?.installed
        ? `${bindingPythonRuntimeName(choice)} 运行库尚未安装，请点击“下载并使用”完成安装。`
        : `所选 ${bindingPythonRuntimeName(choice)} 已安装，但当前账号配置${binding.configured_runtime ? `为 ${bindingPythonRuntimeName(binding.configured_runtime)}` : '尚未选择该执行器'}，请点击“切换”完成配置。`;
    setBindingNotice(`所选 Python 执行器尚未应用：${detail}`, 'warn', { autoHide: false });
    revealBindingControl($('bindingPythonRuntimePanel'));
    $('bindingPythonRuntimePanel')?.scrollIntoView({ block: 'center' });
    return;
  }
  if (normalizeTransportMode(mode) !== 'socket' && !qmtRuntime) {
    setBindingNotice('QMT 调度间隔必须是 1–1000 ms 的整数。', 'error', { autoHide: false });
    revealBindingControl(form.qmt_timer_interval_ms); form.qmt_timer_interval_ms.focus();
    return;
  }
  const dataProvider = !!(form.data_provider && form.data_provider.checked);
  const enabled = !(form.enabled && !form.enabled.checked);
  const qmtAutoLoginSettings = readBindingQmtAutoLoginSettings(form);
  const qmtAutoLogin = qmtAutoLoginSettings.enabled;
  const qmtLoginError = qmtLoginValidationError('binding', qmtAutoLoginSettings, qmtDir);
  if (qmtLoginError) {
    revealBindingControl($('bindingQmtAutoLogin'));
    setBindingNotice(qmtLoginError, 'error', { autoHide: false });
    return;
  }
  if (enabled && isAdvancedTransportMode(mode)) {
    if (!qmtDir || !qmtTradeDir) {
      setBindingNotice('高级模式必须填写普通端和极速交易端两个 QMT 核心目录。', 'error', { autoHide: false });
      return;
    }
    if (qmtDirsAreSame(qmtDir, qmtTradeDir)) {
      setBindingNotice('高级模式的两个 QMT 核心目录必须不同。', 'error', { autoHide: false });
      return;
    }
  }
  const bridgeId = String(form.dataset.bridgeId || '').trim();
  const marketRoutingEnabled = !!(form.market_routing_enabled && form.market_routing_enabled.checked);
  const marketBridges = {
    SH: {
      bridge_id: form.market_sh_bridge_id ? form.market_sh_bridge_id.value.trim() : '',
      qmt_dir: qmtDeploymentPath(form.market_sh_qmt_dir?.value || qmtDir),
      ...marketPositionAccountPayload(form.market_sh_position_account_id ? form.market_sh_position_account_id.value : ''),
    },
    SZ: {
      bridge_id: form.market_sz_bridge_id ? form.market_sz_bridge_id.value.trim() : '',
      qmt_dir: qmtDeploymentPath(form.market_sz_qmt_dir?.value || qmtDir),
      ...marketPositionAccountPayload(form.market_sz_position_account_id ? form.market_sz_position_account_id.value : ''),
    },
  };
  if (!accountId) {
    setBindingNotice('请填写资金账号后再保存绑定。', 'error', { autoHide: false });
    if (form.account_id) { revealBindingControl(form.account_id); form.account_id.focus(); }
    log('账号为空，无法保存绑定');
    return;
  }
  const strategySettings = readQmtStrategySettings('binding');
  if (enabled && strategySettings && strategySettings.enabled && marketRoutingEnabled) {
    const missingMarkets = ['SH', 'SZ'].filter((market) => !marketBridges[market].qmt_dir);
    if (missingMarkets.length) {
      setBindingNotice('自动导入独立市场策略需要填写主 QMT 目录，SH/SZ 共用此目录。', 'error', { autoHide: false });
      const input = form.qmt_dir;
      if (input) { revealBindingControl(input); input.focus(); }
      return;
    }
  }
  const processTargets = [
    { label: 'QMT', path: qmtDir },
    { label: '交易端 QMT', path: qmtTradeDir },
    { label: 'SH QMT', path: marketBridges.SH.qmt_dir },
    { label: 'SZ QMT', path: marketBridges.SZ.qmt_dir },
  ].filter((item) => item.path);
  let confirmation = true;
  setBindingSaveBusy(true, '正在检测 QMT...');
  try {
    if (enabled && processTargets.length) {
      confirmation = await ensureBindingQmtStopped(processTargets, { failOnError: true, deferStop: true });
    }
  } catch (error) {
    setBindingNotice(`保存前检测失败：${error.message}`, 'error', { autoHide: false });
    return;
  } finally {
    setBindingSaveBusy(false);
  }
  if (!confirmation) return;
  setBindingSaveBusy(true);
  setBindingNotice('正在保存绑定并刷新连接状态...', 'busy', { autoHide: false });
  try {
    const data = await saveAccountConfigRequest({
      account_id: accountId,
      auto_close_qmt: !!confirmation.auto_close_qmt,
      display_name: displayName,
      account_type: accountType,
      bridge_id: bridgeId || undefined,
      qmt_dir: qmtDir,
      qmt_trade_dir: qmtTradeDir,
      mode,
      data_provider: dataProvider,
      enabled,
      qmt_auto_login: qmtAutoLoginSettings,
      qmt_proxy: qmtProxy,
      market_routing_enabled: marketRoutingEnabled,
      market_bridges: marketBridges,
      qmt_strategy: strategySettings,
      qmt_runtime: normalizeTransportMode(mode) === 'socket' ? undefined : qmtRuntime,
      qmt_python_choices: Object.keys(pythonChoices).length ? pythonChoices : undefined,
      qmt_vm: qmtVm,
      notification_webhook: notificationWebhook,
    });
    const responseAccount = data.account && typeof data.account === 'object' ? data.account : {};
    if (Object.entries(pythonChoices).some(([role, runtime]) => data.qmt_python_choices?.[role] !== runtime)) {
      throw new Error('所选 Python 版本未被后端确认，请重启 CFQuant 后重新保存绑定。');
    }
    if (notificationWebhook.enabled && (!responseAccount.notification_webhook?.enabled
        || !responseAccount.notification_webhook?.url_configured
        || responseAccount.notification_webhook?.provider !== notificationWebhook.provider)) {
      throw new Error('账号推送配置未被后端保存，请重启 Web 服务后重新保存。');
    }
    if (qmtAutoLoginSettings.password && !(responseAccount.qmt_auto_login && responseAccount.qmt_auto_login.password_saved)) {
      throw new Error('当前后端未保存 QMT 登录密码，请重启项目后重新保存。');
    }
    if (!responseAccount.qmt_proxy || responseAccount.qmt_proxy.enabled !== qmtProxy.enabled
        || (qmtProxy.enabled && responseAccount.qmt_proxy.type !== qmtProxy.type)) {
      throw new Error('QMT 代理配置未被后端保存，请重启 Web 服务后重试。');
    }
    if (normalizeTransportMode(mode) !== 'socket' && qmtRuntime
        && (!responseAccount.qmt_runtime
          || responseAccount.qmt_runtime.timer_interval_ms !== qmtRuntime.timer_interval_ms
          || responseAccount.qmt_runtime.log_enabled !== qmtRuntime.log_enabled)) {
      throw new Error('绑定已保存，但调度与日志设置未被后端保存。请重启 Web 后端后重新保存这两项设置。');
    }
    const savedBridgeId = responseAccount.bridge_id || bridgeId || state.defaultBridgeId || 'default';
    verifySavedBindingVmSettings(responseAccount, qmtVm);
    const savedAccountKey = responseAccount.account_key || form.dataset.accountKey || makeAccountKey(accountId, accountType, savedBridgeId);
    state.accountPairs = data.account_pairs || {};
    state.accountConfigs = data.account_configs || {};
    mergeSavedAccountDisplayName({
      accountKey: savedAccountKey,
      accountId,
      accountType,
      bridgeId: savedBridgeId,
      displayName,
      account: responseAccount,
      qmtDir,
      qmtTradeDir,
      mode,
      dataProvider,
      enabled,
      marketRoutingEnabled,
      marketBridges,
    });
    state.setup = data.setup || state.setup;
    state.bridges = data.bridges || state.bridges;
    if (enabled) {
      state.accountId = accountId;
      state.accountType = accountType;
      state.accountKey = savedAccountKey;
    } else if (state.accountKey === savedAccountKey || (state.accountId === accountId && state.accountType === accountType)) {
      state.accountId = '';
      state.accountKey = '';
    }
    renderBridgeSelect(state.bridges);
    renderAccountSelect();
    selectedAccount();
    if (enabled) applyAccountPair(state.accountKey);
    syncBindingForm();
    renderAccountPairs();
    renderCachedBindingStatuses();
    saveAccountConfigCache(data);
    let refreshError = null;
    try {
      await refreshBindingStatuses();
    } catch (error) {
      refreshError = error;
      log('绑定状态刷新失败', { error: error.message });
    }
    const savedDraftId = form.dataset.draftId;
    closeBindingDialog();
    await window.CfquantBindingDrafts?.onSaved(savedDraftId);
    await restartBindingQmtProcessesAfterSave();
    const deployIssue = qmtCoreDeployHasIssues(data.qmt_core_deploy);
    const noticeLevel = refreshError || deployIssue || data.legacy_fallback || bindingMarketRouteHasMissingDir(marketRoutingEnabled, marketBridges) ? 'warn' : 'success';
    const noticeMessage = bindingSaveSummary({
      accountId,
      accountType,
      displayName,
      mode,
      qmtDir,
      qmtTradeDir,
      dataProvider,
      enabled,
      qmtAutoLogin,
      marketRoutingEnabled,
      marketBridges,
      legacyFallback: !!data.legacy_fallback,
      qmtCoreDeploy: data.qmt_core_deploy,
      qmtStrategyDeploy: data.qmt_strategy_deploy,
    });
    setBindingNotice(refreshError ? `${noticeMessage}，连接状态刷新失败：${refreshError.message}` : noticeMessage, noticeLevel);
    log('账号配置已保存', { account_id: accountId, display_name: displayName, account_type: accountType, mode, data_provider: dataProvider, qmt_dir_configured: !!qmtDir });
    showBindingQmtGuide({
      account_id: accountId,
      account_type: accountType,
      account_key: savedAccountKey,
      bridge_id: savedBridgeId,
      qmt_dir: qmtDir,
      qmt_trade_dir: qmtTradeDir,
      mode,
      enabled,
      marketRoutingEnabled,
      marketBridges,
      qmt_strategy: strategySettings,
      qmt_auto_login: qmtAutoLoginSettings,
    }, data.qmt_core_deploy, { context: 'binding', qmtAutoLogin: data.qmt_auto_login, qmtStrategyDeploy: data.qmt_strategy_deploy });
    if (data.qmt_core_deploy) {
      log('QMT 核心包自动同步已处理', qmtCoreDeployLogPayload(data.qmt_core_deploy));
    }
    if (data.qmt_bridge_identity) {
      log('ctypes 身份配置已处理', data.qmt_bridge_identity);
    }
    if (!qmtDir) log('QMT 核心目录未填写，该账号自动同步和自动更新不可用', { account_id: accountId, account_type: accountType });
  } catch (error) {
    setBindingNotice(`保存失败：${error.message}`, 'error', { autoHide: false });
    log('账号配置保存失败', { error: error.message });
  } finally {
    delete qmtAutoLoginSettings.password;
    resetQmtLoginPassword('binding');
    setBindingSaveBusy(false);
  }
}

async function deleteBridge(bridgeId) {
  const confirmed = window.confirm(`确认删除桥接端 ${bridgeId}？相关账号配对也会移除。`);
  if (!confirmed) return;
  try {
    const data = await api('/api/bridges/delete', {
      method: 'POST',
      body: JSON.stringify({ bridge_id: bridgeId }),
    });
    renderBridgeSelect(data.bridges || {});
    state.accountPairs = data.account_pairs || {};
    renderAccountPairs();
    renderBridgeConfigList();
    renderCachedBindingStatuses();
    saveAccountConfigCache(data);
    await refreshBindingStatuses();
    log('桥接端已删除', { bridge_id: bridgeId });
  } catch (error) {
    log('桥接端删除失败', { bridge_id: bridgeId, error: error.message });
  }
}

async function refreshConfig() {
  const currentBridgeId = selectedBridge();
  const data = await api('/api/config');
  state.envBridges = data.env_bridges || {};
  state.accountPairs = data.account_pairs || {};
  state.accountConfigs = data.account_configs || {};
  state.setup = data.setup || null;
  state.pythonEnvironment = data.python_environment || (data.setup && data.setup.python_environment) || null;
  renderPythonEnvironmentSettings(state.pythonEnvironment);
  state.defaultAccountId = Object.prototype.hasOwnProperty.call(data, 'default_account_id')
    ? (data.default_account_id || '')
    : ((data.setup && data.setup.default_account_id) || '');
  state.defaultAccountType = normalizeAccountType(
    (Object.prototype.hasOwnProperty.call(data, 'default_account_type') ? data.default_account_type : (data.setup && data.setup.default_account_type))
    || 'STOCK',
  );
  state.defaultAccountKey = Object.prototype.hasOwnProperty.call(data, 'default_account_key')
    ? (data.default_account_key || '')
    : ((data.setup && data.setup.default_account_key) || '');
  state.bridgeId = data.bridges && data.bridges[currentBridgeId] ? currentBridgeId : (data.default_bridge_id || Object.keys(data.bridges || {})[0] || 'default');
  renderBridgeSelect(data.bridges || {});
  renderAccountPairs();
  renderBridgeConfigList();
  renderApiDocs(state.apiEndpointId);
  renderCachedBindingStatuses();
  saveAccountConfigCache(data);
  refreshTestsIfVisible();
  await refreshBindingStatuses();
  await refreshUpdateStatus({ log: false }).catch((error) => log('更新状态刷新失败', { error: error.message }));
}

function renderPythonEnvironmentSettings(info = state.pythonEnvironment || {}) {
  info = info || {};
  const mode = $('settingsPythonEnvironmentMode');
  const input = $('settingsPythonExecutable');
  if (mode) mode.value = info.mode || 'default';
  if (input && document.activeElement !== input) input.value = info.configured_executable || '';
  syncPythonEnvironmentField('settings');
}

async function savePythonEnvironmentFromUi(event) {
  if (event) event.preventDefault();
  const mode = $('settingsPythonEnvironmentMode') ? $('settingsPythonEnvironmentMode').value : 'default';
  const executable = $('settingsPythonExecutable') ? $('settingsPythonExecutable').value.trim() : '';
  const status = $('pythonEnvironmentStatus');
  if (mode === 'custom' && !executable) {
    if (status) status.textContent = '请输入指定 Python 解释器路径';
    return;
  }
  if (status) status.textContent = '正在保存...';
  try {
    const data = await api('/api/python-environment', {
      method: 'POST',
      body: JSON.stringify({ python_environment: { mode, python_executable: executable } }),
    });
    state.pythonEnvironment = data.python_environment || null;
    state.setup = data.setup || state.setup;
    renderPythonEnvironmentSettings(state.pythonEnvironment);
    if (status) status.textContent = mode === 'custom'
      ? '指定环境的 SDK 已安装；CFQuant 服务继续使用当前启动的 Python。'
      : '已保存；CFQuant 服务继续使用当前启动的 Python。';
    log('Python 环境设置已保存', { mode, configured: !!executable });
  } catch (error) {
    if (status) status.textContent = `保存失败：${error.message}`;
  }
}

function refreshBindingStatuses() {
  if (state.bindingStatusRefreshInFlight) return state.bindingStatusRefreshInFlight;
  state.bindingStatusRefreshInFlight = loadBindingStatuses().finally(() => {
    state.bindingStatusRefreshInFlight = null;
  });
  return state.bindingStatusRefreshInFlight;
}

async function loadBindingStatuses() {
  const entries = bindingEntriesFromState();
  if (!entries.length) {
    renderBindingEmptyRows();
    if (state.bindingStatusRetryTimer) {
      clearTimeout(state.bindingStatusRetryTimer);
      state.bindingStatusRetryTimer = null;
    }
    return;
  }
  let snapshot;
  try {
    snapshot = await api('/api/bindings/status');
  } catch (error) {
    snapshot = await legacyBindingStatusSnapshot(entries);
    log('绑定状态批量接口不可用，已使用兼容查询', { error: error.message });
  }
  state.bindingStatusSnapshot = snapshot;
  const guideKey = state.bindingQmtGuideValues && state.bindingQmtGuideValues.account_key;
  const loginStatus = (snapshot.bindings || []).find(row => row.account_key === guideKey);
  if (loginStatus && loginStatus.qmt_auto_login && loginStatus.qmt_auto_login.state) {
    state.bindingQmtGuideAutoLogin = { ...(state.bindingQmtGuideAutoLogin || {}), ...loginStatus.qmt_auto_login };
    renderBindingQmtAutoLoginStatus(state.bindingQmtGuideAutoLogin);
    if (state.bindingQmtGuideValues) {
      state.bindingQmtGuideValues.qmt_auto_login = state.bindingQmtGuideAutoLogin;
      state.bindingQmtGuideValues.qmt_strategy_deploy = loginStatus.qmt_strategy_deploy;
      if ($('bindingQmtGuideInstruction')) $('bindingQmtGuideInstruction').textContent = qmtStartupInstruction(state.bindingQmtGuideValues);
    }
  }
  saveAccountConfigCache();
  const statusByKey = new Map();
  const statusByIdentity = new Map();
  (snapshot.bindings || []).forEach((row) => {
    const accountKey = String(row.account_key || '').trim();
    const identity = [
      String(row.bridge_id || '').trim(),
      normalizeAccountType(row.account_type || 'STOCK'),
      String(row.account_id || '').trim(),
    ].join('|');
    if (accountKey) statusByKey.set(accountKey, row);
    if (identity) statusByIdentity.set(identity, row);
  });
  // Bindings may have been edited or removed while the request was pending.
  const currentEntries = bindingEntriesFromState();
  if (!currentEntries.length) {
    renderBindingEmptyRows();
    return;
  }
  const rows = currentEntries.map((item) => {
    const identity = [
      String(item.bridgeId || '').trim(),
      normalizeAccountType(item.accountType || 'STOCK'),
      String(item.accountId || '').trim(),
    ].join('|');
    const row = statusByKey.get(item.accountKey) || statusByIdentity.get(identity);
    if (snapshot.error) return { item, error: snapshot.error };
    if (!row) return { item, error: new Error('绑定状态未返回') };
    if (row.error) return { item, error: new Error(row.error) };
    return { item, status: row.status || null };
  });
  renderBindingRows(rows);
  const monitorWarmingUp = rows.some(({ status }) => {
    const selected = status && status.status ? status.status : status;
    return !!(selected && selected.monitor && selected.monitor.ready === false);
  });
  if (monitorWarmingUp && !state.bindingStatusRetryTimer) {
    state.bindingStatusRetryTimer = setTimeout(() => {
      state.bindingStatusRetryTimer = null;
      refreshBindingStatuses().catch((error) => log('绑定状态初始化重试失败', { error: error.message }));
    }, 1200);
  } else if (!monitorWarmingUp && state.bindingStatusRetryTimer) {
    clearTimeout(state.bindingStatusRetryTimer);
    state.bindingStatusRetryTimer = null;
  }
}

async function legacyBindingStatusSnapshot(entries) {
  const bindings = await Promise.all(entries.map(async (item) => {
    const params = new URLSearchParams();
    params.set('account_id', item.accountId || '');
    params.set('account_type', normalizeAccountType(item.accountType || 'STOCK'));
    params.set('account_key', item.accountKey || '');
    params.set('bridge_id', item.bridgeId || '');
    try {
      return {
        account_key: item.accountKey || '',
        account_id: item.accountId || '',
        account_type: normalizeAccountType(item.accountType || 'STOCK'),
        bridge_id: item.bridgeId || '',
        status: await api(`/api/status?${params.toString()}`),
      };
    } catch (error) {
      return {
        account_key: item.accountKey || '',
        account_id: item.accountId || '',
        account_type: normalizeAccountType(item.accountType || 'STOCK'),
        bridge_id: item.bridgeId || '',
        error: error.message,
      };
    }
  }));
  return { bindings, cached: false, compatibility_fallback: true };
}

function bindingVerifyKey(accountId, bridgeId, accountType = 'STOCK', accountKey = '') {
  return [
    String(accountKey || '').trim(),
    String(bridgeId || '').trim(),
    normalizeAccountType(accountType),
    String(accountId || '').trim(),
  ].join('|');
}

function bindingAccountChannel(item) {
  const mode = item && item.config && item.config.mode;
  return isCtypesTransportMode(mode || 'ctypes') ? 'normal' : 'trade';
}

function updateBindingVerifyButtons() {
  const busyKey = state.bindingVerifyBusyKey;
  document.querySelectorAll('.verify-pair-btn').forEach((button) => {
    const buttonKey = bindingVerifyKey(
      button.dataset.accountId,
      button.dataset.bridgeId,
      button.dataset.accountType,
      button.dataset.accountKey,
    );
    const loading = !!busyKey && busyKey === buttonKey;
    const rowDisabled = !!(button.closest('.binding-list-row') && button.closest('.binding-list-row').classList.contains('is-disabled'));
    button.disabled = !!busyKey || !!state.bindingActionBusyKey || rowDisabled;
    button.classList.toggle('is-loading', loading);
    if (loading) {
      button.setAttribute('aria-busy', 'true');
    } else {
      button.removeAttribute('aria-busy');
    }
    const label = button.querySelector('.binding-verify-label');
    if (label) label.textContent = loading ? '验证中' : '验证';
  });
}

function setBindingVerifyBusy(accountId, bridgeId, accountType = 'STOCK', accountKey = '', busy = true) {
  const key = bindingVerifyKey(accountId, bridgeId, accountType, accountKey);
  state.bindingVerifyBusyKey = busy ? key : '';
  updateBindingVerifyButtons();
}

function bindingStatusRowHtml(item, status, error, withVerify, options = {}) {
  const pending = !!options.pending && !status && !error;
  const stale = !!options.stale && !pending && !error;
  const selected = status && status.status ? status.status : status;
  const normalOnline = !!(selected && selected.normal && selected.normal.online);
  const tradeOnline = !!(selected && selected.trade && selected.trade.online);
  const config = item.config || findAccountConfigByKey(item.accountKey) || {};
  const statusEnabled = !(status && (status.disabled === true || configBool(status.enabled, true) === false));
  const enabled = accountConfigEnabled(item) && accountConfigEnabled(config) && statusEnabled;
  const preferred = (status && status.preferred_mode) || (config && config.mode) || 'ctypes';
  const effective = (status && status.effective_mode) || preferred;
  const provider = enabled && ((status && status.data_provider) || (config && config.data_provider));
  const marketEnabled = enabled && !!((status && status.market_routing_enabled) || isMarketRoutingEnabled(config));
  const marketRoutes = normalizeMarketRoutes(config || {});
  const marketRouteStatuses = (status && status.market_routes) || {};
  const marketLines = ['SH', 'SZ'].map((market) => {
    const routeStatus = marketRouteStatuses[market] || {};
    const routeConfig = marketRoutes[market] || {};
    const tradeStatus = routeStatus.status && routeStatus.status.trade ? routeStatus.status.trade : {};
    const online = !!(routeStatus.ready || tradeStatus.online);
    const routeBridgeId = routeStatus.bridge_id || routeConfig.bridge_id || '';
    return {
      market,
      online,
      bridgeId: routeBridgeId,
      qmtDir: routeStatus.qmt_dir || routeConfig.qmt_dir || '',
      text: `${market}${online ? '在线' : '离线'}${routeBridgeId ? `(${routeBridgeId})` : ''}`,
    };
  });
  const configuredMarketLines = marketLines.filter((row) => row.bridgeId || row.qmtDir || marketEnabled);
  const marketReadyCount = configuredMarketLines.filter((row) => row.online).length;
  const marketStatusText = configuredMarketLines.map((row) => row.text).join(' / ');
  const qmtDirText = config && config.qmt_dir ? config.qmt_dir : '未填写（自动更新不可用）';
  const qmtTradeDirText = config && config.qmt_trade_dir ? config.qmt_trade_dir : '';
  const qmtDisplayText = isAdvancedTransportMode(preferred)
    ? `${qmtDirText} / 极速端：${qmtTradeDirText || '未填写'}`
    : qmtDirText;
  const title = !enabled ? '该绑定账号已禁用' : (error ? error.message : (stale ? '上次状态，正在后台刷新' : ''));
  const accountText = item.accountId || item.account_id || '未绑定';
  const accountType = normalizeAccountType(item.accountType || item.account_type || (config && config.account_type) || 'STOCK');
  const displayName = String(item.displayName || item.display_name || (config && (config.display_name || config.account_name)) || '').trim();
  const accountTitle = displayName || accountText;
  const accountSubtext = displayName ? `${accountText} / ${accountTypeLabel(accountType)}` : accountTypeLabel(accountType);
  const accountKey = item.accountKey || item.account_key || accountConfigKey('', config);
  const strategySnapshot = ((state.bindingStatusSnapshot || {}).bindings || []).find((row) => row.account_key === accountKey);
  const strategyText = qmtStrategyDeploySummary(strategySnapshot && strategySnapshot.qmt_strategy_deploy);
  const bridgeId = item.bridgeId || item.bridge_id || (config && config.bridge_id) || '';
  const bridgeName = (state.bridges && state.bridges[bridgeId] && state.bridges[bridgeId].name) || bridgeId || 'default';
  const verifyKey = bindingVerifyKey(accountText, bridgeId, accountType, accountKey);
  const verifying = !!state.bindingVerifyBusyKey && state.bindingVerifyBusyKey === verifyKey;
  const actionLocked = !!state.bindingActionBusyKey;
  const actionBusy = actionLocked && state.bindingActionBusyKey === verifyKey;
  const busyAction = actionBusy ? state.bindingActionBusyType : '';
  const rowActionDisabled = actionLocked ? ' disabled' : '';
  const verifyDisabled = state.bindingVerifyBusyKey || actionLocked || !enabled ? ' disabled' : '';
  const verifyBusy = verifying ? ' aria-busy="true"' : '';
  const verifyClass = verifying ? ' verify-pair-btn is-loading' : ' verify-pair-btn';
  const verifyLabel = verifying ? '验证中' : '验证';
  const updateLabel = busyAction === 'update-core' ? '更新中' : '更新 cfquant';
  const providerActionLabel = provider ? '行情源' : (busyAction === 'set-data-provider' ? '切换中' : '设为行情源');
  const providerActionDisabled = (!enabled || provider || actionLocked) ? ' disabled' : '';
  const providerActionClass = provider ? 'binding-provider-btn is-current' : 'binding-provider-btn';
  const toggleAction = enabled ? 'disable' : 'enable';
  const toggleLabel = enabled
    ? (busyAction === 'disable' ? '禁用中' : '禁用')
    : (busyAction === 'enable' ? '启用中' : '启用');
  const toggleClass = enabled ? 'binding-disable-btn' : 'binding-enable-btn';
  const preferredLabel = transportModeLabel(preferred, true);
  const effectiveLabel = transportModeLabel(effective, true);
  const statusClass = !enabled ? 'disabled' : (pending ? 'warn' : (error ? 'offline' : (marketEnabled
    ? (marketReadyCount >= 2 ? 'online' : (marketReadyCount > 0 ? 'warn' : 'offline'))
    : (normalOnline && tradeOnline ? 'online' : (normalOnline || tradeOnline ? 'warn' : 'offline')))));
  const statusLabel = !enabled ? '已禁用' : (pending ? '刷新中' : (error ? '状态失败' : (marketEnabled
    ? (marketReadyCount >= 2 ? '市场路由在线' : (marketReadyCount > 0 ? '市场路由部分在线' : '市场路由离线'))
    : (normalOnline && tradeOnline ? '全部在线' : (normalOnline || tradeOnline ? '部分在线' : '离线')))));
  const mainBridgeLabel = normalOnline || tradeOnline ? '在线' : (marketEnabled && marketReadyCount > 0 ? '未启用' : '离线');
  let connectionLines = !enabled
    ? ['已禁用，不参与路由和验证']
    : (pending
    ? ['状态后台刷新中']
    : (marketEnabled && configuredMarketLines.length
    ? [`主桥 ${mainBridgeLabel}`, ...configuredMarketLines.map((row) => row.text)]
    : [`普通${normalOnline ? '在线' : '离线'}`, `极速${tradeOnline ? '在线' : '离线'}`]));
  if (stale && enabled) connectionLines = ['上次状态，后台刷新中', ...connectionLines];
  const loginSession = strategySnapshot && strategySnapshot.qmt_auto_login;
  if (enabled && loginSession && loginSession.message) connectionLines.push(loginSession.message);
  const connectionHtml = connectionLines
    .map((line) => `<small class="binding-cell-note binding-status-line">${esc(line)}</small>`)
    .join('');
  const actionAttrs = `data-account-id="${esc(accountText)}" data-account-type="${esc(accountType)}" data-account-key="${esc(accountKey)}" data-bridge-id="${esc(bridgeId)}" data-display-name="${esc(displayName)}"`;
  if (!withVerify) {
    return `<tr title="${esc(title)}">
      <td>${esc(accountTitle)}<br><small>${esc(accountSubtext)}</small></td>
      <td>${esc(preferredLabel)}</td>
      <td><span class="status-dot ${esc(statusClass)}">${esc(!enabled ? '已禁用' : (pending ? '待刷新' : effectiveLabel))}${status && status.fallback ? '（已回退）' : ''}</span></td>
      <td>${esc(qmtDisplayText)}</td>
      <td>${provider ? '共享行情源' : '--'}</td>
    </tr>`;
  }
  return `<tr class="binding-list-row${enabled ? '' : ' is-disabled'}" title="${esc(title)}">
    <td data-label="操作">
      <div class="binding-row-actions">
        <button type="button" class="${verifyClass.trim()}" data-binding-action="verify" ${actionAttrs}${verifyDisabled}${verifyBusy}>
          <span class="button-spinner" aria-hidden="true"></span><span class="binding-verify-label">${esc(verifyLabel)}</span>
        </button>
        <button type="button" class="binding-update-btn" data-binding-action="update-core" ${actionAttrs}${rowActionDisabled}>${esc(updateLabel)}</button>
        <button type="button" class="${esc(providerActionClass)}" data-binding-action="set-data-provider" ${actionAttrs}${providerActionDisabled}>${esc(providerActionLabel)}</button>
        <button type="button" data-binding-action="edit" ${actionAttrs}${rowActionDisabled}>编辑</button>
        <button type="button" class="${esc(toggleClass)}" data-binding-action="${esc(toggleAction)}" ${actionAttrs}${rowActionDisabled}>${esc(toggleLabel)}</button>
        <button type="button" class="binding-delete-btn" data-binding-action="delete" ${actionAttrs}${rowActionDisabled}>删除</button>
      </div>
    </td>
    <td class="binding-name-cell" data-label="账号名称">
      <strong>${esc(displayName || '--')}</strong>
    </td>
    <td class="binding-account-cell" data-label="资金账号">
      <strong>${esc(accountText)}</strong>
      <small>${esc(accountTypeLabel(accountType))}</small>
    </td>
    <td class="binding-status-cell" data-label="连接状态">
      <span class="status-dot ${esc(statusClass)}">${esc(statusLabel)}</span>
      ${connectionHtml}
      ${strategyText ? `<small class="binding-cell-note qmt-strategy-progress">${esc(strategyText)}</small>` : ''}
    </td>
    <td data-label="首选模式">${esc(preferredLabel)}模式</td>
    <td data-label="实际模式"><span class="status-dot ${esc(statusClass)}">${esc(pending ? '待刷新' : `${effectiveLabel}模式`)}${status && status.fallback ? '（已回退）' : ''}</span></td>
    <td class="binding-channel-cell" data-label="内部通道">
      <strong class="binding-bridge-name">${esc(bridgeName)}</strong>
      <small class="binding-cell-note">${esc(bridgeId || 'default')}</small>
      ${marketEnabled && marketStatusText ? `<small class="binding-cell-note">${esc(marketStatusText)}</small>` : ''}
    </td>
    <td class="binding-dir-cell" data-label="QMT 目录" title="${esc(qmtDisplayText)}">${esc(qmtDisplayText)}</td>
    <td data-label="数据源">${!enabled ? '<span class="binding-muted">已禁用</span>' : (provider ? '<span class="source-pill source-cfquant">共享行情源</span>' : '<span class="binding-muted">普通绑定</span>')}</td>
  </tr>`;
}

async function verifyPair(accountId, bridgeId, accountType = 'STOCK', accountKey = '') {
  accountType = normalizeAccountType(accountType);
  const config = bindingActionConfig(accountId, accountType, accountKey);
  if (config && !accountConfigEnabled(config)) {
    setBindingNotice('该绑定账号已禁用，启用后才能验证连接。', 'warn');
    return;
  }
  if (state.bindingVerifyBusyKey) return;
  const item = bindingEntriesFromState().find((entry) => accountKey
    ? entry.accountKey === accountKey
    : entry.accountId === accountId && entry.accountType === accountType && (!bridgeId || entry.bridgeId === bridgeId));
  if (item) state.bindingAccountKey = item.accountKey;
  syncBindingAccountSelection();
  const revision = ++state.bindingAccountRevision;
  setBindingVerifyBusy(accountId, bridgeId, accountType, accountKey, true);
  const note = $('pairVerifyNote');
  if (note) note.textContent = `正在验证 ${accountId}...`;
  try {
    const data = await api('/api/account-pairs/verify', {
      method: 'POST',
      body: JSON.stringify({
        account_id: accountId,
        account_type: accountType,
        account_key: accountKey,
        bridge_id: bridgeId || bridgeIdForAccount(accountId, accountType),
        channel: bindingAccountChannel(item),
        force: 1,
      }),
    });
    if (revision === state.bindingAccountRevision) renderBindingAccountResult(data.account, accountId);
    log('账号验证完成', { account_id: accountId, account_type: accountType });
  } catch (error) {
    if (revision === state.bindingAccountRevision && note) note.textContent = `验证失败：${error.message}；等待自动重试，已显示的数据可能过期`;
    log('账号验证失败', { account_id: accountId, account_type: accountType, error: error.message });
  } finally {
    setBindingVerifyBusy(accountId, bridgeId, accountType, accountKey, false);
  }
}

function syncBindingAccountSelection() {
  const entries = bindingEntriesFromState();
  const item = entries.find((entry) => entry.accountKey === state.bindingAccountKey) || entries[0] || null;
  state.bindingAccountKey = item ? item.accountKey : '';
  const select = $('bindingAccountSelect');
  if (select) {
    const html = entries.map((entry) => `<option value="${esc(entry.accountKey)}">${esc([
      entry.displayName, entry.accountId, accountTypeLabel(entry.accountType), entry.bridgeId,
      accountConfigEnabled(entry.config) ? '' : '已禁用',
    ].filter(Boolean).join(' / '))}</option>`).join('') || '<option value="">暂无绑定账号</option>';
    if (select.dataset.renderedHtml !== html) {
      select.innerHTML = html;
      select.dataset.renderedHtml = html;
    }
    select.value = state.bindingAccountKey;
    select.disabled = !item;
  }
  const identity = item ? `${bindingVerifyKey(item.accountId, item.bridgeId, item.accountType, item.accountKey)}|${accountConfigEnabled(item.config)}` : '';
  if (identity !== state.bindingAccountIdentity) {
    state.bindingAccountIdentity = identity;
    state.bindingAccountRevision += 1;
    renderPairVerification(null);
    $('pairVerifyNote').textContent = !item ? '暂无绑定账号' : (accountConfigEnabled(item.config)
      ? `正在读取 ${item.accountId}…` : `${item.accountId} 已禁用`);
  }
  return item;
}

function renderBindingAccountResult(account, accountId) {
  renderPairVerification({ account });
  const sections = ['asset', 'positions'].map((name) => (account || {})[name]);
  const failed = sections.some((section) => section && !section.warming_up && (section.ok === false || section.refresh_ok === false || section.stale));
  const pending = sections.some((section) => !section || section.warming_up);
  const checkedAt = account && account.cache && account.cache.checked_at_text;
  $('pairVerifyNote').textContent = failed
    ? `${accountId} 刷新失败；已显示的数据可能过期，等待自动重试`
    : (pending ? `${accountId} 数据正在加载，5 秒后自动更新` : `${accountId} · 更新于 ${checkedAt || nowText()}`);
}

function refreshBindingAccount() {
  const item = syncBindingAccountSelection();
  if (!item || !accountConfigEnabled(item.config)) return Promise.resolve();
  const revision = state.bindingAccountRevision;
  const verifyKey = bindingVerifyKey(item.accountId, item.bridgeId, item.accountType, item.accountKey);
  if (state.bindingVerifyBusyKey === verifyKey) return Promise.resolve();
  if (state.bindingAccountRefresh && state.bindingAccountRefresh.revision === revision) {
    return state.bindingAccountRefresh.promise;
  }
  const params = new URLSearchParams({
    account_id: item.accountId, account_type: item.accountType,
    account_key: item.accountKey, bridge_id: item.bridgeId,
    channel: bindingAccountChannel(item), sections: 'asset,positions',
  });
  const request = { revision, promise: null };
  request.promise = api(`/api/account?${params.toString()}`)
    .then((data) => {
      if (revision === state.bindingAccountRevision) renderBindingAccountResult(data, item.accountId);
    })
    .catch((error) => {
      if (revision === state.bindingAccountRevision) {
        $('pairVerifyNote').textContent = `${item.accountId} 刷新失败：${error.message}；等待自动重试，已显示的数据可能过期`;
      }
    })
    .finally(() => {
      if (state.bindingAccountRefresh === request) state.bindingAccountRefresh = null;
    });
  state.bindingAccountRefresh = request;
  return request.promise;
}

function renderPairVerification(payload) {
  const asset = payload && payload.account && payload.account.asset;
  const assetRow = firstRow(asset);
  const values = [
    assetRow.balance ?? assetRow.m_dBalance,
    assetRow.available ?? assetRow.m_dAvailable,
    assetRow.market_value ?? assetRow.m_dInstrumentValue,
    assetRow.position_profit ?? assetRow.m_dPositionProfit,
  ];
  const assetGrid = $('pairAssetGrid');
  if (assetGrid) {
    const cells = assetGrid.querySelectorAll('strong');
    values.forEach((value, index) => {
      cells[index].textContent = money(value);
      cells[index].className = index === 3 ? signedClass(value) : '';
    });
  }
  const positions = payload && payload.account && payload.account.positions && Array.isArray(payload.account.positions.data)
    ? payload.account.positions.data
    : [];
  const html = positions.map((row) => {
    return `<tr>
      <td>${esc(row.stock_code || `${row.m_strInstrumentID || ''}.${row.m_strExchangeID || ''}`)}</td>
      <td>${esc(row.instrument_name || row.m_strInstrumentName)}</td>
      <td class="num">${esc(row.volume ?? row.m_nVolume)}</td>
      <td class="num">${esc(row.can_use_volume ?? row.m_nCanUseVolume)}</td>
      <td class="num">${money(row.market_value ?? row.m_dInstrumentValue)}</td>
    </tr>`;
  }).join('');
  const positionsBody = $('pairPositionsBody');
  const content = html || '<tr><td colspan="5">无持仓数据</td></tr>';
  if (positionsBody.dataset.renderedHtml !== content) {
    positionsBody.innerHTML = content;
    positionsBody.dataset.renderedHtml = content;
  }
}

function setStatus(id, online, detail) {
  const node = $(id);
  node.classList.toggle('online', !!online);
  node.classList.toggle('offline', !online);
  const text = Array.isArray(detail) ? detail.filter(Boolean).join('\n') : (detail || '');
  node.title = text;
  if (text) {
    node.setAttribute('data-tooltip', text);
    node.setAttribute('tabindex', '0');
  } else {
    node.removeAttribute('data-tooltip');
    node.removeAttribute('tabindex');
  }
}

function boolText(value) {
  if (value === true) return '是';
  if (value === false) return '否';
  return '--';
}

function statusTooltipLines(label, info, snapshot) {
  const data = info || {};
  const bridge = snapshot || {};
  const lines = [
    `${label}：${data.online ? '在线' : '离线或检测超时'}`,
    `内部通道：${bridge.bridge_name || bridge.bridge_id || selectedBridge()}`,
    `请求频道：${data.channel || '--'}`,
    `检测动作：${data.probe_action || '--'}`,
    `检测耗时：${data.latency_ms === undefined ? '--' : `${data.latency_ms} ms`}`,
    `检测时间：${bridge.checked_at_text || '--'}`,
  ];
  if (bridge.monitor && bridge.monitor.cached) {
    lines.push(`状态缓存：已缓存，监控间隔 ${bridge.monitor.interval_seconds || '--'} 秒`);
  }
  const status = data.status || {};
  if (status.bridge || status.request_channel || status.context_ready !== undefined || status.tx_ready !== undefined) {
    lines.push(`桥接类型：${status.bridge || '--'}`);
    lines.push(`Context：${boolText(status.context_ready)}，TX：${boolText(status.tx_ready)}`);
    if (status.request_queue_size !== undefined) {
      lines.push(`请求队列：${status.request_queue_size}`);
    }
  }
  if (data.status_error || (status && status.status_error)) {
    lines.push(`状态探测提示：${data.status_error || status.status_error}`);
  }
  if (data.error) {
    lines.push(`错误：${data.error}`);
  }
  if (label === '普通 QMT') {
    lines.push('');
    lines.push('提示：非交易时间普通 QMT 的回调触发可能较慢，状态检测或委托查询可能短暂超时并进入 cooldown；通常不影响使用，稍后刷新即可。');
  }
  return lines;
}

function renderBridgeSelect(bridges) {
  state.bridges = bridges || {};
  const bridgeSelect = $('bridgeSelect');
  if (!bridgeSelect) return;
  const current = bridgeIdForAccount(state.accountId, state.accountType) || bridgeSelect.value || state.bridgeId;
  const optionsHtml = Object.keys(state.bridges).map((id) => {
    const bridge = state.bridges[id] || {};
    return `<option value="${plain(id)}">${plain(bridge.name || id)}</option>`;
  }).join('');
  bridgeSelect.innerHTML = optionsHtml;
  if (current && state.bridges[current]) {
    bridgeSelect.value = current;
    state.bridgeId = current;
  } else if (state.bridges[state.bridgeId]) {
    bridgeSelect.value = state.bridgeId;
  } else {
    state.bridgeId = Object.keys(state.bridges)[0] || 'default';
    bridgeSelect.value = state.bridgeId;
  }
}

function renderTcpStatus(data) {
  state.tcpStatus = data || null;
  const running = !!(data && data.running);
  const host = data && (data.bind_host || data.host);
  const address = host && data.port ? `${host}:${data.port}` : '--';
  setStatus('tcpStatus', running, [`A TCP：${running ? '运行中' : '未连接'}`, `地址：${address}`, '随中心 A 启停']);
  const fields = { tcpAddress: address, tcpPid: running ? '中心 A 内置' : '--',
    tcpLibraryStatus: running ? 'TCP 直连' : '不可用', tcpRestartPolicy: '随 A 启停' };
  for (const [id, value] of Object.entries(fields)) {
    if ($(id)) $(id).textContent = value;
  }
  const runtime = $('tcpRuntime');
  if (runtime) runtime.textContent = running
    ? `中心 A 监听 ${address}；远程 SDK 请使用服务器实际 IP，端口 ${data.port}。`
    : '中心 A 的 TCP 入口未连接，请检查中心服务状态与端口配置。';
  refreshTestsIfVisible();
}

function renderTcpListener(data) {
  const configured = data.configured || {};
  const current = data.current || {};
  $('tcpBindHostInput').value = configured.bind_host || '0.0.0.0';
  $('tcpListenPortInput').value = String(configured.port || 2049);
  $('tcpBoundAddress').textContent = current.running && current.bind_host
    ? `${current.bind_host}:${current.port}` : '尚未确认监听';
  $('tcpLocalAddress').textContent = current.connect_host ? `${current.connect_host}:${current.port}` : '--';
  $('tcpListenerStatus').textContent = data.requires_restart
    ? '保存的设置尚未生效，点击“保存并重启 A”应用。' : '当前监听与保存设置一致。';
}

let tcpListenerBusy = false;

async function refreshTcpListener() {
  if (tcpListenerBusy) return;
  try {
    const data = await api('/api/tcp-listener');
    if (tcpListenerBusy) return;
    renderTcpListener(data);
    $('saveTcpListenerBtn').disabled = false;
  } catch (error) {
    $('tcpListenerStatus').textContent = `读取 TCP 设置失败：${error.message}`;
  }
}

async function saveTcpListener(options = {}) {
  if (tcpListenerBusy || !$('tcpListenerForm').reportValidity()) return;
  tcpListenerBusy = true;
  const controls = [...$('tcpListenerForm').querySelectorAll('input, button')];
  controls.forEach(node => { node.disabled = true; });
  const status = $('tcpListenerStatus');
  status.textContent = '正在保存 TCP 设置并重启 A，请保持页面打开…';
  try {
    const data = await api('/api/tcp-listener', { method: 'POST', body: JSON.stringify({
      bind_host: $('tcpBindHostInput').value.trim(), port: Number($('tcpListenPortInput').value),
    }) });
    if (!data.reload || data.reload.restart_scope !== 'center' || !data.reload.expected_tcp_listener) {
      throw new Error('服务端未返回完整的 A 重启确认信息');
    }
    status.textContent = '设置已保存，正在确认新的 A 进程和 TCP 监听…';
    const result = await waitForProjectReloadHealth(data.reload, { ...options, quiet: true });
    if (!result.ok) throw new Error(`设置已保存，但 A 重启未确认：${result.error || '等待超时'}`);
    const actual = await api('/api/tcp-listener');
    if (actual.requires_restart) throw new Error('A 已恢复，但保存的 TCP 设置尚未生效');
    renderTcpListener(actual);
    await refreshTcpStatus();
    status.textContent = 'A 已重启，新的 TCP 监听设置已生效。';
  } catch (error) {
    status.textContent = `TCP 设置未完成：${error.message}`;
  } finally {
    tcpListenerBusy = false;
    controls.forEach(node => { node.disabled = false; });
  }
}

async function refreshTcpStatus(options = {}) {
  try {
    const data = await api('/api/tcp');
    renderTcpStatus(data);
    return data;
  } catch (error) {
    setStatus('tcpStatus', false, error.message);
    if (options.keepRuntimeMessage) {
      state.tcpStatus = null;
      const runtime = $('tcpRuntime');
      if (runtime) runtime.textContent = options.keepRuntimeMessage;
    } else {
      renderTcpStatus(null);
    }
    if (options.log !== false) {
      log('TCP 状态检查失败', { error: error.message });
    }
    return null;
  }
}

async function loadConfigLegacy() {
  const data = await api('/api/config');
  renderQmtDependencyStatus(data.qmt_login_dependencies);
  state.defaultAccountId = data.default_account_id || '';
  state.defaultAccountType = normalizeAccountType(data.default_account_type || (data.setup && data.setup.default_account_type) || 'STOCK');
  state.defaultAccountKey = data.default_account_key || (data.setup && data.setup.default_account_key) || '';
  const bridges = data.bridges || {};
  state.envBridges = data.env_bridges || {};
  state.accountPairs = data.account_pairs || {};
  state.accountConfigs = data.account_configs || {};
  state.setup = data.setup || null;
  state.defaultAccountId = data.default_account_id || state.defaultAccountId;
  state.defaultBridgeId = data.default_bridge_id || 'default';
  state.accountKey = localStorage.getItem(ACCOUNT_SELECTION_KEY) || state.defaultAccountKey || '';
  state.accountId = localStorage.getItem('cfquant.account') || state.defaultAccountId || '';
  state.accountType = state.defaultAccountType || 'STOCK';
  state.bridgeId = localStorage.getItem('cfquant.bridge_id') || state.defaultBridgeId;
  if (!bridges[state.bridgeId]) {
    state.bridgeId = state.defaultBridgeId || Object.keys(bridges)[0] || 'default';
  }
  renderBridgeSelect(bridges);
  renderAccountSelect(state.defaultAccountId);
  applyAccountPair(state.accountKey || state.accountId);
  syncBindingForm();
  const queryChannel = localStorage.getItem('cfquant.query_channel');
  if (queryChannel && $('queryChannel').querySelector(`option[value="${queryChannel}"]`)) {
    $('queryChannel').value = queryChannel;
    state.queryChannel = queryChannel;
  }
  const tradeChannel = localStorage.getItem('cfquant.trade_channel');
  if (tradeChannel && $('tradeChannel').querySelector(`option[value="${tradeChannel}"]`)) {
    $('tradeChannel').value = tradeChannel;
  }
  syncTransportChannelControls();
  selectedChannel();
  selectedTradeChannel();
  renderAccountPairs();
  renderBridgeConfigList();
  renderCachedBindingStatuses();
  renderApiKeyStatus(data.api_key);
  const apiBaseInput = $('apiBaseUrlInput');
  if (apiBaseInput) {
    const savedBaseUrl = data.server_access && data.server_access.api_base_url
      ? data.server_access.api_base_url
      : window.location.origin;
    apiBaseInput.value = apiBaseUrlForPage(savedBaseUrl);
  }
  renderServerAccess(data.server_access);
  renderUserProfile(data.user_profile);
  renderLogCleanup(data.log_cleanup);
  renderQmtLogLanguage(data.qmt_log_language);
  renderProjectVersion(data.version);
  renderSystemInfo(data.system_info || (data.version && data.version.system_info) || null, data.version);
  if (!data.auth_required) {
    refreshProjectVersion({ remote: true, log: false }).catch((error) => log('版本状态初始化失败', { error: error.message }));
    refreshProjectUpdateStatus({ remote: false, log: false }).catch((error) => log('Web 项目更新状态初始化失败', { error: error.message }));
  }
  refreshUpdateStatus({ log: false }).catch((error) => log('更新状态初始化失败', { error: error.message }));
  refreshBindingStatuses().catch((error) => log('绑定状态初始化失败', { error: error.message }));
  log('Web TX', { reply_channel: data.reply_channel });
}

async function loadConfig() {
  const data = await api('/api/config');
  renderQmtDependencyStatus(data.qmt_login_dependencies);
  state.pythonEnvironment = data.python_environment || (data.setup && data.setup.python_environment) || null;
  renderPythonEnvironmentSettings(state.pythonEnvironment);
  state.defaultAccountId = data.default_account_id || '';
  state.defaultAccountType = normalizeAccountType(data.default_account_type || (data.setup && data.setup.default_account_type) || 'STOCK');
  state.defaultAccountKey = data.default_account_key || (data.setup && data.setup.default_account_key) || '';
  const bridges = data.bridges || {};
  state.envBridges = data.env_bridges || {};
  state.accountPairs = data.account_pairs || {};
  state.accountConfigs = data.account_configs || {};
  state.setup = data.setup || null;
  state.defaultAccountId = data.default_account_id || state.defaultAccountId;
  state.defaultBridgeId = data.default_bridge_id || 'default';
  state.accountKey = localStorage.getItem(ACCOUNT_SELECTION_KEY) || state.defaultAccountKey || '';
  state.accountId = localStorage.getItem('cfquant.account') || state.defaultAccountId || '';
  state.accountType = state.defaultAccountType || 'STOCK';
  state.bridgeId = localStorage.getItem('cfquant.bridge_id') || state.defaultBridgeId;
  if (!bridges[state.bridgeId]) {
    state.bridgeId = state.defaultBridgeId || Object.keys(bridges)[0] || 'default';
  }
  renderBridgeSelect(bridges);
  renderAccountSelect(state.defaultAccountId);
  applyAccountPair(state.accountKey || state.accountId);
  syncBindingForm();
  const queryChannel = localStorage.getItem('cfquant.query_channel');
  if (queryChannel && $('queryChannel').querySelector(`option[value="${queryChannel}"]`)) {
    $('queryChannel').value = queryChannel;
    state.queryChannel = queryChannel;
  }
  const tradeChannel = localStorage.getItem('cfquant.trade_channel');
  if (tradeChannel && $('tradeChannel').querySelector(`option[value="${tradeChannel}"]`)) {
    $('tradeChannel').value = tradeChannel;
  }
  syncTransportChannelControls();
  selectedChannel();
  selectedTradeChannel();
  renderAccountPairs();
  renderBridgeConfigList();
  renderCachedBindingStatuses();
  renderApiKeyStatus(data.api_key);
  const apiBaseInput = $('apiBaseUrlInput');
  if (apiBaseInput && !apiBaseInput.value.trim()) {
    const savedBaseUrl = data.server_access && data.server_access.api_base_url
      ? data.server_access.api_base_url
      : window.location.origin;
    apiBaseInput.value = apiBaseUrlForPage(savedBaseUrl);
  }
  renderServerAccess(data.server_access);
  renderUserProfile(data.user_profile);
  renderPipeHub(data.pipe_hub);
  renderTransport(data.transport);
  renderLogCleanup(data.log_cleanup);
  renderQmtLogLanguage(data.qmt_log_language);
  renderProjectVersion(data.version);
  renderSystemInfo(data.system_info || (data.version && data.version.system_info) || null, data.version);
  if (!data.auth_required) {
    refreshProjectVersion({ remote: true, log: false }).catch((error) => log('版本状态初始化失败', { error: error.message }));
    refreshProjectUpdateStatus({ remote: false, log: false }).catch((error) => log('Web 项目更新状态初始化失败', { error: error.message }));
  }
  syncOnboardingWizard();
  if (!data.auth_required) saveAccountConfigCache(data);
  refreshTestsIfVisible();
  log('Web TX', { reply_channel: data.reply_channel || '', auth_required: !!data.auth_required });
  return data;
}

async function startAuthenticatedApp() {
  if (state.appStarted) return;
  state.appStarted = true;
  if (state.currentView === 'settings' && state.settingsTab === 'api-key') {
    refreshAccessKeys().then(() => refreshAccessAudit(true)).catch(error => accessKeyMessage(error.message));
  }
  renderApiDocs();
  refreshBindingStatuses().catch((error) => log('绑定状态初始化失败', { error: error.message }));
  refreshVisibleBindings();
  refreshStatus().catch((error) => log('状态初始化失败', { error: error.message }));
  refreshProjectVersion({ remote: true, log: false }).catch((error) => log('版本状态初始化失败', { error: error.message }));
  refreshProjectUpdateStatus({ remote: false, log: false }).catch((error) => log('Web 项目更新状态初始化失败', { error: error.message }));
  refreshInitialAccountData().catch((error) => log('账号数据初始化失败', { error: error.message }));
  refreshUpdateStatus({ log: false }).catch((error) => log('更新状态初始化失败', { error: error.message }));
  connectOrderCallbackSocket({ force: true });
  startTimers();
}

async function refreshInitialAccountData() {
  const requests = [
    {
      sections: 'asset,positions',
      options: undefined,
      error: '初始化查询失败',
    },
    {
      sections: 'orders',
      options: { force: true, subscribe: false },
      error: '委托初始化失败',
    },
    {
      sections: 'trades',
      options: undefined,
      error: '成交初始化失败',
    },
  ];
  for (const request of requests) {
    try {
      await refreshAccount(request.sections, request.options);
    } catch (error) {
      logRequestError(request.error, error, {}, { category: 'account' });
    }
  }
}

async function refreshStatus() {
  const tcpPromise = refreshTcpStatus({ log: false });
  const transportPromise = refreshTransport();
  try {
    const params = new URLSearchParams();
    params.set('account_id', selectedAccount());
    params.set('account_type', selectedAccountType());
    params.set('account_key', selectedAccountKey());
    params.set('bridge_id', selectedBridge());
    const data = await api(`/api/status?${params.toString()}`);
    state.bridgeStatus = data;
    const tcp = await tcpPromise;
    const transport = await transportPromise;
    renderTransport(transport);
    state.accountRouteMode = data.effective_mode || data.preferred_mode || state.accountRouteMode || state.transportMode || 'ctypes';
    state.accountRouteFallback = !!data.fallback;
    syncTopStatusDisplay();
    syncTransportChannelControls();
    const routeMode = state.accountRouteMode;
    const routeIsPipe = isCtypesTransportMode(routeMode);
    const pipeLabel = transportModeLabel(routeMode, true);
    const normalLabel = routeIsPipe ? `${pipeLabel}查询通道` : '高级模式·普通 QMT';
    const tradeLabel = routeIsPipe ? `${pipeLabel}交易通道` : '高级模式·极速交易端';
    const normalLabelNode = $('normalStatusLabel');
    const tradeLabelNode = $('tradeStatusLabel');
    if (normalLabelNode) normalLabelNode.textContent = routeIsPipe ? `${pipeLabel}查询通道` : '普通 QMT';
    if (tradeLabelNode) tradeLabelNode.textContent = routeIsPipe ? `${pipeLabel}交易通道` : '极速交易端';
    const status = data.status || data;
    setStatus('normalStatus', !!(status.normal && status.normal.online), statusTooltipLines(normalLabel, status.normal || {}, data));
    setStatus('tradeStatus', !!(status.trade && status.trade.online), statusTooltipLines(tradeLabel, status.trade || {}, data));
    $('statusDetail').textContent = JSON.stringify({ tcp, bridge: data }, null, 2);
  } catch (error) {
    const tcp = await tcpPromise;
    const transport = await transportPromise;
    state.bridgeStatus = null;
    renderTransport(transport);
    state.accountRouteMode = activeAccountMode();
    state.accountRouteFallback = false;
    syncTopStatusDisplay();
    syncTransportChannelControls();
    const routeMode = state.accountRouteMode;
    const routeIsPipe = isCtypesTransportMode(routeMode);
    const pipeLabel = transportModeLabel(routeMode, true);
    const normalLabel = routeIsPipe ? `${pipeLabel}查询通道` : '高级模式·普通 QMT';
    const tradeLabel = routeIsPipe ? `${pipeLabel}交易通道` : '高级模式·极速交易端';
    const normalLabelNode = $('normalStatusLabel');
    const tradeLabelNode = $('tradeStatusLabel');
    if (normalLabelNode) normalLabelNode.textContent = routeIsPipe ? `${pipeLabel}查询通道` : '普通 QMT';
    if (tradeLabelNode) tradeLabelNode.textContent = routeIsPipe ? `${pipeLabel}交易通道` : '极速交易端';
    setStatus('normalStatus', false, [
      `${normalLabel}：状态检查失败`,
      `内部通道：${selectedBridge()}`,
      `错误：${error.message}`,
      '',
      '提示：非交易时间普通 QMT 的回调触发可能较慢，状态检测或委托查询可能短暂超时并进入 cooldown；通常不影响使用，稍后刷新即可。',
    ]);
    setStatus('tradeStatus', false, [
      `${tradeLabel}：状态检查失败`,
      `内部通道：${selectedBridge()}`,
      `错误：${error.message}`,
    ]);
    $('statusDetail').textContent = JSON.stringify({ tcp, error: error.message }, null, 2);
    log('状态检查失败', { error: error.message });
  }
}



function selectedAccount() {
  const info = selectedAccountInfo();
  state.accountKey = info.accountKey || '';
  state.accountId = info.accountId || '';
  state.accountType = normalizeAccountType(info.accountType || 'STOCK');
  if (state.accountKey) localStorage.setItem(ACCOUNT_SELECTION_KEY, state.accountKey);
  if (state.accountId) localStorage.setItem('cfquant.account', state.accountId);
  return state.accountId;
}

function selectedAccountType() {
  selectedAccount();
  return normalizeAccountType(state.accountType || 'STOCK');
}

function selectedAccountKey() {
  selectedAccount();
  return state.accountKey || makeAccountKey(state.accountId, state.accountType, selectedBridge());
}

function selectedBridge() {
  const select = $('bridgeSelect');
  const info = selectedAccountInfo();
  const accountBridgeId = info.bridgeId || bridgeIdForAccount(info.accountId, info.accountType);
  const bridgeId = accountBridgeId || (select ? select.value : '') || state.bridgeId || 'default';
  if (select && state.bridges && state.bridges[bridgeId]) {
    select.value = bridgeId;
  }
  localStorage.setItem('cfquant.bridge_id', bridgeId);
  state.bridgeId = bridgeId;
  return bridgeId;
}

function selectedChannel() {
  const mode = activeAccountMode();
  state.queryChannel = isCtypesTransportMode(mode) ? 'normal' : 'trade';
  if ($('queryChannel')) $('queryChannel').value = state.queryChannel;
  localStorage.setItem('cfquant.query_channel', state.queryChannel);
  return state.queryChannel;
}

function selectedTradeChannel() {
  const mode = activeAccountMode();
  const channel = isCtypesTransportMode(mode) || normalizeTransportMode(mode) === 'socket'
    ? 'trade'
    : (($('tradeChannel') && $('tradeChannel').value) || 'trade');
  if ($('tradeChannel')) $('tradeChannel').value = channel;
  localStorage.setItem('cfquant.trade_channel', channel);
  return channel;
}

function resetSelectionState() {
  syncActivityLogContext();
  state.callbackSeq = 0;
  state.callbackEvents = [];
  state.callbackLastEventAt = '';
  state.callbackLastEventName = '';
  state.orderSnapshot.clear();
  state.orderSnapshotReady = false;
  state.orderHighlights.clear();
  state.orderCallbackMeta.clear();
  state.cfquantOrderIds.clear();
  state.cfquantOrderRemarks.clear();
  state.orderCallbackRefreshSections.clear();
  state.orderCallbackRefreshPending = false;
  state.orderCallbackRefreshLastAt = -Infinity;
  if (state.orderHighlightTimer) {
    window.clearTimeout(state.orderHighlightTimer);
    state.orderHighlightTimer = null;
  }
  if (state.orderCallbackRefreshTimer) {
    window.clearTimeout(state.orderCallbackRefreshTimer);
    state.orderCallbackRefreshTimer = null;
  }
  renderCallbacks();
}

function refreshCurrentSelection(reason) {
  restartOrderCallbackSocket();
  refreshStatus().catch((error) => log(`${reason}状态刷新失败`, { error: error.message }));
  refreshAccount('asset,positions').catch((error) => logRequestError(`${reason}资产刷新失败`, error));
  refreshAccount('orders', { force: true, subscribe: false }).catch((error) => logRequestError(`${reason}委托刷新失败`, error));
  refreshAccount('trades').catch((error) => logRequestError(`${reason}成交刷新失败`, error));
}

function handleBridgeChange() {
  selectedBridge();
  syncBindingForm();
  resetSelectionState();
  refreshCurrentSelection('桥接端');
  refreshUpdateStatus({ log: false }).catch((error) => log('桥接端更新状态刷新失败', { error: error.message }));
}

function handleAccountChange() {
  const accountId = selectedAccount();
  if (!accountId) {
    log('请选择账号');
    return;
  }
  const info = selectedAccountInfo();
  applyAccountPair(info.accountKey || accountId);
  state.accountRouteMode = (info.config && info.config.mode) || state.transportMode || 'ctypes';
  state.accountRouteFallback = false;
  syncBindingForm();
  resetSelectionState();
  syncTopStatusDisplay();
  syncTransportChannelControls();
  syncCreditOrderControls();
  syncApiFormAccountSelection();
  refreshTestsIfVisible();
  refreshCurrentSelection('账号');
}

function syncApiFormAccountSelection() {
  const form = $('apiForm');
  const endpoint = apiEndpointById(state.apiEndpointId);
  if (!form || !endpoint || endpoint.method === 'DOC') return;
  const accountId = selectedAccount();
  const accountType = selectedAccountType();
  const fields = {
    account_id: accountId,
    account_type: accountType,
    bridge_id: selectedBridge(),
    account_key: selectedAccountKey(),
    channel: apiEndpointChannel(endpoint) || selectedChannel(),
    trade_channel: apiEndpointChannel(endpoint) || selectedTradeChannel(),
  };
  Object.entries(fields).forEach(([fieldName, value]) => {
    const field = apiFieldElement(form, fieldName);
    if (field && value !== undefined && value !== null) field.value = value;
  });
  syncApiAccountFields(endpoint, form);
  updateApiRequestPreview();
}

function switchAccountFromToolbar() {
  const accountId = selectedAccount();
  if (!accountId) {
    log('账号为空，无法切换');
    return;
  }
  handleAccountChange();
  log('账号已切换', { account_id: accountId, account_type: selectedAccountType(), account_key: selectedAccountKey() });
}

function firstRow(section) {
  const data = section && section.data;
  if (Array.isArray(data)) return data[0] || {};
  return data || {};
}

function renderAsset(section) {
  const row = firstRow(section);
  const values = [
    row.balance ?? row.m_dBalance,
    row.available ?? row.m_dAvailable,
    row.market_value ?? row.m_dInstrumentValue,
    row.position_profit ?? row.m_dPositionProfit,
  ];
  const cells = $('assetGrid').querySelectorAll('strong');
  values.forEach((value, index) => {
    cells[index].textContent = money(value);
    cells[index].className = index === 3 ? signedClass(value) : '';
  });
  $('assetLatency').textContent = section && section.latency_ms ? `${section.latency_ms} ms` : '';
}

function renderPositions(section) {
  const rows = (section && Array.isArray(section.data)) ? section.data : [];
  const counts = section && section.market_counts ? section.market_counts : null;
  const countParts = counts
    ? ['SH', 'SZ'].filter((market) => Object.prototype.hasOwnProperty.call(counts, market)).map((market) => `${market} ${counts[market]}`)
    : [];
  const routeText = countParts.length ? `（${countParts.join(' / ')}）` : '';
  const countNode = $('positionCount');
  countNode.textContent = `${rows.length} 条${routeText}`;
  countNode.title = section && Array.isArray(section.partial_errors) ? section.partial_errors.join('\n') : '';
  const html = positionRowsHtml(rows);
  $('positionsBody').innerHTML = html || '<tr><td colspan="7">无持仓数据</td></tr>';
  const tradeBody = $('tradePositionsBody');
  if (tradeBody) {
    tradeBody.innerHTML = html || '<tr><td colspan="7">无持仓数据</td></tr>';
  }
}

function positionRowsHtml(rows) {
  return rows.map((row) => {
    const profit = row.position_profit ?? row.m_dPositionProfit;
    return `<tr>
      <td>${plain(row.stock_code || `${row.m_strInstrumentID || ''}.${row.m_strExchangeID || ''}`)}</td>
      <td>${plain(row.instrument_name || row.m_strInstrumentName)}</td>
      <td class="num">${plain(row.volume ?? row.m_nVolume)}</td>
      <td class="num">${plain(row.can_use_volume ?? row.m_nCanUseVolume)}</td>
      <td class="num">${money(row.open_price ?? row.m_dOpenPrice)}</td>
      <td class="num">${money(row.market_value ?? row.m_dInstrumentValue)}</td>
      <td class="num ${signedClass(profit)}">${money(profit)}</td>
    </tr>`;
  }).join('');
}

function meaningfulOrderId(...values) {
  for (const value of values) {
    if (!hasValue(value)) continue;
    const text = String(value).trim();
    if (!text || text === '-' || text === '--' || text === '-1') continue;
    return text;
  }
  return '';
}

function orderKey(row) {
  if (!row || typeof row !== 'object') return '';
  return meaningfulOrderId(
    row.order_sysid,
    row.m_strOrderSysID,
    row.order_id,
    row.m_strOrderID,
    row.m_nOrderID,
    row.entrust_no,
    row.contract_no,
    row.m_strContractNo,
  );
}

function orderCode(row) {
  return row.stock_code || `${row.m_strInstrumentID || ''}.${row.m_strExchangeID || ''}`;
}

function orderName(row) {
  return row.instrument_name || row.m_strInstrumentName || row.stock_name || row.name || '';
}

function orderRemark(row) {
  return firstField(row, [
    'order_remark',
    'remark',
    'strategy_name',
    'm_strRemark',
    'm_strOrderRemark',
    'm_strStrategyName',
  ]);
}

function isCfquantOrder(row) {
  const id = orderKey(row);
  if (id && state.cfquantOrderIds.has(id)) return true;
  const explicitSource = String(row.order_source || row.source || '').trim().toLowerCase();
  if (explicitSource === 'cfquant') return true;
  const remark = String(orderRemark(row) || '').trim();
  if (remark && state.cfquantOrderRemarks.has(remark)) return true;
  return /^cfquant(?:_|$)/i.test(remark) || /(?:^|[_\-\s])cfquant(?:[_\-\s]|$)/i.test(remark);
}

function orderSource(row) {
  return isCfquantOrder(row) ? 'cfquant' : '其他';
}

function orderSourceClass(row) {
  return isCfquantOrder(row) ? 'source-cfquant' : 'source-other';
}

function rememberCfquantOrder(value) {
  if (!value) return;
  if (Array.isArray(value)) {
    value.forEach((item) => rememberCfquantOrder(item));
    return;
  }
  if (typeof value !== 'object') return;
  const id = meaningfulOrderId(
    value.order_sysid,
    value.m_strOrderSysID,
    value.order_id,
    value.m_strOrderID,
    value.m_nOrderID,
    value.entrust_no,
    value.contract_no,
  );
  const remark = String(
    value.order_remark
    || value.remark
    || value.m_strRemark
    || value.m_strOrderRemark
    || '',
  ).trim();
  if (id) state.cfquantOrderIds.add(id);
  if (remark) state.cfquantOrderRemarks.add(remark);
  if (value.result) rememberCfquantOrder(value.result);
  if (value.results) rememberCfquantOrder(value.results);
  if (value.request_result && typeof value.request_result === 'object') rememberCfquantOrder(value.request_result);
}

function orderVolume(row) {
  return Number(row.order_volume ?? row.m_nVolumeTotalOriginal ?? 0);
}

function tradedVolume(row) {
  return Number(row.traded_volume ?? row.m_nVolumeTraded ?? 0);
}

function rawOrderStatus(row) {
  return row.order_status ?? row.m_nOrderStatus ?? row.m_strOrderStatus ?? row.m_nOrderState ?? row.m_strStatus ?? '';
}

function isCancelableOrder(row) {
  const id = orderKey(row);
  const volume = orderVolume(row);
  const traded = tradedVolume(row);
  if (!id || volume <= 0 || traded >= volume) return false;

  const status = mappedStatus(rawOrderStatus(row), ORDER_STATUS_MAP);
  const nonCancelableStatuses = new Set([
    '已报待撤',
    '部成待撤',
    '部撤',
    '已撤',
    '已成',
    '废单',
  ]);
  return !nonCancelableStatuses.has(status);
}

function orderStatus(row) {
  const orderValue = rawOrderStatus(row);
  if (hasValue(orderValue)) return mappedStatus(orderValue, ORDER_STATUS_MAP);

  const submitValue = row.order_submit_status ?? row.entrust_submit_status ?? row.m_nSubmitStatus ?? row.m_nEntrustSubmitStatus;
  if (hasValue(submitValue)) return mappedStatus(submitValue, SUBMIT_STATUS_MAP);

  return row.m_strStatusMsg || '';
}

function orderStatusReason(row) {
  return firstField(row, [
    'status_msg',
    'm_strStatusMsg',
    'error_msg',
    'm_strErrorMsg',
    'm_strCancelInfo',
    'cancel_info',
    'message',
    'msg',
  ]);
}

function isJunkOrder(row) {
  const value = rawOrderStatus(row);
  return Number(value) === 57 || String(value || '').trim().toUpperCase() === 'ORDER_JUNK';
}

const ORDER_TIME_FIELDS = [
  'order_time',
  'entrust_time',
  'insert_time',
  'm_strOrderTime',
  'm_strEntrustTime',
  'm_strInsertTime',
  'm_nOrderTime',
  'm_nEntrustTime',
  'm_nInsertTime',
];

const ORDER_DATE_FIELDS = [
  'order_date',
  'entrust_date',
  'insert_date',
  'm_strOrderDate',
  'm_strEntrustDate',
  'm_strInsertDate',
  'm_strTradingDay',
  'm_nOrderDate',
  'm_nEntrustDate',
  'm_nInsertDate',
];

const TRADE_TIME_FIELDS = [
  'trade_time',
  'deal_time',
  'm_strTradeTime',
  'm_strDealTime',
  'm_nTradeTime',
  'm_nDealTime',
];

const TRADE_DATE_FIELDS = [
  'trade_date',
  'deal_date',
  'm_strTradeDate',
  'm_strDealDate',
  'm_strTradingDay',
  'm_nTradeDate',
  'm_nDealDate',
];

function firstField(row, fields) {
  for (const field of fields) {
    if (hasValue(row[field])) return row[field];
  }
  return '';
}

function formatDatePart(value) {
  if (!hasValue(value)) return '';
  const digits = String(value).trim().replace(/\D/g, '');
  if (digits.length < 8) return '';
  return `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)}`;
}

function formatClockPart(value) {
  if (!hasValue(value)) return '';
  const text = String(value).trim();
  if (/^\d{1,2}:\d{2}(:\d{2})?$/.test(text)) {
    return text.length === 5 ? `${text}:00` : text;
  }
  const digits = text.replace(/\D/g, '');
  if (!digits) return '';
  if (digits.length <= 6) {
    const padded = digits.padStart(6, '0');
    return `${padded.slice(0, 2)}:${padded.slice(2, 4)}:${padded.slice(4, 6)}`;
  }
  return '';
}

function formatTradeDataTime(value, dateValue) {
  if (!hasValue(value)) return '--';
  const text = String(value).trim();
  if (/^\d{4}[-/]\d{1,2}[-/]\d{1,2}/.test(text)) {
    return text.replace('T', ' ').replace(/\//g, '-').slice(0, 19);
  }
  const digits = text.replace(/\D/g, '');
  if (digits.length === 13 && digits.startsWith('1')) {
    return new Date(Number(digits)).toLocaleString('zh-CN', { hour12: false });
  }
  if (digits.length === 10 && digits.startsWith('1')) {
    return new Date(Number(digits) * 1000).toLocaleString('zh-CN', { hour12: false });
  }
  if (digits.length >= 14) {
    return `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)} ${digits.slice(8, 10)}:${digits.slice(10, 12)}:${digits.slice(12, 14)}`;
  }
  if (digits.length === 12) {
    return `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)} ${digits.slice(8, 10)}:${digits.slice(10, 12)}:00`;
  }
  const clock = formatClockPart(text);
  if (clock) {
    const date = formatDatePart(dateValue);
    return date ? `${date} ${clock}` : clock;
  }
  return text;
}

function orderTime(row) {
  return formatTradeDataTime(firstField(row, ORDER_TIME_FIELDS), firstField(row, ORDER_DATE_FIELDS));
}

function tradeTime(row) {
  return formatTradeDataTime(firstField(row, TRADE_TIME_FIELDS), firstField(row, TRADE_DATE_FIELDS));
}

const ORDER_SORT_COLUMNS = {
  time: { type: 'number', defaultDirection: 'desc' },
  source: { type: 'text', defaultDirection: 'asc' },
  code: { type: 'text', defaultDirection: 'asc' },
  name: { type: 'text', defaultDirection: 'asc' },
  volume: { type: 'number', defaultDirection: 'desc' },
  traded: { type: 'number', defaultDirection: 'desc' },
  status: { type: 'text', defaultDirection: 'asc' },
  id: { type: 'text', defaultDirection: 'asc' },
};

function dateDigitsForSort(value) {
  if (!hasValue(value)) return '';
  const digits = String(value).trim().replace(/\D/g, '');
  return digits.length >= 8 ? digits.slice(0, 8) : '';
}

function clockDigitsForSort(value) {
  if (!hasValue(value)) return '';
  const text = String(value).trim();
  const clockMatch = text.match(/^(\d{1,2}):(\d{2})(?::(\d{2}))?$/);
  if (clockMatch) {
    return `${clockMatch[1].padStart(2, '0')}${clockMatch[2]}${clockMatch[3] || '00'}`;
  }
  const digits = text.replace(/\D/g, '');
  return digits && digits.length <= 6 ? digits.padStart(6, '0') : '';
}

function tradeDataTimeSortValue(value, dateValue) {
  if (!hasValue(value)) return null;
  const text = String(value).trim();
  const digits = text.replace(/\D/g, '');
  if (digits.length === 13 && digits.startsWith('1')) return Number(digits);
  if (digits.length === 10 && digits.startsWith('1')) return Number(digits) * 1000;
  if (digits.length >= 14) return Number(digits.slice(0, 14));
  if (digits.length === 12) return Number(`${digits}00`);

  const clock = clockDigitsForSort(text);
  if (clock) {
    const date = dateDigitsForSort(dateValue);
    return Number(date ? `${date}${clock}` : clock);
  }
  return null;
}

function orderTimeSortValue(row) {
  return tradeDataTimeSortValue(firstField(row, ORDER_TIME_FIELDS), firstField(row, ORDER_DATE_FIELDS));
}

function orderSortValue(row, key) {
  if (key === 'time') return orderTimeSortValue(row);
  if (key === 'source') return orderSource(row);
  if (key === 'code') return orderCode(row);
  if (key === 'name') return orderName(row);
  if (key === 'volume') return orderVolume(row);
  if (key === 'traded') return tradedVolume(row);
  if (key === 'status') return orderStatus(row);
  if (key === 'id') return orderKey(row);
  return '';
}

function compareOrderSortValues(left, right, column, direction) {
  const type = column.type;
  const leftMissing = type === 'number' ? !Number.isFinite(Number(left)) : !hasValue(left);
  const rightMissing = type === 'number' ? !Number.isFinite(Number(right)) : !hasValue(right);
  if (leftMissing && rightMissing) return 0;
  if (leftMissing) return 1;
  if (rightMissing) return -1;

  let result = 0;
  if (type === 'number') {
    result = Number(left) - Number(right);
  } else {
    result = String(left).localeCompare(String(right), 'zh-CN', { numeric: true, sensitivity: 'base' });
  }
  return direction === 'desc' ? -result : result;
}

function sortedOrderRows(rows) {
  const sort = state.orderSort || { key: 'time', direction: 'desc' };
  const column = ORDER_SORT_COLUMNS[sort.key] || ORDER_SORT_COLUMNS.time;
  const direction = sort.direction === 'asc' ? 'asc' : 'desc';
  return rows.map((row, index) => ({ row, index })).sort((left, right) => {
    const result = compareOrderSortValues(
      orderSortValue(left.row, sort.key),
      orderSortValue(right.row, sort.key),
      column,
      direction,
    );
    if (result !== 0) return result;
    return direction === 'desc' ? right.index - left.index : left.index - right.index;
  }).map((item) => item.row);
}

function renderOrderSortHeaders() {
  document.querySelectorAll('[data-order-sort]').forEach((button) => {
    const active = button.dataset.orderSort === state.orderSort.key;
    const mark = button.querySelector('.sort-mark');
    button.classList.toggle('active', active);
    button.dataset.direction = active ? state.orderSort.direction : '';
    if (mark) mark.textContent = active ? (state.orderSort.direction === 'asc' ? '↑' : '↓') : '';
  });
}

function setOrderSort(key) {
  const column = ORDER_SORT_COLUMNS[key];
  if (!column) return;
  const current = state.orderSort || {};
  const direction = current.key === key
    ? (current.direction === 'asc' ? 'desc' : 'asc')
    : column.defaultDirection;
  state.orderSort = { key, direction };
  renderOrderSortHeaders();
  renderOrders({ data: state.latestOrders || [] });
}

function wireOrderSortHeaders() {
  document.querySelectorAll('[data-order-sort]').forEach((button) => {
    button.addEventListener('click', () => setOrderSort(button.dataset.orderSort));
  });
  renderOrderSortHeaders();
}

function pruneOrderHighlights(now = Date.now()) {
  let changed = false;
  state.orderHighlights.forEach((highlight, id) => {
    if (!highlight || highlight.expiresAt <= now) {
      state.orderHighlights.delete(id);
      changed = true;
    }
  });
  return changed;
}

function scheduleOrderHighlightCleanup() {
  if (state.orderHighlightTimer) {
    window.clearTimeout(state.orderHighlightTimer);
    state.orderHighlightTimer = null;
  }
  const expires = Array.from(state.orderHighlights.values()).map((item) => item.expiresAt);
  if (!expires.length) return;
  const nextExpiresAt = Math.min(...expires);
  const delay = Math.max(120, nextExpiresAt - Date.now() + 40);
  state.orderHighlightTimer = window.setTimeout(() => {
    state.orderHighlightTimer = null;
    const changed = pruneOrderHighlights();
    if (changed) renderOrders({ data: state.latestOrders || [] });
    if (state.orderHighlights.size) scheduleOrderHighlightCleanup();
  }, delay);
}

function markOrderHighlight(id, type) {
  if (!id) return;
  state.orderHighlights.set(id, {
    type,
    expiresAt: Date.now() + ORDER_HIGHLIGHT_MS,
  });
  scheduleOrderHighlightCleanup();
}

function orderHighlightType(row) {
  const id = orderKey(row);
  if (!id) return '';
  const highlight = state.orderHighlights.get(id);
  if (!highlight) return '';
  if (highlight.expiresAt <= Date.now()) {
    state.orderHighlights.delete(id);
    return '';
  }
  return highlight.type || 'updated';
}

function trackOrderEvents(rows) {
  const shouldHighlight = state.orderSnapshotReady;
  rows.forEach((row) => {
    const id = orderKey(row);
    if (!id) return;
    const snapshot = {
      code: orderCode(row),
      name: orderName(row),
      order_id: id,
      time: orderTime(row),
      source: orderSource(row),
      volume: row.order_volume ?? row.m_nVolumeTotalOriginal,
      traded: row.traded_volume ?? row.m_nVolumeTraded,
      status: orderStatus(row),
    };
    const previous = state.orderSnapshot.get(id);
    const changed = !previous || JSON.stringify(previous) !== JSON.stringify(snapshot);
    if (changed) {
      state.orderSnapshot.set(id, snapshot);
      if (shouldHighlight) markOrderHighlight(id, previous ? 'updated' : 'new');
    }
  });
  state.orderSnapshotReady = true;
  while (state.orderSnapshot.size > ORDER_SNAPSHOT_LIMIT) {
    const oldest = state.orderSnapshot.keys().next().value;
    if (!oldest) break;
    state.orderSnapshot.delete(oldest);
    state.orderHighlights.delete(oldest);
  }
  pruneOrderHighlights();
}

function timestampMs(value) {
  if (!hasValue(value)) return 0;
  if (value instanceof Date) return value.getTime();
  const text = String(value).trim();
  if (!text) return 0;
  if (!/^-?\d+(\.\d+)?$/.test(text)) {
    const parsed = Date.parse(text);
    return Number.isNaN(parsed) ? 0 : parsed;
  }
  const number = Number(text);
  if (!Number.isFinite(number) || number <= 0) return 0;
  if (number > 100000000000) return Math.round(number);
  if (number > 100000000) return Math.round(number * 1000);
  return 0;
}

function formatDateTimeMs(value) {
  const ms = timestampMs(value);
  if (!ms) return nowText();
  const date = new Date(ms);
  if (Number.isNaN(date.getTime())) return nowText();
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}:${pad2(date.getSeconds())}.${String(date.getMilliseconds()).padStart(3, '0')}`;
}

function callbackEventRawName(event) {
  if (!event || typeof event !== 'object') return '';
  if (typeof event.event === 'string') return event.event;
  if (typeof event.type === 'string') return event.type;
  return '';
}

function callbackEventName(event) {
  return callbackEventRawName(event).toLowerCase();
}

const CALLBACK_FILTER_OPTIONS = [
  ['on_stock_order', '委托'],
  ['on_stock_trade', '成交'],
  ['on_order_error', '下单错误'],
  ['on_cancel_error', '撤单错误'],
  ['on_order_stock_async_response', '异步下单响应'],
  ['on_cancel_order_stock_async_response', '异步撤单响应'],
  ['on_stock_position', '持仓'],
  ['on_stock_asset', '资金'],
  ['on_account_status', '账号状态'],
  ['other', '其他事件'],
];
const CALLBACK_FILTER_STORAGE_KEY = 'cfquant.callbackEventFilters.v1';

function callbackFilterKey(eventName) {
  const name = String(eventName || '').toLowerCase().replace(/^trader:/, '');
  return CALLBACK_FILTER_OPTIONS.some(([key]) => key === name) ? name : 'other';
}

function callbackEventFilters() {
  if (!state.callbackEventFilters) {
    let saved = {};
    try {
      saved = JSON.parse(localStorage.getItem(CALLBACK_FILTER_STORAGE_KEY) || '{}') || {};
    } catch (_) { /* Use defaults when browser storage is unavailable. */ }
    state.callbackEventFilters = Object.fromEntries(CALLBACK_FILTER_OPTIONS.map(([key]) => [
      key, typeof saved[key] === 'boolean' ? saved[key] : key !== 'on_stock_asset',
    ]));
  }
  return state.callbackEventFilters;
}

function callbackEventVisible(row) {
  return callbackEventFilters()[callbackFilterKey(row.type)];
}

function visibleCallbackEvents() {
  return state.callbackEvents.filter(callbackEventVisible).slice(0, 200);
}

function updateCallbackCount() {
  const count = $('callbackCount');
  if (count) count.textContent = `显示 ${visibleCallbackEvents().length} 条回调`;
}

function wireCallbackFilters() {
  const container = $('callbackEventFilters');
  if (!container) return;
  const filters = callbackEventFilters();
  container.innerHTML = CALLBACK_FILTER_OPTIONS.map(([key, label]) =>
    `<label><input type="checkbox" data-callback-filter="${key}"${filters[key] ? ' checked' : ''}>${esc(label)}</label>`
  ).join('');
  container.addEventListener('change', (event) => {
    const key = event.target.dataset.callbackFilter;
    if (!CALLBACK_FILTER_OPTIONS.some(([name]) => name === key)) return;
    filters[key] = event.target.checked;
    try { localStorage.setItem(CALLBACK_FILTER_STORAGE_KEY, JSON.stringify(filters)); } catch (_) { /* Keep the session preference. */ }
    renderCallbacks();
  });
}

function callbackEventLabel(eventName) {
  const name = String(eventName || '').toLowerCase();
  if (name.includes('on_order_error')) return '下单错误';
  if (name.includes('on_cancel_error')) return '撤单错误';
  if (name.includes('on_stock_trade') || name.includes('deal')) return '成交回调';
  if (name.includes('on_stock_order')) return '委托回调';
  if (name.includes('on_account_status')) return '账号状态';
  if (name.includes('on_stock_asset')) return '资金回调';
  if (name.includes('on_stock_position') || name.includes('position')) return '持仓回调';
  if (name.includes('async_response')) return '异步响应';
  return eventName || '回调事件';
}

function callbackEventClass(eventName) {
  const name = String(eventName || '').toLowerCase();
  if (name.includes('error')) return 'callback-event-error';
  if (name.includes('on_stock_trade') || name.includes('deal')) return 'callback-event-trade';
  if (name.includes('order') || name.includes('cancel')) return 'callback-event-order';
  return 'callback-event-other';
}

function callbackEventData(event) {
  let data = event && event.data !== undefined
    ? event.data
    : (event && event.payload !== undefined ? event.payload : null);
  if ((data === null || data === undefined) && event && event.result !== undefined) {
    data = event.result;
  }
  if (data === null || data === undefined) data = event;
  if (data && typeof data === 'object' && data.__cf_type__ === 'object' && data.attrs) {
    return data.attrs;
  }
  if (Array.isArray(data)) return { items: data };
  return data && typeof data === 'object' ? data : {};
}

function callbackReceivedMs(event) {
  return timestampMs(event && event.received_at)
    || timestampMs(event && event.ts)
    || timestampMs(event && event.timestamp)
    || Date.now();
}

function callbackStockCode(data) {
  const direct = firstField(data, ['stock_code', 'security_code', 'code', 'm_strStockCode']);
  if (direct) return direct;
  const instrument = firstField(data, ['m_strInstrumentID', 'instrument_id']);
  const exchange = firstField(data, ['m_strExchangeID', 'exchange_id', 'market']);
  if (instrument && exchange) return `${instrument}.${exchange}`;
  return instrument || '';
}

function callbackOrderId(data) {
  return meaningfulOrderId(
    data.order_sysid,
    data.m_strOrderSysID,
    data.order_id,
    data.orderId,
    data.m_strOrderID,
    data.m_nOrderID,
    data.entrust_no,
    data.contract_no,
    data.m_strContractNo,
  );
}

function callbackSource(event, data) {
  const source = firstField(event || {}, ['source', 'channel'])
    || firstField(data || {}, ['source', 'order_source', 'callback_source']);
  if (!source) return 'callback';
  if (source === '__client__') return 'web';
  return source;
}

function callbackStatus(data) {
  return orderStatus(data)
    || data.status_msg
    || data.m_strStatusMsg
    || data.error_msg
    || data.err_msg
    || data.msg
    || data.message
    || '';
}

function normalizeCallbackEvent(event) {
  const data = callbackEventData(event);
  const rawName = callbackEventRawName(event) || 'callback';
  const eventName = String(rawName).toLowerCase();
  const isTrade = eventName.includes('on_stock_trade') || eventName.includes('deal');
  const receivedMs = callbackReceivedMs(event);
  const accountId = firstField(event || {}, ['account_id', 'm_strAccountID'])
    || firstField(data, ['account_id', 'm_strAccountID']);
  const accountType = firstField(event || {}, ['account_type'])
    || firstField(data, ['account_type']);
  const tradeId = firstField(data, ['traded_id', 'trade_id', 'deal_id', 'm_strTradeID', 'm_strDealID', 'm_nTradeID', 'm_nDealID']);
  const tradeTime = firstField(data, ['trade_time', 'deal_time', 'traded_time', 'm_strTradeTime', 'm_strDealTime', 'm_nTradeTime', 'm_nDealTime']);
  const tradeDate = firstField(data, ['trade_date', 'deal_date', 'm_strTradeDate', 'm_strDealDate', 'm_strTradingDay', 'm_nTradeDate', 'm_nDealDate']);
  const tradeVolume = firstField(data, ['traded_volume', 'm_nVolumeTraded', 'deal_volume', 'm_nDealVolume', 'volume', 'm_nVolume']);
  const tradePrice = firstField(data, ['traded_price', 'm_dTradedPrice', 'price', 'm_dPrice', 'entrust_price', 'm_dOrderPrice']);
  const volume = isTrade
    ? tradeVolume
    : firstField(data, ['order_volume', 'm_nVolumeTotalOriginal', 'volume', 'm_nVolume']);
  const traded = isTrade
    ? tradeVolume
    : firstField(data, ['traded_volume', 'm_nVolumeTraded', 'deal_volume', 'm_nDealVolume']);
  const price = isTrade
    ? tradePrice
    : firstField(data, ['price', 'entrust_price', 'm_dPrice', 'm_dOrderPrice', 'traded_price', 'm_dTradedPrice']);
  const row = {
    seq: Number(event.seq || 0),
    received_ms: receivedMs,
    time: formatDateTimeMs(receivedMs),
    type: rawName,
    label: callbackEventLabel(rawName),
    className: callbackEventClass(rawName),
    cached: !!event.cached,
    bridge_id: firstField(event || {}, ['bridge_id']) || firstField(data, ['bridge_id']),
    account_id: accountId,
    account_type: accountType,
    is_trade: isTrade,
    source: callbackSource(event, data),
    code: callbackStockCode(data),
    name: firstField(data, ['instrument_name', 'm_strInstrumentName', 'stock_name', 'name']),
    order_id: callbackOrderId(data),
    order_status: rawOrderStatus(data),
    status_msg: firstField(data, ['status_msg', 'm_strStatusMsg', 'error_msg', 'm_strErrorMsg', 'm_strCancelInfo', 'cancel_info']),
    traded_id: tradeId,
    trade_time: tradeTime,
    trade_date: tradeDate,
    trade_amount: firstField(data, ['traded_amount', 'trade_amount', 'm_dTradeAmount', 'm_dTradedAmount']),
    volume,
    traded,
    price,
    status: callbackStatus(data) || (isTrade ? '成交' : ''),
    payload_fields: data && typeof data === 'object' ? Object.keys(data).length : 0,
    payload: data,
    raw: event,
  };
  row.summary = [
    row.code,
    row.name,
    row.order_id ? `编号 ${row.order_id}` : '',
    row.is_trade && row.traded_id ? `成交号 ${row.traded_id}` : '',
    hasValue(row.volume) ? `数量 ${row.volume}` : '',
    hasValue(row.traded) ? `成交 ${row.traded}` : '',
    row.is_trade && hasValue(row.trade_time) ? `成交时间 ${row.trade_time}` : '',
    row.status,
  ].filter(Boolean).join(' / ');
  return row;
}

function updateCallbackStatusUi() {
  const status = $('callbackSocketStatus');
  const stateMap = {
    idle: '未连接',
    connecting: '连接中',
    open: '已连接',
    closed: '已断开',
    disabled: '已关闭',
    error: '异常',
  };
  if (status) {
    const label = stateMap[state.orderCallbackSocketState] || state.orderCallbackSocketState || '未连接';
    status.textContent = state.orderCallbackSocketDetail ? `${label} / ${state.orderCallbackSocketDetail}` : label;
    status.className = state.orderCallbackSocketState === 'open' ? 'is-ok' : (state.orderCallbackSocketState === 'error' ? 'is-error' : '');
  }
  const filter = $('callbackFilterStatus');
  if (filter) {
    const accountId = selectedAccount() || '--';
    filter.textContent = `${selectedBridge()} / ${accountTypeLabel(selectedAccountType())} / ${accountId} / trader:*`;
  }
  const last = $('callbackLastEventStatus');
  if (last) {
    last.textContent = state.callbackLastEventAt
      ? `${state.callbackLastEventAt} / ${state.callbackLastEventName || '回调'}`
      : '尚未收到真实回调';
  }
  const seq = $('callbackSeqStatus');
  if (seq) {
    const hello = state.orderCallbackHello || {};
    const clientCount = hello.clients ?? hello.client_count;
    const clients = hasValue(clientCount) ? ` / clients ${clientCount}` : '';
    seq.textContent = `seq ${state.callbackSeq || 0}${clients}`;
  }
  const reconnectBtn = $('callbackReconnectBtn');
  if (reconnectBtn) reconnectBtn.disabled = !state.appStarted || !realtimeOrdersEnabled();
}

function setOrderCallbackSocketState(status, detail = '') {
  state.orderCallbackSocketState = status;
  state.orderCallbackSocketDetail = detail;
  updateCallbackStatusUi();
}

function formatCallbackJson(value) {
  try {
    return JSON.stringify(value, null, 2);
  } catch (error) {
    return String(value);
  }
}

function appendServerCallbackEvent(event, options = {}) {
  if (!event || typeof event !== 'object') return false;
  const seq = Number(event.seq || 0);
  if (seq && seq <= state.callbackSeq) return false;
  if (seq) state.callbackSeq = Math.max(state.callbackSeq, seq);
  const row = normalizeCallbackEvent(event);
  state.callbackEvents.unshift(row);
  // Bound each event category separately so frequent assets cannot evict orders.
  const counts = {};
  state.callbackEvents = state.callbackEvents.filter((item) => {
    const key = callbackFilterKey(item.type);
    counts[key] = (counts[key] || 0) + 1;
    return counts[key] <= 200;
  });
  state.callbackLastEventAt = row.time;
  state.callbackLastEventName = row.label;
  updateCallbackCount();
  updateCallbackStatusUi();
  if (options.render !== false && state.currentView === 'callbacks' && callbackEventVisible(row)) {
    renderCallbacks();
  }
  return row;
}

function callbackEventIsTradeRelated(event) {
  const name = callbackEventName(event);
  return name.includes('order') || name.includes('on_stock_trade') || name.includes('deal') || name.includes('cancel');
}

function callbackEventIsOrderRow(event) {
  return callbackEventName(event).includes('on_stock_order');
}

function orderRowFromCallbackEvent(event) {
  if (!callbackEventIsOrderRow(event)) return null;
  const data = callbackEventData(event);
  if (!data || typeof data !== 'object') return null;
  const row = { ...data };
  if (!hasValue(firstField(row, ORDER_TIME_FIELDS)) && hasValue(event.received_at)) {
    row.order_time = callbackReceivedMs(event);
  }
  return orderKey(row) ? row : null;
}

function rememberOrderCallbackMeta(row) {
  if (!row || !row.order_id) return;
  if (state.orderCallbackMeta.has(row.order_id)) state.orderCallbackMeta.delete(row.order_id);
  state.orderCallbackMeta.set(row.order_id, {
    label: row.label,
    type: row.type,
    className: row.className,
    time: row.time,
    seq: row.seq,
    status: row.status,
  });
  while (state.orderCallbackMeta.size > ORDER_SNAPSHOT_LIMIT) {
    const oldest = state.orderCallbackMeta.keys().next().value;
    if (!oldest) break;
    state.orderCallbackMeta.delete(oldest);
  }
}

function orderCallbackMetaForRow(row) {
  const id = orderKey(row);
  return id ? state.orderCallbackMeta.get(id) : null;
}

function mergeOrderCallbackRow(row) {
  if (!row) return false;
  const id = orderKey(row);
  if (!id) return false;
  if (isCfquantOrder(row)) rememberCfquantOrder(row);
  const rows = (state.latestOrders || []).slice();
  const index = rows.findIndex((item) => orderKey(item) === id);
  if (index >= 0) rows[index] = { ...rows[index], ...row };
  else rows.push(row);
  markOrderHighlight(id, index >= 0 ? 'updated' : 'new');
  renderOrders({ data: rows });
  return true;
}

function visibleOrderCallbackSections() {
  if (!state.appStarted || !visiblePage() || !realtimeOrdersEnabled()) return [];
  if (state.currentView === 'orders') return ['orders'];
  if (state.currentView === 'overview') return ['asset', 'positions', 'orders'];
  if (state.currentView !== 'trade') return [];
  const tab = document.querySelector('.data-tab.active')?.dataset.tab;
  return ['asset', 'positions', ...(['orders', 'trades'].includes(tab) ? [tab] : [])];
}

function clearOrderCallbackRefresh() {
  if (state.orderCallbackRefreshTimer) window.clearTimeout(state.orderCallbackRefreshTimer);
  state.orderCallbackRefreshTimer = null;
  state.orderCallbackRefreshSections.clear();
  state.orderCallbackRefreshPending = false;
}

function refreshVisibleOrderCache() {
  const visible = visibleOrderCallbackSections();
  if (!visible.length) {
    clearOrderCallbackRefresh();
    return;
  }
  // Keep reading after the last callback so a delayed reconciliation reaches
  // the page. Only visible tables renew their server-side cache subscription.
  scheduleOrderCallbackRefresh(visible.filter(section => ['orders', 'trades'].includes(section)).join(','));
}

function runOrderCallbackRefresh() {
  state.orderCallbackRefreshTimer = null;
  const visible = visibleOrderCallbackSections();
  if (!visible.length) {
    clearOrderCallbackRefresh();
    return;
  }
  if (state.orderCallbackRefreshInFlight) {
    state.orderCallbackRefreshPending = true;
    return;
  }
  const sections = Array.from(state.orderCallbackRefreshSections).filter(section => visible.includes(section));
  state.orderCallbackRefreshSections.clear();
  if (!sections.length) return;
  state.orderCallbackRefreshInFlight = true;
  state.orderCallbackRefreshLastAt = performance.now();
  // All automatic readers share AccountDataCache's single-flight, event
  // throttle and failure backoff. Explicit user actions keep their live path.
  refreshAccount(sections.join(','))
    .catch((error) => logRequestError('回调刷新交易数据失败', error, { sections }, { category: 'account' }))
    .finally(() => {
      state.orderCallbackRefreshInFlight = false;
      if (state.orderCallbackRefreshPending || state.orderCallbackRefreshSections.size) {
        state.orderCallbackRefreshPending = false;
        scheduleOrderCallbackRefresh();
      }
    });
}

function scheduleOrderCallbackRefresh(sections = '') {
  const visible = visibleOrderCallbackSections();
  if (!visible.length) {
    clearOrderCallbackRefresh();
    return;
  }
  String(sections).split(',').forEach((section) => {
    const value = section.trim();
    if (visible.includes(value)) state.orderCallbackRefreshSections.add(value);
  });
  if (state.orderCallbackRefreshTimer || !state.orderCallbackRefreshSections.size) return;
  const delay = Math.max(0, state.orderCallbackRefreshLastAt + ORDER_CACHE_POLL_INTERVAL_MS - performance.now());
  state.orderCallbackRefreshTimer = window.setTimeout(runOrderCallbackRefresh, delay);
}

function handleOrderCallbackEvent(event, options = {}) {
  const row = appendServerCallbackEvent(event, { render: false });
  if (!row) return;
  const data = callbackEventData(event);
  rememberCfquantOrder(data);
  rememberOrderCallbackMeta(row);
  const merged = mergeOrderCallbackRow(orderRowFromCallbackEvent(event));
  const name = callbackEventName(event);
  if (name.includes('stock_trade')) {
    scheduleOrderCallbackRefresh('asset,positions,orders,trades');
  } else if (name.includes('stock_asset') || name.includes('stock_position')) {
    scheduleOrderCallbackRefresh('asset,positions');
  } else if (!merged && callbackEventIsTradeRelated(event)) {
    scheduleOrderCallbackRefresh('orders');
  }
  if (options.render !== false && state.currentView === 'callbacks' && callbackEventVisible(row)) {
    renderCallbacks();
  }
}

function handleOrderCallbackPayload(payload) {
  if (!payload) return;
  if (payload.type === 'hello') {
    state.orderCallbackHello = payload;
    const clientText = hasValue(payload.clients) ? `clients ${payload.clients}` : '';
    const prefixText = payload.event_prefix || 'trader:*';
    setOrderCallbackSocketState('open', [prefixText, clientText].filter(Boolean).join(' / '));
    return;
  }
  if (payload.type === 'history' && Array.isArray(payload.events)) {
    payload.events.forEach((event) => handleOrderCallbackEvent(event, { render: false }));
    if (state.currentView === 'callbacks') renderCallbacks();
    return;
  }
  if (payload.type === 'callback' && payload.event) {
    const event = payload.cached && payload.event && typeof payload.event === 'object'
      ? { ...payload.event, cached: true }
      : payload.event;
    handleOrderCallbackEvent(event);
  }
}

function realtimeOrdersEnabled() {
  const control = $('autoRefresh');
  return !control || control.checked;
}

function closeOrderCallbackSocket() {
  if (state.orderCallbackReconnectTimer) {
    window.clearTimeout(state.orderCallbackReconnectTimer);
    state.orderCallbackReconnectTimer = null;
  }
  const socket = state.orderCallbackSocket;
  state.orderCallbackSocket = null;
  state.orderCallbackKey = '';
  if (socket) {
    try {
      socket.close();
    } catch (error) {
      // ignore stale sockets
    }
  }
  setOrderCallbackSocketState(realtimeOrdersEnabled() ? 'closed' : 'disabled', realtimeOrdersEnabled() ? '' : '实时回调开关关闭');
}

function connectOrderCallbackSocket(options = {}) {
  if (!state.appStarted || !realtimeOrdersEnabled()) {
    closeOrderCallbackSocket();
    setOrderCallbackSocketState(realtimeOrdersEnabled() ? 'idle' : 'disabled', realtimeOrdersEnabled() ? '应用尚未启动' : '实时回调开关关闭');
    return;
  }
  const accountId = selectedAccount();
  if (!accountId) {
    closeOrderCallbackSocket();
    setOrderCallbackSocketState('idle', '未选择账号');
    return;
  }
  const bridgeId = selectedBridge();
  const accountType = selectedAccountType();
  const accountKey = selectedAccountKey();
  const socketKey = `${bridgeId}|${accountType}|${accountKey || accountId}`;
  if (!options.force && state.orderCallbackSocket && state.orderCallbackKey === socketKey) return;
  closeOrderCallbackSocket();

  const params = new URLSearchParams();
  params.set('bridge_id', bridgeId);
  params.set('account_id', accountId);
  params.set('account_type', accountType);
  if (accountKey) params.set('account_key', accountKey);
  params.set('event_prefix', 'trader:');
  const socket = new WebSocket(apiWsUrl(`/ws/callbacks?${params.toString()}`));
  const logAccount = logAccountContext({ account_id: accountId, account_key: accountKey, account_type: accountType, bridge_id: bridgeId });
  state.orderCallbackSocket = socket;
  state.orderCallbackKey = socketKey;
  setOrderCallbackSocketState('connecting', `${accountTypeLabel(accountType)} ${accountId}`);
  socket.onopen = () => {
    if (state.orderCallbackSocket !== socket) return;
    setOrderCallbackSocketState('open', `${accountTypeLabel(accountType)} ${accountId}`);
    logCallbackResult(logAccount, 'socket');
  };
  socket.onmessage = (event) => {
    if (state.orderCallbackSocket !== socket) return;
    try {
      handleOrderCallbackPayload(JSON.parse(event.data));
      logCallbackResult(logAccount, 'parse');
    } catch (error) {
      logCallbackResult(logAccount, 'parse', error);
    }
  };
  socket.onerror = () => {
    if (state.orderCallbackSocket === socket) {
      setOrderCallbackSocketState('error', 'WebSocket 异常');
      logCallbackResult(logAccount, 'socket', new Error('WebSocket 连接异常'));
    }
  };
  socket.onclose = () => {
    if (state.orderCallbackSocket !== socket) return;
    state.orderCallbackSocket = null;
    state.orderCallbackKey = '';
    setOrderCallbackSocketState('closed', '等待重连');
    if (!state.appStarted || !realtimeOrdersEnabled() || document.hidden) return;
    state.orderCallbackReconnectTimer = window.setTimeout(() => {
      state.orderCallbackReconnectTimer = null;
      connectOrderCallbackSocket({ force: true });
    }, 2000);
  };
}

function restartOrderCallbackSocket() {
  closeOrderCallbackSocket();
  connectOrderCallbackSocket({ force: true });
}

function logCallbackResult(account, operation, error = null) {
  const labels = { poll: '回调拉取', socket: '实时回调连接', parse: '回调消息解析' };
  log(`${labels[operation]}${error ? '失败' : '已恢复'}`, error ? { error: error.message } : undefined, {
    category: 'callbacks', account,
    incident: {
      operation, label: labels[operation], resolved: !error,
      reason: JSON.stringify([operation, error?.message]),
      recoveredSummary: `${labels[operation]}已恢复`,
      summary: `${labels[operation]}失败：${error?.message || ''}`, attempt: performance.now(),
    },
  });
}

async function refreshCallbacks() {
  const account = logAccountContext();
  try {
    const params = new URLSearchParams();
    params.set('bridge_id', account.bridge);
    params.set('account_id', account.id);
    params.set('account_type', account.type);
    if (account.key) params.set('account_key', account.key);
    params.set('event_prefix', 'trader:');
    params.set('since', state.callbackSeq);
    params.set('limit', 200);
    const payload = await api(`/api/callbacks?${params.toString()}`);
    logCallbackResult(account, 'poll');
    if (selectedAccountKey() !== account.key || selectedBridge() !== account.bridge) return;
    const events = payload.events || [];
    if (!events.length) return;
    events.forEach((event) => handleOrderCallbackEvent(event, { render: false }));
    if (state.currentView === 'callbacks') {
      renderCallbacks();
    }
  } catch (error) {
    logCallbackResult(account, 'poll', error);
  }
}

function renderCallbacks() {
  updateCallbackCount();
  updateCallbackStatusUi();
  const body = $('callbacksBody');
  if (!body) return;
  const html = visibleCallbackEvents().map((row) => `<tr>
    <td>${esc(row.time)}</td>
    <td>
      <span class="callback-event-pill ${esc(row.className || '')}">${esc(row.label)}</span>
      <small class="callback-raw-event">${esc(row.type)}</small>
    </td>
    <td>
      <strong>${esc(row.account_id)}</strong>
      <small>${esc(accountTypeLabel(row.account_type || selectedAccountType()))}</small>
    </td>
    <td>
      <strong>${esc(row.code)}</strong>
      <small>${esc(row.name)}</small>
    </td>
    <td>
      <strong>${esc(row.order_id)}</strong>
      ${row.is_trade && row.traded_id ? `<small>成交号 ${esc(row.traded_id)}</small>` : ''}
    </td>
    <td class="num">${money(row.price)}</td>
    <td class="num">${esc(row.volume)}</td>
    <td class="num">${esc(row.traded)}</td>
    <td class="callback-summary-cell">
      <strong>${esc(row.status)}</strong>
      <small>${esc(row.summary || `字段 ${row.payload_fields || 0}`)}</small>
    </td>
    <td>
      <span>${esc(row.source)}</span>
      ${row.cached ? '<small>缓存</small>' : ''}
    </td>
    <td>
      <details class="callback-detail">
        <summary>完整 JSON</summary>
        <pre>${esc(formatCallbackJson(row.raw))}</pre>
      </details>
    </td>
  </tr>`).join('');
  body.innerHTML = html || `<tr><td colspan="11">${state.callbackEvents.length ? '当前筛选下暂无回调，请勾选其他事件类型。' : '暂无真实回调事件。请确认 QMT 端已启用交易主推并加载 cfquant 回调桥。'}</td></tr>`;
}

function renderOrders(section) {
  const rows = (section && Array.isArray(section.data)) ? section.data : [];
  state.latestOrders = rows.slice();
  trackOrderEvents(rows);
  const cancelableCount = rows.filter(isCancelableOrder).length;
  $('orderCount').textContent = `${rows.length} 条 / ${cancelableCount} 条可撤`;
  const sortedRows = sortedOrderRows(rows);
  const html = orderRowsHtml(sortedRows, { includeTime: true });
  $('ordersBody').innerHTML = html || '<tr><td colspan="11">无委托数据</td></tr>';
  const tradeBody = $('tradeOrdersBody');
  if (tradeBody) {
    tradeBody.innerHTML = html || '<tr><td colspan="11">无委托数据</td></tr>';
  }
  $('selectAllOrders').checked = false;
  const tradeSelectAll = $('selectAllTradeOrders');
  if (tradeSelectAll) tradeSelectAll.checked = false;
  renderOrderSortHeaders();
}

function orderCallbackCellHtml(row) {
  const meta = orderCallbackMetaForRow(row);
  if (!meta) return '<span class="order-callback-empty">未收到</span>';
  return `<span class="order-callback-tag ${esc(meta.className || '')}">${esc(meta.label)}</span><small>${esc(meta.time)}${meta.seq ? ` / seq ${esc(meta.seq)}` : ''}</small>`;
}

function orderRowsHtml(rows, options = {}) {
  const includeTime = !!options.includeTime;
  return rows.map((row, index) => {
    const code = orderCode(row);
    const orderId = orderKey(row);
    const cancelable = isCancelableOrder(row);
    const highlightType = orderHighlightType(row);
    const highlightClass = highlightType ? ` order-row-highlight order-row-${highlightType}` : '';
    const junk = isJunkOrder(row);
    const statusReason = orderStatusReason(row);
    const reasonText = junk
      ? (statusReason || 'QMT未返回废单原因')
      : '';
    return `<tr class="clickable${highlightClass}" data-order-id="${esc(orderId)}" data-code="${esc(code)}" data-cancelable="${cancelable ? '1' : '0'}">
      <td><input class="order-select" type="checkbox" data-order-id="${esc(orderId)}"${cancelable ? '' : ' disabled'}></td>
      <td class="num">${index + 1}</td>
      ${includeTime ? `<td>${esc(orderTime(row))}</td>` : ''}
      <td><span class="source-pill ${orderSourceClass(row)}">${esc(orderSource(row))}</span></td>
      <td>${esc(code)}</td>
      <td>${esc(orderName(row))}</td>
      <td class="num">${esc(orderVolume(row))}</td>
      <td class="num">${esc(tradedVolume(row))}</td>
      <td class="order-status-cell"${reasonText ? ` title="${esc(reasonText)}"` : ''}>
        <strong>${esc(orderStatus(row))}</strong>
        ${reasonText ? `<small class="order-status-reason">废单原因：${esc(reasonText)}</small>` : ''}
      </td>
      <td class="order-callback-cell">${orderCallbackCellHtml(row)}</td>
      <td>${esc(orderId)}</td>
    </tr>`;
  }).join('');
}

function renderTrades(section) {
  const rows = (section && Array.isArray(section.data)) ? section.data : [];
  const html = rows.slice().reverse().map((row) => `<tr>
    <td>${plain(tradeTime(row))}</td>
    <td>${plain(row.stock_code || `${row.m_strInstrumentID || ''}.${row.m_strExchangeID || ''}`)}</td>
    <td>${plain(row.instrument_name || row.m_strInstrumentName)}</td>
    <td class="num">${money(row.price ?? row.m_dPrice)}</td>
    <td class="num">${plain(row.volume ?? row.m_nVolume)}</td>
    <td class="num">${money(row.trade_amount ?? row.m_dTradeAmount)}</td>
  </tr>`).join('');
  const body = $('tradeTradesBody');
  if (body) {
    body.innerHTML = html || '<tr><td colspan="6">无成交数据</td></tr>';
  }
}

const accountRefreshStates = new Map();
const accountRenderedSnapshots = new Map();

function accountFailureSignature(section) {
  // Cache age and HTTP read time change on every poll; the failed query does not.
  const children = Object.entries(section.market_results || {}).sort(([a], [b]) => a.localeCompare(b))
    .map(([market, row]) => [market, row.checked_at, row.error]);
  return JSON.stringify([section.checked_at, section.error, section.partial_errors, children]);
}

function accountQueryLogOptions(name, section, identity, resolved = false) {
  const labels = { asset: '资产', positions: '持仓', orders: '委托', trades: '成交' };
  const error = String(section.error || '');
  const disconnected = section.error_code === 'QMT_BRIDGE_NOT_CONNECTED' || /QMT pipe bridge not connected/.test(error);
  const awaitingMode = /awaiting account mode confirmation/.test(error);
  const markets = Object.entries(section.market_results || {}).filter(([, row]) => row.error || row.refresh_ok === false)
    .map(([market, row]) => [market, row.error_code, row.error]).sort();
  return {
    category: 'account', account: logAccountContext(section, identity),
    incident: {
      operation: name, label: labels[name], resolved,
      reason: JSON.stringify([
        disconnected ? 'QMT_BRIDGE_NOT_CONNECTED' : awaitingMode ? 'QMT_MODE_PENDING' : section.error_code || error,
        section.request_channel || '', markets, section.partial_errors || [],
      ]),
      summary: disconnected ? 'QMT 通道未连接，账号查询失败'
        : awaitingMode ? 'QMT 策略等待运行模式确认' : `账号查询失败：${error || (section.partial_errors || []).join('；') || '部分来源未返回数据'}`,
      attempt: accountFailureSignature(section),
    },
  };
}

function accountQueryLogDetails(section, identity) {
  const fields = ['error', 'error_code', 'checked_at_text', 'next_retry_at', 'request_channel', 'partial_errors'];
  const details = { account_key: identity[0], channel: identity[3] };
  for (const field of fields) if (section[field] !== undefined) details[field] = section[field];
  details.market_results = Object.fromEntries(Object.entries(section.market_results || {}).map(([market, row]) => [market,
    Object.fromEntries(fields.filter(field => row[field] !== undefined).map(field => [field, row[field]])),
  ]));
  return details;
}

function renderAccountSection(name, section, identity) {
  const labels = { asset: '资产', positions: '持仓', orders: '委托', trades: '成交' };
  const renderers = { asset: renderAsset, positions: renderPositions, orders: renderOrders, trades: renderTrades };
  const hasData = !!section.ok || (section.stale === true && section.has_data === true);
  const failed = !section.ok || section.refresh_ok === false || !!(section.partial_errors || []).length;
  const snapshotKey = identity.join('|');
  const snapshotTimes = Object.fromEntries(Object.entries(section.market_results || { default: section })
    .map(([market, row]) => [market, Number(row?.data_checked_at || row?.checked_at || 0)]));
  const displayed = accountRenderedSnapshots.get(name);
  const fullList = name === 'orders' || name === 'trades';
  // A repeated/older cached snapshot must not undo a newer manual query or
  // locally merged order callback. Still update failure notices below.
  const keepRows = fullList && hasData && section.cached && displayed?.key === snapshotKey
    && Object.keys(snapshotTimes).length > 0
    && Object.keys(snapshotTimes).length === Object.keys(displayed.times).length
    && Object.entries(snapshotTimes).every(([market, at]) => at > 0 && at <= displayed.times[market]);
  if (!keepRows) {
    renderers[name](hasData ? section : {});
    if (fullList) accountRenderedSnapshots.set(name, { key: snapshotKey, times: hasData ? snapshotTimes : {} });
  }
  if (!hasData && name !== 'asset') {
    const bodies = { positions: ['positionsBody', 'tradePositionsBody'], orders: ['ordersBody', 'tradeOrdersBody'], trades: ['tradeTradesBody'] };
    const columns = { positions: 7, orders: 11, trades: 6 };
    for (const id of bodies[name]) {
      const node = $(id);
      if (node) node.innerHTML = `<tr><td colspan="${columns[name]}">查询未成功，暂无可用数据</td></tr>`;
    }
    const counter = $(name === 'positions' ? 'positionCount' : name === 'orders' ? 'orderCount' : '');
    if (counter) counter.textContent = '--';
  }
  let notice = '';
  if (failed) {
    if (section.error_code === 'QMT_BRIDGE_NOT_CONNECTED') {
      notice = hasData
        ? 'QMT \u901a\u9053\u672a\u8fde\u63a5\uff0c\u663e\u793a\u4e0a\u6b21\u6210\u529f\u6570\u636e'
        : 'QMT \u901a\u9053\u672a\u8fde\u63a5\uff0c\u7b49\u5f85\u6062\u590d';
    } else if (section.stale && hasData) {
      notice = `刷新失败，数据已过期；最近完整查询：${section.data_checked_at_text || '时间未知'}。`;
    } else if (hasData) {
      notice = '部分来源刷新失败，当前数据可能不完整。';
    } else {
      notice = section.warming_up ? '正在获取数据。' : '查询失败，暂无可用数据。';
    }
    if (section.next_retry_at) notice += ` 下次尝试：${new Date(section.next_retry_at * 1000).toLocaleTimeString('zh-CN', { hour12: false })}。`;
  }
  document.querySelectorAll(`[data-account-refresh-section="${name}"]`).forEach(node => {
    node.textContent = notice;
    node.hidden = !notice;
  });
  const key = JSON.stringify([identity, name]);
  const previous = accountRefreshStates.get(key);
  const signature = accountFailureSignature(section);
  if (failed && !section.warming_up && (!previous || !previous.failed || previous.signature !== signature)) {
    log(`${labels[name]}查询失败`, accountQueryLogDetails(section, identity), accountQueryLogOptions(name, section, identity));
  } else if (!failed && previous && previous.failed) {
    log(`${labels[name]}查询已恢复`, { account_key: section.account_key || identity[0], checked_at: section.checked_at },
      accountQueryLogOptions(name, section, identity, true));
  }
  if (!section.warming_up) accountRefreshStates.set(key, { failed, signature });
  if (accountRefreshStates.size > 500) accountRefreshStates.delete(accountRefreshStates.keys().next().value);
}

async function refreshAccount(sections = 'asset,positions', options = {}) {
  const accountId = selectedAccount();
  const accountType = selectedAccountType();
  const accountKey = selectedAccountKey();
  const channel = selectedChannel();
  const bridgeId = selectedBridge();
  if (!accountId) {
    log('账号为空');
    return;
  }
  const params = new URLSearchParams();
  params.set('bridge_id', bridgeId);
  params.set('account_id', accountId);
  params.set('account_type', accountType);
  if (accountKey) params.set('account_key', accountKey);
  params.set('channel', channel);
  params.set('sections', sections);
  if (options.force) params.set('force', '1');
  if (options.subscribe === false) params.set('subscribe', '0');
  const account = logAccountContext({ account_id: accountId }, [accountKey || accountId, accountType, bridgeId, channel]);
  const logTransport = error => {
    const labels = { asset: '资产', positions: '持仓', orders: '委托', trades: '成交' };
    for (const section of sections.split(',')) {
      log(error ? '账号查询接口访问失败' : '账号查询接口已恢复', error ? { error: error.message } : undefined, {
        category: 'account', account,
        incident: {
          operation: `http:${section}`, label: `${labels[section] || section}接口`, resolved: !error,
          reason: `http:${error?.message || ''}`, summary: `账号查询接口访问失败：${error?.message || ''}`,
          recoveredSummary: '账号查询接口访问已恢复',
          attempt: performance.now(),
        },
      });
    }
  };
  let data;
  try {
    data = await api(`/api/account?${params.toString()}`);
    logTransport(null);
  } catch (error) {
    logTransport(error);
    error.accountQueryLogged = true;
    throw error;
  }
  if (selectedAccount() !== accountId || selectedAccountType() !== accountType || selectedAccountKey() !== accountKey
      || selectedBridge() !== bridgeId || selectedChannel() !== channel) return;
  for (const name of ['asset', 'positions', 'orders', 'trades']) {
    if (data[name]) renderAccountSection(name, data[name], [accountKey || accountId, accountType, bridgeId, channel]);
  }
  $('lastRefresh').textContent = data.cache && data.cache.checked_at_text ? data.cache.checked_at_text : nowText();
}

function normalizeStockCode(value) {
  const raw = String(value || '').trim().toUpperCase();
  if (!raw) return '';
  const parts = raw.split('.');
  let code = parts[0] || '';
  let market = parts[1] || '';
  if (!/^\d+$/.test(code)) return raw;
  const number = Number(code);
  if (!Number.isInteger(number) || number < 0 || number > 999999) return raw;
  if (['HK', 'HGT', 'SGT'].includes(market)) {
    if (code.length > 5 || number <= 0) return raw;
    return `${String(number).padStart(5, '0')}.${market}`;
  }
  code = String(number).padStart(6, '0');
  if (!market) market = code.startsWith('6') ? 'SH' : 'SZ';
  if (market !== 'SH' && market !== 'SZ') return raw;
  return `${code}.${market}`;
}

function buildOrderConfirmation(form) {
  const accountType = normalizeAccountType(state.accountType || 'STOCK');
  let action = form.side.value;
  if (accountType === 'CREDIT' && form.credit_action) {
    action = creditOrderActionMeta(form.credit_action.value, form.side.value).value;
  } else if (isDerivativeAccountType(accountType) && form.order_action) {
    action = derivativeOrderActionMeta(accountType, form.order_action.value, form.side.value).value;
  }
  const code = normalizeStockCode(form.stock_code.value);
  const volume = Number(form.volume.value || 0);
  const priceType = Number((form.price_type && form.price_type.value) || FIX_PRICE);
  const price = Number(form.price.value || 0);
  if (!code || !volume || (priceType === FIX_PRICE && !price)) return '';
  return `${String(action || '').toUpperCase()} ${code} ${volume} @ ${price.toFixed(3)}`;
}

function buildCancelConfirmation(form) {
  const orderId = form.order_id.value.trim();
  return orderId ? `CANCEL ${orderId}` : '';
}

async function submitOrder(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const accountType = selectedAccountType();
  const creditAction = accountType === 'CREDIT' && form.credit_action
    ? creditOrderActionMeta(form.credit_action.value, form.side.value).value
    : '';
  const derivativeAction = isDerivativeAccountType(accountType) && form.order_action
    ? derivativeOrderActionMeta(accountType, form.order_action.value, form.side.value).value
    : '';
  const body = {
    bridge_id: selectedBridge(),
    channel: selectedTradeChannel(),
    account_id: selectedAccount(),
    account_type: accountType,
    account_key: selectedAccountKey(),
    side: form.side.value,
    stock_code: normalizeStockCode(form.stock_code.value),
    price_type: Number((form.price_type && form.price_type.value) || FIX_PRICE),
    price: Number(form.price.value),
    volume: Number(form.volume.value),
    confirm_text: form.confirm_text.value.trim(),
  };
  if (creditAction) body.credit_action = creditAction;
  if (derivativeAction) body.order_action = derivativeAction;
  try {
    const data = await api('/api/order', { method: 'POST', body: JSON.stringify(body) });
    rememberCfquantOrder(data);
    log('委托已提交', data);
    await refreshAccount('asset,positions', { force: true });
    await refreshAccount('orders', { force: true, subscribe: false });
  } catch (error) {
    logRequestError('委托失败', error);
  }
}

function parseBatchOrders(text) {
  const lines = String(text || '').split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  return lines.map((line, index) => {
    const parts = line.split(/[,\s]+/).map((item) => item.trim()).filter(Boolean);
    if (parts.length < 3) {
      throw new Error(`第 ${index + 1} 行格式应为：代码,价格,数量`);
    }
    const row = {
      side: 'buy',
      stock_code: normalizeStockCode(parts[0]),
      price: Number(parts[1]),
      volume: Number(parts[2]),
    };
    const extra = String(parts[3] || '').trim();
    if (extra) {
      const normalized = extra.toLowerCase();
      if (normalized === 'buy' || normalized === 'sell') row.side = normalized;
      else {
        row.credit_action = normalized;
        row.order_action = normalized;
      }
    }
    return row;
  });
}

function updateBatchOrderHint() {
  const form = $('batchOrderForm');
  try {
    const orders = parseBatchOrders(form.orders_text.value);
    const expected = orders.length ? `BATCH ${orders.length}` : '';
    $('batchOrderHint').textContent = expected;
    if (!form.confirm_text.value || /^BATCH\s+\d+$/.test(form.confirm_text.value.trim())) {
      form.confirm_text.value = expected;
    }
  } catch (error) {
    $('batchOrderHint').textContent = error.message;
  }
}

async function submitBatchOrders(event) {
  event.preventDefault();
  const form = event.currentTarget;
  try {
    const orders = parseBatchOrders(form.orders_text.value);
    if (!orders.length) {
      log('批量委托为空');
      return;
    }
    const accountType = selectedAccountType();
    const creditAction = accountType === 'CREDIT' && form.credit_action
      ? creditOrderActionMeta(form.credit_action.value).value
      : '';
    const derivativeAction = isDerivativeAccountType(accountType) && form.order_action
      ? derivativeOrderActionMeta(accountType, form.order_action.value).value
      : '';
    const body = {
      bridge_id: selectedBridge(),
      channel: selectedTradeChannel(),
      account_id: selectedAccount(),
      account_type: accountType,
      account_key: selectedAccountKey(),
      price_type: Number((form.price_type && form.price_type.value) || FIX_PRICE),
      orders,
      confirm_text: form.confirm_text.value.trim(),
    };
    if (creditAction) body.credit_action = creditAction;
    if (derivativeAction) body.order_action = derivativeAction;
    const data = await api('/api/orders/batch', { method: 'POST', body: JSON.stringify(body) });
    rememberCfquantOrder(data);
    log('批量委托已提交', data);
    await refreshAccount('asset,positions', { force: true });
    await refreshAccount('orders', { force: true, subscribe: false });
  } catch (error) {
    logRequestError('批量委托失败', error);
  }
}

async function sendCancel(orderId, channel) {
  const body = {
    bridge_id: selectedBridge(),
    channel: channel || selectedTradeChannel(),
    account_id: selectedAccount(),
    account_type: selectedAccountType(),
    account_key: selectedAccountKey(),
    order_id: String(orderId || '').trim(),
    confirm_text: `CANCEL ${String(orderId || '').trim()}`,
  };
  const data = await api('/api/cancel', { method: 'POST', body: JSON.stringify(body) });
  log('撤单已提交', data);
  await refreshAccount('orders', { force: true, subscribe: false });
}

async function cancelOrder(event) {
  event.preventDefault();
  const form = event.currentTarget;
  try {
    await sendCancel(form.order_id.value.trim(), form.channel.value);
  } catch (error) {
    logRequestError('撤单失败', error);
  }
}

async function cancelOrderFromRow(row) {
  const orderId = row.dataset.orderId;
  if (!orderId || orderId === '--') return;
  if (row.dataset.cancelable !== '1') return;
  const channel = selectedTradeChannel();
  const confirmed = window.confirm(`确认撤单 ${orderId}？`);
  if (!confirmed) return;
  try {
    await sendCancel(orderId, channel);
  } catch (error) {
    logRequestError('双击撤单失败', error, { order_id: orderId });
  }
}

async function cancelSelectedOrders() {
  const checked = Array.from(document.querySelectorAll('.order-select:not(:disabled):checked'));
  const ids = [...new Set(checked.map((item) => item.dataset.orderId).filter(Boolean))];
  if (!ids.length) {
    log('未选择可撤委托');
    return;
  }
  const confirmed = window.confirm(`确认撤销 ${ids.length} 笔委托？`);
  if (!confirmed) return;
  const channel = selectedTradeChannel();
  for (const orderId of ids) {
    try {
      await sendCancel(orderId, channel);
    } catch (error) {
      logRequestError('批量撤单失败', error, { order_id: orderId });
    }
  }
  await refreshAccount('orders', { force: true, subscribe: false });
}

function wireForms() {
  const orderForm = $('orderForm');
  const refreshOrderHint = () => {
    const expected = buildOrderConfirmation(orderForm);
    $('orderHint').textContent = expected;
    if (!orderForm.confirm_text.value || orderForm.confirm_text.value === state.lastOrderConfirm) {
      orderForm.confirm_text.value = expected;
    }
    state.lastOrderConfirm = expected;
  };
  orderForm.addEventListener('input', refreshOrderHint);
  orderForm.addEventListener('submit', submitOrder);
  if (orderForm.credit_action) {
    orderForm.credit_action.addEventListener('change', () => {
      const action = creditOrderActionMeta(orderForm.credit_action.value, orderForm.side.value);
      orderForm.side.value = action.side;
      setTradeTabSide(action.side);
      refreshOrderHint();
    });
  }
  if (orderForm.order_action) {
    orderForm.order_action.addEventListener('change', () => {
      const accountType = normalizeAccountType(state.accountType || selectedAccountType());
      const action = derivativeOrderActionMeta(accountType, orderForm.order_action.value, orderForm.side.value);
      if (action.side) {
        orderForm.side.value = action.side;
        setTradeTabSide(action.side);
      }
      refreshOrderHint();
    });
  }
  if (orderForm.price_type) {
    orderForm.price_type.addEventListener('change', refreshOrderHint);
  }
  const batchOrderForm = $('batchOrderForm');
  batchOrderForm.addEventListener('input', updateBatchOrderHint);
  batchOrderForm.addEventListener('submit', submitBatchOrders);
  if (batchOrderForm.credit_action) {
    batchOrderForm.credit_action.addEventListener('change', updateBatchOrderHint);
  }
  if (batchOrderForm.order_action) {
    batchOrderForm.order_action.addEventListener('change', updateBatchOrderHint);
  }
  if (batchOrderForm.price_type) {
    batchOrderForm.price_type.addEventListener('change', updateBatchOrderHint);
  }
  document.querySelectorAll('.trade-tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      const side = tab.dataset.side === 'sell' ? 'sell' : 'buy';
      orderForm.side.value = side;
      if (normalizeAccountType(state.accountType || selectedAccountType()) === 'CREDIT' && orderForm.credit_action) {
        orderForm.credit_action.value = side === 'sell' ? 'credit_sell' : 'credit_buy';
      }
      if (isDerivativeAccountType(state.accountType || selectedAccountType()) && orderForm.order_action) {
        const accountType = normalizeAccountType(state.accountType || selectedAccountType());
        orderForm.order_action.value = derivativeDefaultOrderAction(accountType, side);
      }
      setTradeTabSide(side);
      refreshOrderHint();
    });
  });
  syncCreditOrderControls();
  $('ordersBody').addEventListener('dblclick', (event) => {
    const row = event.target.closest('tr[data-order-id]');
    if (row) cancelOrderFromRow(row);
  });
  $('selectAllOrders').addEventListener('change', (event) => {
    document.querySelectorAll('.order-select:not(:disabled)').forEach((item) => {
      item.checked = event.target.checked;
    });
  });
  $('selectAllTradeOrders').addEventListener('change', (event) => {
    document.querySelectorAll('.order-select:not(:disabled)').forEach((item) => {
      item.checked = event.target.checked;
    });
  });
  $('cancelSelectedBtn').addEventListener('click', cancelSelectedOrders);
  wireOrderSortHeaders();
}

function wireNavigation() {
  document.querySelectorAll('.nav-item').forEach((node) => {
    node.addEventListener('click', () => setView(node.dataset.view));
  });
  window.addEventListener('pagehide', () => {
    stopQuoteLive({ beacon: true });
    closeDownloadSocket();
    closeOrderCallbackSocket();
  });
  window.addEventListener('beforeunload', () => {
    stopQuoteLive({ beacon: true });
    closeDownloadSocket();
    closeOrderCallbackSocket();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      stopQuoteLive({ beacon: true });
      clearOrderCallbackRefresh();
    } else {
      connectOrderCallbackSocket();
      refreshVisibleOrderCache();
    }
  });
}

function wireDataTabs() {
  document.querySelectorAll('.data-tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      setDataTab(tab.dataset.tab);
    });
  });
}

function setOnboardingStatus(id, message = '', level = '') {
  const node = $(id);
  if (!node) return;
  node.textContent = message;
  node.classList.remove('is-ok', 'is-error', 'is-busy', 'is-warn');
  if (level) node.classList.add(`is-${level}`);
}

function joinWinPath(base, child) {
  base = String(base || '').trim().replace(/[\\\/]+$/, '');
  child = String(child || '').trim().replace(/^[\\\/]+/, '');
  if (!base) return child || '--';
  return child ? `${base}\\${child}` : base;
}

function parentWinPath(path) {
  path = String(path || '').trim().replace(/[\\\/]+$/, '');
  const index = Math.max(path.lastIndexOf('\\'), path.lastIndexOf('/'));
  return index > 0 ? path.slice(0, index) : '';
}

function qmtCoreDirPath(path) {
  path = String(path || '').trim().replace(/[\\\/]+$/, '');
  if (!path) return '';
  const last = path.slice(Math.max(path.lastIndexOf('\\'), path.lastIndexOf('/')) + 1).toLowerCase();
  if (last === 'bin.x64') return path;
  if (last === 'python') {
    const parent = parentWinPath(path);
    return parent ? joinWinPath(parent, 'bin.x64') : path;
  }
  return joinWinPath(path, 'bin.x64');
}

function qmtPythonDirPath(path) {
  path = String(path || '').trim().replace(/[\\\/]+$/, '');
  if (!path) return '';
  const last = path.slice(Math.max(path.lastIndexOf('\\'), path.lastIndexOf('/')) + 1).toLowerCase();
  if (last === 'python') return path;
  const installDir = last === 'bin.x64' ? parentWinPath(path) : path;
  return installDir ? joinWinPath(installDir, 'python') : '';
}

function normalizeQmtDirInput(input) {
  if (!input) return;
  const value = qmtDeploymentPath(input.value);
  if (value) input.value = value;
}

function accountConfigQmtTradeDir(config = {}) {
  return String(config.qmt_trade_dir
    || config.trade_qmt_dir
    || config.advanced_qmt_dir
    || config.qmt_trade_core_dir
    || '').trim();
}

function onboardingCurrentConfig() {
  const selectedInfo = selectedAccountInfo();
  const selectedConfig = selectedInfo && selectedInfo.config ? selectedInfo.config : null;
  const accountId = ($('onboardingAccountId') && $('onboardingAccountId').value.trim())
    || (selectedInfo && selectedInfo.accountId)
    || state.accountId
    || state.defaultAccountId
    || (state.setup && state.setup.default_account_id)
    || '';
  const accountType = normalizeAccountType(
    ($('onboardingAccountType') && $('onboardingAccountType').value)
    || (selectedInfo && selectedInfo.accountType)
    || state.accountType
    || state.defaultAccountType
    || (state.setup && state.setup.default_account_type)
    || 'STOCK'
  );
  const selectedKey = selectedInfo && selectedInfo.accountKey ? selectedInfo.accountKey : '';
  const exact = accountId ? accountConfigEntries().find((item) => (
    item.accountId === accountId && item.accountType === accountType
  )) : null;
  const existing = exact ? exact.config : null;
  const setupKey = state.setup && (state.setup.default_account_key || state.setup.default_account_id);
  const setupConfig = state.setup && state.setup.account_configs
    ? state.setup.account_configs[setupKey]
    : null;
  const selectedKeyConfig = selectedKey ? findAccountConfigByKey(selectedKey) : null;
  return existing || selectedKeyConfig || selectedConfig || setupConfig || {};
}

function onboardingSavedQmtTradeDir(config = onboardingCurrentConfig()) {
  const direct = accountConfigQmtTradeDir(config);
  if (direct) return direct;
  const setupDefault = String(state.setup && state.setup.default_qmt_trade_dir || '').trim();
  if (setupDefault) return setupDefault;
  const valuesAccountId = ($('onboardingAccountId') && $('onboardingAccountId').value.trim())
    || config.account_id
    || state.accountId
    || state.defaultAccountId
    || '';
  const valuesAccountType = normalizeAccountType(
    ($('onboardingAccountType') && $('onboardingAccountType').value)
    || config.account_type
    || state.accountType
    || state.defaultAccountType
    || 'STOCK'
  );
  const entries = accountConfigEntries();
  const exact = entries.find((item) => (
    item.accountId === valuesAccountId
    && item.accountType === valuesAccountType
    && accountConfigQmtTradeDir(item.config)
  ));
  if (exact) return accountConfigQmtTradeDir(exact.config);
  const selected = selectedAccountInfo();
  const selectedTradeDir = accountConfigQmtTradeDir(selected && selected.config || {});
  if (selectedTradeDir) return selectedTradeDir;
  const advanced = entries.filter((item) => (
    isAdvancedTransportMode(item.config && item.config.mode)
    && accountConfigQmtTradeDir(item.config)
  ));
  return advanced.length === 1 ? accountConfigQmtTradeDir(advanced[0].config) : '';
}

function fillOnboardingQmtTradeDirFromSaved() {
  const input = $('onboardingQmtTradeDir');
  const modeInput = $('onboardingMode');
  if (!input || !isAdvancedTransportMode(modeInput && modeInput.value)) return false;
  if (input.value.trim()) return false;
  const saved = onboardingSavedQmtTradeDir();
  if (!saved) return false;
  input.value = qmtDeploymentPath(saved);
  return true;
}

function onboardingValues() {
  const config = onboardingCurrentConfig();
  const accountId = $('onboardingAccountId')
    ? $('onboardingAccountId').value.trim()
    : (config.account_id || state.accountId || state.defaultAccountId || '');
  const accountType = normalizeAccountType(
    $('onboardingAccountType')
      ? $('onboardingAccountType').value
      : (config.account_type || state.accountType || state.defaultAccountType || 'STOCK')
  );
  const qmtDir = $('onboardingQmtDir') ? qmtDeploymentPath($('onboardingQmtDir').value) : qmtDeploymentPath(config.qmt_dir || '');
  const values = {
    account_id: accountId,
    account_type: accountType,
    account_key: config.account_key || makeAccountKey(accountId, accountType, config.bridge_id || state.defaultBridgeId || 'default'),
    qmt_dir: qmtDir,
    qmt_trade_dir: $('onboardingQmtTradeDir') ? qmtDeploymentPath($('onboardingQmtTradeDir').value) : qmtDeploymentPath(accountConfigQmtTradeDir(config)),
    mode: $('onboardingMode') ? $('onboardingMode').value : (config.mode || DEFAULT_BINDING_MODE),
    python_environment: {
      mode: $('onboardingPythonEnvironmentMode') ? $('onboardingPythonEnvironmentMode').value : ((state.setup && state.setup.python_environment && state.setup.python_environment.mode) || 'default'),
      python_executable: $('onboardingPythonExecutable') ? $('onboardingPythonExecutable').value.trim() : ((state.setup && state.setup.python_environment && state.setup.python_environment.configured_executable) || ''),
    },
    qmt_strategy: readQmtStrategySettings('onboarding'),
    data_provider: $('onboardingDataProvider') ? $('onboardingDataProvider').checked : !!config.data_provider,
  };
  values.qmt_auto_login = defaultQmtAutoLoginSettings(config && config.account_id ? config.qmt_auto_login : undefined);
  if ($('onboardingQmtAutoLogin')) values.qmt_auto_login.enabled = $('onboardingQmtAutoLogin').checked;
  values.qmt_auto_login.auto_fill_credentials = qmtAutoFillCredentials('onboarding');
  const onboardingAutoUpdate = $('onboardingQmtAutoUpdate');
  if (onboardingAutoUpdate?.checked || onboardingAutoUpdate?.dataset.configured === 'true') {
    values.qmt_auto_login.auto_update = !!onboardingAutoUpdate.checked;
  } else delete values.qmt_auto_login.auto_update;
  if (values.qmt_auto_login.auto_fill_credentials && $('onboardingQmtLoginAccount')) values.qmt_auto_login.login_account = $('onboardingQmtLoginAccount').value.trim();
  return values;
}

function onboardingDeployPlan(values = onboardingValues()) {
  return [
    ['资金账号', values.account_id || '--'],
    ...qmtDeploymentTargets(values).map((target) => [target.role, target.qmt_dir || '未填写']),
    ['策略管理', values.qmt_strategy && values.qmt_strategy.enabled ? '自动导入并管理' : '未启用'],
  ];
}

function renderOnboardingDeployPlan() {
  const box = $('onboardingDeployPaths');
  if (!box) return;
  const values = onboardingValues();
  box.innerHTML = onboardingDeployPlan(values).map(([label, value]) => (
    `<div class="onboarding-deploy-row"><span>${esc(label)}</span><strong>${esc(value)}</strong></div>`
  )).join('');
  const notice = $('onboardingDeployNotice');
  if (notice) notice.textContent = qmtStartupInstruction({
    ...values,
    ...(state.onboardingBindingValues || {}),
  });
}

function currentOnboardingBindingValues() {
  const values = state.onboardingBindingValues || onboardingValues();
  const config = onboardingCurrentConfig();
  return {
    ...values,
    marketRoutingEnabled: values.marketRoutingEnabled !== undefined
      ? !!values.marketRoutingEnabled
      : isMarketRoutingEnabled(config),
    marketBridges: values.marketBridges || normalizeMarketRoutes(config),
  };
}

function onboardingBridgeReadiness(data, values = currentOnboardingBindingValues()) {
  const mode = normalizeTransportMode(values.mode);
  const marketRoutingEnabled = !!(
    values.marketRoutingEnabled
    || values.market_routing_enabled
    || (data && data.market_routing_enabled)
  );
  if (marketRoutingEnabled) {
    const marketRoutes = data && data.market_routes ? data.market_routes : {};
    const requirements = ['SH', 'SZ'].map((market) => {
      const route = marketRoutes[market] || {};
      const modeStatus = mode === 'socket'
        ? (((route.modes || {}).socket || {}).status || {})
        : (((route.modes || {}).ctypes || {}).status || route.status || {});
      const online = !!(modeStatus.trade && modeStatus.trade.online);
      return {
        label: `${QMT_MARKET_LABELS[market]} QMT`,
        detail: mode === 'socket' ? '极速交易通道' : '交易通道',
        online,
      };
    });
    return { ready: requirements.every((item) => item.online), requirements };
  }

  const modeStatus = mode === 'socket'
    ? ((((data || {}).modes || {}).socket || {}).status || ((data || {}).status || {}))
    : ((((data || {}).modes || {}).ctypes || {}).status || ((data || {}).status || data || {}));
  const requirements = isAdvancedTransportMode(mode)
    ? [
      { label: '普通端 QMT', detail: '查询通道', online: !!(modeStatus.normal && modeStatus.normal.online) },
      { label: '极速交易端 QMT', detail: '交易通道', online: !!(modeStatus.trade && modeStatus.trade.online) },
    ]
    : [
      { label: `${transportModeLabel(mode)} QMT`, detail: '查询通道', online: !!(modeStatus.normal && modeStatus.normal.online) },
      { label: `${transportModeLabel(mode)} QMT`, detail: '交易通道', online: !!(modeStatus.trade && modeStatus.trade.online) },
    ];
  return { ready: requirements.every((item) => item.online), requirements };
}

function renderOnboardingRestartChecklist(values = currentOnboardingBindingValues()) {
  const box = $('onboardingRestartChecklist');
  if (!box) return;
  box.innerHTML = qmtDeploymentTargets(values).map((target, index) => (
    `<div class="onboarding-restart-row">
      <span>${index + 1}</span>
      <div><strong>${esc(target.role)}</strong><small>${esc(qmtStartupInstruction(values))}</small><code>${esc(target.qmt_dir || '未填写 QMT 目录')}</code></div>
    </div>`
  )).join('');
}

function renderOnboardingBridgeSummary(data = state.bridgeStatus, error = null) {
  const box = $('onboardingBridgeSummary');
  if (!box) return;
  const values = currentOnboardingBindingValues();
  const readiness = onboardingBridgeReadiness(data, values);
  const rows = [
    ['资金账号', values.account_id || '--'],
    ['账户类型', accountTypeLabel(values.account_type)],
    ['检测次数', state.onboardingBridgeCheckAttempt ? `第 ${state.onboardingBridgeCheckAttempt} 次` : '尚未开始'],
    ...readiness.requirements.map((item) => [
      item.label,
      error ? `检测失败：${error.message}` : `${item.detail}：${item.online ? '在线' : '等待上线'}`,
    ]),
  ];
  box.innerHTML = rows.map(([label, value]) => (
    `<div class="onboarding-summary-row"><span>${esc(label)}</span><strong>${esc(value)}</strong></div>`
  )).join('');
}

function onboardingSectionRows(section) {
  if (!section || typeof section !== 'object') return [];
  if (Array.isArray(section.data)) return section.data;
  if (Array.isArray(section.rows)) return section.rows;
  return [];
}

function renderOnboardingDataSummary(payload = null, error = null) {
  const box = $('onboardingDataSummary');
  if (!box) return;
  const values = currentOnboardingBindingValues();
  const assetOk = !!(payload && payload.asset && payload.asset.ok);
  const positionData = onboardingSectionRows(payload && payload.positions);
  const positionsOk = !!(payload && payload.positions && payload.positions.ok);
  const positionsRows = positionData.length;
  const rows = [
    ['资金账号', values.account_id || '--'],
    ['账户类型', accountTypeLabel(values.account_type)],
    ['资产查询', error ? `失败：${error.message}` : (payload ? (assetOk ? '成功' : '未返回资产') : '尚未查询')],
    ['持仓查询', error ? `失败：${error.message}` : (payload ? (positionsOk ? '成功' : '未返回持仓') : '尚未查询')],
    ['持仓数量', payload ? `${positionsRows} 条` : '尚未查询'],
    ['下一步', assetOk || positionsRows ? '基础初始化完成，可以接入外部程序' : '先确认 QMT 已登录账号且托管策略已上线'],
  ];
  box.innerHTML = rows.map(([label, value]) => (
    `<div class="onboarding-summary-row"><span>${esc(label)}</span><strong>${esc(value)}</strong></div>`
  )).join('');
}

function showOnboardingSuccess(payload = null) {
  const modal = $('onboardingSuccess');
  if (!modal) return;
  const values = currentOnboardingBindingValues();
  const modeText = transportModeLabel(values.mode);
  const positionsRows = onboardingSectionRows(payload && payload.positions).length;
  const assetOk = !!(payload && payload.asset && payload.asset.ok);
  const positionsOk = !!(payload && payload.positions && payload.positions.ok);
  const text = $('onboardingSuccessText');
  if (text) {
    text.textContent = `账号 ${values.account_id || '--'} 的 ${modeText} 已完成基础验证，资金查询${assetOk ? '成功' : '未返回'}，持仓查询${positionsOk ? `成功（${positionsRows} 条）` : '未返回'}。`;
  }
  modal.classList.remove('hidden');
  modal.setAttribute('aria-hidden', 'false');
  window.setTimeout(() => {
    const button = $('onboardingSuccessHomeBtn');
    if (button) button.focus();
  }, 0);
}

function hideOnboardingSuccess() {
  const modal = $('onboardingSuccess');
  if (!modal) return;
  modal.classList.add('hidden');
  modal.setAttribute('aria-hidden', 'true');
}

function setOnboardingStep(name) {
  if (state.onboardingBindingFlowActive && name !== 'bridge') {
    setOnboardingStatus(
      'onboardingBridgeStatus',
      'QMT 在线检测完成前不能跳过此步骤；如需退出，请使用“强制关闭本次绑定流程”。',
      'warn'
    );
    return false;
  }
  state.onboardingStep = name || 'config';
  document.querySelectorAll('[data-onboarding-step]').forEach((button) => {
    const step = button.dataset.onboardingStep;
    button.classList.toggle('active', step === state.onboardingStep);
    button.classList.toggle('done', state.onboardingDoneSteps.has(step));
  });
  document.querySelectorAll('[data-onboarding-panel]').forEach((panel) => {
    panel.classList.toggle('active', panel.dataset.onboardingPanel === state.onboardingStep);
  });
  syncOnboardingBindingFlowControls();
  return true;
}

function returnOnboardingToPreviousStep() {
  if (state.onboardingBridgeCheckInFlight) {
    setOnboardingStatus(
      'onboardingBridgeStatus',
      '在线检测进行中，暂时不能返回上一步；如需退出，请使用“强制关闭本次绑定流程”。',
      'warn'
    );
    return false;
  }
  if (state.onboardingStep === 'config') {
    return setOnboardingStep('intro');
  }
  if (state.onboardingStep === 'deploy') {
    return setOnboardingStep('config');
  }
  if (state.onboardingStep === 'data') {
    return setOnboardingStep('bridge');
  }
  if (state.onboardingStep !== 'bridge') return false;

  const target = state.onboardingBindingFlowReturnTarget || 'deploy';
  const context = state.onboardingBindingFlowContext || 'onboarding';
  const values = state.onboardingBindingValues || null;
  state.onboardingBindingFlowActive = false;
  state.onboardingBridgeCheckInFlight = false;
  state.onboardingBridgeCheckToken += 1;
  syncOnboardingBindingFlowControls();
  if (target === 'qmt-guide' && values && values.account_id) {
    hideOnboardingModal({ force: true });
    showBindingQmtGuide(values, undefined, { context });
    return true;
  }
  state.onboardingBindingFlowReturnTarget = '';
  return setOnboardingStep('deploy');
}

function markOnboardingStepDone(name) {
  if (name) state.onboardingDoneSteps.add(name);
  setOnboardingStep(state.onboardingStep);
}

function resetOnboardingRunState() {
  state.onboardingBridgeCheckToken += 1;
  state.onboardingBindingValues = null;
  state.onboardingBindingFlowContext = '';
  state.onboardingBindingFlowReturnTarget = '';
  state.onboardingBindingFlowActive = false;
  state.onboardingBridgeCheckInFlight = false;
  state.onboardingBridgeCheckAttempt = 0;
  state.onboardingStep = 'intro';
  state.onboardingDoneSteps = new Set();
  const config = onboardingCurrentConfig();
  if (config && config.account_id) {
    state.onboardingDoneSteps.add('config');
  }
  [
    'onboardingConfigStatus',
    'onboardingDeployStatus',
    'onboardingBridgeStatus',
    'onboardingDataStatus',
  ].forEach((id) => setOnboardingStatus(id, '', ''));
  hideOnboardingSuccess();
  renderOnboardingBridgeSummary(null);
  renderOnboardingDataSummary(null);
  syncOnboardingBindingFlowControls();
}

function syncOnboardingWizard(options = {}) {
  const config = onboardingCurrentConfig();
  const shouldFill = !!options.force;
  const accountInput = $('onboardingAccountId');
  if (accountInput && (shouldFill || !accountInput.value.trim())) {
    accountInput.value = config.account_id || state.accountId || state.defaultAccountId || '';
  }
  const accountTypeInput = $('onboardingAccountType');
  if (accountTypeInput) {
    accountTypeInput.value = normalizeAccountType(config.account_type || state.accountType || state.defaultAccountType || 'STOCK');
  }
  const qmtInput = $('onboardingQmtDir');
  if (qmtInput && (shouldFill || !qmtInput.value.trim())) {
    qmtInput.value = qmtDeploymentPath(config.qmt_dir || (state.setup && state.setup.default_qmt_dir) || '');
  }
  const qmtTradeInput = $('onboardingQmtTradeDir');
  if (qmtTradeInput && (shouldFill || !qmtTradeInput.value.trim())) {
    qmtTradeInput.value = qmtDeploymentPath(accountConfigQmtTradeDir(config) || (state.setup && state.setup.default_qmt_trade_dir) || '');
  }
  const modeInput = $('onboardingMode');
  if (modeInput) {
    modeInput.value = config.mode || DEFAULT_BINDING_MODE;
  }
  const pythonEnvironment = (state.setup && state.setup.python_environment) || {};
  const pythonModeInput = $('onboardingPythonEnvironmentMode');
  const pythonExecutableInput = $('onboardingPythonExecutable');
  if (pythonModeInput && (shouldFill || !pythonModeInput.value)) pythonModeInput.value = pythonEnvironment.mode || 'default';
  if (pythonExecutableInput && (shouldFill || !pythonExecutableInput.value)) pythonExecutableInput.value = pythonEnvironment.configured_executable || '';
  syncPythonEnvironmentField('onboarding');
  if (shouldFill) fillQmtStrategySettings('onboarding', config.account_id ? (config.qmt_strategy || { enabled: false }) : undefined);
  if (shouldFill && $('onboardingQmtAutoLogin')) {
    $('onboardingQmtAutoLogin').checked = defaultQmtAutoLoginSettings(config && config.account_id ? config.qmt_auto_login : undefined).enabled;
    fillQmtLoginCredentials('onboarding', defaultQmtAutoLoginSettings(config.account_id ? (config.qmt_auto_login || {}) : undefined), qmtInput ? qmtInput.value : '', config.account_key);
  }
  syncAdvancedQmtDirField('onboardingQmtTradeDir', modeInput && modeInput.value);
  fillOnboardingQmtTradeDirFromSaved();
  const providerInput = $('onboardingDataProvider');
  if (providerInput) {
    providerInput.checked = config.data_provider !== false;
  }
  if (config.account_id) {
    state.onboardingDoneSteps.add('config');
  }
  renderOnboardingDeployPlan();
  renderOnboardingRestartChecklist();
  renderOnboardingBridgeSummary();
  renderOnboardingDataSummary();
  setOnboardingStep(state.onboardingStep || 'config');
  syncOnboardingBindingFlowControls();
}

async function saveOnboardingConfig(event) {
  if (event) event.preventDefault();
  const values = onboardingValues();
  const qmtLoginError = qmtLoginValidationError('onboarding', values.qmt_auto_login, values.qmt_dir);
  if (qmtLoginError) {
    setOnboardingStatus('onboardingConfigStatus', qmtLoginError, 'error');
    return;
  }
  if (values.python_environment && values.python_environment.mode === 'custom' && !values.python_environment.python_executable) {
    setOnboardingStatus('onboardingConfigStatus', '请输入指定 Python 解释器路径', 'error');
    const input = $('onboardingPythonExecutable');
    if (input) input.focus();
    return;
  }
  if (isAdvancedTransportMode(values.mode)) {
    if (!values.qmt_dir || !values.qmt_trade_dir) {
      setOnboardingStatus('onboardingConfigStatus', '高级模式必须填写普通端和极速交易端两个 QMT 核心目录。', 'error');
      return;
    }
    if (qmtDirsAreSame(values.qmt_dir, values.qmt_trade_dir)) {
      setOnboardingStatus('onboardingConfigStatus', '高级模式的两个 QMT 核心目录必须不同。', 'error');
      return;
    }
  }
  if (!values.account_id) {
    setOnboardingStatus('onboardingConfigStatus', '请先填写资金账号。', 'error');
    return;
  }
  // Keep initialization consistent with the existing binding flow: QMT must be
  // stopped before the backend writes/imports managed strategy files. The
  // binding page already shows the process prompt; initialization previously
  // skipped this check and submitted directly, which made deployment appear to
  // fail without any interactive explanation.
  const processTargets = [
    { label: 'QMT', path: values.qmt_dir },
    { label: '交易端 QMT', path: values.qmt_trade_dir },
  ].filter((item) => item.path);
  if (values.market_routing_enabled && values.market_bridges) {
    for (const market of ['SH', 'SZ']) {
      const route = values.market_bridges[market] || {};
      if (route.qmt_dir) processTargets.push({ label: `${market} QMT`, path: route.qmt_dir });
    }
  }
  // The backend also protects configuration writes when QMT is running even
  // if managed strategy import is disabled, so always run the same interactive
  // preflight whenever the user supplied a QMT target.
  if (processTargets.length) {
    try {
      const confirmation = await ensureBindingQmtStopped(processTargets, { failOnError: true, deferStop: true });
      if (!confirmation) return;
      values.auto_close_qmt = !!confirmation.auto_close_qmt;
    } catch (error) {
      setOnboardingStatus('onboardingConfigStatus', `保存前检测失败：${error.message}`, 'error');
      return;
    }
  }
  setOnboardingStatus('onboardingConfigStatus', '正在保存账号配置...', 'busy');
  if (values.qmt_auto_login.enabled && values.qmt_auto_login.auto_fill_credentials && enteredQmtLoginPassword('onboarding')) {
    values.qmt_auto_login.password = enteredQmtLoginPassword('onboarding');
  }
  try {
    const data = state.setup && state.setup.setup_required
      ? await api('/api/setup/initialize', { method: 'POST', body: JSON.stringify(values) })
      : await saveAccountConfigRequest(values);
    if (values.qmt_auto_login.password && !(data.account && data.account.qmt_auto_login && data.account.qmt_auto_login.password_saved)) {
      throw new Error('当前后端未保存 QMT 登录密码，请重启项目后重新保存。');
    }
    delete values.qmt_auto_login.password;
    state.accountPairs = data.account_pairs || {};
    state.accountConfigs = data.account_configs || state.accountConfigs;
    state.setup = data.setup || state.setup;
    state.bridges = data.bridges || state.bridges;
    state.defaultAccountId = (state.setup && state.setup.default_account_id) || state.defaultAccountId;
    state.defaultAccountType = normalizeAccountType((state.setup && state.setup.default_account_type) || state.defaultAccountType || values.account_type);
    state.defaultAccountKey = (state.setup && state.setup.default_account_key) || state.defaultAccountKey || values.account_key;
    state.accountId = values.account_id;
    state.accountType = normalizeAccountType(values.account_type);
    state.accountKey = (data.account && data.account.account_key) || values.account_key;
    renderBridgeSelect(state.bridges);
    renderAccountSelect();
    applyAccountPair(state.accountKey || values.account_id);
    syncBindingForm();
    renderAccountPairs();
    markOnboardingStepDone('config');
    syncOnboardingWizard({ force: true });
    setOnboardingStatus('onboardingConfigStatus', '账号配置已保存。', 'ok');
    const deployMessage = qmtCoreDeploySummaryText(data.qmt_core_deploy);
    if (data.qmt_bridge_identity && data.qmt_bridge_identity.error) {
      setOnboardingStatus('onboardingDeployStatus', `身份文件写入失败：${data.qmt_bridge_identity.error}`, 'error');
    } else if (qmtCoreDeployHasIssues(data.qmt_core_deploy)) {
      setOnboardingStatus('onboardingDeployStatus', deployMessage || 'cfquant 核心包自动同步失败，请检查 QMT 目录和权限。', 'warn');
    } else if (deployMessage) {
      setOnboardingStatus('onboardingDeployStatus', deployMessage, 'ok');
    } else if (data.qmt_bridge_identity) {
      setOnboardingStatus('onboardingDeployStatus', '身份配置已写入，请查看策略部署结果及启动提醒。', 'ok');
    }
    await refreshBindingStatuses();
    setOnboardingStep('deploy');
    hideOnboardingModal();
    state.onboardingBindingValues = { ...values, qmt_auto_login: data.qmt_auto_login || values.qmt_auto_login,
      qmt_strategy_deploy: data.qmt_strategy_deploy };
    renderOnboardingDeployPlan();
    showBindingQmtGuide(state.onboardingBindingValues, data.qmt_core_deploy, { context: 'onboarding' });
    log('新手引导账号配置已保存', {
      account_id: values.account_id,
      account_type: values.account_type,
      mode: values.mode,
      qmt_dir_configured: !!values.qmt_dir,
      qmt_core_deploy: data.qmt_core_deploy ? qmtCoreDeployLogPayload(data.qmt_core_deploy) : null,
    });
  } catch (error) {
    setOnboardingStatus('onboardingConfigStatus', `保存失败：${error.message}`, 'error');
    log('新手引导账号配置保存失败', { error: error.message });
  } finally {
    delete values.qmt_auto_login.password;
    resetQmtLoginPassword('onboarding');
  }
}

function syncOnboardingBindingFlowControls() {
  const active = !!state.onboardingBindingFlowActive;
  const checking = !!state.onboardingBridgeCheckInFlight;
  const wizard = $('onboardingWizard');
  const closeButton = $('closeOnboardingBtn');
  const checkButton = $('onboardingRefreshBridgeBtn');
  const waiting = $('onboardingBridgeWaiting');
  const waitingText = $('onboardingBridgeWaitingText');
  if (wizard) {
    wizard.classList.toggle('is-binding-locked', active);
    wizard.setAttribute('aria-busy', checking ? 'true' : 'false');
  }
  if (closeButton) {
    closeButton.disabled = active;
    closeButton.title = active ? '完成在线检测或使用“强制关闭本次绑定流程”' : '';
  }
  document.querySelectorAll('[data-onboarding-step]').forEach((button) => {
    button.disabled = active;
  });
  if (checkButton) {
    checkButton.disabled = checking;
    checkButton.textContent = checking ? '正在持续检测...' : '检测连接';
  }
  if (waiting) waiting.classList.toggle('hidden', !checking);
  if (waitingText && checking) {
    waitingText.textContent = state.onboardingBridgeCheckAttempt
      ? `已检测 ${state.onboardingBridgeCheckAttempt} 次，未全部在线时每 ${ONBOARDING_BRIDGE_POLL_MS / 1000} 秒自动重试。`
      : '正在发起首次检测，请保持本页面打开。';
  }
  document.querySelectorAll('.onboarding-back-step').forEach((button) => {
    button.disabled = checking;
  });
}

function beginOnboardingRestartFlow(values = onboardingValues(), options = {}) {
  state.onboardingBridgeCheckToken += 1;
  state.onboardingBindingValues = { ...(values || {}) };
  state.onboardingBindingFlowContext = options.context || 'onboarding';
  state.onboardingBindingFlowReturnTarget = options.returnTarget || 'deploy';
  state.onboardingBindingFlowActive = true;
  state.onboardingBridgeCheckInFlight = false;
  state.onboardingBridgeCheckAttempt = 0;
  state.onboardingDoneSteps.add('config');
  state.onboardingDoneSteps.add('deploy');
  state.onboardingStep = 'bridge';
  showOnboardingModal({ force: true });
  renderOnboardingRestartChecklist(state.onboardingBindingValues);
  renderOnboardingBridgeSummary(null);
  setOnboardingStatus(
    'onboardingBridgeStatus',
    qmtStartupInstruction(values),
    'warn'
  );
  setOnboardingStatus('onboardingDataStatus', '', '');
  syncOnboardingBindingFlowControls();
}

function forceCloseOnboardingBindingFlow() {
  const confirmed = window.confirm(
    '确认强制关闭本次绑定流程吗？账号绑定配置会保留，但 QMT 在线状态尚未验证，可以稍后重新打开新手引导继续检测。'
  );
  if (!confirmed) return;
  state.onboardingBindingFlowActive = false;
  state.onboardingBridgeCheckInFlight = false;
  state.onboardingBridgeCheckToken += 1;
  state.onboardingBindingValues = null;
  state.onboardingBindingFlowContext = '';
  state.onboardingBindingFlowReturnTarget = '';
  syncOnboardingBindingFlowControls();
  hideOnboardingModal({ force: true });
  setView('bindings');
  setBindingNotice('已强制结束本次绑定引导；账号绑定已保留，QMT 在线状态尚未验证。', 'warn', { autoHide: false });
}

async function refreshOnboardingBridge() {
  const values = currentOnboardingBindingValues();
  if (!values.account_id) {
    setOnboardingStatus('onboardingBridgeStatus', '请先填写并保存资金账号。', 'error');
    return;
  }
  if (state.onboardingBridgeCheckInFlight) return;

  state.onboardingBindingValues = { ...values };
  state.onboardingBindingFlowActive = true;
  state.onboardingBridgeCheckInFlight = true;
  state.onboardingBridgeCheckAttempt = 0;
  const token = ++state.onboardingBridgeCheckToken;
  state.accountId = values.account_id;
  state.accountType = normalizeAccountType(values.account_type);
  state.accountKey = values.account_key || state.accountKey;
  renderAccountSelect();
  applyAccountPair(state.accountKey || values.account_id);
  syncOnboardingBindingFlowControls();

  try {
    while (state.onboardingBindingFlowActive && token === state.onboardingBridgeCheckToken) {
      state.onboardingBridgeCheckAttempt += 1;
      setOnboardingStatus(
        'onboardingBridgeStatus',
        `第 ${state.onboardingBridgeCheckAttempt} 次检测中，请不要关闭本页面...`,
        'busy'
      );
      syncOnboardingBindingFlowControls();
      try {
        const params = new URLSearchParams();
        params.set('account_id', values.account_id);
        params.set('account_type', values.account_type);
        if (values.account_key) params.set('account_key', values.account_key);
        params.set('bridge_id', bridgeIdForAccount(values.account_id, values.account_type) || selectedBridge());
        const data = await api(`/api/status?${params.toString()}`);
        if (!state.onboardingBindingFlowActive || token !== state.onboardingBridgeCheckToken) return;
        state.bridgeStatus = data;
        const readiness = onboardingBridgeReadiness(data, values);
        renderOnboardingBridgeSummary(data);
        if (readiness.ready) {
          state.onboardingBindingFlowActive = false;
          state.onboardingBridgeCheckInFlight = false;
          markOnboardingStepDone('bridge');
          setOnboardingStatus('onboardingBridgeStatus', '所有必需的 QMT 通道均已在线。', 'ok');
          setOnboardingStatus(
            'onboardingDataStatus',
            'QMT 已在线。建议打开“查资金”接口并点击“发送请求”，确认当前账号能够返回数据。',
            'ok'
          );
          syncOnboardingBindingFlowControls();
          setOnboardingStep('data');
          renderOnboardingDataSummary(null);
          refreshStatus().catch((error) => log('新手引导在线后状态刷新失败', { error: error.message }));
          refreshBindingStatuses().catch((error) => log('新手引导在线后绑定状态刷新失败', { error: error.message }));
          log('新手引导 QMT 通道检测通过', {
            account_id: values.account_id,
            mode: values.mode,
            attempts: state.onboardingBridgeCheckAttempt,
          });
          return;
        }
        setOnboardingStatus(
          'onboardingBridgeStatus',
          `第 ${state.onboardingBridgeCheckAttempt} 次检测：仍有 QMT 通道未在线，${ONBOARDING_BRIDGE_POLL_MS / 1000} 秒后自动重试。`,
          'warn'
        );
      } catch (error) {
        if (!state.onboardingBindingFlowActive || token !== state.onboardingBridgeCheckToken) return;
        renderOnboardingBridgeSummary(null, error);
        setOnboardingStatus(
          'onboardingBridgeStatus',
          `第 ${state.onboardingBridgeCheckAttempt} 次检测失败：${error.message}。系统将自动重试。`,
          'warn'
        );
      }
      syncOnboardingBindingFlowControls();
      await new Promise((resolve) => window.setTimeout(resolve, ONBOARDING_BRIDGE_POLL_MS));
    }
  } finally {
    if (token === state.onboardingBridgeCheckToken) {
      state.onboardingBridgeCheckInFlight = false;
      syncOnboardingBindingFlowControls();
    }
  }
}

function openOnboardingApiTest() {
  const values = currentOnboardingBindingValues();
  state.accountId = values.account_id || state.accountId;
  state.accountType = normalizeAccountType(values.account_type || state.accountType);
  state.accountKey = values.account_key || state.accountKey;
  state.onboardingBindingValues = null;
  state.onboardingBindingFlowContext = '';
  state.onboardingBindingFlowReturnTarget = '';
  hideOnboardingModal({ force: true });
  setView('api');
  renderApiDocs('asset', { ensureGroupOpen: true });
  window.setTimeout(() => {
    const submit = $('apiForm') && $('apiForm').querySelector('button[type="submit"]');
    if (submit) submit.focus();
  }, 0);
}

async function verifyOnboardingData() {
  const values = currentOnboardingBindingValues();
  if (!values.account_id) {
    setOnboardingStatus('onboardingDataStatus', '请先填写并保存资金账号。', 'error');
    setOnboardingStep('config');
    return;
  }
  state.accountId = values.account_id;
  state.accountType = normalizeAccountType(values.account_type);
  state.accountKey = values.account_key || state.accountKey;
  renderAccountSelect();
  applyAccountPair(state.accountKey || values.account_id);
  setOnboardingStatus('onboardingDataStatus', '正在查询资金和持仓...', 'busy');
  try {
    const channel = selectedChannel();
    const bridgeId = bridgeIdForAccount(values.account_id, values.account_type) || selectedBridge();
    const params = new URLSearchParams();
    params.set('bridge_id', bridgeId);
    params.set('account_id', values.account_id);
    params.set('account_type', values.account_type);
    if (values.account_key) params.set('account_key', values.account_key);
    params.set('channel', channel);
    params.set('sections', 'asset,positions');
    params.set('force', '1');
    const data = await api(`/api/account?${params.toString()}`);
    renderOnboardingDataSummary(data);
    if (data.asset && data.asset.ok) renderAsset(data.asset);
    if (data.positions && data.positions.ok) renderPositions(data.positions);
    const verified = !!((data.asset && data.asset.ok) || (data.positions && data.positions.ok));
    if (verified) {
      markOnboardingStepDone('data');
      setOnboardingStatus('onboardingDataStatus', '验证完成，基础初始化已跑通。', 'ok');
      showOnboardingSuccess(data);
      log('新手引导数据验证完成', { account_id: values.account_id });
    } else {
      setOnboardingStatus('onboardingDataStatus', '验证未通过：资金和持仓都未成功返回。', 'error');
      log('新手引导数据验证未通过', { account_id: values.account_id });
    }
  } catch (error) {
    renderOnboardingDataSummary(null, error);
    setOnboardingStatus('onboardingDataStatus', `验证失败：${error.message}`, 'error');
    log('新手引导数据验证失败', { account_id: values.account_id, error: error.message });
  }
}

function wireOnboardingGuide() {
  document.querySelectorAll('[data-onboarding-step]').forEach((button) => {
    button.addEventListener('click', () => setOnboardingStep(button.dataset.onboardingStep));
  });
  const form = $('onboardingConfigForm');
  if (form) form.addEventListener('submit', saveOnboardingConfig);
  const startConfigBtn = $('onboardingStartConfigBtn');
  if (startConfigBtn) startConfigBtn.addEventListener('click', () => {
    markOnboardingStepDone('intro');
    setOnboardingStep('config');
  });
  const backConfigBtn = $('onboardingBackConfigBtn');
  if (backConfigBtn) backConfigBtn.addEventListener('click', returnOnboardingToPreviousStep);
  const backDeployBtn = $('onboardingBackDeployBtn');
  if (backDeployBtn) backDeployBtn.addEventListener('click', returnOnboardingToPreviousStep);
  const backBridgeBtn = $('onboardingBackBridgeBtn');
  if (backBridgeBtn) backBridgeBtn.addEventListener('click', returnOnboardingToPreviousStep);
  const backDataBtn = $('onboardingBackDataBtn');
  if (backDataBtn) backDataBtn.addEventListener('click', returnOnboardingToPreviousStep);
  ['onboardingAccountId', 'onboardingAccountType', 'onboardingQmtDir', 'onboardingQmtTradeDir', 'onboardingMode', 'onboardingDataProvider', 'onboardingQmtAutoLogin', 'onboardingPythonEnvironmentMode', 'onboardingPythonExecutable'].forEach((id) => {
    const input = $(id);
    if (input) input.addEventListener('input', renderOnboardingDeployPlan);
    if (input) input.addEventListener('change', renderOnboardingDeployPlan);
  });
  const onboardingPythonMode = $('onboardingPythonEnvironmentMode');
  if (onboardingPythonMode) onboardingPythonMode.addEventListener('change', () => syncPythonEnvironmentField('onboarding'));
  ['onboardingQmtDir', 'onboardingQmtTradeDir'].forEach((id) => {
    const input = $(id);
    if (input) input.addEventListener('blur', () => {
      normalizeQmtDirInput(input);
      renderOnboardingDeployPlan();
    });
  });
  const onboardingMode = $('onboardingMode');
  if (onboardingMode) {
    onboardingMode.addEventListener('change', () => {
      syncAdvancedQmtDirField('onboardingQmtTradeDir', onboardingMode.value);
      fillOnboardingQmtTradeDirFromSaved();
      renderOnboardingDeployPlan();
    });
  }
  const useCurrent = $('onboardingUseCurrentBtn');
  if (useCurrent) useCurrent.addEventListener('click', () => {
    syncOnboardingWizard({ force: true });
    setOnboardingStatus('onboardingConfigStatus', '已读取当前账号配置。', 'ok');
  });
  const goBridgeBtn = $('onboardingGoBridgeBtn');
  if (goBridgeBtn) goBridgeBtn.addEventListener('click', () => {
    beginOnboardingRestartFlow(onboardingValues(), { context: 'onboarding', returnTarget: 'deploy' });
  });
  const refreshBridgeBtn = $('onboardingRefreshBridgeBtn');
  if (refreshBridgeBtn) refreshBridgeBtn.addEventListener('click', refreshOnboardingBridge);
  const forceCloseBtn = $('onboardingForceCloseBtn');
  if (forceCloseBtn) forceCloseBtn.addEventListener('click', forceCloseOnboardingBindingFlow);
  const verifyDataBtn = $('onboardingVerifyDataBtn');
  if (verifyDataBtn) verifyDataBtn.addEventListener('click', verifyOnboardingData);
  const openHomeBtn = $('onboardingOpenHomeBtn');
  if (openHomeBtn) openHomeBtn.addEventListener('click', () => {
    hideOnboardingModal();
    setView('overview');
  });
  const openApiBtn = $('onboardingOpenApiBtn');
  if (openApiBtn) openApiBtn.addEventListener('click', openOnboardingApiTest);
  const successHomeBtn = $('onboardingSuccessHomeBtn');
  if (successHomeBtn) successHomeBtn.addEventListener('click', () => {
    hideOnboardingSuccess();
    hideOnboardingModal();
    setView('overview');
  });
  const successApiBtn = $('onboardingSuccessApiBtn');
  if (successApiBtn) successApiBtn.addEventListener('click', () => {
    hideOnboardingSuccess();
    hideOnboardingModal();
    setView('api');
  });
  const successBindingsBtn = $('onboardingSuccessBindingsBtn');
  if (successBindingsBtn) successBindingsBtn.addEventListener('click', () => {
    hideOnboardingSuccess();
    hideOnboardingModal();
    setView('bindings');
  });
  const inlineBtn = $('openOnboardingInlineBtn');
  if (inlineBtn) inlineBtn.addEventListener('click', () => openOnboardingGuide({ manual: true }));
  const closeBtn = $('closeOnboardingBtn');
  if (closeBtn) closeBtn.addEventListener('click', hideOnboardingModal);
  const backdrop = $('onboardingBackdrop');
  if (backdrop) backdrop.addEventListener('click', hideOnboardingModal);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && $('onboardingSuccess') && !$('onboardingSuccess').classList.contains('hidden')) {
      hideOnboardingSuccess();
      return;
    }
    if (event.key === 'Escape' && $('onboardingWizard') && !$('onboardingWizard').classList.contains('hidden')) {
      hideOnboardingModal();
    }
  });
  syncOnboardingWizard();
}

function setTutorialTopic(name) {
  const tutorialAliases = {
    deploy_guide: 'deploy',
    deploy_guide_lite: 'deploy',
    deploy_guide_advanced: 'deploy',
  };
  const deployTabAliases = {
    deploy_guide: 'lite',
    deploy_guide_lite: 'lite',
    deploy_guide_advanced: 'advanced',
  };
  const deployTab = deployTabAliases[name] || '';
  name = tutorialAliases[name] || name;
  if (!document.querySelector(`.tutorial-menu-item[data-guide="${name}"]`)) {
    name = 'deploy';
  }
  localStorage.setItem(TUTORIAL_TOPIC_KEY, name);
  document.querySelectorAll('.tutorial-menu-item').forEach((item) => {
    item.classList.toggle('active', item.dataset.guide === name);
  });
  document.querySelectorAll('.tutorial-topic').forEach((panel) => {
    panel.classList.toggle('active', panel.dataset.guidePanel === name);
  });
  document.querySelector('.tutorial-layout')?.classList.toggle('python-reference-active', name === 'python' && Boolean(window.CfquantPythonReference));
  if (name === 'python') window.CfquantPythonReference?.mount();
  if (name === 'deploy') {
    setDeployModeTab(deployTab || localStorage.getItem(DEPLOY_MODE_TAB_KEY) || 'lite');
  }
  if (name === 'onboarding') syncOnboardingWizard();
  if (name === 'ai_agent') loadAiAgentDocument().catch(() => {});
  if (state.currentView === 'tutorial' || state.tutorialReaderSession) renderActiveTutorialMermaid();
}

const AI_AGENT_DOCUMENTS = {
  mcp: { file: 'AI_MCP_TRADING.md', title: '通过 MCP 查询与交易' },
  migration: { file: 'AI_STRATEGY_MIGRATION.md', title: '改造原有策略' },
};
let aiAgentDocumentMode = 'mcp';
const aiAgentDocumentRequests = new Map();

function aiAgentDocumentUrl(mode = aiAgentDocumentMode) {
  return new URL(`/docs/${AI_AGENT_DOCUMENTS[mode].file}`, window.location.href).href;
}

function selectAiAgentDocument(mode) {
  if (!AI_AGENT_DOCUMENTS[mode]) return;
  aiAgentDocumentMode = mode;
  document.querySelectorAll('[data-ai-document]').forEach((button) => {
    const active = button.dataset.aiDocument === mode;
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', String(active));
  });
  $('aiAgentDocumentText').replaceChildren();
  loadAiAgentDocument().catch(() => {});
}

// Render the public guide's Markdown using DOM nodes. Raw HTML stays text.
function renderAiAgentDocument(markdown) {
  const fragment = document.createDocumentFragment();
  function inline(parent, text) {
    const pattern = /`([^`]+)`|\[([^\]]+)\]\(([^\s)]+)\)|\*\*([^*]+)\*\*/g;
    let offset = 0;
    for (const match of text.matchAll(pattern)) {
      parent.appendChild(document.createTextNode(text.slice(offset, match.index)));
      let node;
      if (match[1] !== undefined) {
        node = document.createElement('code');
        node.textContent = match[1];
      } else if (match[2] !== undefined) {
        const url = new URL(match[3], new URL('/docs/AI_AGENT_INTEGRATION.md', location.href));
        if (!['http:', 'https:'].includes(url.protocol)) {
          parent.appendChild(document.createTextNode(match[0]));
          offset = match.index + match[0].length;
          continue;
        }
        node = document.createElement('a');
        node.href = url.href;
        node.target = '_blank';
        node.rel = 'noopener noreferrer';
        node.textContent = match[2];
      } else {
        node = document.createElement('strong');
        node.textContent = match[4];
      }
      parent.appendChild(node);
      offset = match.index + match[0].length;
    }
    parent.appendChild(document.createTextNode(text.slice(offset)));
  }
  const lines = String(markdown).replace(/\r\n?/g, '\n').split('\n');
  let paragraph = [];
  let list = null;
  function flushParagraph() {
    if (!paragraph.length) return;
    const p = document.createElement('p');
    inline(p, paragraph.join(' '));
    fragment.appendChild(p);
    paragraph = [];
  }
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.startsWith('```')) {
      flushParagraph();
      list = null;
      const language = line.slice(3).trim();
      const content = [];
      while (++i < lines.length && !lines[i].startsWith('```')) content.push(lines[i]);
      const pre = document.createElement('pre');
      pre.className = 'guide-code';
      pre.tabIndex = 0;
      pre.setAttribute('aria-label', language ? `${language} 代码` : '代码');
      const code = document.createElement('code');
      code.textContent = content.join('\n');
      pre.appendChild(code);
      fragment.appendChild(pre);
      continue;
    }
    const heading = line.match(/^(#{1,6})\s+(.+)$/);
    const item = line.match(/^\s*(?:(\d+)\.\s+|[-*+]\s+)(.+)$/);
    if (heading) {
      flushParagraph();
      list = null;
      // The containing tutorial already has its own page heading.
      const h = document.createElement(`h${Math.min(6, heading[1].length + 2)}`);
      inline(h, heading[2]);
      fragment.appendChild(h);
    } else if (item) {
      flushParagraph();
      const type = item[1] ? 'ol' : 'ul';
      if (!list || list.localName !== type) {
        list = document.createElement(type);
        if (item[1]) list.start = Number(item[1]);
        fragment.appendChild(list);
      }
      const li = document.createElement('li');
      inline(li, item[2]);
      list.appendChild(li);
    } else if (!line.trim()) {
      flushParagraph();
      list = null;
    } else {
      list = null;
      paragraph.push(line);
    }
  }
  flushParagraph();
  $('aiAgentDocumentText').replaceChildren(fragment);
}

async function loadAiAgentDocument(mode = aiAgentDocumentMode) {
  const url = aiAgentDocumentUrl(mode);
  if (mode === aiAgentDocumentMode) {
    $('aiAgentDocumentUrl').href = url;
    $('aiAgentDocumentUrl').textContent = url;
    $('aiAgentDocumentStatus').textContent = '正在加载文档…';
    $('aiAgentDocumentText').setAttribute('aria-busy', 'true');
  }
  if (!aiAgentDocumentRequests.has(mode)) {
    const request = (async () => {
      const response = await fetch(url, { cache: 'no-store' });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.text();
    })();
    aiAgentDocumentRequests.set(mode, request);
    request.catch(() => {
      if (aiAgentDocumentRequests.get(mode) === request) aiAgentDocumentRequests.delete(mode);
    });
  }
  try {
    const text = await aiAgentDocumentRequests.get(mode);
    if (mode === aiAgentDocumentMode) {
      renderAiAgentDocument(text);
      $('aiAgentDocumentStatus').textContent = `“${AI_AGENT_DOCUMENTS[mode].title}”已加载，可复制全文交给 AI。`;
    }
    return text;
  } catch (error) {
    if (mode === aiAgentDocumentMode) {
      $('aiAgentDocumentStatus').textContent = `文档加载失败（${error.message}），请点击“重新加载”。`;
    }
    throw error;
  } finally {
    if (mode === aiAgentDocumentMode) $('aiAgentDocumentText').setAttribute('aria-busy', 'false');
  }
}

async function copyAiAgentDocument(button, fullText) {
  const label = button.textContent;
  button.disabled = true;
  try {
    const text = fullText ? await loadAiAgentDocument() : aiAgentDocumentUrl();
    await copyTextWithFallback(text);
    button.textContent = '已复制';
  } catch {
    $('aiAgentDocumentStatus').textContent = '复制失败，请打开 Markdown 原文手动复制。';
  } finally {
    button.disabled = false;
    setTimeout(() => { button.textContent = label; }, 1500);
  }
}

function setDeployModeTab(mode) {
  const aliases = {
    common: 'lite',
    universal: 'lite',
    ctypes: 'lite',
    lite: 'lite',
    extreme: 'lite',
    advanced: 'advanced',
    socket: 'advanced',
  };
  mode = aliases[mode] || 'lite';
  if (!document.querySelector(`[data-deploy-mode="${mode}"]`)) {
    mode = 'lite';
  }
  localStorage.setItem(DEPLOY_MODE_TAB_KEY, mode);
  document.querySelectorAll('[data-deploy-mode]').forEach((button) => {
    const active = button.dataset.deployMode === mode;
    button.classList.toggle('active', active);
    button.setAttribute('aria-selected', active ? 'true' : 'false');
    button.setAttribute('tabindex', active ? '0' : '-1');
  });
  document.querySelectorAll('[data-deploy-mode-panel]').forEach((panel) => {
    const active = panel.dataset.deployModePanel === mode;
    panel.classList.toggle('active', active);
    if (active) {
      panel.removeAttribute('hidden');
    } else {
      panel.setAttribute('hidden', '');
    }
  });
}

function initializeMermaidRenderer() {
  if (!window.mermaid) return false;
  if (mermaidRendererReady) return true;
  window.mermaid.initialize({
    startOnLoad: false,
    securityLevel: 'loose',
    theme: 'base',
    themeVariables: {
      fontFamily: '"Segoe UI", "Microsoft YaHei", Arial, sans-serif',
      primaryColor: '#eef5ff',
      primaryTextColor: '#17202a',
      primaryBorderColor: '#b9d3fb',
      lineColor: '#7d8b9a',
      secondaryColor: '#f1f8f4',
      tertiaryColor: '#fff8ec',
      noteBkgColor: '#fff8ec',
      noteBorderColor: '#efc48e',
      actorBkg: '#eef5ff',
      actorBorder: '#b9d3fb',
      actorTextColor: '#17202a',
      labelBoxBkgColor: '#fbfcfd',
      labelBoxBorderColor: '#dce3ea',
      labelTextColor: '#17202a',
    },
    flowchart: {
      useMaxWidth: true,
      htmlLabels: true,
      curve: 'basis',
    },
    sequence: {
      useMaxWidth: true,
      mirrorActors: false,
      showSequenceNumbers: false,
    },
  });
  mermaidRendererReady = true;
  return true;
}

function markMermaidFallback(node, error) {
  const card = node && node.closest ? node.closest('.guide-mermaid-card') : null;
  if (!card) return;
  card.classList.add('mermaid-fallback');
  if (!card.querySelector('.mermaid-fallback-note')) {
    const note = document.createElement('div');
    note.className = 'mermaid-fallback-note';
    note.textContent = error ? `Mermaid 架构图渲染失败：${error}` : 'Mermaid 渲染脚本未加载，暂时显示图表源码。';
    card.insertBefore(note, card.firstChild);
  }
}

function renderMermaidDiagrams(scope) {
  const root = scope || document;
  const nodes = Array.from(root.querySelectorAll('.mermaid')).filter((node) => !node.dataset.processed);
  if (!nodes.length) return;
  if (!initializeMermaidRenderer()) {
    nodes.forEach((node) => markMermaidFallback(node));
    return;
  }
  window.setTimeout(() => {
    window.mermaid.run({ nodes }).catch((error) => {
      nodes.forEach((node) => markMermaidFallback(node, error.message || String(error)));
      log('Mermaid 架构图渲染失败', { error: error.message || String(error) });
    });
  }, 0);
}

function renderActiveTutorialMermaid() {
  const panel = document.querySelector('.tutorial-topic.active');
  if (!panel || !panel.querySelector('.mermaid')) return;
  window.requestAnimationFrame(() => renderMermaidDiagrams(panel));
}

function ensureOnboardingModalRoot() {
  const backdrop = $('onboardingBackdrop');
  const wizard = $('onboardingWizard');
  if (backdrop && backdrop.parentElement !== document.body) {
    document.body.appendChild(backdrop);
  }
  if (wizard && wizard.parentElement !== document.body) {
    document.body.appendChild(wizard);
  }
}

function syncOnboardingFlowHeading() {
  const binding = state.onboardingBindingFlowContext === 'binding';
  const title = $('onboardingWizardTitle');
  const subtitle = $('onboardingWizardSubtitle');
  const closeButton = $('closeOnboardingBtn');
  const progress = document.querySelector('.onboarding-progress');
  if (title) title.textContent = binding ? 'QMT 绑定检测' : '新手初始化向导';
  if (subtitle) subtitle.textContent = binding ? '确认对应 QMT 已启动并运行策略。' : '只保留启动必需项。';
  if (closeButton) {
    closeButton.setAttribute('aria-label', binding ? '关闭 QMT 绑定检测' : '关闭新手初始化向导');
  }
  if (progress) {
    progress.setAttribute('aria-label', binding ? 'QMT 绑定检测步骤' : '新手初始化步骤');
  }
}

function showOnboardingModal(options = {}) {
  ensureOnboardingModalRoot();
  syncOnboardingFlowHeading();
  syncOnboardingWizard({ force: !!options.force });
  const wizard = $('onboardingWizard');
  const backdrop = $('onboardingBackdrop');
  if (!wizard || !backdrop) return;
  backdrop.classList.remove('hidden');
  wizard.classList.remove('hidden');
  wizard.setAttribute('aria-hidden', 'false');
  wizard.scrollTop = 0;
  document.body.classList.add('onboarding-modal-open');
  syncOnboardingBindingFlowControls();
  const firstInput = $('onboardingAccountId');
  window.setTimeout(() => {
    if (state.onboardingBindingFlowActive && $('onboardingRefreshBridgeBtn')) {
      $('onboardingRefreshBridgeBtn').focus();
    } else if (firstInput && state.onboardingStep === 'config') firstInput.focus();
    else {
      const activeButton = wizard.querySelector('[data-onboarding-step].active');
      if (activeButton) activeButton.focus();
    }
  }, 0);
  if (options.auto) {
    log('已自动打开新手引导', { reason: options.reason || 'first_start' });
  }
}

function hideOnboardingModal(options = {}) {
  resetQmtLoginPassword('onboarding');
  if (state.onboardingBindingFlowActive && !options.force) {
    setOnboardingStatus(
      'onboardingBridgeStatus',
      '当前正在等待 QMT 上线，不能直接关闭。可以继续等待，或使用“强制关闭本次绑定流程”。',
      'warn'
    );
    return false;
  }
  closeHelpTooltips();
  hideOnboardingSuccess();
  const wizard = $('onboardingWizard');
  const backdrop = $('onboardingBackdrop');
  if (wizard) {
    wizard.classList.add('hidden');
    wizard.setAttribute('aria-hidden', 'true');
  }
  if (backdrop) backdrop.classList.add('hidden');
  document.body.classList.remove('onboarding-modal-open');
  return true;
}

function openOnboardingGuide(options = {}) {
  if (options.reset !== false) {
    resetOnboardingRunState();
  }
  state.onboardingStep = options.step || 'intro';
  setTutorialTopic('onboarding');
  localStorage.setItem(onboardingAutoShownKey(), '1');
  showOnboardingModal(options);
}

function setSettingsTab(name, shouldPersist = true) {
  clearAccessKeySecret();
  // Preserve saved navigation from versions with separate transport / QMT log pages.
  if (name === 'transport') name = 'tcp-listener';
  if (name === 'qmt-log') name = 'log-cleanup';
  const items = [...document.querySelectorAll('.settings-menu-item')];
  if (!items.some(item => item.dataset.settingsTab === name)) name = 'tcp-listener';
  state.settingsTab = name;
  if (shouldPersist) {
    localStorage.setItem(SETTINGS_TAB_KEY, name);
  }
  document.body.dataset.settingsTab = name;
  items.forEach((item) => {
    const active = item.dataset.settingsTab === name;
    item.classList.toggle('active', active);
    item.setAttribute('aria-pressed', String(active));
    if (active) item.setAttribute('aria-current', 'page');
    else item.removeAttribute('aria-current');
  });
  if ($('settingsCategorySelect')) $('settingsCategorySelect').value = name;
  document.querySelectorAll('.settings-section').forEach((panel) => {
    const active = panel.dataset.settingsTab === name;
    panel.classList.toggle('active', active);
    panel.hidden = !active;
  });
  if (name === 'api-key' && state.appStarted) {
    refreshAccessKeys().then(() => refreshAccessAudit(true)).catch(error => accessKeyMessage(error.message));
  }
  if (name === 'tcp-listener' && state.appStarted) refreshTcpListener();
}

function openTutorialReader(opener) {
  const reader = $('tutorialReader');
  const layout = document.querySelector('.tutorial-layout');
  if (!reader || !layout || reader.open) return;
  // Move the existing tutorial DOM so its navigation, diagrams and IDs remain shared.
  ensureOnboardingModalRoot();
  const placeholder = document.createComment('tutorial-layout');
  layout.replaceWith(placeholder);
  state.tutorialReaderSession = { placeholder, layout, opener };
  $('tutorialReaderBody').appendChild(layout);
  $('closeTutorialReaderBtn').textContent = opener.dataset.tutorialReturn || '返回引导';
  document.body.classList.add('tutorial-reader-open');
  reader.showModal();
  const topic = localStorage.getItem(TUTORIAL_TOPIC_KEY) || 'deploy';
  setTutorialTopic(topic === 'onboarding' ? 'deploy' : topic);
  layout.querySelector('.tutorial-content').scrollTop = 0;
}

function closeTutorialReader() {
  const session = state.tutorialReaderSession;
  if (!session) return;
  closeImageLightbox();
  const lightbox = $('imageLightbox');
  if (lightbox && lightbox.parentElement === $('tutorialReader')) {
    document.body.appendChild(lightbox);
  }
  session.placeholder.replaceWith(session.layout);
  state.tutorialReaderSession = null;
  document.body.classList.remove('tutorial-reader-open');
  $('tutorialReader').close();
  if (session.opener.isConnected) session.opener.focus({ preventScroll: true });
}

function wireTutorialReader() {
  document.querySelectorAll('[data-open-tutorial]').forEach((button) => {
    button.addEventListener('click', () => openTutorialReader(button));
  });
  $('closeTutorialReaderBtn').addEventListener('click', closeTutorialReader);
  const reader = $('tutorialReader');
  reader.addEventListener('cancel', (event) => {
    event.preventDefault();
    closeTutorialReader();
  });
  reader.addEventListener('click', (event) => {
    const link = event.target.closest('a[href^="#"]');
    const target = link && $(link.hash.slice(1));
    if (!target || !reader.contains(target)) return;
    event.preventDefault();
    target.setAttribute('tabindex', '-1');
    target.scrollIntoView({ block: 'start' });
    target.focus({ preventScroll: true });
  });
  reader.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    event.stopPropagation();
    const lightbox = $('imageLightbox');
    if (lightbox && lightbox.classList.contains('open')) {
      closeImageLightbox();
      $('closeTutorialReaderBtn').focus();
    } else {
      closeTutorialReader();
    }
  });
}

function wireTutorialNavigation() {
  document.querySelectorAll('[data-ai-document]').forEach((button) => {
    button.addEventListener('click', () => selectAiAgentDocument(button.dataset.aiDocument));
  });
  $('copyAiAgentDocument')?.addEventListener('click', (event) => copyAiAgentDocument(event.currentTarget, true));
  $('copyAiAgentDocumentUrl')?.addEventListener('click', (event) => copyAiAgentDocument(event.currentTarget, false));
  $('reloadAiAgentDocument')?.addEventListener('click', () => {
    if ($('aiAgentDocumentText').getAttribute('aria-busy') === 'true') return;
    aiAgentDocumentRequests.delete(aiAgentDocumentMode);
    loadAiAgentDocument().catch(() => {});
  });
  document.querySelectorAll('[data-algo-example]').forEach(block => {
    const entry = (window.CFQUANT_CFTRADER_API || []).find(item => item.name === block.dataset.algoExample);
    if (entry) block.textContent = entry.example;
  });
  document.querySelectorAll('[data-algo-copy]').forEach(button => {
    button.addEventListener('click', () => copyDocumentCode(button, $(button.dataset.algoCopy).textContent));
  });
  document.querySelectorAll('[data-algorithm-guide]').forEach(button => {
    button.addEventListener('click', () => setTutorialTopic('algorithm'));
  });
  document.querySelectorAll('.tutorial-menu-item').forEach((item) => {
    item.addEventListener('click', () => {
      if (item.dataset.guide === 'onboarding') {
        if (state.tutorialReaderSession) closeTutorialReader();
        else openOnboardingGuide({ manual: true });
      } else {
        setTutorialTopic(item.dataset.guide);
        if (state.tutorialReaderSession) {
          state.tutorialReaderSession.layout.querySelector('.tutorial-content').scrollTop = 0;
        }
      }
    });
  });
  setTutorialTopic(window.CfquantPythonReference?.idFromHash() != null ? 'python' : localStorage.getItem(TUTORIAL_TOPIC_KEY) || 'deploy');
}

function wireDeployModeNavigation() {
  document.querySelectorAll('[data-deploy-mode]').forEach((button) => {
    button.addEventListener('click', () => {
      setDeployModeTab(button.dataset.deployMode);
    });
  });
  setDeployModeTab(localStorage.getItem(DEPLOY_MODE_TAB_KEY) || 'lite');
}

function wireViewShortcuts() {
  document.querySelectorAll('[data-view-jump]').forEach((node) => {
    node.addEventListener('click', () => {
      const view = node.dataset.viewJump || 'overview';
      setView(view);
      if (view === 'tutorial' && node.dataset.guide) {
        setTutorialTopic(node.dataset.guide);
      }
    });
  });
}

function wireSettingsNavigation() {
  document.querySelectorAll('.settings-menu-item').forEach((item) => {
    item.addEventListener('click', () => setSettingsTab(item.dataset.settingsTab));
  });
  const categorySelect = $('settingsCategorySelect');
  if (categorySelect) {
    categorySelect.replaceChildren();
    document.querySelectorAll('.settings-menu-group').forEach((group) => {
      const options = document.createElement('optgroup');
      options.label = group.querySelector('h3').textContent;
      group.querySelectorAll('.settings-menu-item').forEach((item) => {
        options.append(new Option(item.querySelector('strong').textContent, item.dataset.settingsTab));
      });
      categorySelect.append(options);
    });
    categorySelect.addEventListener('change', () => setSettingsTab(categorySelect.value));
  }
  const systemInfoPanel = document.querySelector('.settings-section[data-settings-tab="system-info"]');
  if (systemInfoPanel) {
    systemInfoPanel.addEventListener('click', (event) => {
      const button = event.target.closest('[data-copy-system-info]');
      if (!button) return;
      copySystemInfoField(button).catch((error) => log('系统信息复制失败', { error: error.message }));
    });
  }
  const refreshButton = $('refreshSystemInfoBtn');
  if (refreshButton) {
    refreshButton.addEventListener('click', () => {
      refreshProjectVersion({ remote: false, force: true, log: false })
        .catch((error) => log('系统信息刷新失败', { error: error.message }));
    });
  }
  setSettingsTab(localStorage.getItem(SETTINGS_TAB_KEY) || 'tcp-listener');
}

function wireUserProfile() {
  const profileBtn = $('topbarProfileBtn');
  if (profileBtn) {
    profileBtn.addEventListener('click', () => {
      setView('settings');
      setSettingsTab('profile');
    });
  }
  const form = $('userProfileForm');
  if (form) form.addEventListener('submit', saveUserProfileFromUi);
  const uploadBtn = $('uploadUserAvatarBtn');
  if (uploadBtn) uploadBtn.addEventListener('click', uploadUserAvatarFromUi);
  const grid = $('builtinAvatarGrid');
  if (grid) {
    grid.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-avatar-url]');
      if (!button) return;
      selectUserProfileAvatar(button.dataset.avatarUrl);
    });
  }
  renderUserProfile();
}

function closeImageLightbox() {
  const box = $('imageLightbox');
  const img = $('imageLightboxImg');
  const caption = $('imageLightboxCaption');
  if (!box || !img || !caption) return;
  box.classList.remove('open');
  box.setAttribute('aria-hidden', 'true');
  img.removeAttribute('src');
  img.alt = '';
  caption.textContent = '';
}

function openImageLightbox(imgNode) {
  const box = $('imageLightbox');
  const img = $('imageLightboxImg');
  const caption = $('imageLightboxCaption');
  if (!box || !img || !caption || !imgNode) return;
  const reader = $('tutorialReader');
  if (reader && reader.open) reader.appendChild(box);
  img.src = imgNode.currentSrc || imgNode.src;
  img.alt = imgNode.alt || '图片预览';
  const figureCaption = imgNode.closest('figure') && imgNode.closest('figure').querySelector('figcaption');
  caption.textContent = figureCaption ? figureCaption.textContent.trim() : img.alt;
  box.classList.add('open');
  box.setAttribute('aria-hidden', 'false');
}

function wireImageLightbox() {
  document.addEventListener('click', (event) => {
    const img = event.target.closest('.guide-image-card img');
    if (img) {
      openImageLightbox(img);
      return;
    }
    const box = $('imageLightbox');
    if (box && event.target === box) closeImageLightbox();
  });
  const closeBtn = $('imageLightboxClose');
  if (closeBtn) closeBtn.addEventListener('click', closeImageLightbox);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeImageLightbox();
  });
}

function visiblePage() {
  return !document.hidden;
}

function accountSnapshotVisible() {
  return visiblePage() && ['overview', 'trade'].includes(state.currentView);
}

async function refreshVisibleAccountCache() {
  if (!state.appStarted || !accountSnapshotVisible() || state.accountCacheRefreshInFlight) return;
  state.accountCacheRefreshInFlight = true;
  try {
    await refreshAccount('asset,positions');
  } catch (error) {
    logRequestError('账户缓存读取失败', error);
  } finally {
    state.accountCacheRefreshInFlight = false;
  }
}

function shouldPollRouteStatus() {
  return visiblePage();
}

function shouldPollCallbacks() {
  return visiblePage() && state.currentView === 'callbacks';
}

function shouldPollBindingStatuses() {
  return visiblePage() && state.currentView === 'bindings';
}

async function refreshVisibleBindings() {
  if (!state.appStarted || !shouldPollBindingStatuses()) return;
  await Promise.all([
    refreshBindingStatuses().catch((error) => log('绑定状态刷新失败', { error: error.message })),
    refreshBindingAccount(),
  ]);
}

function startTimers() {
  if (state.statusTimer) return;
  setInterval(refreshVisibleAccountCache, ACCOUNT_CACHE_POLL_INTERVAL_MS);
  setInterval(refreshVisibleOrderCache, ORDER_CACHE_POLL_INTERVAL_MS);
  document.addEventListener('visibilitychange', refreshVisibleAccountCache);
  setInterval(refreshVisibleBindings, BINDING_POLL_INTERVAL_MS);
  document.addEventListener('visibilitychange', refreshVisibleBindings);
  setInterval(() => {
    $('clock').textContent = nowText();
  }, 1000);
  state.statusTimer = setInterval(() => {
    if (shouldPollRouteStatus() && !state.statusRefreshInFlight) {
      state.statusRefreshInFlight = true;
      refreshStatus()
        .catch((error) => log('状态定时刷新失败', { error: error.message }))
        .finally(() => {
          state.statusRefreshInFlight = false;
        });
    }
  }, STATUS_REFRESH_INTERVAL_MS);
  setInterval(() => {
    if (!shouldPollCallbacks() || state.callbackRefreshInFlight) return;
    state.callbackRefreshInFlight = true;
    refreshCallbacks().finally(() => {
      state.callbackRefreshInFlight = false;
    });
  }, CALLBACK_POLL_INTERVAL_MS);
}

async function boot() {
  mountQmtStrategySettings();
  wireHelpTooltips();
  wireForms();
  renderProjectUpdateStatus(null);
  renderUpdateStatus(null);
  wireNavigation();
  wireDataTabs();
  wireTutorialNavigation();
  wireTutorialReader();
  wireTestsView();
  wireDeployModeNavigation();
  wireViewShortcuts();
  wireOnboardingGuide();
  wireSettingsNavigation();
  wireUserProfile();
  wireImageLightbox();
  wireVersionBadge();
  wireUpdateRestartNotice();
  wireUpdateConfirm();
  renderCallbacks();
  renderProjectVersion(null);
  setDataTab(localStorage.getItem('cfquant.trade_tab') || 'positions', false);
  setView(window.CfquantPythonReference?.idFromHash() != null ? 'tutorial' : localStorage.getItem('cfquant.view') || 'overview');
  if (hydrateAccountConfigFromCache()) {
    renderBridgeSelect(state.bridges);
    renderAccountSelect(state.defaultAccountId);
    applyAccountPair(state.accountKey || state.accountId);
    syncBindingForm();
    renderAccountPairs();
    renderBridgeConfigList();
    renderCachedBindingStatuses();
  }
  $('refreshBtn').addEventListener('click', async () => {
    try {
      await refreshAccount('asset,positions', { force: true });
      await refreshAccount('orders', { force: true, subscribe: false });
      await refreshAccount('trades', { force: true });
    } catch (error) {
      logRequestError('刷新失败', error, {}, { category: 'account' });
    }
  });
  $('switchAccountBtn').addEventListener('click', switchAccountFromToolbar);
  $('statusBtn').addEventListener('click', refreshStatus);
  $('openAccessSettingsBtn').addEventListener('click', () => { setView('settings'); setSettingsTab('tcp-listener'); });
  $('tcpListenerForm').addEventListener('submit', event => { event.preventDefault(); saveTcpListener(); });
  $('refreshTcpListenerBtn').addEventListener('click', () => refreshTcpListener());
  const openOnboardingGlobalBtn = $('openOnboardingGlobalBtn');
  if (openOnboardingGlobalBtn) {
    openOnboardingGlobalBtn.addEventListener('click', () => openOnboardingGuide({ manual: true }));
  }
  $('savePairBtn').addEventListener('click', () => saveCurrentAccountPair().catch((error) => log('账号配置保存失败', { error: error.message })));
  $('removePairBtn').addEventListener('click', () => removeCurrentAccountPair().catch((error) => log('账号配置删除失败', { error: error.message })));
  $('accountPairList').addEventListener('click', (event) => {
    const button = event.target.closest('button[data-account-id]');
    if (!button) return;
    if (button.dataset.action === 'set-data-provider') {
      setBindingDataProvider(button.dataset.accountId, button.dataset.bridgeId, button.dataset.accountType, button.dataset.accountKey);
      return;
    }
    selectAccountPair(button.dataset.accountId, button.dataset.bridgeId, button.dataset.accountType, button.dataset.accountKey);
  });
  const bindingConfigList = $('bindingAccountConfigList');
  if (bindingConfigList) {
    bindingConfigList.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-account-id]');
      if (!button) return;
      if (button.dataset.action === 'set-data-provider') {
        setBindingDataProvider(button.dataset.accountId, button.dataset.bridgeId, button.dataset.accountType, button.dataset.accountKey);
        return;
      }
      if (button.dataset.action === 'delete-account') {
        removeBindingAccount(button.dataset.accountId, button.dataset.accountType, button.dataset.accountKey)
          .catch((error) => log('账号配置删除失败', { error: error.message }));
        return;
      }
      selectAccountPair(button.dataset.accountId, button.dataset.bridgeId, button.dataset.accountType, button.dataset.accountKey);
    });
  }
  const bridgeForm = $('bridgeForm');
  if (bridgeForm) bridgeForm.addEventListener('submit', submitBridgeForm);
  $('bindingForm').addEventListener('submit', submitBindingForm);
  $('bindingWebhookEnabled').addEventListener('change', syncBindingWebhookSettings);
  $('bindingWebhookSaveBtn').addEventListener('click', saveBindingWebhookSettings);
  $('bindingWebhookProvider').addEventListener('change', syncBindingWebhookSettings);
  $('bindingQmtProxyToggle')?.addEventListener('click', () => {
    setBindingQmtProxyOpen($('bindingQmtProxyToggle').getAttribute('aria-expanded') !== 'true');
  });
  $('bindingQmtProxyBody')?.addEventListener('invalid', () => setBindingQmtProxyOpen(true), true);
  ['bindingQmtProxyEnabled', 'bindingQmtProxyType', 'bindingQmtProxyUdpPolicy'].forEach((id) => {
    $(id)?.addEventListener('change', syncBindingQmtProxySettings);
  });
  $('bindingWebhookClearBtn').addEventListener('click', () => {
    fillBindingWebhookSettings();
    $('bindingWebhookSettings').dataset.clear = 'true';
    setBindingNotice('推送配置已标记清除，保存绑定后生效。', 'warn', { autoHide: false });
  });
  const bindingMode = $('bindingMode');
  $('bindingAdvancedTransport')?.addEventListener('change', () => {
    bindingMode.value = $('bindingAdvancedTransport').value === 'socket' ? 'socket' : 'lite_advanced';
    bindingMode.dispatchEvent(new Event('change', { bubbles: true }));
  });
  if (bindingMode) {
    bindingMode.addEventListener('change', () => {
      syncAdvancedQmtDirField('bindingQmtTradeDir', bindingMode.value);
    });
  }
  ['bindingQmtDir', 'bindingQmtTradeDir', 'bindingMarketShQmtDir', 'bindingMarketSzQmtDir'].forEach((id) => {
    const input = $(id);
    if (input) {
      input.addEventListener('blur', () => normalizeQmtDirInput(input));
      input.addEventListener('input', () => {
        clearTimeout(input._qmtProcessTimer);
        input._qmtProcessTimer = setTimeout(() => {
          if (id === 'bindingQmtDir') inheritSharedQmtLogin();
          checkBindingQmtProcesses(bindingQmtProcessTargetsFromForm());
        }, 350);
      });
    }
  });
  for (const prefix of ['setup', 'onboarding', 'binding', 'settings']) {
    $(`${prefix}QmtDependencies`)?.addEventListener('click', handleQmtDependencyAction);
  }
  const bindingQmtAutoLogin = $('bindingQmtAutoLogin');
  $('bindingVmSettingsToggle')?.addEventListener('click', () => {
    setBindingVmSettingsOpen($('bindingVmSettingsToggle').getAttribute('aria-expanded') !== 'true');
  });
  ['bindingDisableVm', 'bindingInjectMac'].forEach(id => {
    $(id)?.addEventListener('change', syncBindingVmSettingsSummary);
  });
  for (const prefix of ['setup', 'onboarding', 'binding']) {
    const password = $(`${prefix}QmtLoginPassword`);
    const toggle = $(`${prefix}QmtPasswordToggle`);
    if (toggle) toggle.addEventListener('click', () => toggleQmtLoginPassword(prefix));
    if (password) password.addEventListener('input', () => {
      password._qmtRevealGeneration = (password._qmtRevealGeneration || 0) + 1;
      password.dataset.revealedSaved = 'false';
      password.dataset.loading = 'false';
      syncQmtPasswordToggle(prefix);
    });
    for (const suffix of ['QmtAutoLogin', 'QmtAutoFillCredentials', 'QmtLoginAccount', 'QmtDir']) {
      const input = $(`${prefix}${suffix}`);
      if (input) {
        const changed = () => {
          if (password && (password.dataset.revealedSaved === 'true' || password.dataset.loading === 'true'
              || (suffix === 'QmtAutoFillCredentials' && !input.checked))) resetQmtLoginPassword(prefix);
          syncQmtLoginCredentialFields(prefix);
        };
        input.addEventListener('input', changed);
        input.addEventListener('change', changed);
      }
    }
  }
  if (bindingQmtAutoLogin) {
    bindingQmtAutoLogin.addEventListener('change', () => {
      if (bindingQmtAutoLogin.checked && !readBindingQmtRestartTimes().length) renderBindingQmtRestartTimes(['09:00']);
      syncBindingQmtAutoLoginSettingsVisibility();
    });
  }
  const addBindingQmtRestartTimeBtn = $('addBindingQmtRestartTimeBtn');
  if (addBindingQmtRestartTimeBtn) addBindingQmtRestartTimeBtn.addEventListener('click', () => addBindingQmtRestartTime());
  const bindingQmtRestartTimes = $('bindingQmtRestartTimes');
  if (bindingQmtRestartTimes) {
    bindingQmtRestartTimes.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-action="remove-qmt-restart-time"]');
      if (!button) return;
      const row = button.closest('.binding-qmt-restart-row');
      if (row) row.remove();
      syncBindingAutomationSummary();
    });
  }
  const openOnboardingGuideBtn = $('openOnboardingGuideBtn');
  if (openOnboardingGuideBtn) {
    openOnboardingGuideBtn.addEventListener('click', () => openOnboardingGuide({ manual: true }));
  }
  const openBindingDialogBtn = $('openBindingDialogBtn');
  if (openBindingDialogBtn) openBindingDialogBtn.addEventListener('click', () => openBindingDialog());
  const closeBindingDialogBtn = $('closeBindingDialogBtn');
  if (closeBindingDialogBtn) closeBindingDialogBtn.addEventListener('click', closeBindingDialog);
  const cancelBindingDialogBtn = $('cancelBindingDialogBtn');
  if (cancelBindingDialogBtn) cancelBindingDialogBtn.addEventListener('click', closeBindingDialog);
  const bindingPythonRuntimeRefreshBtn = $('bindingPythonRuntimeRefreshBtn');
  if (bindingPythonRuntimeRefreshBtn) bindingPythonRuntimeRefreshBtn.addEventListener('click', async () => {
    if (state.bindingPythonRuntimeJobId) await refreshBindingPythonRuntimeJob(state.bindingPythonRuntimeJobId);
    await refreshBindingPythonRuntime({ throwOnError: false });
  });
  const bindingPythonRuntimeDownloadBtn = $('bindingPythonRuntimeDownloadBtn');
  if (bindingPythonRuntimeDownloadBtn) bindingPythonRuntimeDownloadBtn.addEventListener('click', () => {
    downloadBindingPythonRuntime();
  });
  const bindingPythonRuntimeSelect = $('bindingPythonRuntimeSelect');
  if (bindingPythonRuntimeSelect) bindingPythonRuntimeSelect.addEventListener('change', () => {
    state.bindingPythonRuntimeChoiceManual = true;
    const binding = bindingPythonRuntimeBinding();
    state.bindingPythonRuntimeChoice = bindingPythonRuntimeSelect.value;
    state.bindingPythonRuntimeDeferred = false;
    state.bindingPythonRuntimeChoiceDirty = binding.selected_runtime !== state.bindingPythonRuntimeChoice
      || !binding.runtimes?.[state.bindingPythonRuntimeChoice]?.installed;
    renderBindingPythonRuntimeStatus();
  });
  ['bindingQmtDir', 'bindingQmtTradeDir', 'bindingAccountId', 'bindingMode', 'bindingPythonRuntimeTarget'].forEach((id) => {
    const input = $(id);
    if (!input) return;
    input.addEventListener('input', () => scheduleBindingPythonRuntimeCheck());
    input.addEventListener('change', () => scheduleBindingPythonRuntimeCheck(0));
  });
  const bindingDialogOverlay = $('bindingDialogOverlay');
  if (bindingDialogOverlay) {
    bindingDialogOverlay.addEventListener('click', (event) => {
      if (event.target === bindingDialogOverlay) closeBindingDialog();
    });
  }
  const bindingQmtGuideOverlay = $('bindingQmtGuideOverlay');
  if (bindingQmtGuideOverlay) {
    bindingQmtGuideOverlay.addEventListener('click', (event) => {
      if (event.target === bindingQmtGuideOverlay) closeBindingQmtGuide();
    });
  }
  const closeBindingQmtGuideBtn = $('closeBindingQmtGuideBtn');
  if (closeBindingQmtGuideBtn) closeBindingQmtGuideBtn.addEventListener('click', closeBindingQmtGuide);
  const backBindingQmtGuideBtn = $('backBindingQmtGuideBtn');
  if (backBindingQmtGuideBtn) backBindingQmtGuideBtn.addEventListener('click', returnFromBindingQmtGuide);
  const closeBindingQmtGuideBottomBtn = $('closeBindingQmtGuideBottomBtn');
  if (closeBindingQmtGuideBottomBtn) closeBindingQmtGuideBottomBtn.addEventListener('click', finishBindingQmtGuide);
  const checkBindingQmtConnectionBtn = $('checkBindingQmtConnectionBtn');
  if (checkBindingQmtConnectionBtn) checkBindingQmtConnectionBtn.addEventListener('click', checkBindingQmtConnection);
  const bindingQmtProcessStopContinueBtn = $('bindingQmtProcessStopContinueBtn');
  if (bindingQmtProcessStopContinueBtn) bindingQmtProcessStopContinueBtn.addEventListener('click', () => {
    stopBindingQmtProcessesAndContinue();
  });
  const bindingQmtProcessRecheckBtn = $('bindingQmtProcessRecheckBtn');
  if (bindingQmtProcessRecheckBtn) bindingQmtProcessRecheckBtn.addEventListener('click', () => recheckBindingQmtProcesses());
  const bindingQmtProcessCancelBtn = $('bindingQmtProcessCancelBtn');
  if (bindingQmtProcessCancelBtn) bindingQmtProcessCancelBtn.addEventListener('click', () => closeBindingQmtProcessPrompt(false));
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && bindingDialogOverlay && !bindingDialogOverlay.classList.contains('hidden')) {
      closeBindingDialog();
    }
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && bindingQmtGuideOverlay && !bindingQmtGuideOverlay.classList.contains('hidden')) {
      closeBindingQmtGuide();
    }
  });
  const bridgeConfigList = $('bridgeConfigList');
  if (bridgeConfigList) {
    bridgeConfigList.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-bridge-id]');
      if (!button) return;
      if (button.dataset.action === 'edit') fillBridgeForm(button.dataset.bridgeId);
      if (button.dataset.action === 'delete') deleteBridge(button.dataset.bridgeId);
    });
  }
  const refreshBindingsBtn = $('refreshBindingsBtn');
  if (refreshBindingsBtn) {
    refreshBindingsBtn.addEventListener('click', () => refreshBindingStatuses().catch((error) => log('绑定状态刷新失败', { error: error.message })));
  }
  $('bindingAccountSelect').addEventListener('change', (event) => {
    state.bindingAccountKey = event.target.value;
    refreshBindingAccount();
  });
  $('bindingStatusBody').addEventListener('click', (event) => {
    const button = event.target.closest('button[data-binding-action]');
    if (!button) return;
    const action = button.dataset.bindingAction;
    if (action === 'add') {
      openBindingDialog();
      return;
    }
    if (action === 'edit') {
      openBindingDialog({
        accountId: button.dataset.accountId,
        accountType: button.dataset.accountType,
        accountKey: button.dataset.accountKey,
        bridgeId: button.dataset.bridgeId,
        displayName: button.dataset.displayName,
      });
      return;
    }
    if (action === 'delete') {
      removeBindingAccount(button.dataset.accountId, button.dataset.accountType, button.dataset.accountKey)
        .catch((error) => log('账号配置删除失败', { error: error.message }));
      return;
    }
    if (action === 'update-core') {
      updateBindingCfquant(button.dataset.accountId, button.dataset.bridgeId, button.dataset.accountType, button.dataset.accountKey);
      return;
    }
    if (action === 'set-data-provider') {
      setBindingDataProvider(button.dataset.accountId, button.dataset.bridgeId, button.dataset.accountType, button.dataset.accountKey);
      return;
    }
    if (action === 'enable' || action === 'disable') {
      setBindingEnabled(button.dataset.accountId, button.dataset.bridgeId, button.dataset.accountType, button.dataset.accountKey, action === 'enable');
      return;
    }
    if (action === 'verify') {
      verifyPair(button.dataset.accountId, button.dataset.bridgeId, button.dataset.accountType, button.dataset.accountKey);
    }
  });
  $('apiEndpointList').addEventListener('click', (event) => {
    const groupButton = event.target.closest('button[data-api-group]');
    if (groupButton) {
      const groupId = groupButton.dataset.apiGroup;
      if (state.apiOpenGroups.has(groupId)) state.apiOpenGroups.delete(groupId);
      else state.apiOpenGroups.add(groupId);
      saveApiOpenGroups();
      renderApiDocs(state.apiEndpointId);
      return;
    }
    const button = event.target.closest('button[data-endpoint-id]');
    if (!button) return;
    if (button.dataset.endpointId !== state.apiEndpointId && !isQuoteEndpoint(apiEndpointById(button.dataset.endpointId))) {
      stopQuoteLive();
    }
    renderApiDocs(button.dataset.endpointId, { ensureGroupOpen: true });
  });
  $('quoteConnectBtn').addEventListener('click', () => connectQuoteWebSocket(state.quoteSubscribeId));
  $('quoteStopBtn').addEventListener('click', () => stopQuoteLive());
  $('quoteLatencyFilter').addEventListener('input', event => {
    state.quoteLatencyFilter = event.target.value;
    state.quoteLatencyPage = 1;
    scheduleQuoteRender(true);
  });
  $('quoteLatencySort').addEventListener('change', event => {
    state.quoteLatencySort = event.target.value;
    state.quoteLatencyPage = 1;
    scheduleQuoteRender(true);
  });
  $('quoteLatencyPageSize').addEventListener('change', event => {
    state.quoteLatencyPageSize = Number(event.target.value) || 100;
    state.quoteLatencyPage = 1;
    scheduleQuoteRender(true);
  });
  $('quoteLatencyPrev').addEventListener('click', () => { state.quoteLatencyPage -= 1; scheduleQuoteRender(true); });
  $('quoteLatencyNext').addEventListener('click', () => { state.quoteLatencyPage += 1; scheduleQuoteRender(true); });
  $('quoteLatencyPause').addEventListener('click', () => {
    state.quoteLatencyPaused = !state.quoteLatencyPaused;
    const pending = state.quoteLatencyPending;
    state.quoteLatencyPending = null;
    if (!state.quoteLatencyPaused && pending) handleQuoteEvent(pending, { force: true });
    else scheduleQuoteRender(true);
  });
  $('quoteLatencyExportJson').addEventListener('click', () => exportQuoteLatency('json'));
  $('quoteLatencyExportCsv').addEventListener('click', () => exportQuoteLatency('csv'));
  const downloadClearBtn = $('downloadProgressClearBtn');
  if (downloadClearBtn) downloadClearBtn.addEventListener('click', clearDownloadProgress);
  $('apiForm').addEventListener('input', updateApiRequestPreview);
  $('apiForm').addEventListener('change', updateApiRequestPreview);
  $('apiForm').addEventListener('submit', sendApiDebugRequest);
  $('apiForm').addEventListener('click', (event) => {
    const variant = event.target.closest('button[data-market-variant]');
    if (variant) {
      switchMarketDataEndpoint(variant.dataset.marketVariant);
      return;
    }
    if (event.target.id === 'apiResetBtn') {
      renderApiDocs(state.apiEndpointId);
    }
  });
  $('openSettingsBtn').addEventListener('click', () => setView('settings'));
  wireManagedAccessKeys();
  $('generateApiKeyBtn').addEventListener('click', () => saveApiKey({ generate: true }).catch((error) => log('API Key 生成失败', { error: error.message })));
  $('saveApiKeyBtn').addEventListener('click', () => saveApiKey().catch((error) => log('API Key 保存失败', { error: error.message })));
  $('toggleApiKeyBtn').addEventListener('click', toggleApiKeyVisible);
  $('copyApiKeyBtn').addEventListener('click', () => copyApiKey().catch((error) => log('API Key 复制失败', { error: error.message })));
  $('apiKeyForm').addEventListener('submit', (event) => {
    event.preventDefault();
    saveApiKey().catch((error) => log('API Key 保存失败', { error: error.message }));
  });
  $('apiServerForm').addEventListener('submit', (event) => {
    event.preventDefault();
    saveServerAccessFromUi('api').catch((error) => log('访问设置保存失败', { error: error.message }));
  });
  const pythonEnvironmentForm = $('pythonEnvironmentForm');
  if (pythonEnvironmentForm) pythonEnvironmentForm.addEventListener('submit', savePythonEnvironmentFromUi);
  const settingsPythonMode = $('settingsPythonEnvironmentMode');
  if (settingsPythonMode) settingsPythonMode.addEventListener('change', () => syncPythonEnvironmentField('settings'));
  $('reloadWebServerBtn').addEventListener('click', () => {
    saveServerAccessFromUi('api', { reload: true }).catch((error) => log('Web 重载失败', { error: error.message }));
  });
  $('webAuthForm').addEventListener('submit', loginWebAuth);
  const webAuthLoginResetBtn = $('webAuthLoginResetBtn');
  if (webAuthLoginResetBtn) webAuthLoginResetBtn.addEventListener('click', () => {
    resetWebAuthPasswordFromUi().catch((error) => log('Web 密码重置失败', { error: error.message }));
  });
  const resetWebAuthPasswordBtn = $('resetWebAuthPasswordBtn');
  if (resetWebAuthPasswordBtn) resetWebAuthPasswordBtn.addEventListener('click', () => {
    resetWebAuthPasswordFromUi().catch((error) => log('Web 密码重置失败', { error: error.message }));
  });
  const logoutBtn = $('webAuthLogoutBtn');
  if (logoutBtn) logoutBtn.addEventListener('click', () => logoutWebAuth());
  $('setupForm').addEventListener('submit', submitSetupForm);
  const setupEnableWebAuth = $('setupEnableWebAuth');
  if (setupEnableWebAuth) {
    setupEnableWebAuth.addEventListener('change', () => {
      const fields = $('setupAdminFields');
      if (fields) fields.classList.toggle('hidden', !setupEnableWebAuth.checked);
    });
  }
  const setupMode = $('setupMode');
  if (setupMode) {
    setupMode.addEventListener('change', () => syncAdvancedQmtDirField('setupQmtTradeDir', setupMode.value));
  }
  const setupPythonMode = $('setupPythonEnvironmentMode');
  if (setupPythonMode) setupPythonMode.addEventListener('change', () => syncPythonEnvironmentField('setup'));
  ['setupQmtDir', 'setupQmtTradeDir'].forEach((id) => {
    const input = $(id);
    if (input) input.addEventListener('blur', () => normalizeQmtDirInput(input));
  });
  $('reinitializeSetupBtn').addEventListener('click', reinitializeSetup);
  $('logCleanupForm').addEventListener('submit', (event) => {
    event.preventDefault();
    saveLogCleanupFromUi().catch((error) => log('日志清理设置保存失败', { error: error.message }));
  });
  const logDate = $('logFilesDate');
  const today = new Date();
  logDate.value = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
  let logRequest = 0;
  $('logFilesForm').addEventListener('submit', async (event) => {
    event.preventDefault();
    const request = ++logRequest;
    $('logFileContent').textContent = '';
    $('logFileSelect').replaceChildren(new Option('请选择日志文件', ''));
    $('logFileStatus').textContent = '正在查询…';
    try {
      const data = await api(`/api/log-files?date=${encodeURIComponent(logDate.value)}`);
      if (request !== logRequest) return;
      (data.files || []).forEach(row => $('logFileSelect').add(new Option(`${row.name} (${Math.ceil(row.size / 1024)} KB)`, row.name)));
      $('logFileStatus').textContent = `找到 ${(data.files || []).length} 个文件（最多列出 1000 个）`;
    } catch (error) {
      if (request === logRequest) $('logFileStatus').textContent = error.message;
    }
  });
  $('readLogFileBtn').addEventListener('click', async () => {
    const name = $('logFileSelect').value;
    if (!name) return;
    const request = ++logRequest;
    $('logFileStatus').textContent = '正在读取…';
    try {
      const data = await api(`/api/log-file?name=${encodeURIComponent(name)}`);
      if (request !== logRequest) return;
      $('logFileContent').textContent = data.text;
      $('logFileStatus').textContent = data.truncated ? '仅显示文件末尾 256 KB，较早内容未加载。' : '已显示完整文件。';
    } catch (error) {
      if (request === logRequest) $('logFileStatus').textContent = error.message;
    }
  });
  const qmtLogLanguageForm = $('qmtLogLanguageForm');
  if (qmtLogLanguageForm) {
    qmtLogLanguageForm.addEventListener('submit', (event) => {
      event.preventDefault();
      saveQmtLogLanguageFromUi().catch((error) => log('QMT 日志设置保存失败', { error: error.message }));
    });
  }
  $('runLogCleanupBtn').addEventListener('click', () => {
    runLogCleanupFromUi().catch((error) => log('日志清理执行失败', { error: error.message }));
  });
  $('refreshProjectUpdateStatusBtn').addEventListener('click', () => {
    refreshProjectUpdateStatus({ remote: true }).catch((error) => log('Web 项目更新状态刷新失败', { error: error.message }));
  });
  $('runProjectGithubUpdateBtn').addEventListener('click', () => {
    runProjectGithubUpdateFromUi({ source: 'settings' }).catch((error) => {
      renderProjectUpdateResult({ error: error.message });
      log('Web 项目官网优先更新失败', { error: error.message });
    });
  });
  $('uploadProjectZipUpdateBtn').addEventListener('click', () => {
    uploadProjectZipUpdateFromUi().catch((error) => {
      renderProjectUpdateResult({ error: error.message });
      log('Web 项目 zip 更新失败', { error: error.message });
    });
  });
  $('rollbackProjectUpdateBtn').addEventListener('click', () => {
    rollbackProjectUpdateFromUi().catch((error) => {
      renderProjectUpdateResult({ error: error.message });
      log('Web 项目回滚失败', { error: error.message });
    });
  });
  const qmtUpdateProgressCloseBtn = $('qmtUpdateProgressCloseBtn');
  if (qmtUpdateProgressCloseBtn) qmtUpdateProgressCloseBtn.addEventListener('click', closeQmtUpdateProgress);
  const qmtUpdateProgressCloseBottomBtn = $('qmtUpdateProgressCloseBottomBtn');
  if (qmtUpdateProgressCloseBottomBtn) qmtUpdateProgressCloseBottomBtn.addEventListener('click', closeQmtUpdateProgress);
  $('useCurrentOriginBtn').addEventListener('click', () => {
    $('apiBaseUrlInput').value = window.location.origin;
    updateApiRequestPreview();
  });
  $('useLanOriginBtn').addEventListener('click', () => {
    const target = state.serverAccess && state.serverAccess.lan_url ? state.serverAccess.lan_url : window.location.origin;
    const normalized = normalizeApiBaseUrl(target);
    $('apiBaseUrlInput').value = normalized;
    updateApiRequestPreview();
  });
  $('apiBaseUrlInput').addEventListener('input', updateApiRequestPreview);
  $('allowApiRemoteAccess').addEventListener('change', () => {
    const overviewToggle = $('allowRemoteAccess');
    if (overviewToggle) overviewToggle.checked = $('allowApiRemoteAccess').checked;
  });
  const overviewRemoteToggle = $('allowRemoteAccess');
  if (overviewRemoteToggle) {
    overviewRemoteToggle.addEventListener('change', () => {
      const apiToggle = $('allowApiRemoteAccess');
      if (apiToggle) apiToggle.checked = overviewRemoteToggle.checked;
    });
  }
  $('ordersBtn').addEventListener('click', () => refreshAccount('orders', { force: true, subscribe: false }).catch((error) => logRequestError('委托刷新失败', error)));
  const realtimeOrdersToggle = $('autoRefresh');
  if (realtimeOrdersToggle) {
    realtimeOrdersToggle.addEventListener('change', () => {
      if (realtimeOrdersToggle.checked) connectOrderCallbackSocket({ force: true });
      else closeOrderCallbackSocket();
    });
  }
  const callbackRefreshBtn = $('callbackRefreshBtn');
  wireCallbackFilters();
  if (callbackRefreshBtn) {
    callbackRefreshBtn.addEventListener('click', () => refreshCallbacks().catch((error) => log('回调刷新失败', { error: error.message })));
  }
  const callbackReconnectBtn = $('callbackReconnectBtn');
  if (callbackReconnectBtn) {
    callbackReconnectBtn.addEventListener('click', () => restartOrderCallbackSocket());
  }
  const callbackClearBtn = $('callbackClearBtn');
  if (callbackClearBtn) {
    callbackClearBtn.addEventListener('click', () => {
      state.callbackEvents = [];
      state.callbackLastEventAt = '';
      state.callbackLastEventName = '';
      renderCallbacks();
    });
  }
  $('clearLogBtn').addEventListener('click', () => {
    const removed = window.CfquantActivityLog?.clearVisible() || [];
    for (const key of accountRefreshStates.keys()) {
      const [identity] = JSON.parse(key);
      if (removed.some(row => row.category === 'account' && row.account.key === identity[0]
        && row.account.type === identity[1] && row.account.bridge === identity[2] && row.account.channel === identity[3])) {
        accountRefreshStates.delete(key);
      }
    }
  });
  $('bridgeSelect').addEventListener('change', handleBridgeChange);
  $('accountInput').addEventListener('change', handleAccountChange);
  $('queryChannel').addEventListener('change', selectedChannel);
  $('tradeChannel').addEventListener('change', selectedTradeChannel);
  state.webAuthToken = savedWebAuthToken();
  await loadConfig();
  loadApiOpenGroups();
  renderApiDocs();
  if (await ensureWebAuth()) {
    await continueAfterConfig();
  }
}

boot().catch((error) => log('启动失败', { error: error.message }));
