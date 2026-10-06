// Browser push operations cannot always be cancelled. Only the awaited result
// may advance setup, so a late result after timeout cannot mark it enabled.
export function pushStep<T>(operation: Promise<T>, step: string, timeout = 20_000): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => reject(new Error(`${step} timed out. Check browser notification permissions and your connection, then retry.`)), timeout);
    operation.then(resolve, reject).finally(() => window.clearTimeout(timer));
  });
}

export function pushFailureMessage(error: unknown): string {
  if (!window.isSecureContext) return 'Open Cue using its HTTPS address to enable notifications.';
  const detail = error instanceof Error ? error.message : 'Push setup failed in this browser.';
  if (error instanceof Error && error.name === 'NotAllowedError') {
    return 'Background notifications were not allowed. Check notification permissions for Cue and any device or managed-browser restrictions, then retry.';
  }
  if (error instanceof Error && error.name === 'NotSupportedError') {
    return 'Background notifications are unavailable in this browser or browsing mode. You can still use Cue and receive in-app reminders while it is open.';
  }
  if (/push service error|registration failed|push registration timed out/i.test(detail)) {
    return 'Your browser could not connect to its notification service. Check that site notifications and background push messaging are enabled in browser settings, and that your network or device policy allows them. Then retry. Cue’s in-app reminders remain available while it is open.';
  }
  return detail;
}
