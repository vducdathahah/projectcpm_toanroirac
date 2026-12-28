import React from "react";

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

/** Bắt lỗi render bất ngờ trên giao diện để tránh trắng màn hình đột ngột (R6). */
export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error?.message || "Lỗi giao diện không xác định.",
    };
  }

  componentDidCatch(error: Error): void {
    console.error("ProjectCPM UI ErrorBoundary:", error);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-white border border-rose-200 rounded-xl shadow-sm p-6 text-center space-y-3">
            <h1 className="text-base font-bold text-rose-700">
              Đã xảy ra lỗi hiển thị giao diện
            </h1>
            <p className="text-xs text-slate-600 break-words">{this.state.message}</p>
            <button
              onClick={() => window.location.reload()}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
            >
              Tải lại trang
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
