import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Calendar,
  Bell,
  Shield,
  Smartphone,
  Laptop,
  Zap,
  Sparkles,
  ArrowRight,
  CheckCircle2,
  Lock,
  RefreshCw,
  Clock,
  ChevronDown,
  ChevronUp,
  Sliders,
  Users,
  MessageSquare,
  Volume2,
  Inbox,
  ShieldCheck,
  Globe,
} from 'lucide-react';
import { CueLogo } from '../components/CueLogo';
import { CueAbout } from '../components/CueAbout';
import { WhatsAppIcon, EmailIcon } from '../components/ChannelIcon';
import { useAuth } from '../hooks/useAuth';
import { isStandaloneApp } from '../services/environment';

export const LandingPage: React.FC = () => {
  const { user, loading } = useAuth();
  const navigate = useNavigate();

  // If running inside Android Capacitor, Windows Companion, or standalone PWA,
  // bypass marketing landing page completely and jump directly to app.
  useEffect(() => {
    if (!loading && isStandaloneApp()) {
      if (user) {
        navigate('/dashboard', { replace: true });
      } else {
        navigate('/login', { replace: true });
      }
    }
  }, [user, loading, navigate]);

  // Active FAQ accordion state
  const [openFaq, setOpenFaq] = useState<number | null>(null);

  const toggleFaq = (idx: number) => {
    setOpenFaq(openFaq === idx ? null : idx);
  };

  const faqs = [
    {
      q: 'Does Cue read or store all my personal WhatsApp chats?',
      a: 'Cue processes messages from sources you connect to detect events using your rules. Gmail scans retrieve eligible message content before deciding whether it matches. Saved message bodies and event excerpts are encrypted by the application; the server can decrypt them to provide Cue’s features. See our Privacy Policy for storage, notifications and deletion details.',
    },
    {
      q: 'How does Cue make sure I never miss an alarm on my phone or computer?',
      a: 'Unlike generic push notifications that easily get lost or dismissed, Cue features native AlarmManager integration on Android with persistent lock-screen audio playback, desktop tray alerts on Windows, and synchronized in-browser chimes. When an alarm rings, it rings with intent until you actively snooze or dismiss it.',
    },
    {
      q: 'What happens if someone reschedules a meeting in a chat?',
      a: 'Cue automatically matches incoming updates with existing events. If a message contains words like "rescheduled to", "postponed", or "moved to", Cue updates your calendar and alarm time automatically or prompts you in your Inbox to confirm the update.',
    },
    {
      q: 'Can I silence an alarm on my computer from my phone?',
      a: 'Yes! Cue features cross-device action synchronization. Whenever an alarm is actively ringing on any client (Windows Companion, Android phone, or web browser), background reconciliation accelerates to 2 seconds. Dismissing or snoozing on one device immediately silences all other ringing screens.',
    },
    {
      q: 'Which email services are supported?',
      a: 'Cue supports Google OAuth for Gmail accounts without storing your email password, as well as IMAP for Outlook, Yahoo, and private domain email providers. Incoming emails are scanned on a lightweight schedule in the background.',
    },
  ];

  if (isStandaloneApp()) {
    return (
      <div className="grid min-h-screen place-items-center bg-[#f7f8f6] text-sm font-bold text-slate-500">
        Loading Cue…
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#fcfdfa] text-slate-900 font-sans selection:bg-teal-500/20 selection:text-teal-900">
      {/* 1. Header / Navigation */}
      <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/85 backdrop-blur-xl transition-all">
        <div className="mx-auto flex h-16 max-w-[1600px] items-center justify-between px-6 sm:px-10 lg:px-16 2xl:px-24">
          <Link to="/" className="flex items-center gap-2">
            <CueLogo markClassName="h-8 w-8" wordClassName="text-slate-950 font-black tracking-tight" />
          </Link>

          {/* Desktop Nav Links */}
          <nav className="hidden md:flex items-center gap-8 text-xs font-bold text-slate-600">
            <a href="#features" className="hover:text-teal-700 transition-colors">Features</a>
            <a href="#how-it-works" className="hover:text-teal-700 transition-colors">How It Works</a>
            <a href="#security" className="hover:text-teal-700 transition-colors">Security</a>
            <a href="#downloads" className="hover:text-teal-700 transition-colors">Apps</a>
            <a href="#about" className="hover:text-teal-700 transition-colors">About</a>
            <a href="#faq" className="hover:text-teal-700 transition-colors">FAQ</a>
          </nav>

          {/* User Auth Buttons */}
          <div className="flex items-center gap-3">
            {user ? (
              <div className="flex items-center gap-3">
                <span className="hidden sm:inline-block text-xs font-semibold text-slate-500">
                  Hi, {user.display_name || user.username}
                </span>
                <Link
                  to="/dashboard"
                  className="inline-flex items-center gap-1.5 rounded-full bg-teal-600 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-teal-700 transition-all"
                >
                  <span>Go to Dashboard</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            ) : (
              <div className="flex items-center gap-2 sm:gap-3">
                <Link
                  to="/login"
                  className="rounded-full px-3.5 py-2 text-xs font-bold text-slate-700 hover:text-slate-950 hover:bg-slate-100 transition-all"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-teal-600 transition-all"
                >
                  <span>Get Started Free</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* 2. Hero Section */}
      <section className="relative overflow-hidden pt-12 pb-20 sm:pt-20 sm:pb-28 lg:pt-24 lg:pb-32">
        <div className="mx-auto max-w-[1600px] px-6 sm:px-10 lg:px-16 2xl:px-24 text-center relative z-10">
          {/* Badge */}
          <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50/80 px-3.5 py-1.5 text-xs font-bold text-teal-900 shadow-xs mb-8">
            <Sparkles className="h-3.5 w-3.5 text-teal-600" />
            <span>Cross-device meeting detection & alarms</span>
          </div>

          {/* Giant Headline */}
          <h1 className="mx-auto max-w-4xl text-3xl sm:text-5xl lg:text-6xl font-black tracking-tight text-slate-950 leading-[1.12]">
            Never miss an event buried in your{' '}
            <span className="text-teal-700">WhatsApp</span> or{' '}
            <span className="text-orange-600">inbox</span> again.
          </h1>

          {/* Subtitle */}
          <p className="mx-auto mt-6 max-w-2xl text-base sm:text-lg text-slate-600 leading-relaxed font-medium">
            Cue continuously scans your messages in the background, extracts meetings and deadlines using rule-based text processing, and rings unmissable alarms across your devices before they start.
          </p>

          {/* CTA Row */}
          <div className="mt-8 sm:mt-10 flex flex-wrap items-center justify-center gap-3 sm:gap-4">
            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-2xl bg-teal-600 px-6 py-3.5 text-sm font-black text-white shadow-lg shadow-teal-600/25 hover:bg-teal-700 hover:scale-[1.01] transition-all"
              >
                <span>Open Dashboard</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 rounded-2xl bg-teal-600 px-6 py-3.5 text-sm font-black text-white shadow-lg shadow-teal-600/25 hover:bg-teal-700 hover:scale-[1.01] transition-all"
                >
                  <span>Create Free Account</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-6 py-3.5 text-sm font-bold text-slate-800 shadow-xs hover:bg-slate-50 transition-all"
                >
                  <span>Sign In</span>
                </Link>
              </>
            )}
            <Link
              to="/download"
              className="inline-flex items-center gap-2 rounded-2xl border border-slate-200/80 bg-slate-50/60 px-5 py-3.5 text-sm font-semibold text-slate-700 hover:bg-slate-100 transition-all"
            >
              <Smartphone className="h-4 w-4 text-slate-500" />
              <span>Get Android & Windows Apps</span>
            </Link>
          </div>

          {/* Trust Guarantees */}
          <div className="mt-10 flex flex-wrap items-center justify-center gap-6 text-xs font-semibold text-slate-500">
            <span className="flex items-center gap-1.5">
              <Lock className="h-3.5 w-3.5 text-emerald-600" /> Per-user message encryption at rest
            </span>
            <span className="flex items-center gap-1.5">
              <Zap className="h-3.5 w-3.5 text-amber-500" /> Zero browser overhead WhatsApp socket
            </span>
            <span className="flex items-center gap-1.5">
              <RefreshCw className="h-3.5 w-3.5 text-teal-600" /> Real-time cross-device silence sync
            </span>
          </div>

          {/* 3. Hero Visual Mockup: The 3-Step Transformation */}
          <div className="mx-auto mt-14 max-w-6xl rounded-3xl border border-slate-200/80 bg-white p-4 sm:p-8 shadow-xl shadow-slate-200/40">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-left">
              {/* Step 1: Chat Received */}
              <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-4 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-900">
                      <WhatsAppIcon className="h-3 w-3 text-[#25D366]" /> Chat Captured
                    </span>
                    <span className="text-[10px] font-mono text-slate-400">10:42 AM</span>
                  </div>
                  <div className="rounded-xl bg-white p-3 border border-slate-200/60 shadow-xs">
                    <div className="text-[11px] font-bold text-slate-800">Sarah (Course Rep)</div>
                    <div className="mt-1 text-xs text-slate-700 leading-relaxed font-sans">
                      "Hey everyone, project defense rehearsal is scheduled for <span className="bg-amber-100 text-amber-900 font-semibold px-1 rounded">tomorrow at 3:00 PM</span> in Conference Hall B."
                    </div>
                  </div>
                </div>
                <div className="mt-4 text-[11px] font-bold text-slate-400 flex items-center gap-1">
                  <span>1. Automatic message capture</span>
                </div>
              </div>

              {/* Step 2: Extracted Event */}
              <div className="rounded-2xl border border-teal-200/80 bg-teal-50/40 p-4 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <span className="inline-flex items-center gap-1 rounded-full bg-teal-100 px-2 py-0.5 text-[10px] font-bold text-teal-900">
                      <Sparkles className="h-3 w-3 text-teal-700" /> Extracted by Cue
                    </span>
                    <span className="text-[10px] font-bold text-teal-700">High Confidence</span>
                  </div>
                  <div className="rounded-xl bg-white p-3 border border-teal-200 shadow-xs">
                    <div className="text-xs font-black text-slate-900">Project Defense Rehearsal</div>
                    <div className="mt-1.5 space-y-1 text-[11px] text-slate-600">
                      <div className="flex items-center gap-1.5 text-teal-800 font-bold">
                        <Clock className="h-3 w-3" /> Tomorrow at 3:00 PM
                      </div>
                      <div className="text-slate-500">📍 Conference Hall B</div>
                      <div className="text-[10px] text-slate-400">From Sarah in Course Rep</div>
                    </div>
                  </div>
                </div>
                <div className="mt-4 text-[11px] font-bold text-teal-700 flex items-center gap-1">
                  <span>2. Structured calendar item</span>
                </div>
              </div>

              {/* Step 3: Alarm Rings */}
              <div className="rounded-2xl border border-slate-900 bg-slate-900 text-white p-4 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/20 px-2 py-0.5 text-[10px] font-bold text-rose-300">
                      <Volume2 className="h-3 w-3 text-rose-400 animate-pulse" /> Alarm Ringing
                    </span>
                    <span className="text-[10px] font-mono text-slate-400">2:45 PM (15m before)</span>
                  </div>
                  <div className="rounded-xl bg-white/10 p-3 border border-white/10 backdrop-blur-xs">
                    <div className="text-xs font-black text-white">Project Defense Rehearsal</div>
                    <div className="text-[11px] text-slate-300 mt-1">Starting in 15 minutes at Conference Hall B</div>
                    <div className="mt-2.5 flex items-center gap-2">
                      <span className="rounded-lg bg-teal-400 px-2 py-1 text-[10px] font-bold text-slate-950">
                        Dismiss
                      </span>
                      <span className="rounded-lg bg-white/20 px-2 py-1 text-[10px] font-bold text-white">
                        Snooze 5m
                      </span>
                    </div>
                  </div>
                </div>
                <div className="mt-4 text-[11px] font-bold text-teal-300 flex items-center gap-1">
                  <span>3. Unmissable full-screen alarm</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 4. Core Features Section */}
      <section id="features" className="py-20 border-t border-slate-200/80 bg-white">
        <div className="mx-auto max-w-[1600px] px-6 sm:px-10 lg:px-16 2xl:px-24">
          <div className="text-center max-w-2xl mx-auto mb-16">
            <span className="text-xs font-bold uppercase tracking-wider text-teal-700">Core Capabilities</span>
            <h2 className="mt-2 text-3xl sm:text-4xl font-black text-slate-950 tracking-tight">
              Built to keep you on schedule. Never miss a commitment.
            </h2>
            <p className="mt-4 text-sm sm:text-base text-slate-600 font-medium">
              Cue replaces manual calendar entry with automated background ingestion, multi-tier advance alerts, and native device integration.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {/* Feature 1 */}
            <div className="rounded-2xl border border-slate-100 bg-slate-50/50 p-6 hover:border-teal-200 hover:bg-teal-50/20 transition-all">
              <div className="h-10 w-10 rounded-xl bg-teal-100 text-teal-700 flex items-center justify-center mb-4">
                <WhatsAppIcon className="h-5 w-5 text-[#25D366]" />
              </div>
              <h3 className="text-base font-bold text-slate-950">Zero-Browser WhatsApp Socket</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Direct lightweight socket connection with WhatsApp. Operates 24/7 without resource-heavy Chromium browsers, consuming negligible host RAM and surviving server restarts.
              </p>
            </div>

            {/* Feature 2 */}
            <div className="rounded-2xl border border-slate-100 bg-slate-50/50 p-6 hover:border-teal-200 hover:bg-teal-50/20 transition-all">
              <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center mb-4">
                <Lock className="h-5 w-5 text-emerald-700" />
              </div>
              <h3 className="text-base font-bold text-slate-950">Field-Level Per-User Encryption</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Saved message bodies and meeting excerpts are encrypted by the application, and account access controls separate users’ records. Cue’s server processes connected messages to detect events. Read our Privacy Policy for details.
              </p>
            </div>

            {/* Feature 3 */}
            <div className="rounded-2xl border border-slate-100 bg-slate-50/50 p-6 hover:border-teal-200 hover:bg-teal-50/20 transition-all">
              <div className="h-10 w-10 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center mb-4">
                <Bell className="h-5 w-5 text-amber-700" />
              </div>
              <h3 className="text-base font-bold text-slate-950">Persistent Native Alarms</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Full-screen AlarmManager alarms on Android, dedicated desktop notice forms on Windows Companion, and synchronized web audio ensure you never overlook a meeting.
              </p>
            </div>

            {/* Feature 4 */}
            <div className="rounded-2xl border border-slate-100 bg-slate-50/50 p-6 hover:border-teal-200 hover:bg-teal-50/20 transition-all">
              <div className="h-10 w-10 rounded-xl bg-indigo-100 text-indigo-700 flex items-center justify-center mb-4">
                <RefreshCw className="h-5 w-5 text-indigo-700" />
              </div>
              <h3 className="text-base font-bold text-slate-950">Cross-Device Silence Sync</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Silence or snooze on your phone, and your laptop immediately stops ringing within 2 seconds. Seamless bidirectional action propagation across all active clients.
              </p>
            </div>

            {/* Feature 5 */}
            <div className="rounded-2xl border border-slate-100 bg-slate-50/50 p-6 hover:border-teal-200 hover:bg-teal-50/20 transition-all">
              <div className="h-10 w-10 rounded-xl bg-sky-100 text-sky-700 flex items-center justify-center mb-4">
                <Calendar className="h-5 w-5 text-sky-700" />
              </div>
              <h3 className="text-base font-bold text-slate-950">Reschedule & Conflict Merging</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Automatically detects when a meeting is postponed or moved to a new time. Links updates, merges duplicates, and alerts you to same-day scheduling conflicts.
              </p>
            </div>

            {/* Feature 6 */}
            <div className="rounded-2xl border border-slate-100 bg-slate-50/50 p-6 hover:border-teal-200 hover:bg-teal-50/20 transition-all">
              <div className="h-10 w-10 rounded-xl bg-purple-100 text-purple-700 flex items-center justify-center mb-4">
                <Users className="h-5 w-5 text-purple-700" />
              </div>
              <h3 className="text-base font-bold text-slate-950">Caller ID & .vcf Import</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Import your contacts directly via vCard (.vcf) file. Phone numbers in WhatsApp messages automatically resolve to friendly names like "From Dr. Sarah Johnson".
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 5. How It Works Section */}
      <section id="how-it-works" className="py-20 border-t border-slate-200/80 bg-[#f7f8f6]">
        <div className="mx-auto max-w-[1600px] px-6 sm:px-10 lg:px-16 2xl:px-24">
          <div className="text-center max-w-2xl mx-auto mb-16">
            <span className="text-xs font-bold uppercase tracking-wider text-teal-700">Simple Setup</span>
            <h2 className="mt-2 text-3xl sm:text-4xl font-black text-slate-950 tracking-tight">
              Three steps to automated peace of mind
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-100 relative">
              <div className="h-9 w-9 rounded-xl bg-teal-600 text-white font-black text-sm flex items-center justify-center mb-4">
                1
              </div>
              <h3 className="text-base font-extrabold text-slate-900">Connect Channels</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Link your WhatsApp in under 30 seconds via QR code or phone pair code. Connect your Google account or IMAP email.
              </p>
            </div>

            <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-100 relative">
              <div className="h-9 w-9 rounded-xl bg-teal-600 text-white font-black text-sm flex items-center justify-center mb-4">
                2
              </div>
              <h3 className="text-base font-extrabold text-slate-900">Configure Rules & Tiers</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Customize your trigger keywords (e.g. "standup", "lecture", "defense"). Pick your advance warning tier (Gentle, Standard, Intensive, or Custom).
              </p>
            </div>

            <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-100 relative">
              <div className="h-9 w-9 rounded-xl bg-teal-600 text-white font-black text-sm flex items-center justify-center mb-4">
                3
              </div>
              <h3 className="text-base font-extrabold text-slate-900">Relax & Never Miss Out</h3>
              <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                Cue detects meetings as messages arrive. You receive timely advance heads-up alerts and ringing alarms before events start.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 6. Native Apps & Downloads Section */}
      <section id="downloads" className="py-20 border-t border-slate-200/80 bg-white">
        <div className="mx-auto max-w-[1600px] px-6 sm:px-10 lg:px-16 2xl:px-24">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <span className="text-xs font-bold uppercase tracking-wider text-teal-700">Multi-Device Ecosystem</span>
            <h2 className="mt-2 text-3xl sm:text-4xl font-black text-slate-950 tracking-tight">
              Everywhere you work and communicate
            </h2>
            <p className="mt-4 text-sm text-slate-600 font-medium">
              Cue runs seamlessly across web browsers and dedicated native companion apps.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Android Card */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50/60 p-6 flex flex-col justify-between hover:border-teal-200 hover:bg-white transition-all">
              <div>
                <Smartphone className="h-8 w-8 text-emerald-600 mb-3" />
                <h3 className="text-base font-bold text-slate-950">Android APK</h3>
                <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                  Native AlarmManager background scheduler, full-screen lock-screen ringing, and offline snooze controls.
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-slate-200/60">
                <Link to="/download" className="text-xs font-bold text-teal-700 hover:text-teal-900 inline-flex items-center gap-1">
                  <span>Download APK</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>

            {/* Windows Card */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50/60 p-6 flex flex-col justify-between hover:border-teal-200 hover:bg-white transition-all">
              <div>
                <Laptop className="h-8 w-8 text-sky-600 mb-3" />
                <h3 className="text-base font-bold text-slate-950">Windows Desktop</h3>
                <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                  Runs discreetly in the system tray, displays top-level desktop alerts with excerpt context, and rings synchronized alarms.
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-slate-200/60">
                <Link to="/download" className="text-xs font-bold text-teal-700 hover:text-teal-900 inline-flex items-center gap-1">
                  <span>Download Windows App</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>

            {/* Web PWA Card */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50/60 p-6 flex flex-col justify-between hover:border-teal-200 hover:bg-white transition-all">
              <div>
                <Globe className="h-8 w-8 text-indigo-600 mb-3" />
                <h3 className="text-base font-bold text-slate-950">Web & PWA</h3>
                <p className="mt-2 text-xs text-slate-600 leading-relaxed font-medium">
                  Accessible from any modern browser with Web Push notification support and instant installation to your home screen.
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-slate-200/60">
                <Link to="/dashboard" className="text-xs font-bold text-teal-700 hover:text-teal-900 inline-flex items-center gap-1">
                  <span>Launch Web App</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 7. Security Section */}
      <section id="security" className="py-20 border-t border-slate-200/80 bg-slate-900 text-white">
        <div className="mx-auto max-w-[1600px] px-6 sm:px-10 lg:px-16 2xl:px-24">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full bg-teal-400/10 border border-teal-400/20 px-3.5 py-1 text-xs font-bold text-teal-300 mb-6">
                <ShieldCheck className="h-3.5 w-3.5 text-teal-400" />
                <span>Privacy & Security First</span>
              </div>
              <h2 className="text-3xl sm:text-4xl font-black tracking-tight text-white">
                Your private communications stay completely private.
              </h2>
              <p className="mt-4 text-sm text-slate-300 leading-relaxed font-medium">
                Cue is engineered from the ground up to respect user confidentiality. We do not mine your messages, sell advertising, or keep unencrypted copies of your sensitive chats.
              </p>

              <div className="mt-8 space-y-4">
                <div className="flex items-start gap-3">
                  <CheckCircle2 className="h-5 w-5 text-teal-400 shrink-0 mt-0.5" />
                  <div>
                    <h4 className="text-sm font-bold text-white">Per-User Fernet Encryption at Rest</h4>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Message subjects, bodies, and meeting excerpts are encrypted with HMAC-derived keys unique to your user account.
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3">
                  <CheckCircle2 className="h-5 w-5 text-teal-400 shrink-0 mt-0.5" />
                  <div>
                    <h4 className="text-sm font-bold text-white">No Full History Backlogs</h4>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Cue does not sync or read your historical chat backups. It listens only to incoming messages from the moment you link your account.
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3">
                  <CheckCircle2 className="h-5 w-5 text-teal-400 shrink-0 mt-0.5" />
                  <div>
                    <h4 className="text-sm font-bold text-white">Instant Data Reset</h4>
                    <p className="text-xs text-slate-400 mt-0.5">
                      You can wipe all messages, meetings, and scheduled alarms in a single click anytime from Settings.
                    </p>
                  </div>
                </div>
              </div>
            </div>

            <div className="rounded-3xl border border-white/10 bg-white/5 p-6 sm:p-8 backdrop-blur-md">
              <div className="rounded-2xl border border-white/10 bg-slate-950 p-6 font-mono text-xs text-slate-300 space-y-3">
                <div className="flex items-center justify-between border-b border-white/10 pb-3 text-slate-400">
                  <span>Cryptographic Isolation</span>
                  <span className="text-teal-400 font-bold">256-bit AES-CBC</span>
                </div>
                <div>
                  <span className="text-slate-500">// Encrypted Row at Rest</span>
                  <div className="text-teal-300 break-all text-[11px] mt-1">
                    cue:msg:v1:42:gAAAAABqyrRBb9...
                  </div>
                </div>
                <div className="pt-2 border-t border-white/10">
                  <span className="text-slate-500">// In-Memory Verified Decryption</span>
                  <div className="text-white text-xs mt-1">
                    "Meeting tomorrow at 3:00 PM with Dr. Sarah"
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 8. About & Creator Attribution */}
      <section id="about" className="py-16 border-t border-slate-200/80 bg-slate-50/50">
        <div className="mx-auto max-w-[1600px] px-6 sm:px-10 lg:px-16 2xl:px-24">
          <div className="rounded-3xl border border-slate-200/80 bg-white p-6 sm:p-10 shadow-xs flex flex-col md:flex-row items-center justify-between gap-6">
            <div className="flex items-center gap-5">
              <div className="w-14 h-14 shrink-0 rounded-2xl bg-[#101b2d] text-teal-300 font-black text-xl flex items-center justify-center shadow-md">
                JO
              </div>
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-teal-700">Project & Creator</span>
                <h3 className="text-lg font-black text-slate-950">Jibril Olajuwon Olajire</h3>
                <p className="text-xs text-slate-600 font-medium mt-0.5">
                  Department of Computer Science &bull; Lagos State University
                </p>
              </div>
            </div>
            <div className="text-xs text-slate-500 font-medium max-w-md text-center md:text-right">
              Cue turns meeting details in messages into reviewable reminders. Designed and built by Jibril Olajuwon Olajire at Lagos State University.
            </div>
          </div>
        </div>
      </section>

      {/* 9. FAQ Section */}
      <section id="faq" className="py-20 border-t border-slate-200/80 bg-white">
        <div className="mx-auto max-w-5xl px-6 sm:px-10 lg:px-16">
          <div className="text-center mb-14">
            <span className="text-xs font-bold uppercase tracking-wider text-teal-700">Got Questions?</span>
            <h2 className="mt-2 text-3xl font-black text-slate-950 tracking-tight">
              Frequently Asked Questions
            </h2>
          </div>

          <div className="space-y-3">
            {faqs.map((faq, idx) => {
              const isOpen = openFaq === idx;
              return (
                <div
                  key={idx}
                  className="rounded-2xl border border-slate-200/80 bg-slate-50/50 overflow-hidden transition-all"
                >
                  <button
                    type="button"
                    onClick={() => toggleFaq(idx)}
                    className="w-full flex items-center justify-between p-5 text-left text-sm font-bold text-slate-900 hover:text-teal-800 transition"
                  >
                    <span>{faq.q}</span>
                    {isOpen ? (
                      <ChevronUp className="h-4 w-4 text-teal-600 shrink-0 ml-4" />
                    ) : (
                      <ChevronDown className="h-4 w-4 text-slate-400 shrink-0 ml-4" />
                    )}
                  </button>
                  {isOpen && (
                    <div className="px-5 pb-5 text-xs text-slate-600 leading-relaxed font-medium border-t border-slate-100 pt-3">
                      {faq.a}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* 10. Bottom CTA Banner */}
      <section className="py-16 bg-teal-800 text-white">
        <div className="mx-auto max-w-5xl px-6 sm:px-10 lg:px-16 text-center">
          <h2 className="text-2xl sm:text-4xl font-black tracking-tight">
            Stop worrying about missed deadlines today.
          </h2>
          <p className="mt-3 text-sm sm:text-base text-teal-100 font-medium max-w-xl mx-auto">
            Connect your WhatsApp or email in seconds and let Cue take care of your schedule.
          </p>
          <div className="mt-8 flex justify-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-2xl bg-white px-6 py-3.5 text-sm font-black text-teal-900 shadow-lg hover:bg-teal-50 transition-all"
              >
                <span>Go to Dashboard</span>
                <ArrowRight className="h-4 w-4 text-teal-700" />
              </Link>
            ) : (
              <Link
                to="/register"
                className="inline-flex items-center gap-2 rounded-2xl bg-white px-6 py-3.5 text-sm font-black text-teal-900 shadow-lg hover:bg-teal-50 transition-all"
              >
                <span>Get Started Free</span>
                <ArrowRight className="h-4 w-4 text-teal-700" />
              </Link>
            )}
          </div>
        </div>
      </section>

      {/* 11. Footer */}
      <footer className="border-t border-slate-200 bg-slate-50 py-12 text-xs text-slate-500 font-medium">
        <div className="mx-auto max-w-[1600px] px-6 sm:px-10 lg:px-16 2xl:px-24 flex flex-col sm:flex-row items-center justify-between gap-6">
          <div className="flex items-center gap-3">
            <CueLogo markClassName="h-6 w-6" wordClassName="text-slate-800 font-bold" />
            <span className="text-slate-300">|</span>
            <span>Cross-device meeting detection & alarms</span>
          </div>

          <div className="flex flex-wrap justify-center items-center gap-6">
            <Link to="/privacy" className="hover:text-slate-900 transition">Privacy Policy</Link>
            <Link to="/terms" className="hover:text-slate-900 transition">Terms of Service</Link>
            <Link to="/download" className="hover:text-slate-900 transition">Download</Link>
            <Link to="/help" className="hover:text-slate-900 transition">Help</Link>
            <Link to="/login" className="hover:text-slate-900 transition">Sign in</Link>
            <Link to="/register" className="hover:text-slate-900 transition">Register</Link>
          </div>

          <div className="text-slate-400">
            &copy; {new Date().getFullYear()} Cue. All rights reserved.
          </div>
        </div>

        <div className="mx-auto max-w-[1600px] px-6 sm:px-10 lg:px-16 2xl:px-24 mt-6 pt-6 border-t border-slate-200/60 flex flex-col sm:flex-row items-center justify-between gap-3 text-[11px] text-slate-500">
          <p>Jibril Olajuwon Olajire · Department of Computer Science · Lagos State University</p>
          <p>© {new Date().getFullYear()} Cue</p>
        </div>
      </footer>
    </div>
  );
};
