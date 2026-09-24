import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { Loader2 } from 'lucide-react';
import { CueLogo } from './CueLogo';

export const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen bg-[#101b2d] flex flex-col items-center justify-center p-4 text-white">
        <div className="flex flex-col items-center gap-4">
          <CueLogo showWord={false} markClassName="h-14 w-14 animate-pulse" />
          <div className="flex items-center gap-2 text-sm font-bold text-slate-300">
            <Loader2 className="w-4 h-4 animate-spin text-teal-300" />
            <span>Loading your Cue dashboard...</span>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
};
