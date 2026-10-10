import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Mail, Loader2, AlertCircle, ArrowRight, ArrowLeft, CheckCircle2 } from 'lucide-react';
import { api } from '../services/api';
import { friendlyError } from '../services/friendlyError';
import { CueLogo } from '../components/CueLogo';
import { CueAbout } from '../components/CueAbout';

export const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [sentMessage, setSentMessage] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) {
      setError('Enter your registered email address or username.');
      return;
    }

    setError(null);
    setLoading(true);
    try {
      const res = await api.requestPasswordReset(email.trim());
      setSentMessage(res.message || 'If an account exists with that email address, password reset instructions have been sent.');
      setSubmitted(true);
    } catch (err: any) {
      setError(friendlyError(err, 'Could not send reset link. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="cue-auth min-h-screen bg-[#101b2d] flex flex-col justify-center py-6 sm:px-6 sm:py-10 lg:px-8 relative overflow-hidden">
      {/* Background Glow Decorations */}
      <div className="absolute -top-32 right-0 w-[34rem] h-[34rem] bg-teal-300/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-40 -left-20 w-[30rem] h-[30rem] bg-amber-300/10 rounded-full blur-3xl pointer-events-none" />

      {/* Brand Header */}
      <div className="cue-auth-brand sm:mx-auto sm:w-full sm:max-w-md text-center relative z-10">
        <motion.div
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          className="mb-3 inline-flex items-center justify-center"
        >
          <CueLogo showWord={false} markClassName="h-12 w-12 sm:h-14 sm:w-14" />
        </motion.div>
        <h1 className="text-3xl font-black tracking-tight text-white">
          Forgot password?
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-slate-400">
          We'll send you a link to reset your account password.
        </p>
      </div>

      {/* Reset Request Card */}
      <motion.div
        initial={{ opacity: 0, y: 15 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="cue-auth-form relative z-10 mt-6 px-4 sm:mx-auto sm:mt-7 sm:w-full sm:max-w-md sm:px-0"
      >
        <div className="cue-auth-card space-y-4 rounded-[1.5rem] border border-white/70 bg-white px-5 py-6 shadow-2xl shadow-slate-950/25 sm:space-y-6 sm:px-10 sm:py-8">
          {/* Error Alert */}
          {error && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold flex items-start gap-2.5"
            >
              <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
              <div className="flex-1 leading-relaxed">{error}</div>
            </motion.div>
          )}

          {submitted ? (
            <div className="space-y-4 py-2 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-teal-50 text-teal-600">
                <CheckCircle2 className="h-7 w-7" />
              </div>
              <div className="space-y-1">
                <h3 className="text-base font-bold text-slate-800">Check your inbox</h3>
                <p className="text-xs leading-relaxed text-slate-600">
                  {sentMessage}
                </p>
              </div>
              <p className="text-xs text-slate-400">
                Didn't receive an email? Check your spam folder or try again in a few minutes.
              </p>
              <div className="pt-2 flex flex-col gap-2">
                <button
                  type="button"
                  onClick={() => { setSubmitted(false); setEmail(''); }}
                  className="w-full py-2.5 px-4 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-700 font-semibold text-xs transition-colors"
                >
                  Try another address
                </button>
                <Link
                  to="/login"
                  className="w-full py-2.5 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-xs shadow-md shadow-teal-500/20 flex items-center justify-center gap-1.5 transition-colors"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                  <span>Back to Sign In</span>
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Email or username
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="text"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="Enter your email or username"
                    autoComplete="email"
                    required
                    disabled={loading}
                    className="w-full bg-slate-50 hover:bg-slate-100/80 focus:bg-white text-slate-800 text-sm pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all"
                  />
                </div>
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-3 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-extrabold text-sm shadow-md shadow-teal-500/20 flex items-center justify-center gap-2 transition-all disabled:opacity-50"
                >
                  {loading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Sending reset link...</span>
                    </>
                  ) : (
                    <>
                      <span>Send reset link</span>
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </div>

              <div className="pt-4 border-t border-slate-100 text-center">
                <Link
                  to="/login"
                  className="text-xs font-bold text-slate-600 hover:text-teal-700 transition-colors inline-flex items-center gap-1.5"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                  <span>Back to Sign In</span>
                </Link>
              </div>
            </form>
          )}
        </div>
      </motion.div>
      <div className="relative z-10 mx-auto mt-5 max-w-md px-6 text-center"><CueAbout appearance="dark" /></div>
    </div>
  );
};
