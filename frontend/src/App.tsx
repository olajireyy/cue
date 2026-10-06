import { pollWhileVisible } from './services/polling';
import React, { lazy, Suspense, useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Link, useLocation } from 'react-router-dom';
import { Sidebar, MobileNavigation, MobileMoreSheet } from './components/Sidebar';
import { Topbar } from './components/Topbar';
import { ToastContainer } from './components/ToastContainer';
import { AlarmModal } from './components/AlarmModal';
import { ProtectedRoute } from './components/ProtectedRoute';
import { DashboardSkeleton } from './components/DashboardSkeleton';
import { ToastProvider } from './hooks/useToast';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { useAlarms } from './hooks/useAlarms';
import { useWhatsAppStatus } from './hooks/useWhatsAppStatus';
import { api } from './services/api';
import { startNativeAlarmSync } from './services/nativeAlarms';

const LoginPage = lazy(() => import('./pages/LoginPage').then((module) => ({ default: module.LoginPage })));
const RegisterPage = lazy(() => import('./pages/RegisterPage').then((module) => ({ default: module.RegisterPage })));
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((module) => ({ default: module.DashboardPage })));
const InboxPage = lazy(() => import('./pages/InboxPage').then((module) => ({ default: module.InboxPage })));
const SchedulePage = lazy(() => import('./pages/SchedulePage').then((module) => ({ default: module.SchedulePage })));
const HistoryPage = lazy(() => import('./pages/HistoryPage').then((module) => ({ default: module.HistoryPage })));
const RulesPage = lazy(() => import('./pages/RulesPage').then((module) => ({ default: module.RulesPage })));
const IntegrationsPage = lazy(() => import('./pages/IntegrationsPage').then((module) => ({ default: module.IntegrationsPage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((module) => ({ default: module.SettingsPage })));
const SetupPage = lazy(() => import('./pages/SetupPage').then((module) => ({ default: module.SetupPage })));
const ScanPage = lazy(() => import('./pages/ScanPage').then((module) => ({ default: module.ScanPage })));

const PageLoader = () => <div className="grid min-h-[45vh] place-items-center text-sm font-bold text-slate-400">Loading Cue…</div>;

const AppLayout: React.FC = () => {
  const { pathname } = useLocation();
  const [mobileMoreOpen, setMobileMoreOpen] = useState(false);
  const [desktopSidebarOpen, setDesktopSidebarOpen] = useState(() => localStorage.getItem('cue:desktop-sidebar') !== 'closed');
  const [pendingCount, setPendingCount] = useState(0);
  const [reviewCount, setReviewCount] = useState(0);
  const [backendOnline, setBackendOnline] = useState(true);
  const [connected, setConnected] = useState(true);
  useEffect(() => {
    // Connectivity can briefly be unknown while the native WebView starts.
    // Confirm failures before showing a banner; success cancels the pending warning.
    let timer: ReturnType<typeof setTimeout> | undefined;
    const update = (online: boolean) => {
      if (online) { clearTimeout(timer); timer = undefined; setConnected(true); }
      else if (!timer) timer = setTimeout(() => { timer = undefined; setConnected(false); }, 5000);
    };
    const offline = () => update(false);
    const online = () => { api.retryNow(); update(true); };
    const connection = (event: Event) => update((event as CustomEvent<boolean>).detail);
    if (!navigator.onLine) offline();
    window.addEventListener('offline', offline); window.addEventListener('online', online); window.addEventListener('cue:connection', connection);
    return () => { clearTimeout(timer); window.removeEventListener('offline', offline); window.removeEventListener('online', online); window.removeEventListener('cue:connection', connection); };

  }, []);
  const [emailConnected, setEmailConnected] = useState(false);

  const { user, logout } = useAuth();
  const needsSetup = user?.onboarding_completed === false;
  const setupRouteAllowed = ['/setup', '/integrations', '/rules'].includes(pathname);
  // Global Alarms hook & listener
  const { activeDueAlarm, alarmOptions, dismissDueAlarm, snoozeDueAlarm, previewAlarm } = useAlarms();
  // Global WhatsApp status hook for Topbar badge
  const { status: waStatus } = useWhatsAppStatus();
  const usesCompactPageGutter = ['/rules', '/integrations', '/settings'].includes(pathname);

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
      api
        .getInboxCount()
        .then((res) => {
          setPendingCount(res.pending_count);
          setReviewCount(res.needs_review_count);
          setBackendOnline(true);
        })
        .catch(() => setBackendOnline(false));
      api
        .getEmailAccounts()
        .then((res) => setEmailConnected(res.accounts.some((account) => account.is_active)))
        .catch(() => {});
    };

    updateInboxCount();
    const stopPolling = pollWhileVisible(updateInboxCount, 60000);
    window.addEventListener('cue:counts-changed', updateInboxCount);
    return () => {
      stopPolling();
      window.removeEventListener('cue:counts-changed', updateInboxCount);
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
          backendOnline={backendOnline}
        />

        <main className={`cue-mobile-main w-full flex-1 py-5 sm:py-6 xl:py-8 ${
          usesCompactPageGutter
            ? 'px-4 sm:px-6 lg:px-10 xl:px-12'
            : 'px-5 sm:px-8 lg:px-12 xl:px-16 2xl:px-20'
        }`}>
          {!connected && <div role="status" className="mb-4 rounded-xl bg-amber-50 p-3 text-sm text-amber-950">Offline or unable to reach Cue. Showing saved information where available. Messages and scans cannot update. Saved phone alarms and their snooze/dismiss controls still work; changes sync when connected.</div>}
          {needsSetup && pathname !== '/setup' && setupRouteAllowed && <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-teal-50 px-4 py-3 text-sm text-teal-900"><span>Set up Cue · Choose a source and save your detection rules.</span><Link to="/setup" className="font-bold underline underline-offset-4">Back to setup</Link></div>}
          {needsSetup && !setupRouteAllowed ? <Navigate to="/setup" replace /> : <Suspense fallback={pathname === '/' ? <DashboardSkeleton /> : <PageLoader />}>
          <Routes>
            <Route path="/setup" element={<SetupPage sourceConnected={waStatus.connected || emailConnected} />} />
            <Route path="/scan" element={<ScanPage />} />
            <Route path="/" element={<DashboardPage />} />
            <Route path="/inbox" element={<InboxPage pendingCount={pendingCount} reviewCount={reviewCount} />} />
            <Route path="/schedule" element={<SchedulePage />} />
            <Route path="/upcoming" element={<Navigate to="/schedule" replace />} />
            <Route path="/alarms" element={<Navigate to="/schedule" replace />} />
            <Route path="/logs" element={<HistoryPage />} />
            <Route path="/history" element={<Navigate to="/logs" replace />} />
            <Route path="/rules" element={<RulesPage />} />
            <Route path="/integrations" element={<IntegrationsPage />} />
            <Route path="/settings" element={<SettingsPage onPreviewAlarm={previewAlarm} />} />
            <Route path="*" element={<Navigate to="/" replace />} />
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
          <Suspense fallback={<PageLoader />}>
            <Routes>
              {/* Public Auth Routes */}
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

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
