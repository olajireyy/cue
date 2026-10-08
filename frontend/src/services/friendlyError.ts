const technicalDetail = /(?:https?:\/\/|\/api\/|traceback|exception|stack|csrf|json|http\s*\d|status\s*\d|\b(?:sql|django|gunicorn|postgres|fetch|typeerror|referenceerror|syntaxerror|localhost|backend)\b|[{}<>])/i;

/** Keep diagnostics in the console, not in messages shown to Cue users. */
export function friendlyError(error: unknown, fallback: string): string {
  const raw = error instanceof Error ? error.message : typeof error === 'string' ? error : '';
  const message = raw.trim();
  if (!message || message.length > 180 || technicalDetail.test(message)) return fallback;
  if (/^(failed to fetch|load failed|networkerror|network request failed)$/i.test(message))
    return 'Cue could not connect. Check your connection and try again.';
  return message;
}

export function responseError(status: number, detail: unknown): string {
  if (status === 401) return 'Your session has ended. Sign in again.';
  if (status === 403) return 'Cue could not complete this action. Refresh the page and try again.';
  if (status === 404) return 'This item is no longer available. Refresh the page.';
  if (status === 429) return 'Too many attempts. Wait a moment and try again.';
  if (status >= 500) return 'Cue is having trouble right now. Please try again shortly.';
  return friendlyError(detail, 'Cue could not complete this action. Please check your information and try again.');
}
