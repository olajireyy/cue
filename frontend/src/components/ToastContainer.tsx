import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { CheckCircle2, AlertCircle, Info, AlertTriangle, X } from 'lucide-react';
import { useToast } from '../hooks/useToast';

export const ToastContainer: React.FC = () => {
  const { toasts, removeToast } = useToast();

  const getIcon = (type: string) => {
    switch (type) {
      case 'success':
        return <CheckCircle2 className="h-4 w-4 flex-shrink-0 text-emerald-500 sm:h-5 sm:w-5" />;
      case 'error':
        return <AlertCircle className="h-4 w-4 flex-shrink-0 text-rose-500 sm:h-5 sm:w-5" />;
      case 'warning':
        return <AlertTriangle className="h-4 w-4 flex-shrink-0 text-amber-500 sm:h-5 sm:w-5" />;
      default:
        return <Info className="h-4 w-4 flex-shrink-0 text-teal-600 sm:h-5 sm:w-5" />;
    }
  };

  const getBorderColor = (type: string) => {
    switch (type) {
      case 'success':
        return 'border-emerald-200 bg-emerald-50/90 text-emerald-950';
      case 'error':
        return 'border-rose-200 bg-rose-50/90 text-rose-950';
      case 'warning':
        return 'border-amber-200 bg-amber-50/90 text-amber-950';
      default:
        return 'border-teal-200 bg-teal-50/95 text-teal-950';
    }
  };

  return (
    <div className="cue-toast-container pointer-events-none fixed left-3 right-3 top-[max(0.75rem,env(safe-area-inset-top))] z-[120] flex flex-col gap-2 sm:left-auto sm:right-5 sm:top-5 sm:w-full sm:max-w-sm">
      <AnimatePresence>
        {toasts.map((toast) => (
          <motion.div
            key={toast.id}
            initial={{ opacity: 0, y: -14, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, scale: 0.9, transition: { duration: 0.2 } }}
            className={`pointer-events-auto flex items-start gap-2.5 rounded-xl border p-3 shadow-lg shadow-slate-900/10 backdrop-blur-md transition-all sm:gap-3 sm:rounded-2xl sm:p-4 ${getBorderColor(
              toast.type
            )}`}
          >
            {getIcon(toast.type)}
            <div className="flex-1 pr-1 text-xs font-semibold leading-5 sm:pr-2 sm:text-sm sm:font-medium sm:leading-relaxed">
              {toast.message}
            </div>
            <button
              onClick={() => removeToast(toast.id)}
              className="text-slate-400 hover:text-slate-600 transition-colors p-0.5 rounded-lg"
            >
              <X className="w-4 h-4" />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
};
