import { Link } from 'react-router-dom';
import { CueLogo } from '../components/CueLogo';
import { InstallChoices } from '../components/InstallChoices';
import { CueAbout } from '../components/CueAbout';

export function DownloadPage() {
  return <main className="min-h-[100dvh] bg-[#f5f8f7] px-5 py-10 text-slate-900 sm:px-8 sm:py-16">
    <div className="mx-auto max-w-3xl">
      <header className="flex items-center justify-between gap-4">
        <CueLogo showWord markClassName="h-10 w-10" />
        <Link to="/login" className="rounded-full border border-teal-200 px-4 py-2 text-sm font-semibold text-teal-800 hover:bg-teal-50">Sign in</Link>
      </header>
      <section className="mt-14 rounded-[2rem] border border-teal-100 bg-white p-6 shadow-xl shadow-teal-950/5 sm:p-10">
        <p className="text-xs font-bold uppercase tracking-[0.22em] text-teal-700">Cue for your device</p>
        <h1 className="mt-3 text-3xl font-black tracking-tight sm:text-4xl">Take your reminders with you.</h1>
        <p className="mt-4 max-w-xl text-sm leading-6 text-slate-600">Download Cue for Android or Windows, or install the web app from your browser.</p>
        <div className="mt-8"><InstallChoices showAll /></div>
      </section>
      <p className="mt-5 text-center text-xs leading-5 text-slate-600">Android and Windows installers are hosted separately from Cue. The iPhone web app uses iOS notifications and cannot show a native offline alarm screen.</p>
      <div className="mt-8 text-center"><CueAbout /></div>
    </div>
  </main>;
}
