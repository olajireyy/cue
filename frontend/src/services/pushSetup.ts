// Browser push operations cannot always be cancelled. Only the awaited result
// may advance setup, so a late result after timeout cannot mark it enabled.
export function pushStep<T>(operation: Promise<T>, step: string, timeout = 20_000): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => reject(new Error(`${step} timed out. Check browser notification permissions and your connection, then retry.`)), timeout);
    operation.then(resolve, reject).finally(() => window.clearTimeout(timer));
  });
}

export function pushPermissionHelp(): string {
  return 'No prompt? Allow notifications for Cue in your browser’s site settings, then try again.';
}

export function pushFailureMessage(error: unknown): string {
  if (!window.isSecureContext) return 'Open Cue using its HTTPS address to enable notifications.';
  const detail = error instanceof Error ? error.message : 'Push setup failed in this browser.';
  if (error instanceof Error && error.name === 'NotAllowedError') {
    return 'Allow notifications for Cue in your browser’s site settings, then try again.';
  }
  if (error instanceof Error && error.name === 'NotSupportedError') {
    return 'Background notifications are unavailable in this browser or browsing mode. You can still use Cue and receive in-app reminders while it is open.';
  }
  if (/push service error|registration failed|push registration timed out/i.test(detail)) {
    return 'Push is unavailable. Check your browser’s push messaging setting, then try again.';
  }
  if (/Waiting for notification permission timed out/i.test(detail)) return 'No prompt appeared. Allow notifications for Cue in your browser’s site settings, then try again.';
  return 'Cue could not enable notifications in this browser. Check this site’s notification permission, then try again.';
}
