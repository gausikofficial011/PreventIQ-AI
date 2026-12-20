import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';
import { useUIStore } from '../../stores/uiStore';
import { cn } from '../../utils/cn';

export function ToastContainer() {
  const { toasts, removeToast } = useUIStore();
  if (toasts.length === 0) return null;
  return (
    <div className="fixed bottom-4 right-4 z-[100] flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0">
      {toasts.map((t) => {
        const Icon = t.type === 'success' ? CheckCircle2 : t.type === 'error' ? AlertCircle : Info;
        return (
          <div
            key={t.id}
            className={cn(
              'animate-fade-in flex items-start gap-2.5 rounded-xl border p-3.5 shadow-2xl backdrop-blur-md',
              t.type === 'success' && 'border-[#23C98A]/40 bg-[#0E241E]/95 text-[#A7F3D0]',
              t.type === 'error' && 'border-[#FF5268]/40 bg-[#291017]/95 text-[#FECDD3]',
              t.type === 'warning' && 'border-[#FFB547]/40 bg-[#261D0C]/95 text-[#FDE68A]',
              t.type === 'info' && 'border-[#00D5FF]/40 bg-[#0C1D2E]/95 text-[#BAE6FD]',
            )}
          >
            <Icon className="mt-0.5 h-4 w-4 shrink-0" />
            <div className="flex-1 text-xs">
              <div className="font-semibold text-white">{t.title}</div>
              {t.message && <div className="mt-0.5 opacity-90">{t.message}</div>}
            </div>
            <button onClick={() => removeToast(t.id)} className="opacity-70 hover:opacity-100">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
