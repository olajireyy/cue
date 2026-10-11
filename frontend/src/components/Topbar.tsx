import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { WhatsAppStatus } from '../types';
import { EmailIcon, WhatsAppIcon } from './ChannelIcon';
import { CueLogo } from './CueLogo';

interface TopbarProps {
  whatsappStatus?: WhatsAppStatus;
  emailConnected?: boolean;
  pendingCount?: number;
  backendOnline?: boolean;
}

export const Topbar: React.FC<TopbarProps> = ({
  whatsappStatus,
  emailConnected = false,
  pendingCount = 0,
  backendOnline = true,
}) => {
  const navigate = useNavigate();
  const isWaConnected = whatsappStatus?.connected ?? false;
  const isEmailActive = emailConnected;
  const whatsAppUnavailable = whatsappStatus?.daemon_status === 'error';

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-200/70 bg-[#f7f8f6]/90 px-3 backdrop-blur-xl sm:px-4 md:px-10 xl:px-12">
      {/* Left: Mobile Logo only */}
      <div className="flex items-center gap-3">
        <Link to="/dashboard" aria-label="Cue home" className="shrink-0 md:hidden">
          <CueLogo markClassName="h-8 w-8" wordClassName="hidden min-[390px]:inline text-slate-900" />
        </Link>
      </div>

      {/* Center area: completely blank */}
      <div className="flex-1" />

      {/* Right: Integration Status Pills & Notification Bell */}
      <div className="flex items-center gap-2.5 sm:gap-3">
        <div className="hidden items-center gap-2 sm:flex">
          <Link
            to="/integrations"
            title={!backendOnline || whatsAppUnavailable ? 'WhatsApp connection unavailable' : isWaConnected ? 'WhatsApp is active' : 'Connect WhatsApp'}
            className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1.5 text-xs font-semibold transition-all ${
              !backendOnline || whatsAppUnavailable
                ? 'border-rose-200 bg-rose-50 text-rose-700'
                : isWaConnected
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100/80'
                  : 'border-slate-200 bg-slate-100 text-slate-600 hover:bg-slate-200/80'
            }`}
          >
            <WhatsAppIcon className={`h-3.5 w-3.5 ${backendOnline && isWaConnected ? 'text-[#25D366]' : !backendOnline || whatsAppUnavailable ? 'text-rose-500' : 'text-slate-400'}`} />
            <span className="hidden sm:inline">WhatsApp {isWaConnected ? 'active' : !backendOnline || whatsAppUnavailable ? 'unavailable' : 'inactive'}</span>
          </Link>
          <Link
            to="/integrations"
            title={!backendOnline ? 'Email connection unavailable' : isEmailActive ? 'Email scanning is active' : 'Connect an email account'}
            className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1.5 text-xs font-semibold transition-all ${
              !backendOnline
                ? 'border-rose-200 bg-rose-50 text-rose-700'
                : isEmailActive
                  ? 'border-orange-200 bg-orange-50 text-orange-700 hover:bg-orange-100/80'
                  : 'border-slate-200 bg-slate-100 text-slate-600 hover:bg-slate-200/80'
            }`}
          >
            <EmailIcon className={`h-3.5 w-3.5 ${backendOnline && isEmailActive ? 'text-[#EA4335]' : !backendOnline ? 'text-rose-500' : 'text-slate-400'}`} />
            <span className="hidden sm:inline">Email {isEmailActive ? 'active' : !backendOnline ? 'unavailable' : 'inactive'}</span>
          </Link>
        </div>

        {/* Inbox / Notification Bell */}
        <button
          onClick={() => navigate('/inbox')}
          title="Inbox items awaiting review"
          className="relative p-2.5 rounded-xl text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition-colors"
        >
          <Bell className="w-4 h-4" />
          {pendingCount > 0 && (
            <span className="absolute -top-1 -right-1 min-w-5 rounded-full bg-teal-600 px-1 text-center text-[10px] font-bold leading-5 text-white ring-2 ring-white">{pendingCount}</span>
          )}
        </button>
      </div>
    </header>
  );
};
