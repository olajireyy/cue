import React, { useEffect, useRef } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { LayoutDashboard, Inbox, Calendar, Sparkles, Link2, Settings, LogOut, X, FileText, MoreHorizontal, PanelLeftClose, PanelLeftOpen, ChevronRight, ClipboardPaste } from 'lucide-react';
import { UserProfile } from '../types';
import { CueLogo } from './CueLogo';

interface SidebarProps {
  pendingCount?: number;
  user?: UserProfile;
  desktopOpen: boolean;
  onToggleDesktop: () => void;
  onLogout?: () => void;
}

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/inbox', label: 'Inbox', icon: Inbox },
  { to: '/scan', label: 'Scan message', icon: ClipboardPaste },
  { to: '/schedule', label: 'Schedule & Alarms', icon: Calendar },
  { to: '/logs', label: 'Scan Logs', icon: FileText },
  { to: '/rules', label: 'Rules', icon: Sparkles },
  { to: '/integrations', label: 'Integrations', icon: Link2 },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export const Sidebar: React.FC<SidebarProps> = ({ pendingCount = 0, user, desktopOpen, onToggleDesktop, onLogout }) => (
  <aside aria-label="Desktop navigation" className={`sticky top-0 hidden h-screen shrink-0 flex-col justify-between overflow-hidden bg-[#101b2d] text-white transition-[width] duration-300 md:flex ${desktopOpen ? 'md:w-64' : 'md:w-[72px]'}`}>
    <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">
      {desktopOpen ? (
        <div className="flex h-16 shrink-0 items-center justify-between px-5">
          <NavLink to="/" aria-label="Cue home"><CueLogo wordClassName="text-white" /></NavLink>
          <button type="button" onClick={onToggleDesktop} aria-label="Collapse sidebar" title="Collapse sidebar" className="rounded-lg p-2 text-slate-400 hover:bg-white/10 hover:text-white"><PanelLeftClose className="h-5 w-5" /></button>
        </div>
      ) : (
        <div className="flex h-16 shrink-0 items-center justify-center">
          <button type="button" onClick={onToggleDesktop} aria-label="Expand sidebar" title="Expand sidebar" className="group relative flex h-10 w-10 items-center justify-center rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-300">
            <CueLogo showWord={false} markClassName="h-9 w-9 transition-opacity group-hover:opacity-0 group-focus-visible:opacity-0" />
            <PanelLeftOpen className="absolute h-5 w-5 text-teal-200 opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" />
          </button>
        </div>
      )}
      <nav className={`space-y-1 ${desktopOpen ? 'p-3' : 'px-2 py-3'}`}>
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'} aria-label={label} title={desktopOpen ? undefined : label} className={({ isActive }) => `relative flex min-h-11 items-center rounded-xl text-sm font-semibold transition-colors ${desktopOpen ? 'justify-between px-3.5 py-2.5' : 'justify-center p-2.5'} ${isActive ? 'bg-white/10 text-white' : 'text-slate-300 hover:bg-white/[0.06] hover:text-white'}`}>
            <span className={`flex items-center ${desktopOpen ? 'gap-3' : ''}`}><Icon className={`${desktopOpen ? 'h-4 w-4' : 'h-5 w-5'}`} />{desktopOpen && label}</span>
            {to === '/inbox' && pendingCount > 0 && <span className={desktopOpen ? 'rounded-full bg-teal-300 px-2 py-0.5 text-xs font-bold text-slate-950' : 'absolute right-1 top-1 min-w-4 rounded-full bg-teal-300 px-1 text-center text-[9px] font-bold leading-4 text-slate-950'}>{pendingCount}</span>}
          </NavLink>
        ))}
      </nav>
    </div>
    <div className={`border-t border-white/10 ${desktopOpen ? 'p-3' : 'flex flex-col items-center gap-2 p-2'}`}>
      {desktopOpen ? (
      <div className="flex items-center gap-2.5 rounded-2xl bg-white/[0.06] p-2.5">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-teal-300 text-xs font-black text-slate-950">{user?.initials || 'CU'}</div>
        <div className="min-w-0 flex-1"><div className="truncate text-xs font-bold">{user?.display_name || 'Cue User'}</div><div className="truncate text-[11px] text-slate-400">{user?.email || ''}</div></div>
        {onLogout && <button type="button" onClick={onLogout} aria-label="Log out" title="Log out" className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"><LogOut className="h-4 w-4" /></button>}
      </div>
      ) : (
        <>
          <NavLink to="/settings" aria-label="Account settings" title="Account settings" className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-300 text-xs font-black text-slate-950">{user?.initials || 'CU'}</NavLink>
          {onLogout && <button type="button" onClick={onLogout} aria-label="Log out" title="Log out" className="rounded-xl p-2 text-slate-400 hover:bg-white/10 hover:text-white"><LogOut className="h-4 w-4" /></button>}
        </>
      )}
    </div>
  </aside>
);

interface MobileNavigationProps {
  pendingCount: number;
  moreOpen: boolean;
  onMore: () => void;
}

