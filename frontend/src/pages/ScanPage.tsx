import React from 'react';
import { Link } from 'react-router-dom';
import { ClipboardPaste, ArrowRight } from 'lucide-react';
import { PageHeader } from '../components/PageHeader';
import { QuickScanBox } from '../components/QuickScanBox';

export const ScanPage: React.FC = () => (
  <div className="cue-page mx-auto max-w-4xl space-y-6">
    <PageHeader eyebrow="Add a message" title="Scan message" description="Paste a message from any conversation or email. Cue will look for events and add detected meetings to your Inbox." icon={ClipboardPaste} tone="sage">
      <Link to="/inbox" className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-3 text-sm font-bold text-teal-800 shadow-sm">Open Inbox<ArrowRight className="h-4 w-4" /></Link>
    </PageHeader>
    <QuickScanBox className="!bg-white p-5 sm:p-6" placeholder="Paste the full message here, including its date, time, and location…" />
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="rounded-2xl bg-[#e6f3ef] p-5"><h2 className="text-sm font-bold text-teal-950">A little context helps</h2><p className="mt-2 text-sm leading-6 text-teal-900">Include the event name, date, time, and location. Replace “tomorrow” with a date when copying an older message.</p></div>
      <div className="rounded-2xl bg-white p-5"><h2 className="text-sm font-bold text-slate-900">Want messages checked automatically?</h2><p className="mt-2 text-sm leading-6 text-slate-500">Connect email or WhatsApp and keep pasting messages whenever you need to.</p><Link to="/integrations" className="mt-3 inline-flex items-center gap-2 text-sm font-bold text-teal-700">Connect a source<ArrowRight className="h-4 w-4" /></Link></div>
    </div>
  </div>
);
