export type ChatStatus = "AI" | "ESCALATED" | "ACTIVE" | "RESOLVED";
export type Sentiment = "neg" | "neu" | "pos";
export type Priority = "Urgent" | "High" | "Normal";
export type RefundStatus = "AI_TRIAGE" | "MANUAL_REVIEW" | "IN_PROCESS" | "COMPLETED";
export type DemandStatus = "detected" | "considering" | "building" | "live";
export type LogType = "email" | "whatsapp" | "broadcast" | "voice" | "escalation";

export type EscalationState = "waiting" | "picked" | "none";

export type Sig = [text: string, warn?: number];
export type Bubble = [role: "cu" | "ai" | "tm", text: string];
export type ChatLink = { k: "refund" | "demand"; id: string };

export interface Chat {
  id: string;
  name: string;
  phone: string;
  title: string;
  summary: string;
  tags: string[];
  intent: string;
  sent: Sentiment;
  priority: Priority;
  status: ChatStatus;
  conf: number;
  course: string;
  order: string;
  lang: string;
  ts: number;
  owner: string | null;
  lock: { at: number } | null;
  notified: { to: string; at: number } | null;
  sig: Sig[];
  links: ChatLink[];
  tr: Bubble[];
  resolvedBy?: string;
  tried?: string[];
}

export interface Member {
  id: string;
  name: string;
  email: string;
  role: string;
  skills: string[];
  status: "active" | "inactive";
  away: string;
  cap: number;
  rating: number;
  resp: string;
  done: number;
  hue: string;
}

export interface ChecklistItem {
  t: string;
  done: boolean;
}

export interface Refund {
  id: string;
  order: string;
  title: string;
  name: string;
  email: string;
  date: string;
  pay: string;
  cat: string;
  amt: number;
  prog: number;
  st: RefundStatus;
  conf: number;
  ts: number;
  lock: { by: string; at: number } | null;
  chat: string | null;
  sig: Sig[];
  chk: ChecklistItem[];
}

