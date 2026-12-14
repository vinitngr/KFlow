interface ApiErrorBody {
  ok?: boolean;
  error?: { message?: string };
}

/** Read the standard KFlow error envelope without leaking anything else. */
export async function apiErrorMessage(response: Response, fallback: string): Promise<string> {
  try {
    const body = (await response.json()) as ApiErrorBody;
    return body.error?.message ?? fallback;
  } catch {
    return fallback;
  }
}
