import axios from "axios";

const API_BASE_STORAGE_KEY = "dcap_api_base";

function getApiBaseCandidates() {
  const fromEnv = import.meta.env.VITE_API_BASE;
  const fromStorage = localStorage.getItem(API_BASE_STORAGE_KEY);
  const defaults = import.meta.env.DEV
    ? ["/api/v1", "http://127.0.0.1:8001/api/v1", "http://127.0.0.1:8000/api/v1"]
    : ["http://127.0.0.1:8000/api/v1", "http://127.0.0.1:8001/api/v1"];

  const all = [fromStorage, fromEnv, ...defaults].filter(Boolean).map((item) => item.trim());
  return [...new Set(all)];
}

function saveApiBase(baseURL) {
  if (!baseURL) return;
  localStorage.setItem(API_BASE_STORAGE_KEY, baseURL);
}

function shouldTryNextBase(error) {
  if (!error?.response) {
    return true;
  }
  const status = error.response.status;
  return status === 404 || status >= 500;
}

function errorMessage(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (error?.message) {
    return error.message;
  }
  return "请求失败";
}

async function requestWithFallback(method, url, payload) {
  const candidates = getApiBaseCandidates();
  let lastError = null;

  for (const baseURL of candidates) {
    try {
      const { data } = await axios({
        method,
        url,
        baseURL,
        timeout: 30000,
        data: payload,
      });
      saveApiBase(baseURL);
      return data;
    } catch (error) {
      lastError = error;
      if (!shouldTryNextBase(error)) {
        break;
      }
    }
  }

  throw new Error(errorMessage(lastError));
}

export async function apiGet(url) {
  return requestWithFallback("get", url, undefined);
}

export async function apiPost(url, payload) {
  return requestWithFallback("post", url, payload);
}

export async function apiDelete(url) {
  return requestWithFallback("delete", url, undefined);
}

export function getPreferredApiBase() {
  const candidates = getApiBaseCandidates();
  return candidates[0] || "";
}

export function setPreferredApiBase(baseURL) {
  saveApiBase(baseURL);
}

export const workflowApi = {
  validate: (payload) => apiPost("/workflow/validate", payload),
  dryRun: (payload) => apiPost("/workflow/dry-run", payload),
  execute: (payload) => apiPost("/workflow/execute", payload),
  listRuns: () => apiGet("/workflow/runs"),
  getRun: (runId) => apiGet(`/workflow/runs/${runId}`),
  getLogs: (runId, nodeId) =>
    apiGet(nodeId ? `/workflow/runs/${runId}/logs?node_id=${encodeURIComponent(nodeId)}` : `/workflow/runs/${runId}/logs`),
  cancel: (runId) => apiPost(`/workflow/runs/${runId}/cancel`, {}),
};

export const collectionApi = {
  parseCurl: (curl_command) => apiPost("/collection/parse-curl", { curl_command }),
  getAntiBot: () => apiGet("/collection/anti-bot/config"),
  saveAntiBot: (payload) => apiPost("/collection/anti-bot/config", payload),
  newIds: () => apiPost("/collection/ids/new", {}),
  getConfigTree: () => apiGet(`/collection/config/tree?_ts=${Date.now()}`),
  createConfigFolder: (parent_path, folder_name) => apiPost("/collection/config/folder", { parent_path, folder_name }),
  renameConfigFolder: (folder_path, new_name) => apiPost("/collection/config/folder/rename", { folder_path, new_name }),
  deleteConfigFolder: (folder_path) => apiPost("/collection/config/folder/delete", { folder_path }),
  saveConfig: (folder_path, collection_id, config) => apiPost("/collection/config/save", { folder_path, collection_id, config }),
  loadConfig: (path) => apiGet(`/collection/config/load?path=${encodeURIComponent(path)}`),
  deleteConfig: (config_path) => apiPost("/collection/config/delete", { config_path }),
};

