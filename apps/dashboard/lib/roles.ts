import type { TeamRole } from "./types";

/** The role ladder, in assignment order for pickers. Owner is never
 * assignable (it only comes from server bootstrap) so it is excluded here. */
export const ASSIGNABLE_ROLES: TeamRole[] = ["Admin", "Manager", "Member"];

/** Rank used only for display ordering; permissions are enforced server-side. */
export const ROLE_RANK: Record<TeamRole, number> = {
  Owner: 3,
  Admin: 2,
  Manager: 1,
  Member: 0,
};

export function canManageTeam(role: string): boolean {
  return role === "Owner" || role === "Admin";
}

export function isOwner(role: string): boolean {
  return role === "Owner";
}

export function isSelf(userId: string, viewerId: string | undefined | null): boolean {
  return !!viewerId && userId === viewerId;
}
