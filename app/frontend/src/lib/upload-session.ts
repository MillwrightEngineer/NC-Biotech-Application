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

export type UploadResultSession = {
  uploaded_files: Array<{
    filename: string;
    source?: string;
    size: number;
    validation_summary?: {
      total_rows: number;
      valid_rows: number;
      invalid_rows: number;
      failed_columns_counts?: Record<string, number>;
    };
  }>;
  unified_dataset: UnifiedDatasetInfo | null;
  summary_outputs?: {
    executive?: {
      download_url?: string;
      txt_filename?: string;
      txt_download_url?: string;
      summary?: {
        generated_at?: string;
        import_batch_id?: string;
        merged_record_count?: number;
        conflict_count?: number;
        records_with_conflicts?: number;
        source_record_counts?: Record<string, number>;
        source_mix?: Array<{ source: string; count: number }>;
        top_stages?: Array<{ highest_phase: string; count: number }>;
        top_indications?: Array<{ indication: string; count: number }>;
        top_companies?: Array<{ developer: string; count: number }>;
      };
    };
    analyst?: {
      download_url?: string;
      txt_filename?: string;
      txt_download_url?: string;
      summary?: {
        generated_at?: string;
        import_batch_id?: string;
        batch_summary?: {
          source_record_counts?: Record<string, number>;
          input_record_count?: number;
          merged_record_count?: number;
          records_collapsed_during_merge?: number;
        };
        counts?: {
          by_stage?: Array<{ highest_phase: string; count: number }>;
          by_indication?: Array<{ indication: string; count: number }>;
          by_company?: Array<{ developer: string; count: number }>;
          by_source?: Array<{ source: string; count: number }>;
        };
        conflicts?: {
          total_conflicts?: number;
          records_with_conflicts?: number;
          by_field?: Array<{ field_name: string; count: number }>;
          by_type?: Array<{ conflict_type: string; count: number }>;
          by_severity?: Array<{ severity: string; count: number }>;
        };
      };
    };
    tables?: Record<string, { path?: string; filename?: string; download_url?: string }>;
  };
};

const STORAGE_KEY = "unified-dataset-session";
const RESULT_STORAGE_KEY = "upload-result-session";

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

export function persistUploadResult(result: UploadResultSession) {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(RESULT_STORAGE_KEY, JSON.stringify(result));
  } catch {
    // Storage may be full; ignore
  }
}

export function readUploadResult(): UploadResultSession | null {
  if (typeof window === "undefined") return null;

  const rawValue = window.localStorage.getItem(RESULT_STORAGE_KEY);
  if (!rawValue) return null;

  try {
    return JSON.parse(rawValue) as UploadResultSession;
  } catch {
    window.localStorage.removeItem(RESULT_STORAGE_KEY);
    return null;
  }
}
