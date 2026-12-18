/** Activity wire contract. Server owner: kflow_api.schemas.activity. */
export interface ActivityEvent {
  id: string;
  type: string;
  category: string;
  severity: string;
  summary: string;
  actor: { type: string; id: string | null; name: string | null; email: string | null; role: string | null; hue: string | null };
  subject: { type: string | null; id: string | null; label: string | null };
  meta: Record<string, unknown>;
  count: number;
  firstAt: string;
  lastAt: string;
}

export interface ActivityListResponse {
  ok: boolean;
  events: ActivityEvent[];
  total: number;
  limit: number;
  offset: number;
}

export interface ActivityActor {
  type: string;
  id: string | null;
  name: string | null;
  email: string | null;
  role: string | null;
  hue: string | null;
}

export interface ActivityActorListResponse {
  ok: boolean;
  actors: ActivityActor[];
}
