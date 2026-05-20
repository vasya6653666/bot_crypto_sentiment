/** DTO домена control. */

export type ServiceState = "active" | "inactive" | "activating" | "failed" | "unknown";

export interface ServiceStatus {
  state: ServiceState;
  isActive: boolean;
  mainPid: number | null;
  startedAt: string | null;
  uptimeSeconds: number | null;
  botVersion: string | null;
  gitBranch: string | null;
  gitCommit: string | null;
}

export interface HealthItem {
  name: string;
  ok: boolean;
  detail: string | null;
}

export interface HealthResponse {
  overallOk: boolean;
  items: HealthItem[];
}

export interface GitStatus {
  branch: string | null;
  commit: string | null;
  dirty: boolean;
  upstreamAhead: number;
  upstreamBehind: number;
}

export type ServiceAction = "start" | "stop" | "restart" | "git_pull" | "reload_config";
export type ServiceActionResult = "success" | "failure" | "partial";

export interface ServiceActionResponse {
  action: ServiceAction;
  result: ServiceActionResult;
  output: string | null;
  durationMs: number | null;
}

export interface ServiceActionLog {
  id: string;
  action: ServiceAction;
  initiatedByUserId: string | null;
  result: ServiceActionResult;
  output: string | null;
  durationMs: number | null;
  createdAt: string;
}
