import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bell, Sparkles } from 'lucide-react';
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
      {/* Left: Mobile Logo & Desktop Live Status */}
      <div className="flex items-center gap-3">
        <Link to="/dashboard" aria-label="Cue home" className="shrink-0 md:hidden">
          <CueLogo markClassName="h-8 w-8" wordClassName="hidden min-[390px]:inline text-slate-900" />
        </Link>

        <div className="hidden md:flex items-center gap-2.5">
          <span className="relative flex h-2.5 w-2.5">
            <span className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${backendOnline ? 'bg-emerald-400' : 'bg-rose-400'}`}></span>
            <span className={`relative inline-flex rounded-full h-2.5 w-2.5 ${backendOnline ? 'bg-emerald-500' : 'bg-rose-500'}`}></span>
          </span>
          <span className="text-xs font-bold text-slate-800 tracking-tight">
            {backendOnline ? 'Cue Active' : 'Offline'}
          </span>
          <span className="text-slate-300">·</span>
          <span className="text-xs text-slate-500 font-medium">
            Autonomous background detection
          </span>
        </div>
      </div>

      {/* Center / Action: Quick Scan Action */}
      <div className="flex items-center gap-2">
        <Link
          to="/scan"
          className="inline-flex items-center gap-1.5 rounded-full border border-teal-200/80 bg-teal-50/70 px-3 py-1.5 text-xs font-semibold text-teal-800 hover:bg-teal-100/80 transition-all shadow-xs"
        >
          <Sparkles className="h-3.5 w-3.5 text-teal-600" />
          <span className="hidden sm:inline">Scan message or flyer</span>
          <span className="sm:hidden">Scan</span>
        </Link>
      </div>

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
