import React from 'react';
import { Inbox } from 'lucide-react';

type IconProps = React.SVGProps<SVGSVGElement> & { title?: string };

export const WhatsAppIcon: React.FC<IconProps> = ({ title, ...props }) => (
  <svg
    viewBox="0 0 24 24"
    fill="currentColor"
    role={title ? 'img' : undefined}
    aria-hidden={title ? undefined : true}
    {...props}
  >
    {title && <title>{title}</title>}
    <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.075-.792.372-.272.297-1.04 1.016-1.04 2.479s1.065 2.876 1.213 3.074c.149.198 2.095 3.2 5.076 4.487.709.306 1.262.489 1.694.626.712.226 1.36.194 1.872.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 0 1-5.031-1.378l-.361-.214-3.741.981.998-3.648-.235-.374a9.86 9.86 0 0 1-1.51-5.26C2.168 6.442 6.603 2 12.055 2c2.64 0 5.122 1.03 6.988 2.896a9.825 9.825 0 0 1 2.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0 0 12.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 0 0 5.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 0 0-3.48-8.413Z" />
  </svg>
);

export const EmailIcon: React.FC<IconProps> = ({ title, ...props }) => (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    role={title ? 'img' : undefined}
    aria-hidden={title ? undefined : true}
    {...props}
  >
    {title && <title>{title}</title>}
    <rect x="2" y="4" width="20" height="16" rx="3" fill="currentColor" />
    <path d="m4.5 7 7.5 5.25L19.5 7" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    <path d="m4.5 17 5.1-4.1M19.5 17l-5.1-4.1" stroke="white" strokeWidth="1.35" strokeLinecap="round" opacity=".72" />
  </svg>
);

interface ChannelIconProps {
  channel?: string | null;
  className?: string;
}

export const ChannelIcon: React.FC<ChannelIconProps> = ({ channel, className = 'h-5 w-5' }) => {
  const normalized = (channel || '').toLowerCase();
  if (normalized.includes('whatsapp')) return <WhatsAppIcon className={className} title="WhatsApp" />;
  if (normalized.includes('email') || normalized.includes('imap')) return <EmailIcon className={className} title="Email" />;
  return <Inbox className={className} aria-label="Direct ingest" />;
};
