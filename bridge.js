/* Browser bridge for the VibeStarter local preview.
 *
 * Provides a small in-browser implementation of the desktop runtime calls
 * used by the interface so the app can run in a regular browser without an
 * account, login code, local VM or remote backend. Preview data is kept in
 * localStorage; unknown commands receive neutral defaults. */
(function () {
  "use strict";
  let nextCb = 1;
  const callbacks = new Map();

  const settings = {
    locale: "fr",
    language: "fr",
    theme: "dark",
    theme_resolved: "dark",
    onboarding_done: true,
    onboarding_step: "done",
    hardware_tier: "good",
    app_language: "fr",
  };

  // ---- persisted preview preferences (localStorage) ---------------------------
  const STORE_KEY = "vibestarter:preview-store";
  let storeData = {};
  try { storeData = JSON.parse(localStorage.getItem(STORE_KEY) || "{}") || {}; } catch (_) { storeData = {}; }
  const DEFAULTS = {
    onboardingCompleted: true,
    language: "fr",
    languageSource: "detected",
    themePreference: "dark",
    dictationChoice: "skip",
    autoUpdateEnabled: false,
    tcgNoticeDismissed: true,
    apiPlusBannerDismissed: true,
    desktopNotifications: false,
    confirmAgentClose: false,
    bypassAssetPreview: false,
    dictationEnabled: false,
    assetMode: "hybrid",
    notificationMode: "in-app",
  };
  for (const k of Object.keys(DEFAULTS)) {
    if (storeData[k] === undefined) storeData[k] = DEFAULTS[k];
  }
  const WEEK = 7 * 24 * 3600 * 1000;
  if (typeof storeData.robloxLinkPromptSnoozedUntil !== "number" || storeData.robloxLinkPromptSnoozedUntil < Date.now()) {
    storeData.robloxLinkPromptSnoozedUntil = Date.now() + WEEK;
  }
  if (typeof storeData.robloxRefreshPromptSnoozedUntil !== "number" || storeData.robloxRefreshPromptSnoozedUntil < Date.now()) {
    storeData.robloxRefreshPromptSnoozedUntil = Date.now() + WEEK;
  }
  if (storeData.robloxKeyRelayNoticeSeen === undefined) storeData.robloxKeyRelayNoticeSeen = true;
  function persistStore() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(storeData)); } catch (_) {}
  }
  let nextRid = 1;

  // ---- persisted demo projects (localStorage) --------------------------------
  // Local-preview project store. Projects are kept in their own localStorage
  // key so the UI's project list, open-workspace flow and reload all see the
  // same demo data without any backend, VM or cloud sync.
  const PROJECTS_KEY = "vibestarter:preview-projects";
  let projectsData = [];
  try { projectsData = JSON.parse(localStorage.getItem(PROJECTS_KEY) || "[]") || []; } catch (_) { projectsData = []; }
  if (!Array.isArray(projectsData)) projectsData = [];
  function persistProjects() {
    try { localStorage.setItem(PROJECTS_KEY, JSON.stringify(projectsData)); } catch (_) {}
  }
  function slugify(s) {
    return String(s || "")
      .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
      .trim().toLowerCase().replace(/\s+/g, "-")
      .replace(/[^a-z0-9_-]/g, "").replace(/-{2,}/g, "-")
      .replace(/^-+|-+$/g, "");
  }
  // A plausible-looking local folder path for display purposes only.
  function demoProjectPath(slug) {
    return "C:\\Users\\Demo\\VibeStarter\\projects\\" + slug;
  }
  // Shape of a project object as read by the interface. Kept intentionally
  // complete (cloud/studio fields nulled) so list rows and the workspace
  // header render without reaching for missing properties.
  function makeProject(name, displayName, assetMode) {
    const slug = slugify(name) || ("projet-" + Date.now());
    const now = new Date().toISOString();
    return {
      path: demoProjectPath(slug),
      name: slug,
      display_name: (displayName && String(displayName).trim()) || name || slug,
      studio_name: null,
      ownership: "mine",
      is_owner: true,
      created_at: now,
      modified: now,
      updated_at: now,
      universe_id: null,
      place_id: null,
      cloud_project_id: null,
      asset_mode: assetMode || "hybrid",
      icon: null,
      color: null,
      tags: [],
      thumbnails: [],
      size: 0,
      size_bytes: 0,
    };
  }
  function findProject(path) {
    return projectsData.find((p) => p && p.path === path) || null;
  }
  // Neutral but well-formed cloud-sync result. The interface reads several
  // array fields off this object (removed_by_merge, kept_local, ...); returning
  // null makes it throw, so the preview always returns an empty-but-valid shape.
  function emptyCloudSync() {
    return {
      removed_by_merge: [], kept_local: [], contribs_skipped: [],
      admin_lines_rewritten: [], name_restored: null, history_rebuilt: null,
    };
  }

  // ---- event bridge bookkeeping ----------------------------------------------
  window.__TAURI_EVENT_PLUGIN_INTERNALS__ = {
    unregisterListener(_event, _id) {},
  };


  // ---- real local tools (served by serve.py) ------------------------------------
  // bridge.js runs in the browser and cannot start processes: these calls go to
  // serve.py, which runs the real binaries (vibestarter-engine, v3d) and returns
  // their output. Nothing here is simulated: if a tool is missing or fails, the
  // promise rejects with the tool's real error. Nothing is called at startup.
  async function localTool(method, route, body) {
    const opts = { method, headers: {} };
    if (method === "POST") {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body || {});
    }
    const res = await fetch(route, opts);
    let data = null;
    try { data = await res.json(); } catch (_) { data = null; }
    if (!res.ok) {
      const err = new Error((data && data.error) || ("HTTP " + res.status + " on " + route));
      err.status = res.status;
      err.details = data;
      throw err;
    }
    return data;
  }
  const localTools = {
    status: () => localTool("GET", "/api/tools"),
    engineVersion: () => localTool("GET", "/api/engine/version"),
    uploadPlace: (name, contentBase64) => localTool("POST", "/api/places", { name, content_base64: contentBase64 }),
    engineRun: (o) => localTool("POST", "/api/engine/run", o),
    engineUi: (o) => localTool("POST", "/api/engine/ui", o),
    v3dVersion: () => localTool("GET", "/api/v3d/version"),
    v3dNew: (o) => localTool("POST", "/api/v3d/new", o),
    v3dRun: (o) => localTool("POST", "/api/v3d/run", o),
    v3dLook: (o) => localTool("POST", "/api/v3d/look", o),
    v3dPublish: (o) => localTool("POST", "/api/v3d/publish", o),
  };
  window.__VIBESTARTER_LOCAL_TOOLS__ = localTools;

  // ---- preview command handlers ----------------------------------------------
  const handlers = {
    // real local tools, reachable through invoke() as "local_tools|<action>"
    // (the app's own build never calls the engine; these are for local use)
    "local_tools|status": () => localTools.status(),
    "local_tools|engine_version": () => localTools.engineVersion(),
    "local_tools|upload_place": (a) => localTools.uploadPlace(a.name, a.contentBase64),
    "local_tools|engine_run": (a) => localTools.engineRun(a),
    "local_tools|engine_ui": (a) => localTools.engineUi(a),
    "local_tools|v3d_version": () => localTools.v3dVersion(),
    "local_tools|v3d_new": (a) => localTools.v3dNew(a),
    "local_tools|v3d_run": (a) => localTools.v3dRun(a),
    "local_tools|v3d_look": (a) => localTools.v3dLook(a),
    "local_tools|v3d_publish": (a) => localTools.v3dPublish(a),
    // app / window / settings
    get_user_settings: () => ({ ...settings }),
    patch_user_settings: (a) => {
      const patch = (a && a.patch) || a || {};
      for (const k of ["language", "locale", "theme"]) {
        if (patch[k] != null) settings[k] = patch[k];
      }
      return { ...settings };
    },
    set_app_language: (a) => { settings.language = settings.locale = (a && a.language) || "fr"; return true; },
    set_account_locale: (a) => { settings.locale = (a && (a.locale || a.language)) || "fr"; return true; },
    get_app_language: () => "fr",
    app_language: () => "fr",
    get_app_version: () => ({ version: "4.7.3", build: 72 }),
    app_version: () => ({ version: "4.7.3", build: 72 }),
    check_server_key: () => "valid",
    check_app_policy: () => ({ ok: true, min_version: null, update_required: false }),
    app_update_status: () => ({ status: "up_to_date", available: false, version: "4.7.3", current: "4.7.3", downloading: false, ready: false }),
    report_app_version: () => null,
    report_app_usage_session: () => null,
    // The settings "Application" panel and the patch-notes dialog expect a
    // list of versions (each with `fixes` and `highlights` arrays). Empty so
    // the preview starts straight on Projects without a "what's new" dialog.
    release_notes: () => [],
    install_location: () => ({ kind: "ok", path: "local", readOnly: false }),
    current_account_id: () => 1,
    legacy_data_owner_account_id: () => 1,
    account_locale: () => "fr",
    set_account_locale: () => true,
    account_features: () => ({
      community: false,
      analytics: false,
      studio_seat: false,
      studios: [],
      project_environments: true,
      preparation_publish: false,
    }),
    get_notify_port: () => 63117,
    session_clock_skew: () => null,
    check_connectivity: () => true,
    thumbnail_stats: () => ({ ready: 0 }),
    // local preview account
    auth_me: () => ({ id: 1, email: "demo@local.invalid", name: "Compte démo", locale: "fr" }),
    auth_status: () => ({ authenticated: true, local: true }),
    logout: () => true,
    request_magic_link: () => { throw new Error("PREVIEW_NO_LOGIN"); },
    // hardware
    hardware_check: () => ({ ok: true, ready: true, status: "pass", whpx: true, virtualization: true, tier: "good", checks: [], issues: [] }),
    whpx_repair_status: () => ({ status: "pass", needed: false, state: "ready" }),
    // local runtime / projects
    vm_get_state: () => ({ state: "ready", ssh_port: 0, rojo_port: 0, boot_time_ms: 1000, accel: { mode: "off", reason: null } }),
    vm_start: () => ({ state: "ready", ssh_port: 0, rojo_port: 0, boot_time_ms: 1000, accel: { mode: "off", reason: null } }),
    vm_retry: () => ({ state: "ready", ssh_port: 0, rojo_port: 0, boot_time_ms: 1000, accel: { mode: "off", reason: null } }),
    studio_plugin_status: () => ({
      consented: true, managed: false, installed: true, upToDate: true,
      installError: null, toolsReady: true, toolsMessage: null, path: "local",
    }),
    accept_studio_plugin: () => ({
      consented: true, managed: false, installed: true, upToDate: true,
      installError: null, toolsReady: true, toolsMessage: null, path: "local",
    }),
    repair_studio_plugin: () => ({
      consented: true, managed: false, installed: true, upToDate: true,
      installError: null, toolsReady: true, toolsMessage: null, path: "local",
    }),
    get_roblox_status: () => ({ linked: false, connected: false, status: "disconnected" }),
    studio_channel_status: () => ({ phase: "disconnected", studioCount: 0, windows: [] }),
    get_studio_connected: () => false,
    list_projects: () => projectsData.slice(),
    projects: () => projectsData.slice(),
    // local preview: create / rename / delete persisted demo projects
    create_project: (a) => {
      const name = (a && a.name) || "projet";
      const proj = makeProject(name, a && a.displayName, a && a.assetMode);
      // Avoid duplicate paths if the same name is created twice.
      if (findProject(proj.path)) proj.path = proj.path + "-" + Date.now();
      projectsData.push(proj);
      persistProjects();
      return proj.path; // the UI looks the project up by this path afterwards
    },
    rename_project: (a) => {
      const p = findProject(a && a.projectPath);
      if (p) { p.display_name = (a && (a.displayName || a.name)) || p.display_name; p.modified = new Date().toISOString(); persistProjects(); }
      return p ? { ...p } : null;
    },
    delete_project: (a) => {
      const path = a && a.projectPath;
      const before = projectsData.length;
      projectsData = projectsData.filter((p) => p && p.path !== path);
      if (projectsData.length !== before) persistProjects();
      return true;
    },
    project_compatibility: () => ({ compatible: true, issues: [] }),
    // cloud sync neutralised with a well-formed (empty) result, not null
    cloud_sync: () => emptyCloudSync(),
    cloud_host_project: () => emptyCloudSync(),
    runCloudSync: () => emptyCloudSync(),
    // lists
    library_list: () => ({ entries: [], forgottenBankIds: [] }),
    cloud_list_projects: () => [],
    cloud_linked_projects: () => [],
    cloud_list_invites: () => [],
    cloud_list_transfers: () => [],
    cloud_list_notifications: () => [],
    cloud_my_stats: (a) => {
      // Usage/consumption stats for the account screen. The page destructures
      // { usage_time, assets, storage, projects } and reads nested arrays and
      // byte counts, so every branch must be well-formed. Values are demo-only
      // (all zero), which reads honestly as "nothing used yet" in the preview.
      const days = (a && a.days) || 30;
      const daily = [];
      for (let i = days - 1; i >= 0; i--) {
        const d = new Date(Date.now() - i * 86400000);
        daily.push({ date: d.toISOString().slice(0, 10), total_seconds: 0 });
      }
      return {
        daily_activity: daily,
        usage_time: {
          total_seconds: 0, this_week_seconds: 0, last_7d_seconds: 0, session_count: 0,
          average_session_seconds: 0, active_days: 0, last_session_at: null,
        },
        assets: {
          by_type: [
            { asset_type: "icon", count: 0 }, { asset_type: "model", count: 0 },
            { asset_type: "music", count: 0 }, { asset_type: "sfx", count: 0 },
          ],
          recent: [],
          total_count: 0, created_this_week: 0, favorite_count: 0, roblox_upload_count: 0,
        },
        storage: {
          quota_bytes: 0, asset_bytes: 0, cloud_bytes: 0,
          quota_applies: false, bank_full: false,
        },
        projects: {
          owned_count: projectsData.length, collaborating_count: 0, with_universe_count: 0,
          pending_invites_count: 0, recent: [],
        },
      };
    },
    studio_mine: () => [],
    detect_cli_tools: () => [],
    bank_search_assets: () => ({ assets: [], total: 0, offset: 0, limit: 50 }),
    bank_get_type_counts: () => [],
    quota_get_all: () => [],
    get_roblox_key_fallback: () => false,
    check_roblox_presence: () => false,
    remote_create_ticket: () => "preview-ticket",
    remote_instance_profile: () => ({ id: "preview", name: "Aperçu local" }),
    resolve_studio_places: () => ({ resolutions: [], unresolved: 0 }),
    list_studio_places_for_project: () => ({ places: [], linkableWindows: [], universeId: 0, mayChangeGame: false }),
    game_hub_list: () => [],
    resolve_studio_place: () => ({ kind: "no-studio" }),
    // project assets: empty list, not null, so the UI shows "empty" not a read error
    assets_list: () => [],
    place_state_read: () => null,
    notes_list: () => [],
    dictation_devices: () => [],
    audit_mcp_configs: () => ({ anomalies: [], configs: [] }),
    mcp_connectors_list: () => ({ connectors: [], installed: [] }),
    project_folders_load: () => ({ folders: [] }),
    // storage
    // Storage panel: give enough detail that figures stop reading "inconnue".
    storage_location_info: () => ({
      id: "preview", kind: "local", label: "Disque local (démo)",
      path: "C:\\Users\\Demo\\VibeStarter", mode: "local", default: true,
    }),
    host_storage_usage: () => ({
      used: 0, total: 128 * 1024 * 1024 * 1024, free: 128 * 1024 * 1024 * 1024,
    }),
    // vm_user_volume_usage and library_storage_info: left as default (null)
    // because the storage UI reads very specific nested shapes (largestProjects,
    // totalBytes, ...). A wrong shape here crashes the panel outright.
    ai_credits_offers: () => [],
    get_roblox_profile: () => null,
    // misc UI helpers
    frontend_log: () => true,
    renderer_heartbeat: () => ({ ok: true }),
    renderer_diagnostic_event: () => null,
    set_sleep_inhibited: () => true,
    set_discord_rich_presence: () => null,
    load_presets: () => "[]",
  };

  // ---- offline WebSocket: never open a real network socket --------------------
  const NativeWebSocket = window.WebSocket;
  function OfflineWebSocket(url, protocols) {
    if (String(url).includes("/ws/remote/instance")) {
      const ws = {
        url: String(url),
        readyState: 0,
        onopen: null, onmessage: null, onerror: null, onclose: null,
        send() {},
        close() {
          if (ws.readyState === 3) return;
          ws.readyState = 3;
          const ev = { type: "close", code: 1006, reason: "offline-preview", wasClean: false };
          if (typeof ws.onclose === "function") ws.onclose(ev);
        },
      };
      setTimeout(() => {
        if (ws.readyState !== 0) return;
        ws.readyState = 3;
        const ev = { type: "error" };
        if (typeof ws.onerror === "function") ws.onerror(ev);
        if (typeof ws.onclose === "function") ws.onclose({ type: "close", code: 1006, reason: "offline-preview", wasClean: false });
      }, 0);
      return ws;
    }
    return protocols === undefined ? new NativeWebSocket(url) : new NativeWebSocket(url, protocols);
  }
  OfflineWebSocket.CONNECTING = 0;
  OfflineWebSocket.OPEN = 1;
  OfflineWebSocket.CLOSING = 2;
  OfflineWebSocket.CLOSED = 3;
  OfflineWebSocket.prototype = NativeWebSocket.prototype;
  window.WebSocket = OfflineWebSocket;

  function defaultFor(cmd) {
    // Neutral fallback for commands not yet implemented in the preview.
    const c = String(cmd || "");
    // List-style commands almost always return an array; returning null here
    // makes components that .map() over the result crash. Default them to [].
    if (/(^|_)list(_|$)/.test(c) || /_list$/.test(c) || /(^|_)(entries|items|history)$/.test(c)) return [];
    if (/(^|_)(get|list|read|status|state|info|snapshot|check|poll|fetch|load)(_|$)/.test(c) || /^plugin:.*\|(get|is|list)/.test(c)) return null;
    if (/(^|_)(set|patch|write|update|put|save|close|cancel|stop|clear|delete|remove|reveal|open|start|toggle|ack|dismiss|mark|report|heartbeat|log)(_|$)/.test(c)) return true;
    return null;
  }

  async function invoke(cmd, args) {
    const name = String(cmd);
    if (name === "plugin:store|load") return nextRid++;
    if (name === "plugin:store|get") {
      const key = args && args.key;
      const has = Object.prototype.hasOwnProperty.call(storeData, key);
      return [has ? storeData[key] : null, has];
    }
    if (name === "plugin:store|set") {
      if (args && args.key != null) { storeData[args.key] = args.value; persistStore(); }
      return null;
    }
    if (name === "plugin:store|save" || name === "plugin:store|reload" || name === "plugin:store|reset") {
      persistStore();
      return null;
    }
    if (name === "plugin:store|has") return Object.prototype.hasOwnProperty.call(storeData, args && args.key);
    if (name === "plugin:store|delete") { delete storeData[args && args.key]; persistStore(); return true; }
    if (name === "plugin:store|keys") return Object.keys(storeData);
    if (name === "plugin:store|values") return Object.values(storeData);
    if (name === "plugin:store|entries") return Object.entries(storeData).map(([k, v]) => ({ key: k, value: v }));
    if (name === "plugin:store|length") return Object.keys(storeData).length;
    if (name === "plugin:store|get_store" || name === "plugin:store|create") return nextRid++;
    if (name.startsWith("plugin:") && !handlers[name]) {
      let res = null;
      if (name === "plugin:window|is_maximized") res = false;
      if (name === "plugin:window|is_fullscreen") res = false;
      if (name === "plugin:window|is_focused") res = true;
      if (name === "plugin:window|scale_factor") res = 1;
      if (name === "plugin:window|inner_position" || name === "plugin:window|outer_position") res = { x: 0, y: 0 };
      if (name === "plugin:window|inner_size" || name === "plugin:window|outer_size") res = { width: 1216, height: 809 };
      if (name === "plugin:event|listen") res = nextCb++;
      if (name === "plugin:event|unlisten" || name === "plugin:event|emit" || name === "plugin:event|emit_to") res = null;
      if (name === "plugin:app|version") res = "4.7.3";
      if (name === "plugin:os|platform") res = "windows";
      return res;
    }
    if (Object.prototype.hasOwnProperty.call(handlers, name)) {
      return await handlers[name](args || {});
    }
    return defaultFor(name);
  }

  window.__TAURI_INTERNALS__ = {
    invoke,
    transformCallback(cb, once) {
      const id = nextCb++;
      callbacks.set(id, { cb, once: !!once });
      return id;
    },
    unregisterCallback(id) { callbacks.delete(id); },
    convertFileSrc(path) { return String(path || ""); },
    metadata: {
      currentWindow: { label: "main" },
      currentWebview: { label: "main", windowLabel: "main" },
    },
  };
  window.isTauri = true;
  window.__TAURI__ = window.__TAURI__ || {};
})();
