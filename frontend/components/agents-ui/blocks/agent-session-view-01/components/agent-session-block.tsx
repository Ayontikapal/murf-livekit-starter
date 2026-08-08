'use client';

import React, { useEffect, useRef, useState } from 'react';
import { ConnectionState } from 'livekit-client';
import { AnimatePresence, type MotionProps, motion } from 'motion/react';
import { useAgent, useSessionContext, useSessionMessages, useLocalParticipant } from '@livekit/components-react';
import { AgentChatTranscript } from '@/components/agents-ui/agent-chat-transcript';
import {
  AgentControlBar,
  type AgentControlBarControls,
} from '@/components/agents-ui/agent-control-bar';
import { Shimmer } from '@/components/ai-elements/shimmer';
import { cn } from '@/lib/shadcn/utils';
import { TileLayout } from './tile-view';
import { Button } from '@/components/ui/button';
import {
  Loader2,
  Mic,
  Volume2,
  AlertTriangle,
  RotateCcw,
  Sparkles,
  CheckCircle2,
  Briefcase
} from 'lucide-react';

const MotionMessage = motion.create(Shimmer);

const BOTTOM_VIEW_MOTION_PROPS: MotionProps = {
  variants: {
    visible: {
      opacity: 1,
      translateY: '0%',
    },
    hidden: {
      opacity: 0,
      translateY: '100%',
    },
  },
  initial: 'hidden',
  animate: 'visible',
  exit: 'hidden',
  transition: {
    duration: 0.3,
    delay: 0.5,
    ease: 'easeOut',
  },
};

const CHAT_MOTION_PROPS: MotionProps = {
  variants: {
    hidden: {
      opacity: 0,
      transition: {
        ease: 'easeOut',
        duration: 0.3,
      },
    },
    visible: {
      opacity: 1,
      transition: {
        delay: 0.2,
        ease: 'easeOut',
        duration: 0.3,
      },
    },
  },
  initial: 'hidden',
  animate: 'visible',
  exit: 'hidden',
};

const SHIMMER_MOTION_PROPS: MotionProps = {
  variants: {
    visible: {
      opacity: 1,
      transition: {
        ease: 'easeIn',
        duration: 0.5,
        delay: 0.8,
      },
    },
    hidden: {
      opacity: 0,
      transition: {
        ease: 'easeIn',
        duration: 0.5,
        delay: 0,
      },
    },
  },
  initial: 'hidden',
  animate: 'visible',
  exit: 'hidden',
};

interface FadeProps {
  top?: boolean;
  bottom?: boolean;
  className?: string;
}

export function Fade({ top = false, bottom = false, className }: FadeProps) {
  return (
    <div
      className={cn(
        'from-background pointer-events-none h-4 bg-linear-to-b to-transparent',
        top && 'bg-linear-to-b',
        bottom && 'bg-linear-to-t',
        className
      )}
    />
  );
}

export interface AgentSessionView_01Props {
  preConnectMessage?: string;
  supportsChatInput?: boolean;
  supportsVideoInput?: boolean;
  supportsScreenShare?: boolean;
  isPreConnectBufferEnabled?: boolean;

  audioVisualizerType?: 'bar' | 'wave' | 'grid' | 'radial' | 'aura';
  audioVisualizerColor?: `#${string}`;
  audioVisualizerColorShift?: number;
  audioVisualizerBarCount?: number;
  audioVisualizerGridRowCount?: number;
  audioVisualizerGridColumnCount?: number;
  audioVisualizerRadialBarCount?: number;
  audioVisualizerRadialRadius?: number;
  audioVisualizerWaveLineWidth?: number;
  className?: string;
}

