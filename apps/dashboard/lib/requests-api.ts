import { apiErrorMessage } from "@/lib/api-error";

export interface TeamRequest {
  id: string;
  learnerName: string | null;
  phone: string;
  email: string | null;
  conversationId: string | null;
  category: string;
  request: string;
  status: "open" | "resolved";
  resolvedBy: { id: string; name: string } | null;
  resolvedAt: string | null;
  createdAt: string;
  updatedAt: string;
}

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`/api/admin/requests${path}`, {
    method: path ? "POST" : "GET",
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, "Unable to load or update requests."));
  }
  return response.json() as Promise<T>;
}

export async function listTeamRequests(): Promise<TeamRequest[]> {
  const body = await request<{ requests: TeamRequest[] }>("");
  return body.requests;
}

export function resolveTeamRequest(id: string): Promise<TeamRequest> {
  return request<TeamRequest>(`/${encodeURIComponent(id)}/resolve`);
}

export function reopenTeamRequest(id: string): Promise<TeamRequest> {
  return request<TeamRequest>(`/${encodeURIComponent(id)}/reopen`);
}
