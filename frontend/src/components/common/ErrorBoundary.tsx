import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean; message: string }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, message: error?.message || 'Unexpected rendering error.' };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-[60vh] flex-col items-center justify-center p-8 text-center">
          <div className="pq-card max-w-md border-[#FF5268]/40 p-6">
            <AlertTriangle className="mx-auto mb-3 h-8 w-8 text-[#FF5268]" />
            <h2 className="text-lg font-semibold text-white">Display Error</h2>
            <p className="mt-1 text-sm text-[#9AAAC0]">{this.state.message}</p>
            <button
              onClick={() => this.setState({ hasError: false, message: '' })}
              className="pq-btn-primary mt-4"
            >
              <RefreshCw className="h-4 w-4" /> Recover View
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
