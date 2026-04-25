export type UnifiedDatasetInfo = {
  filename: string;
  path: string;
  download_url: string;
  xlsx_filename?: string;
  xlsx_download_url?: string;
  batch_manifest_url?: string;
  record_count: number;
  sources: string[];
  import_batch_id?: string;
  export_timestamp?: string;
};

const STORAGE_KEY = "unified-dataset-session";

export function persistUnifiedDatasetSession(dataset: UnifiedDatasetInfo) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(dataset));
}

export function readUnifiedDatasetSession(): UnifiedDatasetInfo | null {
  if (typeof window === "undefined") return null;

  const rawValue = window.localStorage.getItem(STORAGE_KEY);
  if (!rawValue) return null;

  try {
    return JSON.parse(rawValue) as UnifiedDatasetInfo;
  } catch {
    window.localStorage.removeItem(STORAGE_KEY);
    return null;
  }
}
