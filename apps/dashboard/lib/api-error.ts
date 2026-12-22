interface ApiErrorBody {
  ok?: boolean;
  error?: { message?: string; details?: { path?: string; message?: string }[] };
}

/** Read the standard KFlow error envelope without leaking anything else. */
export async function apiErrorMessage(response: Response, fallback: string): Promise<string> {
  try {
    const body = (await response.json()) as ApiErrorBody;
    const detail = response.status === 422 ? body.error?.details?.[0] : undefined;
    if (detail?.message) {
      const field = detail.path && detail.path !== "body"
        ? detail.path.split(".").at(-1)?.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/^./, (c) => c.toUpperCase())
        : null;
      return field ? `${field}: ${detail.message}` : detail.message;
    }
    return body.error?.message ?? fallback;
  } catch {
    return fallback;
  }
}
