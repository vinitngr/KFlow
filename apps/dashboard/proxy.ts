import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIE = process.env.KFLOW_SESSION_COOKIE_NAME ?? "kflow_session";
const API_URL = (process.env.KFLOW_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

const PUBLIC_PATHS = ["/login", "/forgot-password", "/reset-password", "/setup-password", "/setup-owner"];

function isPublicPath(pathname: string): boolean {
  return PUBLIC_PATHS.some((path) => pathname === path || pathname.startsWith(`${path}/`));
}

function safeNextPath(value: string | null): string {
  if (!value || !value.startsWith("/") || value.startsWith("//")) return "/";
  return value;
}

/**
 * Validate the opaque session cookie against the FastAPI API. The proxy runs
 * before page rendering so unauthenticated users never receive app markup.
 * Cookie presence alone is not enough: expired or revoked sessions fail closed.
 */
async function hasValidSession(request: NextRequest): Promise<boolean> {
  if (!request.cookies.get(SESSION_COOKIE)?.value) return false;
  const cookieHeader = request.headers.get("cookie");
  if (!cookieHeader) return false;
  try {
    const response = await fetch(`${API_URL}/api/auth/me`, {
      headers: { cookie: cookieHeader },
      cache: "no-store",
    });
    return response.ok;
  } catch {
    return false;
  }
}

export async function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const publicPath = isPublicPath(pathname);
  const valid = await hasValidSession(request);

  if (!valid && !publicPath) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = "";
    if (pathname !== "/") url.searchParams.set("next", `${pathname}${search}`);
    return NextResponse.redirect(url);
  }

  if (valid && pathname === "/login") {
    const url = request.nextUrl.clone();
    const next = safeNextPath(request.nextUrl.searchParams.get("next"));
    const target = new URL(next, request.url);
    url.pathname = target.pathname;
    url.search = target.search;
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|.*\\..*).*)"],
};
