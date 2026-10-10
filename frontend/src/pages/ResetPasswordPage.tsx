import React, { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Lock, Eye, EyeOff, Loader2, AlertCircle, ArrowRight, CheckCircle2 } from 'lucide-react';
import { api } from '../services/api';
import { friendlyError } from '../services/friendlyError';
import { CueLogo } from '../components/CueLogo';
import { CueAbout } from '../components/CueAbout';

export const ResetPasswordPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const uid = searchParams.get('uid') || '';
  const token = searchParams.get('token') || '';

  const [verifying, setVerifying] = useState(true);
  const [tokenValid, setTokenValid] = useState(false);
  const [username, setUsername] = useState<string | null>(null);

  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (!uid || !token) {
      setVerifying(false);
      setTokenValid(false);
      setError('This password reset link is invalid or incomplete. Please request a new one.');
      return;
    }

    let isMounted = true;
    (async () => {
      try {
        const res = await api.verifyPasswordResetToken(uid, token);
        if (isMounted) {
          if (res.valid) {
            setTokenValid(true);
            setUsername(res.username || null);
          } else {
            setTokenValid(false);
            setError(res.error || 'This reset link has expired or is invalid. Please request a new link.');
          }
        }
      } catch (err: any) {
        if (isMounted) {
          setTokenValid(false);
          setError(friendlyError(err, 'This password reset link is invalid or has expired.'));
        }
      } finally {
        if (isMounted) {
          setVerifying(false);
        }
      }
    })();

    return () => {
      isMounted = false;
    };
  }, [uid, token]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!password || !confirmPassword) {
      setError('Please fill in both password fields.');
      return;
    }

    if (password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    if (password !== confirmPassword) {
      setError('Passwords do not match. Please re-enter.');
      return;
    }

    setError(null);
    setLoading(true);
    try {
      await api.confirmPasswordReset({
        uid,
        token,
        new_password: password,
      });
      setSuccess(true);
    } catch (err: any) {
      setError(friendlyError(err, 'Could not reset password. Please try again.'));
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
          Choose a new password
        </h1>
        {username && (
          <p className="mt-2 text-sm leading-relaxed text-slate-400">
            Resetting password for <strong className="text-teal-300">{username}</strong>
          </p>
        )}
      </div>

      {/* Card */}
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

          {verifying ? (
            <div className="py-8 text-center text-slate-500 flex flex-col items-center justify-center gap-3">
              <Loader2 className="w-6 h-6 animate-spin text-teal-600" />
              <p className="text-xs font-medium">Verifying reset link…</p>
            </div>
          ) : success ? (
            <div className="space-y-4 py-2 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-teal-50 text-teal-600">
                <CheckCircle2 className="h-7 w-7" />
              </div>
              <div className="space-y-1">
                <h3 className="text-base font-bold text-slate-800">Password reset complete</h3>
                <p className="text-xs leading-relaxed text-slate-600">
                  Your password has been successfully updated. You can now sign in to Cue with your new credentials.
                </p>
              </div>
              <div className="pt-2">
                <Link
                  to="/login"
                  className="w-full py-3 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-extrabold text-sm shadow-md shadow-teal-500/20 flex items-center justify-center gap-2 transition-all"
                >
                  <span>Sign In Now</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            </div>
          ) : !tokenValid ? (
            <div className="space-y-4 py-2 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-rose-50 text-rose-600">
                <AlertCircle className="h-7 w-7" />
              </div>
              <div className="space-y-1">
                <h3 className="text-base font-bold text-slate-800">Reset link expired or invalid</h3>
                <p className="text-xs leading-relaxed text-slate-600">
                  Password reset links are one-time use and expire for your security. Please request a new link.
                </p>
              </div>
              <div className="pt-2 flex flex-col gap-2">
                <Link
                  to="/forgot-password"
                  className="w-full py-3 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-extrabold text-sm shadow-md shadow-teal-500/20 flex items-center justify-center gap-2 transition-all"
                >
                  <span>Request New Link</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  to="/login"
                  className="w-full py-2.5 px-4 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-700 font-semibold text-xs transition-colors"
                >
                  Back to Sign In
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {/* New Password */}
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  New password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="At least 8 characters"
                    autoComplete="new-password"
                    required
                    disabled={loading}
                    className="w-full bg-slate-50 hover:bg-slate-100/80 focus:bg-white text-slate-800 text-sm pl-10 pr-10 py-2.5 rounded-xl border border-slate-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-mono"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors p-1"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {/* Confirm New Password */}
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Confirm new password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type={showConfirmPassword ? 'text' : 'password'}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter new password"
                    autoComplete="new-password"
                    required
                    disabled={loading}
                    className="w-full bg-slate-50 hover:bg-slate-100/80 focus:bg-white text-slate-800 text-sm pl-10 pr-10 py-2.5 rounded-xl border border-slate-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all font-mono"
                  />
                  <button
                    type="button"
                    onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                    className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 transition-colors p-1"
                  >
                    {showConfirmPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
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
                      <span>Saving new password...</span>
                    </>
                  ) : (
                    <>
                      <span>Reset Password</span>
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </div>

              <div className="pt-4 border-t border-slate-100 text-center">
                <Link
                  to="/login"
                  className="text-xs font-bold text-slate-600 hover:text-teal-700 transition-colors"
                >
                  Cancel and return to Sign In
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