export interface DemandEntry {
  id: string;
  contactId: string | null;
  learnerName: string | null;
  phone: string | null;
  email: string | null;
  format: string | null;
  level: string | null;
  budgetMin: number | null;
  budgetMax: number | null;
  notes: string | null;
  askedTopic: string | null;
  source: string | null;
  conversationId: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface DemandDay {
  date: string;
  asks: number;
  waitlist: number;
}

export interface Demand {
  id: string;
  topic: string;
  normalizedKey: string;
  keywords: string[];
  category: string;
  format: string | null;
  level: string | null;
  budgetMin: number | null;
  budgetMax: number | null;
  suggestedPrice: number;
  currency: string;
  status: DemandStatus;
  asks: number;
  waitlistCount: number;
  potentialRevenue: number;
  trendPct: number;
  spark: number[];
  linkedCourseId: string | null;
  entries: DemandEntry[];
  createdAt: string;
  updatedAt: string;
  // Short aliases kept for compact widgets.
  cat: string;
  mode: string;
  wait: number;
  price: number;
  trend: number;
  course: string | null;
  quotes: string[];
  ai: string;
}

export interface CourseFile {
  id: string;
  name: string;
  kind: string;
  /** What the file is for — "Week 2 worksheet", "Refund policy". */
  description: string;
  size: string;
  chunks: number;
  status: "indexed" | "pending";
}

/** 0=Sunday … 6=Saturday (JS Date#getDay). */
export type Weekday = 0 | 1 | 2 | 3 | 4 | 5 | 6;

export interface CourseHoliday {
  date: string; // YYYY-MM-DD
  label: string;
}

export interface CourseSchedule {
  startDate: string; // YYYY-MM-DD
  endDate: string; // YYYY-MM-DD
  /** Weekdays the course runs. Days not listed are weekly off and render greyed. */
  days: Weekday[];
  startTime: string; // HH:mm, 24-hour local time
  durationMinutes: number;
  timezone: string;
  meetUrl: string;
  /** Explicit leave dates on top of the weekly off days. */
  holidays: CourseHoliday[];
}

export interface SyllabusModule {
  id: string;
  order: number;
  title: string;
  summary: string;
  topics: string[];
  sessions: number;
  status: "published" | "draft";
}

export type AttendanceMark = "present" | "absent" | "excused";
export type LearnerStatus = "active" | "stalled" | "completed" | "dropped";

export interface CourseBatch {
  id: string;
  name: string;
  /** Each batch owns its own calendar, timing, meet link and leave dates. */
  schedule: CourseSchedule;
  capacity: number;
  enrolled?: number;
  mentor: string;
  status: "enrolling" | "active" | "paused" | "completed";
  /** Server-computed schedule progress (0–100), gated by batch status. */
  progress?: number | null;
}

export type CourseBatchInput = Omit<CourseBatch, "id" | "status" | "progress">;

export interface CourseLearner {
  id: string;
  name: string;
  email: string;
  phone: string;
  enrolledAt: string; // YYYY-MM-DD
  progress: number; // 0–100
  currentModule: number;
  lastActiveAt: string; // YYYY-MM-DD
  status: LearnerStatus;
  source: "order" | "demo" | "manual";
  paymentStatus: "paid" | "unpaid" | "none";
  /** Which batch/cohort the learner attends. */
  batchId: string | null;
  /** Session date (YYYY-MM-DD) → attendance. Written when a learner joins Google Meet. */
  attendance: Record<string, AttendanceMark>;
}

export type DemoJoinerStatus = "pending" | "approved" | "waitlisted" | "rejected";

export interface DemoAttendance {
  date: string; // YYYY-MM-DD
  attended: boolean;
}

export interface DemoJoiner {
  id: string;
  name: string;
  phone: string;
  email: string;
  requestedAt: string; // ISO timestamp
  source: string;
  note: string;
  /** Demo seat assigned by the WhatsApp AI flow (not by the admin directly). */
  assignedSeat: string | null;
  preferredBatchId: string | null;
  history: DemoAttendance[];
  status: DemoJoinerStatus;
}

export interface CourseDemoSettings {
  enabled: boolean;
  /** Fixed demo classes one learner may attend before an admin has to approve. */
  maxPerLearner: number;
  capacity: number;
  meetUrl: string;
  nextSession: string; // ISO datetime
  assigned: number;
}

export interface Course {
  id: string;
  title: string;
  cat: string;
  mode: string;
  price: number;
  status: "Live" | "Draft";
  enrolled: number;
  prog: number;
  comp: number;
  rating: number;
  modules: number;
  drop: { m: number; name: string };
  dist: number[];
  stalled: number;
  demand?: string | null;
  files?: CourseFile[];
  bannerUrl?: string | null;
  description: string;
  level: string;
  language: string;
  tags: string[];
  instructor: string;
  durationWeeks: number;
  seats: number;
  batches: CourseBatch[];
  syllabus: SyllabusModule[];
  learners: CourseLearner[];
  demo: CourseDemoSettings;
  demoJoiners: DemoJoiner[];
  lastMeetSyncAt: string | null;
}

export interface SyllabusModuleInput {
  title: string;
  summary: string;
  topics: string[];
  sessions: number;
  status: "published" | "draft";
}

export interface CourseDemoInput {
  enabled: boolean;
  maxPerLearner: number;
  capacity: number;
  meetUrl: string;
  nextSession: string;
}

/** Wire contract for `POST /api/admin/courses` (documented in docs/courses-api.md).
 * The dashboard currently keeps courses in local mock state. */
export interface CourseCreatePayload {
  title: string;
  category: "Tech" | "Non-tech";
  mode: "Online" | "Remote live";
  level: string;
  language: string;
  instructor: string;
  description: string;
  tags: string[];
  price: number;
  seats: number;
  durationWeeks: number;
  batches: CourseBatchInput[];
  syllabus: SyllabusModuleInput[];
  demo: CourseDemoInput;
  assets: { name: string; kind: string; description?: string | null }[];
  demandId?: string | null;
}

/** Wire contract for `PATCH /api/admin/courses/{id}` (course Settings tab). */
export interface CoursePatchPayload {
  title?: string;
  category?: "Tech" | "Non-tech";
  mode?: "Online" | "Remote live";
  level?: string | null;
  language?: string | null;
  instructor?: string | null;
  description?: string | null;
  tags?: string[];
  price?: number;
  seats?: number;
  durationWeeks?: number;
}

export interface LogEntry {
  type: LogType;
  to: string;
  subj: string;
  msg: string;
  ts: number;
  ref?: string;
  dur?: string;
  sla?: number;
  state?: EscalationState;
}

export type GroupKind = "waitlist" | "cohort" | "refund" | "segment" | "manual";

export interface AudienceMember {
  id: string;
  name: string;
  phone: string;
  email?: string;
  source: string;
}

export interface AudienceGroup {
  id: string;
  name: string;
  desc: string;
  kind: GroupKind;
  auto: boolean;
  source: string;
  members: AudienceMember[];
  ts: number;
}

export interface Rule {
  tag: string;
  sla: number;
}

export interface Smtp {
  host: string;
  port: number;
  user: string;
  pass: string;
  from: string;
  secure: boolean;
}

export interface VoiceSettings {
  enabled: boolean;
  agentVoice: string;
  callerId: string;
  ringTimeout: number;
  fallback: boolean;
}

export interface Settings {
  workspace: string;
  supportEmail: string;
  theme: "system" | "light" | "dark";
  kipps: string;
  webhook: string;
  apiKey: string;
  smtp: Smtp;
  voice: VoiceSettings;
  auto: number;
  high: number;
  windowDays: number;
  progressLimit: number;
  reroute: boolean;
  welcome: boolean;
}

/* ----- Real team wire types (from the FastAPI API) ----- */

export type TeamRole = "Owner" | "Admin" | "Manager" | "Member";
export type TeamStatus = "active" | "pending" | "disabled";

export interface TeamMember {
  id: string;
  email: string;
  name: string;
  role: TeamRole;
  hue: string | null;
  status: TeamStatus;
  /** Personal presence — the member's own escalation switch. */
  available: boolean;
  tags: string[];
  capacity: number;
  rating: number;
  avgPickupSeconds: number | null;
  handledTotal: number;
  isActive: boolean;
  invitedByName: string | null;
  invitedAt: string | null;
  lastLoginAt: string | null;
  createdAt: string;
}

export interface TeamInviteInput {
  email: string;
  name: string;
  role: TeamRole;
  tags: string[];
  capacity: number;
}

export interface TeamPatchInput {
  name?: string;
  role?: TeamRole;
  status?: TeamStatus;
  /** Self-service only: flip your own availability. */
  available?: boolean;
  tags?: string[];
  capacity?: number;
}

/** Result of an invite or resend: the setup link exists either way; dev-only
 * builds also echo it so admins can copy it directly. */
export interface TeamInviteResult {
  ok: boolean;
  setupUrl: string | null;
  emailSent: boolean;
  emailDetail: string;
}

/* ----- Real admin-settings wire types (from the FastAPI API) ----- */

export interface EmailSettingsSection {
  provider: string;
  fromName: string | null;
  fromAddress: string | null;
}

export interface EscalationRuleSetting {
  tag: string;
  sla: number;
}

export interface EscalationSettingsSection {
  reroute: boolean;
  welcome: boolean;
  leaveNotice: boolean;
  waitingNotice: boolean;
  maxReroutes: number;
  autoReassignWhenOffline: boolean;
  notifyAssigneeEmail: boolean;
  notifyAssigneeWhatsapp: boolean;
  rules: EscalationRuleSetting[];
}

export interface RefundPolicySection {
  autoThreshold: number;
  highValue: number;
  windowDays: number;
  progressLimit: number;
  processingDays: number;
  allowPartialRefunds: boolean;
  requireProof: boolean;
}

export interface EnrollmentPolicySection {
  enforceBatchCapacity: boolean;
  requireLiveCourse: boolean;
  requireBatch: boolean;
  requireEmail: boolean;
  allowUnpaidSeatHold: boolean;
  allowClassAccessWithoutPayment: boolean;
  oneActiveEnrollmentPerCourse: boolean;
  allowReenrollAfterDrop: boolean;
  autoAssignDefaultBatch: boolean;
}

export interface PaymentPolicySection {
  currency: "INR";
  paymentLinkExpiryMinutes: number;
  paymentGraceDays: number;
  allowLinkRegeneration: boolean;
  maxLinkRegenerations: number;
  autoDropUnpaidAfterGrace: boolean;
  allowManualMarkPaid: boolean;
  allowPartialPayments: boolean;
  expireUnpaidOrdersAfterDays: number;
}

export interface PaymentGatewaySection {
  provider: "none" | "razorpay";
  razorpayKeyId: string;
  /** Write-only: GET responses never include secrets, and blank keeps stored. */
  razorpayKeySecret: string;
  razorpayWebhookSecret: string;
  razorpayKeySecretConfigured: boolean;
  razorpayWebhookSecretConfigured: boolean;
}

export interface DemoPolicySection {
  enabledByDefault: boolean;
  defaultMaxPerLearner: number;
  defaultCapacity: number;
  defaultDurationMinutes: number;
  autoApprove: boolean;
  sendJoinLink: boolean;
  waitlistWhenFull: boolean;
}

export interface NotificationSettingsSection {
  enrollmentConfirmed: boolean;
  paymentLinkCreated: boolean;
  paymentReceived: boolean;
  paymentReminder: boolean;
  paymentOverdue: boolean;
  demoApproved: boolean;
  demoWaitlisted: boolean;
  demoRejected: boolean;
  classStartingSoon: boolean;
  classStartingMinutes: number;
  refundStatusUpdated: boolean;
  coursePublished: boolean;
  waitlistJoined: boolean;
  quietHoursEnabled: boolean;
  quietHoursStart: string;
  quietHoursEnd: string;
}

export type SettingFieldKind = "boolean" | "number" | "time" | "select" | "text";

export interface SettingFieldSpec {
  key: string;
  kind: SettingFieldKind;
  label: string;
  description: string;
  min: number | null;
  max: number | null;
  unit: string | null;
  options: string[] | null;
}

/** Per-section field metadata from the API drives the settings controls. */
export interface PolicyFieldSchema {
  escalation: SettingFieldSpec[];
  refundPolicy: SettingFieldSpec[];
  enrollmentPolicy: SettingFieldSpec[];
  paymentPolicy: SettingFieldSpec[];
  demoPolicy: SettingFieldSpec[];
  notifications: SettingFieldSpec[];
}

export interface AdminSettingsDoc {
  workspaceName: string;
  supportEmail: string | null;
  /** Workspace-wide topic vocabulary. The AI labels chats/sessions with these;
   * escalation rules may only reference tags from this list. */
  tags: string[];
  email: EmailSettingsSection;
  escalation: EscalationSettingsSection;
  refundPolicy: RefundPolicySection;
  enrollmentPolicy: EnrollmentPolicySection;
  paymentPolicy: PaymentPolicySection;
  paymentGateway: PaymentGatewaySection;
  demoPolicy: DemoPolicySection;
  notifications: NotificationSettingsSection;
  fieldSchema: PolicyFieldSchema;
}

/** Read-only values owned by server env, surfaced for display only. */
export interface ServerInfo {
  webhookUrl: string;
  kippsInboxUrl: string;
  apiPublicUrl: string;
  availableEmailProviders: string[];
  brevoConfigured: boolean;
  paymentProvider: string;
  paymentConfigured: boolean;
  paymentWebhookUrl: string;
}

/* ---------- Enrollments / payments (admin /api/admin/enrollments) ---------- */

export interface EnrollmentOrderInfo {
  id: string;
  status: "pending" | "paid" | "failed" | "cancelled" | string;
  amount: number;
  currency: string;
  provider: string;
  paymentUrl: string | null;
  linkExpiresAt: string | null;
  linkRegenerations: number;
  paidAmount: number | null;
  paidAt: string | null;
  overdue: boolean;
  graceEndsAt: string | null;
  expiresAt: string | null;
}

export interface EnrollmentRowActionFlags {
  canRegenerateLink: boolean;
  canMarkPaid: boolean;
  canDrop: boolean;
  hasPaymentLink: boolean;
}

export interface EnrollmentRowInfo {
  id: string;
  kind: "enrollment" | "order";
  name: string;
  phone: string;
  email: string | null;
  courseId: string;
  courseTitle: string;
  price: number;
  batchId: string | null;
  batchName: string | null;
  enrolledAt: string | null;
  progress: number;
  status: string;
  source: string;
  order: EnrollmentOrderInfo | null;
  classAccess: boolean;
  actions: EnrollmentRowActionFlags;
}

export interface EnrollmentCountsInfo {
  total: number;
  paid: number;
  awaiting: number;
  overdue: number;
  dropped: number;
}

export interface ApiKeyInfo {
  id: string;
  name: string;
  prefix: string;
  createdAt: string;
  lastUsedAt: string | null;
  revokedAt: string | null;
}

export interface AccountSession {
  id: string;
  createdAt: string;
  expiresAt: string;
  current: boolean;
}

export interface WorkspaceBranding {
  name: string;
  logoUrl: string | null;
}

/* ---------- Tags & contacts (admin /api/admin/tags, /api/admin/contacts) ---------- */

export interface Tag {
  id: string;
  name: string;
  slug: string;
  type: string;
  kippsTagId: string | null;
  createdAt: string;
}

export interface ContactEnrollmentRef {
  id: string;
  courseId: string;
  courseTitle: string;
  batchId: string | null;
  batchName: string | null;
  status: string;
  progress: number;
  enrolledAt: string;
}

export interface Contact {
  id: string;
  name: string;
  phone: string;
  email: string | null;
  source: string;
  createdAt: string;
  enrollments: ContactEnrollmentRef[];
  tags: Tag[];
  kippsContactId: string | null;
  kippsSyncedAt: string | null;
}

export interface ContactSyncSummary {
  pulled: { created: number; updated: number; tagsImported: number };
  pushed: number;
  failed: number;
  skipped: boolean;
}

export type ModalState =
  | { k: "chat"; id: string }
  | { k: "refund"; id: string }
  | { k: "demand"; id: string }
  | { k: "group"; id: string }
  | null;
