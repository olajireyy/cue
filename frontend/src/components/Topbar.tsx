import React, { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Search,
  Bell,
  X,
  Loader2,
  Calendar,
  Inbox as InboxIcon,
  MessageSquare,
  MapPin,
  Clock,
  ArrowRight,
  Sparkles,
} from 'lucide-react';
import { WhatsAppStatus, GlobalSearchResult } from '../types';
import { api } from '../services/api';
import { EmailIcon, WhatsAppIcon } from './ChannelIcon';
import { CueLogo } from './CueLogo';

interface TopbarProps {
  whatsappStatus?: WhatsAppStatus;
  emailConnected?: boolean;
  pendingCount?: number;
  backendOnline?: boolean;
  onSelectMeeting?: (meetingId: number) => void;
}

export const Topbar: React.FC<TopbarProps> = ({
  whatsappStatus,
  emailConnected = false,
  pendingCount = 0,
  backendOnline = true,
}) => {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<GlobalSearchResult | null>(null);

  const inputRef = useRef<HTMLInputElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const isWaConnected = whatsappStatus?.connected ?? false;
  const isEmailActive = emailConnected;

  const whatsAppUnavailable = whatsappStatus?.daemon_status === 'error';

  // Keyboard shortcut (Ctrl+K / Cmd+K) to focus search
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
        setIsOpen(true);
      } else if (e.key === 'Escape') {
        setIsOpen(false);
        inputRef.current?.blur();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Debounced search query
  useEffect(() => {
    if (!query.trim()) {
      setResults(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    const timer = setTimeout(() => {
      api
        .searchGlobal(query.trim())
        .then((res) => {
          setResults(res);
          setLoading(false);
        })
        .catch(() => {
          setResults(null);
          setLoading(false);
        });
    }, 200);

    return () => clearTimeout(timer);
  }, [query]);

  const handleSelectMeeting = (meetingId: number) => {
    setIsOpen(false);
    setQuery('');
    navigate('/schedule');
  };

  const handleSelectInbox = (meetingId: number) => {
    setIsOpen(false);
    setQuery('');
    navigate('/inbox');
  };

  const handleSelectLog = (logId: number) => {
    setIsOpen(false);
    setQuery('');
    navigate('/logs');
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-200/70 bg-[#f7f8f6]/90 px-3 backdrop-blur-xl sm:px-4 md:px-10 xl:px-12">
      <div ref={containerRef} className="relative flex min-w-0 flex-1 items-center gap-2.5 md:max-w-2xl md:gap-3">
        <Link to="/" aria-label="Cue home" className="shrink-0 md:hidden"><CueLogo markClassName="h-8 w-8" wordClassName="hidden min-[390px]:inline text-slate-900" /></Link>

        <div className="relative min-w-0 flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          
          <input
            ref={inputRef}
            type="text"
            value={query}
            onFocus={() => setIsOpen(true)}
            onChange={(e) => {
              setQuery(e.target.value);
              setIsOpen(true);
            }}
            placeholder="Search Cue..."
            className="w-full bg-white hover:bg-white focus:bg-white text-slate-800 placeholder-slate-400 text-sm pl-10 pr-9 sm:pr-20 py-2.5 rounded-full border border-slate-200 focus:border-teal-500/50 focus:ring-4 focus:ring-teal-500/10 transition-all outline-none shadow-sm"
          />

          <div className="absolute right-3 top-1/2 -translate-y-1/2 flex items-center gap-1.5">
            {loading ? (
              <Loader2 className="w-3.5 h-3.5 text-teal-600 animate-spin" />
            ) : query ? (
              <button
                type="button"
                onClick={() => {
                  setQuery('');
                  setResults(null);
                  inputRef.current?.focus();
                }}
                className="p-0.5 rounded-full hover:bg-slate-200 text-slate-400 hover:text-slate-600 transition-colors"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            ) : (
              <kbd className="hidden sm:inline-flex items-center px-1.5 py-0.5 text-[10px] font-semibold text-slate-400 bg-white border border-slate-200 rounded shadow-xs">
                ⌘K
              </kbd>
            )}
          </div>
        </div>

        {/* Quick Search Floating Results Dropdown */}
        {isOpen && query.trim() && (
          <div className="absolute left-0 right-0 top-full mt-2 bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden z-50 max-h-[80vh] flex flex-col">
            {/* Search Header */}
            <div className="px-4 py-2.5 bg-slate-50/80 border-b border-slate-100 flex items-center justify-between text-xs text-slate-500">
              <span className="font-bold flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-teal-600" />
                <span>Search Results for "{query}"</span>
              </span>
              {results && (
                <span className="font-semibold text-slate-400">
                  {results.total_count} result{results.total_count === 1 ? '' : 's'}
                </span>
              )}
            </div>

            {/* Results Body */}
            <div className="overflow-y-auto p-2 space-y-3 divide-y divide-slate-100">
              {loading && !results && (
                <div className="p-8 text-center text-xs text-slate-400 flex items-center justify-center gap-2">
                  <Loader2 className="w-4 h-4 animate-spin text-teal-600" />
                  <span>Searching schedule, inbox & logs...</span>
                </div>
              )}

              {results && results.total_count === 0 && (
                <div className="p-8 text-center space-y-1">
                  <p className="text-xs font-bold text-slate-700">No matching results found</p>
                  <p className="text-[11px] text-slate-400">
                    Try searching by meeting title, sender name, keyword, or venue.
                  </p>
                </div>
              )}

              {/* 1. Confirmed / Upcoming Meetings */}
              {results && results.meetings.length > 0 && (
                <div className="pt-2 first:pt-0 space-y-1.5">
                  <div className="px-2 text-[10px] font-bold uppercase tracking-wider text-teal-700 flex items-center gap-1">
                    <Calendar className="w-3 h-3" />
                    <span>Confirmed Schedule ({results.meetings.length})</span>
                  </div>

                  <div className="space-y-1">
                    {results.meetings.map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => handleSelectMeeting(m.id)}
                        className="w-full text-left p-2.5 rounded-xl hover:bg-teal-50/70 border border-transparent hover:border-teal-100 transition-all flex items-center justify-between gap-3 group"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="text-xs font-bold text-slate-900 group-hover:text-teal-900 truncate">
                            {m.title}
                          </div>
                          <div className="flex items-center gap-2 text-[11px] text-slate-500 mt-0.5 flex-wrap">
                            <span className="text-teal-700 font-semibold">{m.starts_at_display}</span>
                            {m.location && (
                              <span className="flex items-center gap-0.5 truncate text-slate-400">
                                <MapPin className="w-3 h-3 flex-shrink-0" />
                                {m.location}
                              </span>
                            )}
                            {m.sender && (
                              <span className="text-slate-400">• from {m.sender}</span>
                            )}
                          </div>
                        </div>

                        <ArrowRight className="w-3.5 h-3.5 text-slate-300 group-hover:text-teal-600 flex-shrink-0 group-hover:translate-x-0.5 transition-transform" />
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* 2. Pending Inbox Items */}
              {results && results.inbox.length > 0 && (
                <div className="pt-2 space-y-1.5">
                  <div className="px-2 text-[10px] font-bold uppercase tracking-wider text-amber-700 flex items-center gap-1">
                    <InboxIcon className="w-3 h-3" />
                    <span>Pending Inbox ({results.inbox.length})</span>
                  </div>

                  <div className="space-y-1">
                    {results.inbox.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => handleSelectInbox(item.id)}
                        className="w-full text-left p-2.5 rounded-xl hover:bg-amber-50/70 border border-transparent hover:border-amber-100 transition-all flex items-center justify-between gap-3 group"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="text-xs font-bold text-slate-900 group-hover:text-amber-900 truncate">
                            {item.title}
                          </div>
                          <div className="flex items-center gap-2 text-[11px] text-slate-500 mt-0.5">
                            <span className="text-amber-700 font-semibold">{item.starts_at_display}</span>
                            {item.sender && <span className="text-slate-400">• from {item.sender}</span>}
                          </div>
                        </div>

                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-amber-100 text-amber-800 flex-shrink-0">
                          Confirm in Inbox
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* 3. Captured Logs */}
              {results && results.logs.length > 0 && (
                <div className="pt-2 space-y-1.5">
                  <div className="px-2 text-[10px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1">
                    <MessageSquare className="w-3 h-3" />
                    <span>Scan Logs ({results.logs.length})</span>
                  </div>

                  <div className="space-y-1">
                    {results.logs.map((log) => (
                      <button
                        key={log.id}
                        type="button"
                        onClick={() => handleSelectLog(log.id)}
                        className="w-full text-left p-2.5 rounded-xl hover:bg-slate-100 border border-transparent hover:border-slate-200 transition-all flex items-center justify-between gap-3 group"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="text-xs text-slate-800 line-clamp-1 font-medium font-mono">
                            "{log.body_snippet}"
                          </div>
                          <div className="flex items-center gap-2 text-[10px] text-slate-400 mt-0.5">
                            <span className="font-bold text-slate-600">{log.sender}</span>
                            {log.group_name && <span>({log.group_name})</span>}
                            <span>• {log.channel}</span>
                            {log.scanned_at_relative && <span>• {log.scanned_at_relative}</span>}
                          </div>
                        </div>

                        <ArrowRight className="w-3.5 h-3.5 text-slate-300 group-hover:text-slate-700 flex-shrink-0 group-hover:translate-x-0.5 transition-transform" />
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Footer Tip */}
            <div className="px-4 py-2 bg-slate-50 border-t border-slate-100 text-[10px] text-slate-400 flex items-center justify-between">
              <span>Press <kbd className="font-semibold text-slate-600">Esc</kbd> to close</span>
              <span>Click any item to view details</span>
            </div>
          </div>
        )}
      </div>

      {/* Right: Status Pill & Inbox Notification */}
      <div className="flex items-center gap-3">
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
