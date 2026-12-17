export type NavItem = {
  key: string;
  label: string;
  href: string;
  icon: string;
  badge?: "chats" | "refunds" | "demand";
};

export type NavGroup = { label: string; items: NavItem[] };

export const NAV: NavGroup[] = [
  {
    label: "Workspace",
    items: [
      { key: "overview", label: "Overview", href: "/", icon: "grid" },
      { key: "chats", label: "Conversations", href: "/chats", icon: "chat", badge: "chats" },
      { key: "refunds", label: "Refunds", href: "/refunds", icon: "refund", badge: "refunds" },
    ],
  },
  {
    label: "Growth",
    items: [
      { key: "demand", label: "Demand", href: "/demand", icon: "demand", badge: "demand" },
      { key: "courses", label: "Courses", href: "/courses", icon: "course" },
      { key: "enrollments", label: "Enrollments", href: "/enrollments", icon: "enroll" },
      { key: "broadcast", label: "Broadcast", href: "/broadcast", icon: "broadcast" },
    ],
  },
  {
    label: "Admin",
    items: [
      { key: "team", label: "Team", href: "/admin/team", icon: "team" },
      { key: "tags", label: "Tags & contacts", href: "/admin/tags", icon: "tag" },
      { key: "activity", label: "Activity", href: "/admin/activity", icon: "activity" },
      { key: "settings", label: "Settings", href: "/admin/settings", icon: "settings" },
    ],
  },
];