export const storageApi = {
  validateModel: (model) => apiPost("/storage/model/validate", model),
  saveModel: (model) => apiPost("/storage/model/save", model),
  listVersions: (modelId) => apiGet(`/storage/model/${modelId}/versions`),
  getVersion: (modelId, version) => apiGet(`/storage/model/${modelId}/versions/${version}`),
  previewMigration: (old_model, new_model) => apiPost("/storage/migration/preview", { old_model, new_model }),
  applyMigration: (database_url, statements) => apiPost("/storage/migration/apply", { database_url, statements }),
  precheck: (csv_path, config) => apiPost("/storage/precheck", { csv_path, config }),
  newIds: () => apiPost("/storage/ids/new", {}),
  getConfigTree: () => apiGet(`/storage/config/tree?_ts=${Date.now()}`),
  createConfigFolder: (parent_path, folder_name) => apiPost("/storage/config/folder", { parent_path, folder_name }),
  renameConfigFolder: (folder_path, new_name) => apiPost("/storage/config/folder/rename", { folder_path, new_name }),
  deleteConfigFolder: (folder_path) => apiPost("/storage/config/folder/delete", { folder_path }),
  saveConfig: (folder_path, ingestion_id, config) => apiPost("/storage/config/save", { folder_path, ingestion_id, config }),
  loadConfig: (path) => apiGet(`/storage/config/load?path=${encodeURIComponent(path)}`),
  deleteConfig: (config_path) => apiPost("/storage/config/delete", { config_path }),
  resolveCollectionCsv: (collection_id) => apiGet(`/storage/collection-config/csv?collection_id=${encodeURIComponent(collection_id)}`),
  previewCsv: (csv_path, limit = 20) => apiPost("/storage/csv/preview", { csv_path, limit }),
  selectDatabaseDir: () => apiPost("/storage/database/select-dir", {}),
  selectDatabaseFile: () => apiPost("/storage/database/select-file", {}),
  createDatabase: (directory_path, database_name) => apiPost("/storage/database/create", { directory_path, database_name }),
  getDatabaseDocTree: () => apiGet("/storage/database-doc/tree"),
  listDatabaseDocs: () => apiGet("/storage/database-doc/databases"),
  saveDatabaseDocModel: (database_name, model_id, config) =>
    apiPost("/storage/database-doc/model/save", { database_name, model_id, config }),
  loadDatabaseDocModel: (database_name, model_id) =>
    apiGet(
      `/storage/database-doc/model/load?database_name=${encodeURIComponent(database_name)}&model_id=${encodeURIComponent(model_id)}`
    ),
  deleteDatabaseDocNode: (kind, database_name, model_id = null) =>
    apiPost("/storage/database-doc/node/delete", { kind, database_name, model_id }),
};

export const analysisApi = {
  query: (payload) => apiPost("/analysis/sql/query", payload),
  exportByQuery: (payload) => apiPost("/analysis/sql/export-by-query", payload),
  executePython: (payload) => apiPost("/analysis/python/execute", payload),
};

export const lineageApi = {
  listRuns: () => apiGet("/lineage/runs"),
  runGraph: (runId) => apiGet(`/lineage/runs/${runId}/graph`),
  datasetGraph: (datasetId) => apiGet(`/lineage/datasets/${encodeURIComponent(datasetId)}/graph`),
  tableGraph: (tableName) => apiGet(`/lineage/tables/${encodeURIComponent(tableName)}/graph`),
};

export const systemApi = {
  health: () => apiGet("/health"),
  workspaceRoot: () => apiGet("/workspace-root"),
};

export const fileApi = {
  deleteFile: async (path) => {
    const candidates = [
      "/api",
      ...getApiBaseCandidates(),
      ...getApiBaseCandidates().map((base) => base.replace(/\/api\/v1\/?$/i, "/api")),
    ];
    const uniqueCandidates = [...new Set(candidates.filter(Boolean))];

    let lastError = null;
    for (const baseURL of uniqueCandidates) {
      try {
        const { data } = await axios({
          method: "delete",
          url: "/files",
          baseURL,
          params: { path },
          timeout: 30000,
        });
        return data;
      } catch (error) {
        lastError = error;
      }
    }

    throw new Error(errorMessage(lastError));
  },
  openDirectory: async (path) => {
    const candidates = [
      "/api",
      ...getApiBaseCandidates(),
      ...getApiBaseCandidates().map((base) => base.replace(/\/api\/v1\/?$/i, "/api")),
    ];
    const uniqueCandidates = [...new Set(candidates.filter(Boolean))];

    let lastError = null;
    for (const baseURL of uniqueCandidates) {
      try {
        const { data } = await axios({
          method: "post",
          url: "/files/open-dir",
          baseURL,
          params: { path },
          timeout: 30000,
        });
        return data;
      } catch (error) {
        lastError = error;
      }
    }

    throw new Error(errorMessage(lastError));
  },
};
