import { friendlyError } from '../services/friendlyError';
import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Lock, User, Eye, EyeOff, Loader2, AlertCircle, ArrowRight } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { CueLogo } from '../components/CueLogo';
import { CueAbout } from '../components/CueAbout';

export const LoginPage: React.FC = () => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const rawFrom = (location.state as any)?.from?.pathname;
  const from = rawFrom && rawFrom !== '/' ? rawFrom : '/dashboard';
  const accountMissing = error?.toLowerCase().includes('no account found');

  // If already authenticated, redirect
  React.useEffect(() => {
    if (isAuthenticated) {
      navigate(from, { replace: true });
    }
  }, [isAuthenticated, navigate, from]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password.trim()) {
      setError('Enter your username or email and password.');
      return;
    }

    setError(null);
    setLoading(true);
    try {
      await login({ username: username.trim(), password: password.trim() });
      navigate(from, { replace: true });
    } catch (err: any) {
      setError(friendlyError(err, 'Could not sign in.'));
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
          Welcome back.
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-slate-400 sm:hidden">Your day, a little more organised.</p>
      </div>
      <Link to="/download" className="relative z-10 mx-auto mt-4 text-sm font-semibold text-teal-200 underline underline-offset-4">Get Cue for your device</Link>

      {/* Login Card */}
      <motion.div
        initial={{ opacity: 0, y: 15 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="cue-auth-form relative z-10 mt-5 px-4 sm:mx-auto sm:mt-7 sm:w-full sm:max-w-md sm:px-0"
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

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Username / Email */}
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                Username or email
              </label>
              <div className="relative">
                <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Email or username"
                  autoComplete="username"
                  required
                  disabled={loading}
                  className="w-full bg-slate-50 hover:bg-slate-100/80 focus:bg-white text-slate-800 text-sm pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 focus:border-teal-500 focus:ring-4 focus:ring-teal-500/10 outline-none transition-all"
                />
              </div>
            </div>

            {/* Password */}
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-xs font-bold text-slate-700">
                  Password
                </label>
                <Link
                  to="/forgot-password"
                  className="text-xs font-semibold text-teal-600 hover:text-teal-700 hover:underline transition-colors"
                >
                  Forgot password?
                </Link>
              </div>

              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  autoComplete="current-password"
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

            {/* Submit Button */}
            <div className="pt-2">
              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 px-4 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-extrabold text-sm shadow-md shadow-teal-500/20 flex items-center justify-center gap-2 transition-all disabled:opacity-50"
              >
                {loading ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Signing in...</span>
                  </>
                ) : (
                  <>
                    <span>Sign In</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </form>

          {/* Footer Link */}
          {!accountMissing && <div className="pt-4 border-t border-slate-100 text-center">
            <p className="text-xs text-slate-500 font-medium">
              New to Cue?{' '}
              <Link
                to="/register"
                className="font-bold text-teal-700 hover:text-teal-800 transition-colors inline-flex items-center gap-1"
              >
                <span>Sign up</span>
                <ArrowRight className="w-3 h-3" />
              </Link>
            </p>
          </div>}
          {accountMissing && (
            <Link to="/register" className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-50 px-4 py-3 text-sm font-bold text-teal-800">
              Sign up <ArrowRight className="h-4 w-4" />
            </Link>
          )}
        </div>
      </motion.div>
      <div className="relative z-10 mx-auto mt-5 max-w-md px-6 text-center"><CueAbout appearance="dark" /></div>
    </div>
  );
};