export const MobileNavigation: React.FC<MobileNavigationProps> = ({ pendingCount, moreOpen, onMore }) => {
  const location = useLocation();
  const items = [
    { to: '/', label: 'Home', icon: LayoutDashboard },
    { to: '/inbox', label: 'Inbox', icon: Inbox },
    { to: '/schedule', label: 'Schedule', icon: Calendar },
  ];
  const moreActive = moreOpen || ['/scan', '/setup', '/logs', '/rules', '/integrations', '/settings'].some((path) => location.pathname.startsWith(path));
  return (
    <nav aria-label="Mobile navigation" className="cue-mobile-nav fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 bg-[#fbfcfa]/95 px-2 pt-1.5 shadow-[0_-10px_35px_rgba(15,23,42,0.07)] backdrop-blur-xl md:hidden">
      {items.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `relative flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-xl text-[11px] font-semibold transition-colors ${isActive && !moreOpen ? 'text-[#116c67]' : 'text-slate-500 hover:text-slate-800'}`}>
          {({ isActive }) => <><span className={`relative flex h-8 w-14 items-center justify-center rounded-full transition-colors ${isActive && !moreOpen ? 'bg-[#dcefeb]' : ''}`}><Icon className="h-[19px] w-[19px]" strokeWidth={isActive && !moreOpen ? 2.4 : 1.9} />{to === '/inbox' && pendingCount > 0 && <span className="absolute -right-1 -top-1 min-w-4 rounded-full bg-[#116c67] px-1 text-center text-[9px] leading-4 text-white">{pendingCount}</span>}</span><span>{label}</span></>}
        </NavLink>
      ))}
      <button type="button" onClick={onMore} aria-label="More options" aria-expanded={moreOpen} aria-controls="mobile-more-sheet" className={`flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-xl text-[11px] font-semibold transition-colors ${moreActive ? 'text-[#116c67]' : 'text-slate-500 hover:text-slate-800'}`}><span className={`flex h-8 w-14 items-center justify-center rounded-full ${moreActive ? 'bg-[#dcefeb]' : ''}`}><MoreHorizontal className="h-5 w-5" strokeWidth={moreActive ? 2.4 : 1.9} /></span><span>More</span></button>
    </nav>
  );
};

interface MobileMoreSheetProps {
  open: boolean;
  onClose: () => void;
  user?: UserProfile;
  onLogout?: () => void;
}

export const MobileMoreSheet: React.FC<MobileMoreSheetProps> = ({ open, onClose, user, onLogout }) => {
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  useEffect(() => { if (open) closeButtonRef.current?.focus(); }, [open]);
  if (!open) return null;
  const sections = [
    { title: 'Activity', items: [{ to: '/scan', label: 'Scan message', description: 'Paste a message to find events', icon: ClipboardPaste }, { to: '/logs', label: 'Scan logs', description: 'Messages Cue has checked', icon: FileText }] },
    { title: 'Set up', items: [
      { to: '/rules', label: 'Detection rules', description: 'Choose what Cue looks for', icon: Sparkles },
      { to: '/integrations', label: 'Integrations', description: 'Connect your accounts', icon: Link2 },
      { to: '/settings', label: 'Settings', description: 'Preferences and account', icon: Settings },
    ] },
  ];
  return (
    <div className="fixed inset-0 z-40 md:hidden">
      <button type="button" aria-label="Close More options" onClick={onClose} className="absolute inset-0 w-full bg-[#101b2d]/35 backdrop-blur-[2px]" />
      <section id="mobile-more-sheet" role="dialog" aria-modal="true" aria-labelledby="mobile-more-title" className="absolute inset-x-0 bottom-0 max-h-[calc(100dvh-2rem)] overflow-y-auto rounded-t-[28px] bg-[#fbfcfa] px-5 pb-[calc(1.5rem+env(safe-area-inset-bottom))] pt-3 shadow-[0_-18px_60px_rgba(15,23,42,0.18)]">
        <div className="mx-auto mb-5 h-1 w-10 rounded-full bg-slate-300" />
        <div className="mb-5 flex items-center justify-between"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#116c67]">Your workspace</p><h2 id="mobile-more-title" className="mt-0.5 text-2xl font-bold tracking-tight text-slate-900">More</h2></div><button ref={closeButtonRef} type="button" onClick={onClose} aria-label="Close More options" className="rounded-full bg-slate-100 p-2 text-slate-600"><X className="h-5 w-5" /></button></div>
        {sections.map((section) => <div key={section.title} className="mb-5"><h3 className="mb-2 text-[11px] font-bold uppercase tracking-[0.14em] text-slate-400">{section.title}</h3><div className="overflow-hidden rounded-2xl bg-white shadow-[0_2px_12px_rgba(15,23,42,0.035)]">{section.items.map(({ to, label, description, icon: Icon }, index) => <NavLink key={to} to={to} onClick={onClose} className={`flex min-h-16 items-center gap-3 px-3.5 py-2.5 active:bg-slate-50 ${index > 0 ? 'border-t border-slate-100' : ''}`}><span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#e6f3ef] text-[#116c67]"><Icon className="h-[18px] w-[18px]" /></span><span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-slate-900">{label}</span><span className="block text-xs text-slate-500">{description}</span></span><ChevronRight className="h-4 w-4 text-slate-300" /></NavLink>)}</div></div>)}
        <div className="flex items-center gap-3 rounded-2xl bg-[#edf2ef] p-3.5"><div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#cbe8df] text-xs font-black text-[#11534f]">{user?.initials || 'CU'}</div><div className="min-w-0 flex-1"><div className="truncate text-sm font-semibold text-slate-900">{user?.display_name || 'Cue User'}</div><div className="truncate text-xs text-slate-500">{user?.email || ''}</div></div>{onLogout && <button type="button" onClick={() => { onClose(); onLogout(); }} aria-label="Log out" className="rounded-xl p-2 text-slate-500"><LogOut className="h-5 w-5" /></button>}</div>
      </section>
    </div>
  );
};
