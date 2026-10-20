import { PermissionPrompt } from './components/PermissionPrompt';
import { pollWhileVisible } from './services/polling';
import React, { lazy, Suspense, useState, useEffect, useRef } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Link, useLocation } from 'react-router-dom';
import { Sidebar, MobileNavigation, MobileMoreSheet } from './components/Sidebar';
import { Topbar } from './components/Topbar';
import { ToastContainer } from './components/ToastContainer';
import { AlarmModal } from './components/AlarmModal';
import { DownloadBanner } from './components/DownloadBanner';
import { NativeUpdateNotice } from './components/NativeUpdateNotice';
import { ProtectedRoute } from './components/ProtectedRoute';
import { DashboardSkeleton } from './components/DashboardSkeleton';
import { ToastProvider } from './hooks/useToast';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { useAlarms } from './hooks/useAlarms';
import { useWhatsAppStatus } from './hooks/useWhatsAppStatus';
import { api, checkConnection } from './services/api';
import { startNativeAlarmSync } from './services/nativeAlarms';

const LoginPage = lazy(() => import('./pages/LoginPage').then((module) => ({ default: module.LoginPage })));
const RegisterPage = lazy(() => import('./pages/RegisterPage').then((module) => ({ default: module.RegisterPage })));
const ForgotPasswordPage = lazy(() => import('./pages/ForgotPasswordPage').then((module) => ({ default: module.ForgotPasswordPage })));
const ResetPasswordPage = lazy(() => import('./pages/ResetPasswordPage').then((module) => ({ default: module.ResetPasswordPage })));
const DownloadPage = lazy(() => import('./pages/DownloadPage').then((module) => ({ default: module.DownloadPage })));
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((module) => ({ default: module.DashboardPage })));
const InboxPage = lazy(() => import('./pages/InboxPage').then((module) => ({ default: module.InboxPage })));
const SchedulePage = lazy(() => import('./pages/SchedulePage').then((module) => ({ default: module.SchedulePage })));
const HistoryPage = lazy(() => import('./pages/HistoryPage').then((module) => ({ default: module.HistoryPage })));
const RulesPage = lazy(() => import('./pages/RulesPage').then((module) => ({ default: module.RulesPage })));
const IntegrationsPage = lazy(() => import('./pages/IntegrationsPage').then((module) => ({ default: module.IntegrationsPage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((module) => ({ default: module.SettingsPage })));
const HelpPage = lazy(() => import('./pages/HelpPage').then((module) => ({ default: module.HelpPage })));
const SetupPage = lazy(() => import('./pages/SetupPage').then((module) => ({ default: module.SetupPage })));
const ScanPage = lazy(() => import('./pages/ScanPage').then((module) => ({ default: module.ScanPage })));
const LandingPage = lazy(() => import('./pages/LandingPage').then((module) => ({ default: module.LandingPage })));

const LegalPage = lazy(() => import('./pages/LegalPage').then((module) => ({ default: module.LegalPage })));

const PageLoader = () => <div className="grid min-h-[45vh] place-items-center text-sm font-bold text-slate-400">Loading Cue…</div>;

const AppLayout: React.FC = () => {
  const { pathname } = useLocation();
  const [mobileMoreOpen, setMobileMoreOpen] = useState(false);
  const [desktopSidebarOpen, setDesktopSidebarOpen] = useState(() => localStorage.getItem('cue:desktop-sidebar') !== 'closed');
  const [pendingCount, setPendingCount] = useState(0);
  const [reviewCount, setReviewCount] = useState(0);
  const countMutations = useRef(0);
  const countRevision = useRef(0);
  const [connected, setConnected] = useState(true);
  const [backOnline, setBackOnline] = useState(false);
  useEffect(() => {
    let offlineShown=false;
    let offlineTimer: ReturnType<typeof setTimeout> | undefined;
    let recovered: ReturnType<typeof setTimeout> | undefined;
    const connection=(event: Event) => {
      const online=(event as CustomEvent<boolean>).detail;
      if (online) {
        clearTimeout(offlineTimer); offlineTimer=undefined;
        setConnected(true);
        if (offlineShown) { setBackOnline(true); clearTimeout(recovered); recovered=setTimeout(() => setBackOnline(false),4000); }
        offlineShown=false;
      } else if (!offlineShown && !offlineTimer) {
        // A cold-start or network handoff can fail one probe while the app loads.
        offlineTimer=setTimeout(() => {offlineTimer=undefined;offlineShown=true;setBackOnline(false);setConnected(false);},5000);
      }
    };
    const verify=() => { api.retryNow(); void checkConnection(); };
    const visible=() => {if(!document.hidden) verify();};
    window.addEventListener('cue:connection',connection);
    window.addEventListener('offline',verify); window.addEventListener('online',verify);
    document.addEventListener('visibilitychange',visible);
    if(!navigator.onLine) verify();
    return () => {clearTimeout(offlineTimer);clearTimeout(recovered);window.removeEventListener('cue:connection',connection);window.removeEventListener('offline',verify);window.removeEventListener('online',verify);document.removeEventListener('visibilitychange',visible);};
  }, []);
  const [emailConnected, setEmailConnected] = useState(false);

  const { user, logout } = useAuth();
  const needsSetup = user?.onboarding_completed === false;
  const setupRouteAllowed = ['/setup', '/integrations', '/rules', '/help'].includes(pathname);
  // Global Alarms hook & listener
  const { activeDueAlarm, alarmOptions, dismissDueAlarm, cancelUpcomingAlarm, snoozeDueAlarm, previewAlarm } = useAlarms();
  // Global WhatsApp status hook for Topbar badge
  const { status: waStatus } = useWhatsAppStatus();
  const usesCompactPageGutter = ['/rules', '/integrations', '/settings', '/help'].includes(pathname);

  useEffect(() => {
    localStorage.setItem('cue:desktop-sidebar', desktopSidebarOpen ? 'open' : 'closed');
  }, [desktopSidebarOpen]);

  useEffect(() => {
    let disposed = false;
    let stop = () => {};
    void startNativeAlarmSync(user?.id).then((cleanup) => { if (disposed) cleanup(); else stop = cleanup; }).catch((error) => console.warn('Native alarm sync unavailable:', error));
    return () => { disposed = true; stop(); };
  }, [user?.id]);

  useEffect(() => {
    if (!mobileMoreOpen) return;
    const previousOverflow = document.body.style.overflow;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobileMoreOpen(false);
    };
    const handleResize = () => {
      if (window.matchMedia('(min-width: 768px)').matches) setMobileMoreOpen(false);
    };
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('resize', handleResize);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('resize', handleResize);
    };
  }, [mobileMoreOpen]);

  // Load pending count periodically
  useEffect(() => {
    const updateInboxCount = () => {
      if (countMutations.current) return;
      const revision = ++countRevision.current;
      api
        .getInboxCount()
        .then((res) => {
          if (revision !== countRevision.current || countMutations.current) return;
          setPendingCount(res.pending_count);
          setReviewCount(res.needs_review_count);

        })
        .catch(() => {});
      api
        .getEmailAccounts()
        .then((res) => setEmailConnected(res.accounts.some((account) => account.is_active)))
        .catch(() => {});
    };

    updateInboxCount();
    const stopPolling = pollWhileVisible(updateInboxCount, 60000);
    const onCountsChanged = (event: Event) => {
      const change = (event as CustomEvent<{ pendingDelta?: number; reviewDelta?: number; phase?: 'optimistic' | 'settled' }>).detail;
      if (change?.phase === 'optimistic') countMutations.current += 1;
      if (change?.phase === 'settled') countMutations.current = Math.max(0, countMutations.current - 1);
      if (change && (change.pendingDelta || change.reviewDelta)) {
        countRevision.current += 1;
        if (change.pendingDelta) setPendingCount((count) => Math.max(0, count + change.pendingDelta!));
        if (change.reviewDelta) setReviewCount((count) => Math.max(0, count + change.reviewDelta!));
      }
      if (!change || change.phase === 'settled' || (!change.pendingDelta && !change.reviewDelta)) updateInboxCount();
    };
    window.addEventListener('cue:counts-changed', onCountsChanged);
    return () => {
      stopPolling();
      window.removeEventListener('cue:counts-changed', onCountsChanged);
    };
  }, []);

  return (
    <div className="flex min-h-[100dvh] bg-[#f7f8f6] font-sans text-slate-900">
      {/* Sidebar Navigation */}
      <Sidebar
        desktopOpen={desktopSidebarOpen}
        onToggleDesktop={() => setDesktopSidebarOpen((open) => !open)}
        pendingCount={pendingCount + reviewCount}
        user={user || undefined}
        onLogout={logout}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <Topbar
          whatsappStatus={waStatus}
          emailConnected={emailConnected}
          pendingCount={pendingCount + reviewCount}
          backendOnline={connected}
        />

        <main className={`cue-mobile-main w-full flex-1 py-5 sm:py-6 xl:py-8 ${
          usesCompactPageGutter
            ? 'px-4 sm:px-6 lg:px-10 xl:px-12'
            : 'px-5 sm:px-8 lg:px-12 xl:px-16 2xl:px-20'
        }`}>
          {(!connected || backOnline) && <div role="status" className={`fixed bottom-24 left-1/2 z-40 -translate-x-1/2 rounded-full px-4 py-2 text-xs font-bold shadow-lg md:bottom-6 ${connected ? 'bg-teal-800 text-white' : 'bg-slate-900 text-white'}`} title="Saved information remains available. New messages and scans need a connection.">{connected ? 'Back online' : navigator.onLine === false ? 'Offline · saved information' : 'Connection interrupted · saved information'}</div>}
          {!needsSetup && <PermissionPrompt />}
          {pathname !== '/settings' && <DownloadBanner />}
          {needsSetup && pathname !== '/setup' && setupRouteAllowed && <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-teal-50 px-4 py-3 text-sm text-teal-900"><span>Set up Cue · Choose a source and save your detection rules.</span><Link to="/setup" className="font-bold underline underline-offset-4">Back to setup</Link></div>}
          {needsSetup && !setupRouteAllowed ? <Navigate to="/setup" replace /> : <Suspense fallback={pathname === '/dashboard' || pathname === '/' ? <DashboardSkeleton /> : <PageLoader />}>
          <Routes>
            <Route path="/setup" element={<SetupPage sourceConnected={waStatus.connected || emailConnected} />} />
            <Route path="/scan" element={<ScanPage />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/inbox" element={<InboxPage pendingCount={pendingCount} reviewCount={reviewCount} />} />
            <Route path="/schedule" element={<SchedulePage />} />
            <Route path="/upcoming" element={<Navigate to="/schedule" replace />} />
            <Route path="/alarms" element={<Navigate to="/schedule" replace />} />
            <Route path="/logs" element={<HistoryPage />} />
            <Route path="/history" element={<Navigate to="/logs" replace />} />
            <Route path="/rules" element={<RulesPage />} />
            <Route path="/integrations" element={<IntegrationsPage />} />
            <Route path="/settings" element={<SettingsPage onPreviewAlarm={previewAlarm} />} />
            <Route path="/help" element={<HelpPage />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
          </Suspense>}
        </main>
      </div>

      <MobileNavigation pendingCount={pendingCount + reviewCount} moreOpen={mobileMoreOpen} onMore={() => setMobileMoreOpen((open) => !open)} />
      <MobileMoreSheet open={mobileMoreOpen} onClose={() => setMobileMoreOpen(false)} user={user || undefined} onLogout={logout} />

      {/* Live Audio Alarm Modal */}
      <AlarmModal
        alarm={activeDueAlarm}
        options={alarmOptions}
        onDismiss={dismissDueAlarm}
        onCancelAlarm={cancelUpcomingAlarm}
        onSnooze={snoozeDueAlarm}
      />

      {/* Floating Notifications */}
      <ToastContainer />
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <NativeUpdateNotice />
          <Suspense fallback={<PageLoader />}>
            <Routes>
              {/* Marketing Landing Page at root */}
              <Route path="/" element={<LandingPage />} />

              {/* Public Auth Routes */}
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/forgot-password" element={<ForgotPasswordPage />} />
              <Route path="/reset-password" element={<ResetPasswordPage />} />
              <Route path="/download" element={<DownloadPage />} />
              <Route path="/privacy" element={<LegalPage kind="privacy" />} />
              <Route path="/terms" element={<LegalPage kind="terms" />} />


              {/* Protected Dashboard & App Routes */}
              <Route
                path="/*"
                element={
                  <ProtectedRoute>
                    <AppLayout />
                  </ProtectedRoute>
                }
              />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
};

export default App;
