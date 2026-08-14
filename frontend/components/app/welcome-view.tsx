import React, { useState, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Briefcase, Mic, Sparkles, CheckCircle2, AlertTriangle, ShieldCheck } from 'lucide-react';

interface WelcomeViewProps {
  startButtonText: string;
  onStartCall: () => void;
}

export const WelcomeView = ({
  startButtonText,
  onStartCall,
  ref,
}: React.ComponentProps<'div'> & WelcomeViewProps) => {
  const [micState, setMicState] = useState<'prompt' | 'granted' | 'denied'>('prompt');

  useEffect(() => {
    if (typeof navigator !== 'undefined' && navigator.permissions?.query) {
      navigator.permissions
        .query({ name: 'microphone' as PermissionName })
        .then((result) => {
          setMicState(result.state as 'prompt' | 'granted' | 'denied');
          result.onchange = () => {
            setMicState(result.state as 'prompt' | 'granted' | 'denied');
          };
        })
        .catch(() => {
          // Fallback if query permissions fails
        });
    }
  }, []);

  const requestMicAccess = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((track) => track.stop());
      setMicState('granted');
      onStartCall();
    } catch (err) {
      setMicState('denied');
    }
  };

  const handleStart = () => {
    if (micState === 'granted') {
      onStartCall();
    } else {
      requestMicAccess();
    }
  };

  return (
    <div ref={ref} className="w-full max-w-2xl mx-auto px-4 py-8">
      <section className="bg-card border border-border/80 shadow-xl rounded-2xl p-8 flex flex-col items-center text-center relative overflow-hidden backdrop-blur-sm">
        {/* Header Icon */}
        <div className="size-16 rounded-2xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 flex items-center justify-center mb-6 shadow-inner border border-indigo-500/20">
          <Briefcase className="size-8" />
        </div>

        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-600 dark:text-indigo-300 text-xs font-semibold uppercase tracking-wider mb-3">
          <Sparkles className="size-3.5" /> AI Interview Prep Partner
        </div>

        <h1 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl mb-3">
          Mock Voice Interview Practice
        </h1>

        <p className="text-muted-foreground text-sm sm:text-base max-w-lg mb-6 leading-relaxed">
          Practice technical and behavioral interview questions with your interactive AI Coach. Get real-time audio responses, feedback, and instant tips.
        </p>

        {/* Feature Badges */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 w-full max-w-md mb-8">
          <div className="flex items-center justify-center gap-2 p-2.5 rounded-lg bg-muted/50 border border-border/50 text-xs font-medium">
            <CheckCircle2 className="size-4 text-emerald-500 shrink-0" />
            <span>Technical & STAR</span>
          </div>
          <div className="flex items-center justify-center gap-2 p-2.5 rounded-lg bg-muted/50 border border-border/50 text-xs font-medium">
            <CheckCircle2 className="size-4 text-indigo-500 shrink-0" />
            <span>Real-time Audio</span>
          </div>
          <div className="flex items-center justify-center gap-2 p-2.5 rounded-lg bg-muted/50 border border-border/50 text-xs font-medium">
            <CheckCircle2 className="size-4 text-violet-500 shrink-0" />
            <span>Instant Feedback</span>
          </div>
        </div>

        {/* Mic Permission Alert if denied */}
        {micState === 'denied' && (
          <div className="w-full max-w-md mb-6 p-4 rounded-xl bg-destructive/10 border border-destructive/30 text-destructive text-left text-xs space-y-1.5">
            <div className="flex items-center gap-2 font-semibold text-sm">
              <AlertTriangle className="size-4 shrink-0" />
              Microphone Access Blocked
            </div>
            <p>
              Your browser blocked microphone access. Please click the lock/camera icon in your address bar, allow Microphone permissions, and refresh the page.
            </p>
          </div>
        )}

        {/* Primary Action Button & Navigation */}
        <div className="flex flex-col items-center gap-3 w-full max-w-xs">
          <Button
            size="lg"
            onClick={handleStart}
            className="w-full h-12 rounded-full bg-indigo-600 hover:bg-indigo-700 text-white font-semibold shadow-lg shadow-indigo-500/25 transition-all duration-200 hover:scale-[1.02] flex items-center justify-center gap-2"
          >
            <Mic className="size-5" />
            {startButtonText}
          </Button>
          <a
            href="/dashboard"
            className="w-full h-10 rounded-full border border-indigo-500/30 bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-600 dark:text-indigo-300 font-medium text-sm flex items-center justify-center gap-2 transition-all duration-200"
          >
            📊 View Call Analytics Dashboard
          </a>
          <div className="flex items-center gap-1.5 text-xs text-muted-foreground mt-1">
            <ShieldCheck className="size-3.5 text-emerald-500" />
            <span>Microphone required • 100% private session</span>
          </div>
        </div>
      </section>

      {/* Guidance footer */}
      <div className="mt-6 text-center text-xs text-muted-foreground">
        <p>
          Tips: Speak clearly when answering, explain your thought process for technical questions, and use the STAR method for behavioral questions.
        </p>
      </div>
    </div>
  );
};
