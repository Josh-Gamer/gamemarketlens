import { apiRequest } from "./api";
import {
  isAutomaticReportHistoryDeleteData,
  isAutomaticReportHistoryListData,
  isAutomaticReportHistoryReadData,
  type AutomaticReportHistoryDeleteData,
  type AutomaticReportHistoryListData,
  type AutomaticReportHistoryReadData
} from "./automaticReportHistory";

export function listAutomaticReportHistory(signal?: AbortSignal) {
  return apiRequest<AutomaticReportHistoryListData>(
    "/api/research-reports/history",
    { signal },
    isAutomaticReportHistoryListData,
    true
  );
}

export function readAutomaticReportHistory(
  reportId: string,
  signal?: AbortSignal
) {
  return apiRequest<AutomaticReportHistoryReadData>(
    `/api/research-reports/history/${encodeURIComponent(reportId)}`,
    { signal },
    (value): value is AutomaticReportHistoryReadData =>
      isAutomaticReportHistoryReadData(value) && value.history.report_id === reportId,
    true
  );
}

export function deleteAutomaticReportHistory(
  reportId: string,
  signal?: AbortSignal
) {
  return apiRequest<AutomaticReportHistoryDeleteData>(
    `/api/research-reports/history/${encodeURIComponent(reportId)}`,
    { method: "DELETE", signal },
    (value): value is AutomaticReportHistoryDeleteData =>
      isAutomaticReportHistoryDeleteData(value) && value.report_id === reportId,
    true
  );
}