export function AgentSessionView_01({
  preConnectMessage = 'AI Interview Coach is listening... Answer the question or ask for feedback.',
  supportsChatInput = true,
  supportsVideoInput = true,
  supportsScreenShare = true,
  isPreConnectBufferEnabled = true,

  audioVisualizerType,
  audioVisualizerColor,
  audioVisualizerColorShift,
  audioVisualizerBarCount,
  audioVisualizerGridRowCount,
  audioVisualizerGridColumnCount,
  audioVisualizerRadialBarCount,
  audioVisualizerRadialRadius,
  audioVisualizerWaveLineWidth,
  ref,
  className,
  ...props
}: React.ComponentProps<'section'> & AgentSessionView_01Props) {
  const session = useSessionContext();
  const { messages } = useSessionMessages(session);
  const [chatOpen, setChatOpen] = useState(false);
  const scrollAreaRef = useRef<HTMLDivElement>(null);
  const { state: agentState } = useAgent();
  const { isMicrophoneEnabled, localParticipant } = useLocalParticipant();
  const [micError, setMicError] = useState<string | null>(null);

  // Monitor microphone permission errors locally
  useEffect(() => {
    if (session.isConnected && !isMicrophoneEnabled) {
      // Check if permission denied
      navigator.mediaDevices?.getUserMedia({ audio: true }).catch((err) => {
        if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
          setMicError('Microphone permission blocked by browser. Please allow microphone access to talk to your AI Interview Coach.');
        }
      });
    } else if (isMicrophoneEnabled) {
      setMicError(null);
    }
  }, [session.isConnected, isMicrophoneEnabled]);

  const controls: AgentControlBarControls = {
    leave: true,
    microphone: true,
    chat: supportsChatInput,
    camera: supportsVideoInput,
    screenShare: supportsScreenShare,
  };

  useEffect(() => {
    const lastMessage = messages.at(-1);
    const lastMessageIsLocal = lastMessage?.from?.isLocal === true;

    if (scrollAreaRef.current && lastMessageIsLocal) {
      scrollAreaRef.current.scrollTop = scrollAreaRef.current.scrollHeight;
    }
  }, [messages]);

  // Determine current active speaking state and label
  const isConnecting =
    session.connectionState === ConnectionState.Connecting ||
    agentState === 'connecting' ||
    agentState === 'initializing';
  const isSpeaking = agentState === 'speaking';
  const isListening = agentState === 'listening';
  const isThinking = agentState === 'thinking';
  const isDisconnected = !session.isConnected && session.connectionState !== ConnectionState.Connecting;

  return (
    <section
      ref={ref}
      className={cn('bg-background relative z-10 h-full w-full overflow-hidden flex flex-col items-center', className)}
      {...props}
    >
      <Fade top className="absolute inset-x-4 top-0 z-10 h-40" />

      {/* Top Bar: Clear State Indicator Badges (Requirement 2 & 3) */}
      <div className="absolute top-4 inset-x-0 z-40 flex flex-col items-center gap-2 px-4 pointer-events-none">
        <div className="pointer-events-auto flex items-center gap-2 bg-card/90 border border-border/80 backdrop-blur-md px-4 py-2 rounded-full shadow-lg">
          <Briefcase className="size-4 text-indigo-500" />
          <span className="text-xs font-semibold text-foreground">AI Interview Coach</span>
          <span className="text-muted-foreground">•</span>

          {/* State Badges */}
          {isConnecting && (
            <div className="flex items-center gap-2 text-amber-500 text-xs font-semibold">
              <Loader2 className="size-3.5 animate-spin" />
              <span>Connecting to session... Please wait</span>
            </div>
          )}

          {isSpeaking && (
            <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400 text-xs font-semibold animate-pulse">
              <Volume2 className="size-3.5" />
              <span>AI Coach is speaking</span>
            </div>
          )}

          {isListening && (
            <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 text-xs font-semibold">
              <Mic className="size-3.5 animate-bounce" />
              <span>Listening to you</span>
            </div>
          )}

          {isThinking && (
            <div className="flex items-center gap-2 text-violet-600 dark:text-violet-400 text-xs font-semibold">
              <Sparkles className="size-3.5 animate-spin" />
              <span>Evaluating response...</span>
            </div>
          )}
        </div>

        {/* Mic Error Banner (Requirement 4) */}
        {micError && (
          <div className="pointer-events-auto max-w-lg w-full bg-destructive/15 border border-destructive/40 text-destructive text-xs p-3 rounded-xl flex items-start gap-2 shadow-md">
            <AlertTriangle className="size-4 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="font-semibold">Microphone Access Error</p>
              <p>{micError}</p>
            </div>
          </div>
        )}
      </div>

      {/* Transcript */}
      <div className="absolute top-16 bottom-[135px] flex w-full flex-col md:bottom-[170px]">
        <AnimatePresence>
          {chatOpen && (
            <motion.div
              {...CHAT_MOTION_PROPS}
              className="flex h-full w-full flex-col gap-4 space-y-3 transition-opacity duration-300 ease-out"
            >
              <AgentChatTranscript
                agentState={agentState}
                messages={messages}
                className="mx-auto w-full max-w-2xl [&_.is-user>div]:rounded-[22px] [&>div>div]:px-4 [&>div>div]:pt-40 md:[&>div>div]:px-6"
              />
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Tile layout */}
      <TileLayout
        chatOpen={chatOpen}
        audioVisualizerType={audioVisualizerType}
        audioVisualizerColor={audioVisualizerColor}
        audioVisualizerColorShift={audioVisualizerColorShift}
        audioVisualizerBarCount={audioVisualizerBarCount}
        audioVisualizerRadialBarCount={audioVisualizerRadialBarCount}
        audioVisualizerRadialRadius={audioVisualizerRadialRadius}
        audioVisualizerGridRowCount={audioVisualizerGridRowCount}
        audioVisualizerGridColumnCount={audioVisualizerGridColumnCount}
        audioVisualizerWaveLineWidth={audioVisualizerWaveLineWidth}
      />

      {/* Connecting overlay notice (Requirement 2: Connecting) */}
      {isConnecting && (
        <div className="absolute inset-0 bg-background/60 backdrop-blur-xs z-30 flex flex-col items-center justify-center pointer-events-none">
          <div className="bg-card border border-border px-6 py-4 rounded-2xl shadow-xl flex items-center gap-3">
            <Loader2 className="size-6 text-indigo-500 animate-spin" />
            <div>
              <p className="text-sm font-semibold text-foreground">Joining Interview Room...</p>
              <p className="text-xs text-muted-foreground">Please wait while your AI Coach prepares</p>
            </div>
          </div>
        </div>
      )}

      {/* Call Ended View / Restart Modal (Requirement 2 & Step 5: Call ended) */}
      {isDisconnected && (
        <div className="absolute inset-0 bg-background/95 backdrop-blur-md z-50 flex items-center justify-center p-4">
          <div className="bg-card border border-border shadow-2xl rounded-2xl p-8 max-w-md w-full text-center space-y-6">
            <div className="size-16 rounded-full bg-emerald-500/10 text-emerald-500 flex items-center justify-center mx-auto border border-emerald-500/20">
              <CheckCircle2 className="size-8" />
            </div>

            <div className="space-y-2">
              <h2 className="text-2xl font-bold text-foreground">Interview Session Ended</h2>
              <p className="text-xs text-muted-foreground">
                Great job completing your practice round! You can start a new interview session anytime.
              </p>
            </div>

            <Button
              size="lg"
              onClick={() => session.start()}
              className="w-full h-12 rounded-full bg-indigo-600 hover:bg-indigo-700 text-white font-semibold flex items-center justify-center gap-2 shadow-lg shadow-indigo-500/20"
            >
              <RotateCcw className="size-4" />
              Start New Practice Interview
            </Button>
          </div>
        </div>
      )}

      {/* Bottom Controls */}
      <motion.div
        {...BOTTOM_VIEW_MOTION_PROPS}
        className="absolute inset-x-3 bottom-0 z-50 md:inset-x-12"
      >
        {/* Pre-connect message */}
        {isPreConnectBufferEnabled && (
          <AnimatePresence>
            {messages.length === 0 && (
              <MotionMessage
                key="pre-connect-message"
                duration={2}
                aria-hidden={messages.length > 0}
                {...SHIMMER_MOTION_PROPS}
                className="pointer-events-none mx-auto block w-full max-w-2xl pb-4 text-center text-sm font-semibold text-indigo-400"
              >
                {preConnectMessage}
              </MotionMessage>
            )}
          </AnimatePresence>
        )}
        <div className="bg-background relative mx-auto max-w-2xl pb-3 md:pb-12">
          <Fade bottom className="absolute inset-x-0 top-0 h-4 -translate-y-full" />
          <AgentControlBar
            variant="livekit"
            controls={controls}
            isChatOpen={chatOpen}
            isConnected={session.isConnected}
            onDisconnect={session.end}
            onIsChatOpenChange={setChatOpen}
          />
        </div>
      </motion.div>
    </section>
  );
}
