export type DownloadLinks = {
  android: string;
  windows: string;
  android_version_code?: number;
  windows_version?: string;
  android_min_supported_version_code?: number;
  windows_min_supported_version?: string;
};

export type NativeUpdate = {
  platform: 'android' | 'windows';
  url: string;
  version: string;
  required: boolean;
};

function compareVersions(a: string, b: string): number {
  const left = a.split('.').map(Number);
  const right = b.split('.').map(Number);
  if ([...left, ...right].some((part) => !Number.isSafeInteger(part) || part < 0)) return 0;
  for (let i = 0; i < Math.max(left.length, right.length); i++) {
    const difference = (left[i] || 0) - (right[i] || 0);
    if (difference) return difference;
  }
  return 0;
}

export function androidUpdate(installed: number, links: DownloadLinks): NativeUpdate | null {
  const latest = links.android_version_code || 0;
  if (!links.android || !Number.isSafeInteger(installed) || latest <= installed) return null;
  const minimum = links.android_min_supported_version_code || 0;
  return { platform: 'android', url: links.android, version: String(latest),
    required: minimum > installed && minimum <= latest };
}

export function windowsUpdate(installed: string, links: DownloadLinks): NativeUpdate | null {
  const latest = links.windows_version || '';
  if (!links.windows || !latest || compareVersions(latest, installed) <= 0) return null;
  const minimum = links.windows_min_supported_version || '';
  return { platform: 'windows', url: links.windows, version: latest,
    required: !!minimum && compareVersions(minimum, installed) > 0 && compareVersions(latest, minimum) >= 0 };
}
