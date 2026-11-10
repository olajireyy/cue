import { friendlyError } from '../services/friendlyError';
import { Capacitor, registerPlugin } from '@capacitor/core';
import { useLocation } from 'react-router-dom';
import React, { useState, useEffect, useRef } from 'react';
import {
  Link2,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  Trash2,
  Loader2,
  ShieldCheck,
  ChevronDown,
  Search,
  Eye,
  EyeOff,
  Info,
  KeyRound,
  ExternalLink,
} from 'lucide-react';

type EmailProviderType = 'gmail_oauth' | 'gmail_app_password' | 'outlook' | 'yahoo' | 'custom';
import { useWhatsAppStatus } from '../hooks/useWhatsAppStatus';
import { api } from '../services/api';
import { EmailAccount } from '../types';
import { useToast } from '../hooks/useToast';
import { PageHeader } from '../components/PageHeader';
import { EmailIcon, WhatsAppIcon } from '../components/ChannelIcon';
import { phoneCountries } from '../data/phoneCountries';

const flagUrl = (iso: string) => `https://flagcdn.com/${iso.toLowerCase()}.svg`;

export const IntegrationsPage: React.FC = () => {
  const {
    status: waStatus,
    loading: waLoading,
    actionLoading: waActionLoading,
    pendingAction: waPendingAction,
    error: waError,
    restart: restartWa,
    connect: connectWa,
    requestPairCode: pairWa,
    disconnect: disconnectWa,
  } = useWhatsAppStatus();

  const [waTab, setWaTab] = useState<'qr' | 'code'>('qr');
  const [phoneCountry, setPhoneCountry] = useState('NG');
  const [countryPickerOpen, setCountryPickerOpen] = useState(false);
  const [countrySearch, setCountrySearch] = useState('');
  const countryPickerRef = useRef<HTMLDivElement>(null);
  const [phoneNumber, setPhoneNumber] = useState('');
  const [submittedPhone, setSubmittedPhone] = useState('');
  const selectedCountry = phoneCountries.find((country) => country.iso === phoneCountry) || phoneCountries[0];
  const typedPhone = phoneNumber.replace(/[^\d+]/g, '');
  const normalizedPhone = typedPhone.startsWith('+')
    ? `+${typedPhone.slice(1).replace(/\D/g, '')}`
    : typedPhone.startsWith('00')
      ? `+${typedPhone.slice(2).replace(/\D/g, '')}`
      : `+${selectedCountry.dialCode}${typedPhone.replace(/\D/g, '').replace(/^0+/, '')}`;
  const internationalDigits = normalizedPhone.replace(/^\+/, '');
  const inferredCountry = [...phoneCountries]
    .sort((a, b) => b.dialCode.length - a.dialCode.length)
    .find((country) => internationalDigits.startsWith(country.dialCode));
  const pairingCountry = typedPhone.startsWith('+') || typedPhone.startsWith('00')
    ? inferredCountry || selectedCountry
    : selectedCountry;
  const pairingNationalNumber = internationalDigits.slice(pairingCountry.dialCode.length).replace(/^0+/, '');
  const validPhone = /^\+[1-9]\d{7,14}$/.test(normalizedPhone);
  const filteredCountries = phoneCountries.filter((country) =>
    `${country.name} ${country.iso} ${country.dialCode}`.toLowerCase().includes(countrySearch.trim().toLowerCase())
  );
  const [emailAccounts, setEmailAccounts] = useState<EmailAccount[]>([]);
  const [emailLoading, setEmailLoading] = useState(false);
  const [emailScanning, setEmailScanning] = useState(false);
  const [emailProvider, setEmailProvider] = useState<EmailProviderType>('gmail_oauth');
  const [showPassword, setShowPassword] = useState(false);
  const waConnectionProgress = !waStatus.connected && !!waStatus.alive && [
    'initializing', 'retrying', 'navigating', 'restoring_session',
    'connecting', 'syncing_chats', 'reconnecting',
  ].includes(waStatus.daemon_status || '');
  const waFinishingSetup = [
    'restoring_session', 'connecting', 'syncing_chats', 'reconnecting',
  ].includes(waStatus.daemon_status || '');
  const waRestoring = waPendingAction === 'restart' || waStatus.linking_mode === 'restart';
  const waLinking = !!waPendingAction || (!!waStatus.alive && !['error', 'pairing_failed', 'disconnected'].includes(waStatus.daemon_status || ''));

  // Email form state
  const [emailForm, setEmailForm] = useState({
    name: 'Personal Gmail',
    host: 'imap.gmail.com',
    port: 993,
    email: '',
    password: '',
  });

  const { showToast } = useToast();

  const routeLocation = useLocation();
  const handleGoogleConnect = async () => {
    try {
      if (Capacitor.getPlatform() === 'android') {
        const {authorization_url} = await api.getGoogleAuthorization();
        await registerPlugin<{openGoogleAuth:(data:{url:string})=>Promise<void>}>('CueBrowser').openGoogleAuth({url:authorization_url});
      } else window.location.assign(`${(import.meta.env.VITE_CUE_API_ORIGIN || '').replace(/\/$/,'')}/api/email/google/connect/`);
    } catch(error) { showToast(friendlyError(error, 'Google linking could not start. Please retry.'), 'error'); }
  };

  useEffect(() => {
    const result = new URLSearchParams(window.location.search).get('gmail');
    if (!result) return;
    if (result === 'connected') showToast('Gmail linked successfully.', 'success');
    else if (result === 'missing_read_permission') showToast('Gmail read permission is required. Choose Continue with Gmail again and allow read access on Google’s consent screen.', 'error');
    else if (result === 'cancelled') showToast('Gmail linking was cancelled.', 'info');
    else showToast('Gmail could not be linked. Please try again.', 'error');
    window.history.replaceState({}, '', '/integrations');
    fetchEmailAccounts();
  }, [routeLocation.search]);

  const fetchEmailAccounts = () => {
    api
      .getEmailAccounts()
      .then((res) => setEmailAccounts(res.accounts || []))
      .catch(() => {});
  };

  useEffect(() => {
    fetchEmailAccounts();
  }, [routeLocation.search]);

  useEffect(() => {
    const closePicker = (event: PointerEvent) => {
      if (!countryPickerRef.current?.contains(event.target as Node)) setCountryPickerOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setCountryPickerOpen(false);
    };
    document.addEventListener('pointerdown', closePicker);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closePicker);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, []);

  const handlePreset = (provider: EmailProviderType) => {
    setEmailProvider(provider);
    switch (provider) {
      case 'gmail_oauth':
        break;
      case 'gmail_app_password':
        setEmailForm((prev) => ({
          ...prev,
          name: 'Personal Gmail',
          host: 'imap.gmail.com',
          port: 993,
        }));
        break;
      case 'outlook':
        setEmailForm((prev) => ({
          ...prev,
          name: 'Outlook / Office 365',
          host: 'outlook.office365.com',
          port: 993,
        }));
        break;
      case 'yahoo':
        setEmailForm((prev) => ({
          ...prev,
          name: 'Yahoo Mail',
          host: 'imap.mail.yahoo.com',
          port: 993,
        }));
        break;
      case 'custom':
        setEmailForm((prev) => ({
          ...prev,
          name: 'Custom IMAP',
          host: '',
          port: 993,
        }));
        break;
    }
  };

  const handleEmailAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emailForm.email || !emailForm.password || !emailForm.host) {
      showToast('Please fill in IMAP host, email address, and password', 'warning');
      return;
    }

    setEmailLoading(true);
    try {
      const res = await api.authEmail(emailForm);
      showToast(res.message || 'Email account linked successfully!', 'success');
      setEmailForm((prev) => ({ ...prev, password: '' }));
      fetchEmailAccounts();
    } catch (err: any) {
      showToast(friendlyError(err, 'Email authentication failed'), 'error');
    } finally {
      setEmailLoading(false);
    }
  };

  const handleEmailScanNow = async () => {
    setEmailScanning(true);
    try {
      const res = await api.scanEmailNow();
      showToast(
        res.message || `Scan completed! Found ${res.found_count} meeting(s).`,
        'success'
      );
      fetchEmailAccounts();
    } catch (err: any) {
      showToast(friendlyError(err, 'Email scan failed'), 'error');
    } finally {
      setEmailScanning(false);
    }
  };

  const handleDeleteEmailAccount = async (id: number) => {
    if (!window.confirm('Are you sure you want to disconnect this email account?')) return;
    try {
      await api.deleteEmailAccount(id);
      setEmailAccounts((prev) => prev.filter((a) => a.id !== id));
      showToast('Email account disconnected', 'info');
    } catch (err: any) {
      showToast(friendlyError(err, 'Failed to remove email account'), 'error');
    }
  };

  const handlePairSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!validPhone) {
      showToast('Enter a valid mobile number for the selected country.', 'warning');
      return;
    }
    setSubmittedPhone(normalizedPhone);
    void pairWa(normalizedPhone, pairingCountry.iso, pairingCountry.name, pairingCountry.dialCode, pairingNationalNumber);
  };

  const formatScannedTime = (rawTime?: string | null, displayTime?: string | null) => {
    if (displayTime) return displayTime;
    if (!rawTime) return '';
    try {
      const cleanStr = rawTime.replace(' ', 'T').split('.')[0];
      const dt = new Date(cleanStr);
      if (isNaN(dt.getTime())) {
        return rawTime.substring(0, 16);
      }
      const now = new Date();
      const isToday = dt.toDateString() === now.toDateString();
      const timeStr = dt.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', hour12: true });
      if (isToday) {
        return `Today at ${timeStr}`;
      }
      const yesterday = new Date();
      yesterday.setDate(yesterday.getDate() - 1);
      if (yesterday.toDateString() === dt.toDateString()) {
        return `Yesterday at ${timeStr}`;
      }
      const dateStr = dt.toLocaleDateString([], { month: 'short', day: 'numeric' });
      return `${dateStr} at ${timeStr}`;
    } catch {
      return rawTime.substring(0, 16);
    }
  };

  return (
    <div className="cue-page space-y-5">
      <PageHeader
        eyebrow="Message sources"
        title="Connected accounts"
        description="Connect WhatsApp or email."
        icon={Link2}
        tone="sage"
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* WhatsApp Card */}
        <section className="relative space-y-4 overflow-hidden rounded-2xl bg-[#10251f] p-4 text-white shadow-lg shadow-emerald-950/10 sm:space-y-5 sm:rounded-[1.75rem] sm:p-6" aria-label="WhatsApp linking">
          <div className="pointer-events-none absolute -right-14 -top-16 h-44 w-44 rounded-full bg-emerald-400/10" />
          <div className="flex items-center justify-between gap-3">
            <div className="relative flex items-center gap-3"><div className="grid h-11 w-11 place-items-center rounded-2xl bg-[#25D366] text-white shadow-lg shadow-emerald-950/20"><WhatsAppIcon className="h-6 w-6" title="WhatsApp" /></div><div><p className="text-[10px] font-bold uppercase tracking-[0.18em] text-emerald-300">Message source</p><h2 className="text-base font-black">WhatsApp</h2></div></div>
            <span className={`relative text-xs font-semibold rounded-full px-3 py-1 ${waStatus.connected ? 'bg-emerald-300 text-emerald-950' : 'bg-white/10 text-slate-200'}`}>
              {waLoading ? 'Checking connection…' : waStatus.connected ? 'Connected' : waStatus.daemon_status === 'unavailable' ? 'Connection unavailable' : waConnectionProgress ? (waFinishingSetup ? 'Finishing setup…' : 'Starting WhatsApp…') : waPendingAction === 'pair' ? 'Requesting code' : waStatus.daemon_status === 'pairing_failed' ? 'Pairing failed' : waStatus.daemon_status === 'error' && !waStatus.alive ? 'Connection unavailable' : waStatus.daemon_running || waStatus.alive ? 'Ready to link' : 'Not connected'}
            </span>
          </div>
          {waError && <div role="alert" className="relative rounded-xl border border-rose-300/30 bg-rose-400/10 p-3 text-sm text-rose-100">{waError}</div>}
          {waStatus.daemon_status === 'unavailable' ? (
            <div className="relative space-y-2 text-sm text-slate-300">
              <p>WhatsApp linking is unavailable on this server. Contact the Cue administrator to check the connection service.</p>
            </div>
          ) : waStatus.connected ? (
            <div className="space-y-4">
              <p className="text-sm text-slate-300">Listening for new messages.</p>
              <div className="flex gap-3">
                <button type="button" title="Restart the message listener and reuse your saved WhatsApp login" onClick={() => { void restartWa(); }} disabled={waActionLoading || !!waPendingAction} className="px-4 py-2 rounded-xl bg-slate-100 text-slate-800 text-sm font-semibold disabled:opacity-50">Restart listener</button>
                <button type="button" title="Stop listening and remove the saved WhatsApp login from Cue" onClick={() => { void disconnectWa(); }} disabled={waActionLoading || !!waPendingAction} className="px-4 py-2 rounded-xl bg-rose-50 text-rose-700 text-sm font-semibold disabled:opacity-50">Disconnect &amp; unlink</button>
              </div>
            </div>
          ) : (
            waConnectionProgress ? (
              <div role="status" aria-live="polite" className="relative flex min-h-72 flex-col items-center justify-center rounded-2xl border border-emerald-300/20 bg-white/10 px-6 py-10 text-center">
                <div className="grid h-14 w-14 place-items-center rounded-full bg-emerald-300/15 text-emerald-300">
                  <Loader2 className="h-7 w-7 animate-spin" />
                </div>
                <h3 className="mt-5 text-lg font-black">
                  {waRestoring ? 'Restoring WhatsApp connection…' : waFinishingSetup ? 'Finishing WhatsApp setup…' : 'Starting WhatsApp…'}
                </h3>
                <p className="mt-2 max-w-sm text-sm text-slate-200">
                  {friendlyError(waStatus.status_detail, 'WhatsApp is preparing your connection.')}
                </p>
                <p className="mt-4 max-w-sm text-xs text-slate-400">This can take up to three minutes. Keep this page open.</p>
              </div>
            ) : <>
              {waStatus.has_saved && !waStatus.qr_image && !waLinking && (
                <div className="relative rounded-2xl border border-emerald-300/20 bg-emerald-300/10 p-4">
                  <p className="text-sm font-bold text-emerald-100">Saved WhatsApp connection found</p>
                  <p className="mt-1 text-xs text-slate-300">Try restoring it. If you unlinked Cue on your phone or restoration fails, forget this connection and link again.</p>
                  <button type="button" onClick={() => { void restartWa(); }} disabled={waActionLoading || !!waPendingAction} className="mt-3 rounded-xl bg-emerald-300 px-4 py-2 text-sm font-bold text-emerald-950 disabled:opacity-50">Restore connection</button>
                  <button type="button" onClick={() => { void disconnectWa(); }} disabled={waActionLoading || !!waPendingAction} className="ml-2 mt-3 rounded-xl bg-white/10 px-4 py-2 text-sm font-bold text-white disabled:opacity-50">Forget saved connection</button>
                </div>
              )}
              <div className="relative flex gap-2 rounded-xl bg-white/10 p-1" role="tablist" aria-label="Linking method">
                <button type="button" role="tab" aria-selected={waTab === 'qr'} onClick={() => setWaTab('qr')} className={`flex-1 rounded-lg py-2 text-sm font-semibold ${waTab === 'qr' ? 'bg-emerald-300 text-emerald-950 shadow-sm' : 'text-slate-300'}`}>Scan QR</button>
                <button type="button" role="tab" aria-selected={waTab === 'code'} onClick={() => setWaTab('code')} className={`flex-1 rounded-lg py-2 text-sm font-semibold ${waTab === 'code' ? 'bg-emerald-300 text-emerald-950 shadow-sm' : 'text-slate-300'}`}>Use phone number</button>
              </div>
              {waTab === 'qr' ? (
                <div className="space-y-4 text-center">
                  <p className="text-sm text-slate-300">Scan from WhatsApp → Linked devices.</p>
                  <div className="mx-auto flex h-56 w-56 items-center justify-center rounded-2xl border border-white/10 bg-white p-3 text-slate-600" aria-live="polite">
                    {waPendingAction === 'qr' || waPendingAction === 'restart' ? (
                      <div role="status" className="space-y-3 text-sm text-teal-700"><Loader2 className="mx-auto h-8 w-8 animate-spin" /><p>{waPendingAction === 'restart' ? 'Restoring saved WhatsApp session…' : 'Generating QR code…'}</p><p className="text-xs">{friendlyError(waStatus.status_detail, waPendingAction === 'restart' ? 'No new scan is normally required.' : 'Waiting for WhatsApp to open.')}</p></div>
                    ) : waStatus.qr_image ? (
                      <img src={waStatus.qr_image} alt="WhatsApp QR code" className="h-full w-full object-contain" />
                    ) : <p className="text-sm text-slate-500">Generate a QR code to begin.</p>}
                  </div>
                  <div className="flex justify-center gap-3">
                    <button type="button" onClick={() => { void connectWa(); }} disabled={waActionLoading || !!waPendingAction} className="rounded-xl bg-emerald-300 px-4 py-2 text-sm font-bold text-emerald-950 disabled:opacity-50">{waPendingAction === 'restart' ? 'Restoring session…' : waPendingAction === 'qr' ? 'Generating QR code…' : 'Generate QR'}</button>
                    <button type="button" onClick={() => { void connectWa(); }} disabled={!waStatus.qr_image || waActionLoading || !!waPendingAction} className="rounded-xl bg-white/10 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">Refresh</button>
                  </div>
                </div>
              ) : (
                <form onSubmit={handlePairSubmit} className="relative space-y-4 rounded-2xl bg-white p-5 text-slate-900">
                  <div><label className="block text-sm font-bold" htmlFor="wa-phone">Your WhatsApp number</label><p className="mt-1 text-xs text-slate-500">Choose a country, then enter the number as you normally write it locally.</p></div>
                  <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)] gap-2">
                    <div className="relative min-w-0" ref={countryPickerRef}>
                      <button type="button" id="wa-country" aria-haspopup="listbox" aria-expanded={countryPickerOpen} onClick={() => setCountryPickerOpen((open) => !open)} disabled={waPendingAction === 'pair'} className="flex h-full w-full min-w-0 items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-left outline-none transition hover:bg-white focus:border-emerald-500 focus:bg-white focus:ring-4 focus:ring-emerald-500/10 disabled:opacity-50">
                        <img src={flagUrl(selectedCountry.iso)} alt="" className="h-5 w-7 flex-none rounded-sm object-cover shadow-sm" />
                        <span className="min-w-0 flex-1 truncate text-xs font-bold">{selectedCountry.name}</span>
                        <span className="flex-none text-xs font-semibold text-slate-500">+{selectedCountry.dialCode}</span>
                        <ChevronDown className={`h-4 w-4 flex-none text-slate-400 transition ${countryPickerOpen ? 'rotate-180' : ''}`} />
                      </button>
                      {countryPickerOpen && (
                        <div className="absolute left-0 top-full z-40 mt-2 w-[min(22rem,calc(100vw-4rem))] overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl" role="listbox" aria-label="Country calling code">
                          <div className="relative border-b border-slate-100 p-2">
                            <Search className="absolute left-5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                            <input autoFocus value={countrySearch} onChange={(event) => setCountrySearch(event.target.value)} placeholder="Search country or code" className="w-full rounded-xl bg-slate-50 py-2.5 pl-9 pr-3 text-xs font-semibold outline-none focus:ring-2 focus:ring-emerald-500/20" />
                          </div>
                          <div className="max-h-64 overflow-y-auto p-2">
                            {filteredCountries.map((country) => (
                              <button key={country.iso} type="button" role="option" aria-selected={country.iso === phoneCountry} onClick={() => { setPhoneCountry(country.iso); setSubmittedPhone(''); setCountryPickerOpen(false); setCountrySearch(''); }} className={`flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left text-xs transition ${country.iso === phoneCountry ? 'bg-emerald-50 text-emerald-900' : 'text-slate-700 hover:bg-slate-50'}`}>
                                <img loading="lazy" src={flagUrl(country.iso)} alt="" className="h-4 w-6 flex-none rounded-sm object-cover shadow-sm" />
                                <span className="min-w-0 flex-1 truncate font-semibold">{country.name}</span>
                                <span className="font-bold text-slate-500">+{country.dialCode}</span>
                              </button>
                            ))}
                            {filteredCountries.length === 0 && <p className="px-3 py-6 text-center text-xs text-slate-500">No matching country</p>}
                          </div>
                        </div>
                      )}
                    </div>
                    <input id="wa-phone" type="tel" inputMode="tel" autoComplete="tel-national" value={phoneNumber} onChange={(e) => { setPhoneNumber(e.target.value); setSubmittedPhone(''); }} placeholder="080 1234 5678" disabled={waPendingAction === 'pair'} className="min-w-0 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-3 text-sm font-semibold outline-none transition focus:border-emerald-500 focus:bg-white focus:ring-4 focus:ring-emerald-500/10" />
                  </div>
                  {phoneNumber && validPhone && <div className="rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-800" aria-live="polite">Cue will request a code for <strong>{normalizedPhone}</strong></div>}
                  <button type="submit" disabled={!validPhone || waActionLoading || !!waPendingAction} className="w-full rounded-xl bg-emerald-600 px-4 py-3 text-sm font-extrabold text-white disabled:opacity-40">{waPendingAction === 'pair' && submittedPhone ? 'Getting your code…' : 'Get pairing code'}</button>
                  {waPendingAction === 'pair' && submittedPhone && <div role="status" className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-sm font-semibold text-emerald-800"><Loader2 className="h-5 w-5 animate-spin" />Waiting for WhatsApp…</div>}
                  {waStatus.pairing_code && <div className="rounded-2xl bg-slate-950 p-5 text-center" aria-live="polite"><p className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-300">Enter on your phone</p><p aria-label={`WhatsApp pairing code ${waStatus.pairing_code}`} className="mt-3 font-mono text-3xl font-black tracking-[0.2em] text-white">{waStatus.pairing_code}</p><p className="mt-3 text-xs text-slate-400">WhatsApp → Linked devices → Link with phone number</p></div>}
                </form>
              )}
              {waPendingAction === 'disconnect' && <p role="status" className="text-sm text-slate-300">Disconnecting WhatsApp…</p>}
            </>
          )}
        </section>

        {/* Email IMAP Accounts Card */}
        <section className="rounded-2xl bg-white p-6 shadow-sm space-y-5">
          {/* Card Header */}
          <div className="flex items-center justify-between pb-4 border-b border-slate-100">
            <div className="flex items-center gap-3">
              <div className="w-11 h-11 rounded-2xl bg-[#EA4335] text-white border border-red-500/10 shadow-sm flex items-center justify-center">
                <EmailIcon className="h-6 w-6" title="Email" />
              </div>
              <div>
                <h2 className="text-base font-extrabold text-slate-900">Email</h2>
                <p className="hidden text-xs text-slate-500 sm:block">Connect Gmail or another inbox.</p>
              </div>
            </div>

            {emailAccounts.length > 0 && (
              <button
                type="button"
                onClick={handleEmailScanNow}
                disabled={emailScanning}
                className="px-3 py-1.5 rounded-xl bg-white hover:bg-rose-50 text-rose-700 border border-rose-200 font-bold text-xs flex items-center gap-1.5 transition-all"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${emailScanning ? 'animate-spin' : ''}`} />
                <span>{emailScanning ? 'Scanning...' : 'Scan Now'}</span>
              </button>
            )}
          </div>

          {/* Preset Buttons */}
          <div className="space-y-1.5">
            <div className="text-xs font-bold text-slate-700">Connect a provider:</div>
            <div className="flex gap-2 flex-wrap">
              {[
                { id: 'gmail_oauth', label: 'Gmail (Google OAuth)' },
                { id: 'gmail_app_password', label: 'Gmail (App Password)' },
                { id: 'outlook', label: 'Outlook / 365' },
                { id: 'yahoo', label: 'Yahoo Mail' },
                { id: 'custom', label: 'Custom IMAP' },
              ].map((p) => (
                <button
                  type="button"
                  key={p.id}
                  onClick={() => handlePreset(p.id as EmailProviderType)}
                  className={`px-2.5 py-1 rounded-full text-xs font-semibold border transition-all ${
                    emailProvider === p.id
                      ? 'border-[#EA4335] bg-[#EA4335] text-white shadow-sm'
                      : 'border-rose-100 bg-white text-slate-700 hover:bg-rose-100'
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          {/* Email Setup */}
          {emailProvider === 'gmail_oauth' ? (
            <div className="rounded-2xl border border-rose-100 bg-white p-5 text-center shadow-sm space-y-3">
              <div className="mx-auto grid h-12 w-12 place-items-center rounded-2xl bg-rose-50 text-[#EA4335]">
                <EmailIcon className="h-6 w-6" title="Gmail" />
              </div>
              <h3 className="text-sm font-black text-slate-900">Connect your Gmail inbox</h3>
              <p className="mx-auto max-w-md text-xs text-slate-500">
                Read permission is required so Cue can detect events in your messages. Allow read access on Google’s consent screen to finish linking. Your password stays with Google.
              </p>

              <div className="rounded-xl border border-amber-200 bg-amber-50/80 p-3 text-left text-xs text-amber-900 space-y-1">
                <div className="flex items-center gap-1.5 font-bold text-amber-950">
                  <Info className="h-4 w-4 text-amber-600 flex-none" />
                  <span>Academic Test Deployment Notice</span>
                </div>
                <p className="leading-relaxed">
                  During evaluation, if Google displays <em>“Google hasn’t verified this app”</em>, proceed by selecting <strong>Advanced → Go to Cue (unsafe)</strong>.
                </p>
                <p className="leading-relaxed text-amber-800">
                  Google requires testing accounts to be added as authorized <strong>Test Users</strong> in Google Cloud Console. If your account is not yet on the test user list, select <strong>Gmail (App Password)</strong> above.
                </p>
              </div>

              <button
                type="button"
                onClick={handleGoogleConnect}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#101b2d] px-4 py-3 text-sm font-black text-white shadow-md shadow-slate-900/15 transition hover:bg-slate-800"
              >
                <EmailIcon className="h-4 w-4" title="Gmail" />
                Continue with Gmail
              </button>

              <div className="pt-1 text-xs text-slate-500">
                Prefer to connect using an App Password instead?{' '}
                <button
                  type="button"
                  onClick={() => handlePreset('gmail_app_password')}
                  className="font-bold text-[#EA4335] hover:underline"
                >
                  Use Gmail App Password &rarr;
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleEmailAuth} className="space-y-3 pt-1">
              {emailProvider === 'gmail_app_password' && (
                <div className="rounded-xl border border-rose-100 bg-rose-50/70 p-3 text-xs text-rose-950 space-y-1">
                  <div className="flex items-center gap-1.5 font-bold">
                    <KeyRound className="h-4 w-4 text-[#EA4335] flex-none" />
                    <span>Gmail App Password Setup</span>
                  </div>
                  <p className="leading-relaxed text-slate-600">
                    To connect Gmail without OAuth, generate a 16-character App Password at{' '}
                    <a
                      href="https://myaccount.google.com/apppasswords"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-bold text-[#EA4335] underline underline-offset-2 hover:text-red-700 inline-flex items-center gap-0.5"
                    >
                      myaccount.google.com/apppasswords
                      <ExternalLink className="h-3 w-3 inline" />
                    </a>
                    . <em>(Requires 2-Step Verification enabled on your Google Account)</em>.
                  </p>
                </div>
              )}

              {emailProvider === 'outlook' && (
                <div className="rounded-xl border border-blue-100 bg-blue-50/70 p-3 text-xs text-blue-950 space-y-1">
                  <div className="flex items-center gap-1.5 font-bold">
                    <KeyRound className="h-4 w-4 text-blue-600 flex-none" />
                    <span>Outlook / Microsoft 365 Setup</span>
                  </div>
                  <p className="leading-relaxed text-slate-600">
                    If your Outlook or Microsoft 365 account supports IMAP App Passwords, generate one in its account security settings before connecting.
                  </p>
                </div>
              )}

              {emailProvider === 'yahoo' && (
                <div className="rounded-xl border border-purple-100 bg-purple-50/70 p-3 text-xs text-purple-950 space-y-1">
                  <div className="flex items-center gap-1.5 font-bold">
                    <KeyRound className="h-4 w-4 text-purple-600 flex-none" />
                    <span>Yahoo Mail Setup</span>
                  </div>
                  <p className="leading-relaxed text-slate-600">
                    Generate a Yahoo App Password in Account Security → Manage App Passwords before connecting.
                  </p>
                </div>
              )}

              {emailProvider === 'custom' && (
                <div className="rounded-xl border border-slate-100 bg-slate-50/80 p-3 text-xs text-slate-700 space-y-1">
                  <div className="flex items-center gap-1.5 font-bold text-slate-900">
                    <KeyRound className="h-4 w-4 text-slate-600 flex-none" />
                    <span>Custom IMAP Setup</span>
                  </div>
                  <p className="leading-relaxed text-slate-500">
                    Enter your mail provider’s SSL IMAP host (typically port 993) and credentials supported by that provider.
                  </p>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-bold text-slate-700 mb-1">
                    IMAP Server Host
                  </label>
                  <input
                    type="text"
                    value={emailForm.host}
                    onChange={(e) => setEmailForm({ ...emailForm, host: e.target.value })}
                    placeholder={
                      emailProvider === 'gmail_app_password'
                        ? 'imap.gmail.com'
                        : emailProvider === 'outlook'
                        ? 'outlook.office365.com'
                        : emailProvider === 'yahoo'
                        ? 'imap.mail.yahoo.com'
                        : 'imap.example.com'
                    }
                    className="w-full bg-white text-xs p-2.5 rounded-xl border border-rose-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none font-mono"
                    required
                  />
                </div>

                <div>
                  <label className="block text-[11px] font-bold text-slate-700 mb-1">
                    Port
                  </label>
                  <input
                    type="number"
                    value={emailForm.port}
                    onChange={(e) =>
                      setEmailForm({ ...emailForm, port: parseInt(e.target.value) || 993 })
                    }
                    className="w-full bg-white text-xs p-2.5 rounded-xl border border-rose-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none font-mono"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-bold text-slate-700 mb-1">
                  Email Address
                </label>
                <input
                  type="email"
                  value={emailForm.email}
                  onChange={(e) => setEmailForm({ ...emailForm, email: e.target.value })}
                  placeholder={
                    emailProvider === 'gmail_app_password'
                      ? 'name@gmail.com'
                      : emailProvider === 'outlook'
                      ? 'name@outlook.com'
                      : emailProvider === 'yahoo'
                      ? 'name@yahoo.com'
                      : 'name@example.com'
                  }
                  className="w-full bg-white text-xs p-2.5 rounded-xl border border-rose-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none"
                  required
                />
              </div>

              <div>
                <label className="block text-[11px] font-bold text-slate-700 mb-1">
                  App Password / Password
                </label>
                <div className="relative">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={emailForm.password}
                    onChange={(e) => setEmailForm({ ...emailForm, password: e.target.value })}
                    placeholder="16-character app password (e.g. abcd efgh ijkl mnop)"
                    className="w-full bg-white text-xs p-2.5 pr-9 rounded-xl border border-rose-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none"
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
                <p className="mt-1 text-[11px] text-slate-400">
                  {emailProvider === 'gmail_app_password'
                    ? 'Use the 16-character App Password generated from your Google Account security settings.'
                    : 'Use a dedicated app password generated in your account security settings.'}
                </p>
              </div>

              <button
                type="submit"
                disabled={emailLoading}
                className="w-full py-2.5 rounded-xl bg-[#101b2d] hover:bg-slate-800 text-white font-black text-xs shadow-md shadow-slate-900/15 transition-all flex items-center justify-center gap-2 disabled:opacity-50"
              >
                {emailLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ShieldCheck className="w-3.5 h-3.5" />}
                <span>
                  {emailLoading
                    ? 'Authenticating...'
                    : emailProvider === 'gmail_app_password'
                    ? 'Link Gmail Account'
                    : emailProvider === 'outlook'
                    ? 'Link Outlook Account'
                    : emailProvider === 'yahoo'
                    ? 'Link Yahoo Account'
                    : 'Link Email Account'}
                </span>
              </button>

              {emailProvider === 'gmail_app_password' && (
                <div className="pt-1 text-center text-xs text-slate-500">
                  Want one-click Google sign-in instead?{' '}
                  <button
                    type="button"
                    onClick={() => handlePreset('gmail_oauth')}
                    className="font-bold text-[#EA4335] hover:underline"
                  >
                    Switch to Google OAuth &rarr;
                  </button>
                </div>
              )}
            </form>
          )}

          {/* Connected Email Accounts List */}
          {emailAccounts.length > 0 && (
            <div className="pt-3 border-t border-slate-100 space-y-2">
              <div className="text-xs font-bold text-slate-700">Linked Accounts:</div>
              {emailAccounts.map((acc) => (
                <div
                  key={acc.id}
                  className="p-3 rounded-2xl bg-white border border-rose-100 flex items-center justify-between gap-3 text-xs"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="grid h-9 w-9 flex-none place-items-center rounded-xl bg-rose-50 text-[#EA4335]"><EmailIcon className="h-5 w-5" title="Email" /></div>
                    <div className="min-w-0">
                      <div className="font-bold text-slate-900 truncate">{acc.email}</div>
                      <div className="text-[11px] text-slate-400 truncate">
                        {acc.auth_type === 'google' ? 'Google OAuth' : `${acc.host}:${acc.port}`} &bull; {acc.last_scanned_at ? `Scanned ${formatScannedTime(acc.last_scanned_at, acc.last_scanned_display)}` : 'Active'}
                      </div>
                    </div>
                  </div>

                  <button
                    onClick={() => handleDeleteEmailAccount(acc.id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
