"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";

interface CallLog {
  call_id: string;
  user_id: string;
  outcome: string;
  reason: string;
  duration_seconds: number;
  created_at: string;
}

interface AnalyticsData {
  total_calls: number;
  successful_calls: number;
  failed_calls: number;
  success_rate: number;
  recent_calls?: CallLog[];
  last_updated: string;
}

export default function DashboardPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchAnalytics = async () => {
    try {
      const res = await fetch("/api/analytics");
      const json = await res.json();
      if (json.success) {
        setData(json.data);
        setError(null);
      } else {
        setError(json.error || "Failed to load metrics");
      }
    } catch (err) {
      setError("Network error fetching metrics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnalytics();
    const interval = setInterval(fetchAnalytics, 2000);
    return () => clearInterval(interval);
  }, []);

  return (
    <main className="min-h-screen bg-[#0d1117] text-slate-100 p-4 sm:p-8 font-sans selection:bg-indigo-500 selection:text-white">
      <div className="max-w-5xl mx-auto space-y-6">

        {/* Top Navbar Header */}
        <header className="bg-[#161b22] border border-slate-800/80 rounded-2xl p-5 shadow-sm flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-md bg-amber-500/10 text-amber-300 border border-amber-500/20">
                Learning & Literacy Track
              </span>
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-md bg-violet-500/10 text-violet-300 border border-violet-500/20">
                Murf Falcon TTS
              </span>
              <span className="text-xs font-medium px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                Live Sync
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-slate-100 tracking-tight mt-2">
              Call Performance Analytics
            </h1>
            <p className="text-slate-400 text-xs sm:text-sm mt-0.5">
              AI Job Interview Coach — Track real candidate outcomes & completed practice sessions
            </p>
          </div>

          <div className="flex items-center gap-2.5 self-end sm:self-auto">
            <Link
              href="/"
              className="px-3.5 py-2 text-xs font-medium text-slate-300 hover:text-white bg-slate-800/80 hover:bg-slate-700 rounded-xl transition border border-slate-700/60"
            >
              ← Back to Agent
            </Link>
            <button
              onClick={fetchAnalytics}
              className="px-3.5 py-2 text-xs font-medium text-white bg-indigo-600 hover:bg-indigo-500 rounded-xl transition shadow-md"
            >
              Refresh Data
            </button>
          </div>
        </header>


        {/* 3 Main Stat Metric Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">

          {/* Total Calls */}
          <div className="bg-[#161b22] border border-slate-800/80 rounded-2xl p-5 shadow-sm space-y-2">
            <span className="text-slate-400 text-xs font-medium tracking-wide uppercase">Total Calls</span>
            <div className="flex items-baseline justify-between pt-1">
              <span className="text-4xl font-extrabold text-slate-100 font-mono">
                {loading ? "..." : data?.total_calls ?? 0}
              </span>
              <span className="text-xs text-slate-500 font-sans">all sessions</span>
            </div>
            <p className="text-[11px] text-slate-500 border-t border-slate-800/60 pt-2 mt-2">
              Combined browser & telephony calls
            </p>
          </div>

          {/* Successful Calls */}
          <div className="bg-[#161b22] border border-emerald-900/40 rounded-2xl p-5 shadow-sm space-y-2">
            <span className="text-emerald-400 text-xs font-medium tracking-wide uppercase">Successful Calls</span>
            <div className="flex items-baseline justify-between pt-1">
              <span className="text-4xl font-extrabold text-emerald-400 font-mono">
                {loading ? "..." : data?.successful_calls ?? 0}
              </span>
              <span className="text-xs text-emerald-600 font-sans">exercises completed</span>
            </div>
            <p className="text-[11px] text-slate-500 border-t border-slate-800/60 pt-2 mt-2">
              Reached success condition
            </p>
          </div>

          {/* Failed Calls */}
          <div className="bg-[#161b22] border border-rose-900/40 rounded-2xl p-5 shadow-sm space-y-2">
            <span className="text-rose-400 text-xs font-medium tracking-wide uppercase">Failed Calls</span>
            <div className="flex items-baseline justify-between pt-1">
              <span className="text-4xl font-extrabold text-rose-400 font-mono">
                {loading ? "..." : data?.failed_calls ?? 0}
              </span>
              <span className="text-xs text-rose-600 font-sans">ended prematurely</span>
            </div>
            <p className="text-[11px] text-slate-500 border-t border-slate-800/60 pt-2 mt-2">
              Ended before practice completion
            </p>
          </div>

        </div>

        {/* Completion Success Rate Progress Bar */}
        <div className="bg-[#161b22] border border-slate-800/80 rounded-2xl p-5 space-y-2.5">
          <div className="flex items-center justify-between text-xs font-medium">
            <span className="text-slate-300">Overall Success Rate</span>
            <span className="text-indigo-400 font-mono font-bold text-sm">
              {loading ? "..." : `${data?.success_rate ?? 0}%`}
            </span>
          </div>
          <div className="w-full bg-slate-900 h-2.5 rounded-full overflow-hidden flex">
            <div
              className="bg-emerald-500 h-full transition-all duration-500 ease-in-out"
              style={{ width: `${data?.success_rate ?? 0}%` }}
            />
            <div
              className="bg-rose-500 h-full transition-all duration-500 ease-in-out"
              style={{ width: `${100 - (data?.success_rate ?? 0)}%` }}
            />
          </div>
          <div className="flex justify-between text-[11px] text-slate-500 pt-0.5">
            <span>Automated SQLite event tracking</span>
            <span>Last sync: {data?.last_updated ? new Date(data.last_updated).toLocaleTimeString() : "Just now"}</span>
          </div>
        </div>

        {/* Live Call Tracking Feed */}
        <div className="bg-[#161b22] border border-slate-800/80 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
                📋 Live Call Activity Feed
                <span className="text-[10px] font-mono px-2 py-0.5 bg-slate-800 text-slate-400 rounded">
                  Real-time DB Logs
                </span>
              </h2>
              <p className="text-[11px] text-slate-400 mt-0.5">
                Every call outcome recorded live with caller ID and specific exercise status
              </p>
            </div>
            <span className="text-[11px] text-slate-400 font-mono">
              Auto-updating (2s)
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-800/60 text-slate-400 font-medium bg-slate-950/40">
                  <th className="py-2.5 px-3">Call ID / Room</th>
                  <th className="py-2.5 px-3">User ID</th>
                  <th className="py-2.5 px-3">Outcome</th>
                  <th className="py-2.5 px-3">Duration</th>
                  <th className="py-2.5 px-3">Reason / Details</th>
                  <th className="py-2.5 px-3 text-right">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50 text-slate-300">
                {(!data?.recent_calls || data.recent_calls.length === 0) ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-slate-500 font-mono text-xs">
                      No call records logged yet. Make a call to test live recording!
                    </td>
                  </tr>
                ) : (
                  data.recent_calls.map((call) => (
                    <tr key={call.call_id} className="hover:bg-slate-800/30 transition">
                      <td className="py-2.5 px-3 font-mono text-indigo-300">
                        {call.call_id}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-400">
                        {call.user_id}
                      </td>
                      <td className="py-2.5 px-3">
                        {call.outcome === "SUCCESS" ? (
                          <span className="px-2 py-0.5 bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 rounded font-medium text-[11px]">
                            SUCCESS
                          </span>
                        ) : (
                          <span className="px-2 py-0.5 bg-rose-500/10 text-rose-400 border border-rose-500/30 rounded font-medium text-[11px]">
                            FAILED
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-400">
                        {call.duration_seconds}s
                      </td>
                      <td className="py-2.5 px-3 text-slate-300 max-w-xs truncate">
                        {call.reason || "—"}
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-500 font-mono text-[11px]">
                        {new Date(call.created_at).toLocaleTimeString()}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Footer Privacy Note */}
        <footer className="p-3 bg-[#161b22]/50 border border-slate-800/50 rounded-xl text-[11px] text-slate-400 flex items-center justify-between">
          <span>🛡️ Caller Privacy Protected — Passwords, OTPs, PINs & transcripts excluded.</span>
          <span>Day 8 Dashboard</span>
        </footer>

      </div>
    </main>
  );
}
