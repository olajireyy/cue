// Browser push operations cannot always be cancelled. Only the awaited result
// may advance setup, so a late result after timeout cannot mark it enabled.
export function pushStep<T>(operation: Promise<T>, step: string, timeout = 20_000): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => reject(new Error(`${step} timed out. Check browser notification permissions and your connection, then retry.`)), timeout);
    operation.then(resolve, reject).finally(() => window.clearTimeout(timer));
  });
}

export function pushPermissionHelp(): string {
  return 'No prompt? Open this site’s permissions from the address bar or browser settings, set Notifications to Allow, then return to Cue and click Enable push. Menu names vary by browser.';
}

export function pushFailureMessage(error: unknown): string {
  if (!window.isSecureContext) return 'Open Cue using its HTTPS address to enable notifications.';
  const detail = error instanceof Error ? error.message : 'Push setup failed in this browser.';
  if (error instanceof Error && error.name === 'NotAllowedError') {
    return `Notifications are blocked. ${pushPermissionHelp()}`;
  }
  if (error instanceof Error && error.name === 'NotSupportedError') {
    return 'Background notifications are unavailable in this browser or browsing mode. You can still use Cue and receive in-app reminders while it is open.';
  }
  if (/push service error|registration failed|push registration timed out/i.test(detail)) {
    return 'Push registration failed. Allow Notifications for Cue in your browser’s site settings. If your browser has “Use Google services for push messaging” or a separate push messaging setting, enable it too. Return to Cue and click Enable push; if needed, restart the browser first.';
  }
  if (/Waiting for notification permission timed out/i.test(detail)) return pushPermissionHelp();
  return detail;
}
