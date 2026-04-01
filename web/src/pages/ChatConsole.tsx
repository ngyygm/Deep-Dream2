import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  Send,
  Loader2,
  Brain,
  Search,
  Save,
  GitMerge,
  Eye,
  CheckCircle2,
  AlertCircle,
  Sparkles,
} from 'lucide-react';
import { streamDreamCode, SSEEvent } from '../api/client';
import { useGraphSpace } from '../hooks/useGraphSpace';

// ── Types ────────────────────────────────────────────────────

interface ChatMessage {
  id: string;
  role: 'user' | 'system';
  content: string;
  timestamp: number;
  events?: SSEEvent[];
}

interface ToolCallDisplay {
  tool: string;
  status: 'running' | 'done' | 'error';
  result?: any;
}

// ── Component ────────────────────────────────────────────────

export function ChatConsole() {
  const { spaceId } = useGraphSpace();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [activeToolCalls, setActiveToolCalls] = useState<Map<string, ToolCallDisplay>>(new Map());
  const [intentInfo, setIntentInfo] = useState<any>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, activeToolCalls]);

  // Focus input
  useEffect(() => {
    if (!streaming) inputRef.current?.focus();
  }, [streaming]);

  const handleSubmit = useCallback(async () => {
    if (!input.trim() || streaming || !spaceId) return;
    const userMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: input.trim(),
      timestamp: Date.now(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setStreaming(true);
    setIntentInfo(null);
    setActiveToolCalls(new Map());

    const events: SSEEvent[] = [];
    let answerText = '';

    try {
      for await (const event of streamDreamCode(userMsg.content, spaceId)) {
        events.push(event);

        switch (event.event) {
          case 'intent_classified':
            setIntentInfo(event.data);
            break;

          case 'plan_generated':
            // Plan shown in tool calls panel
            break;

          case 'tool_call_started': {
            const key = `${event.data.step}_${event.data.tool}`;
            setActiveToolCalls(
              (prev) =>
                new Map(prev).set(key, {
                  tool: event.data.tool,
                  status: 'running',
                }),
            );
            break;
          }

          case 'tool_call_result': {
            const rKey = `${event.data.step}_${event.data.tool}`;
            setActiveToolCalls(
              (prev) => {
                const next = new Map(prev);
                const existing = next.get(rKey);
                if (existing) {
                  next.set(rKey, { ...existing, status: 'done', result: event.data.result });
                }
                return next;
              },
            );
            // If result has answer text, accumulate it
            if (event.data.result?.answer) {
              answerText += event.data.result.answer;
            }
            break;
          }

          case 'thought':
            // Thinking bubble — show in stream
            break;

          case 'patch_proposed':
            // Highlight patch
            break;

          case 'answer_chunk':
            answerText += event.data.text || '';
            break;

          case 'done':
            // Finalize
            break;

          case 'error':
            answerText += `\n⚠ Error: ${event.data.error}`;
            break;
        }
      }
    } catch (e: any) {
      answerText += `\n⚠ Connection error: ${e.message}`;
    }

    // Add system message
    const sysMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'system',
      content: answerText || '(no response)',
      timestamp: Date.now(),
      events,
    };
    setMessages((prev) => [...prev, sysMsg]);
    setStreaming(false);
  }, [input, streaming, spaceId]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  // ── Intent icon ───────────────────────────────────────

  const getIntentIcon = (intent?: string) => {
    switch (intent) {
      case 'INGEST': return <Save size={14} />;
      case 'SEARCH': return <Search size={14} />;
      case 'DREAM': return <Brain size={14} />;
      case 'CONSOLIDATE': return <GitMerge size={14} />;
      case 'INSPECT': return <Eye size={14} />;
      default: return <Sparkles size={14} />;
    }
  };

  const getIntentColor = (intent?: string) => {
    switch (intent) {
      case 'INGEST': return 'text-green-400';
      case 'SEARCH': return 'text-blue-400';
      case 'DREAM': return 'text-purple-400';
      case 'CONSOLIDATE': return 'text-yellow-400';
      case 'INSPECT': return 'text-cyan-400';
      default: return 'text-indigo-400';
    }
  };

  // ── Render ────────────────────────────────────────────

  return (
    <div className="h-full flex flex-col bg-gray-950">
      {/* Header */}
      <header className="h-10 border-b border-gray-800 flex items-center px-4 gap-3 shrink-0">
        <Sparkles size={16} className="text-indigo-400" />
        <span className="text-sm font-medium text-gray-300">dream-code console</span>
        {intentInfo && (
          <span className={`ml-auto text-xs flex items-center gap-1 ${getIntentColor(intentInfo.intent)}`}>
            {getIntentIcon(intentInfo.intent)}
            {intentInfo.intent}
            <span className="text-gray-600 ml-1">
              {(intentInfo.confidence * 100).toFixed(0)}%
            </span>
          </span>
        )}
      </header>

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-4">
        {messages.length === 0 && (
          <div className="flex items-center justify-center h-full text-gray-600">
            <div className="text-center space-y-3">
              <Brain size={48} className="mx-auto text-gray-700" />
              <p className="text-lg">Deep Dream 2</p>
              <p className="text-sm">dream-code 长期记忆服务</p>
              <div className="text-xs text-gray-700 space-y-1 mt-4">
                <p>记住信息: "记住：今天讨论了..."</p>
                <p>搜索记忆: "关于X你知道什么？"</p>
                <p>触发梦境: "做个梦境巩固"</p>
              </div>
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className="animate-fade-in-up">
            {msg.role === 'user' ? (
              <UserBubble content={msg.content} />
            ) : (
              <SystemMessage content={msg.content} events={msg.events} />
            )}
          </div>
        ))}

        {/* Active tool calls */}
        {streaming && activeToolCalls.size > 0 && (
          <div className="space-y-2">
            {Array.from(activeToolCalls.entries()).map(([key, tc]) => (
              <ToolCallBadge key={key} toolCall={tc} />
            ))}
          </div>
        )}

        {/* Streaming indicator */}
        {streaming && (
          <div className="flex items-center gap-2 text-gray-500 text-sm">
            <Loader2 size={14} className="animate-spin" />
            <span>thinking...</span>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div className="border-t border-gray-800 p-3 shrink-0">
        <div className="max-w-3xl mx-auto relative">
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={spaceId ? '输入意图...' : '请先选择 Graph Space'}
            disabled={streaming || !spaceId}
            rows={1}
            className="w-full bg-gray-900 border border-gray-700 rounded-lg pl-4 pr-12 py-3 text-sm
                       text-gray-200 placeholder-gray-600 resize-none focus:outline-none
                       focus:border-indigo-500/50 focus:ring-1 focus:ring-indigo-500/25
                       disabled:opacity-50 disabled:cursor-not-allowed"
            style={{ minHeight: '48px', maxHeight: '160px' }}
            onInput={(e) => {
              const el = e.currentTarget;
              el.style.height = 'auto';
              el.style.height = Math.min(el.scrollHeight, 160) + 'px';
            }}
          />
          <button
            onClick={handleSubmit}
            disabled={streaming || !input.trim() || !spaceId}
            className="absolute right-2 top-1/2 -translate-y-1/2 p-2 rounded-md
                       text-gray-500 hover:text-indigo-400 hover:bg-indigo-500/10
                       disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          >
            <Send size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Sub-components ───────────────────────────────────────────

function UserBubble({ content }: { content: string }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[70%] bg-indigo-600/20 border border-indigo-500/30 rounded-lg px-4 py-2.5 text-sm">
        {content}
      </div>
    </div>
  );
}

function SystemMessage({ content, events }: { content: string; events?: SSEEvent[] }) {
  const [showDetails, setShowDetails] = useState(false);
  const hasToolCalls = events?.some((e) => e.event === 'tool_call_result');

  return (
    <div className="max-w-[85%] space-y-2">
      <div className="bg-gray-900 border border-gray-800 rounded-lg px-4 py-3 text-sm text-gray-300 whitespace-pre-wrap">
        {content}
      </div>
      {hasToolCalls && (
        <button
          onClick={() => setShowDetails(!showDetails)}
          className="text-xs text-gray-600 hover:text-gray-400 transition-colors"
        >
          {showDetails ? 'Hide' : 'Show'} tool calls
        </button>
      )}
      {showDetails && events && (
        <div className="bg-gray-900/50 rounded-lg p-3 text-xs font-mono space-y-1 max-h-48 overflow-y-auto">
          {events
            .filter((e) => e.event === 'tool_call_result')
            .map((e, i) => (
              <div key={i} className="text-gray-500">
                <span className="text-indigo-400">{e.data.tool}</span>
                <span className="mx-1">→</span>
                <span className="text-gray-400">
                  {typeof e.data.result === 'string'
                    ? e.data.result.slice(0, 100)
                    : JSON.stringify(e.data.result).slice(0, 100)}
                </span>
              </div>
            ))}
        </div>
      )}
    </div>
  );
}

function ToolCallBadge({ toolCall: tc }: { toolCall: ToolCallDisplay }) {
  const icon =
    tc.status === 'running' ? (
      <Loader2 size={12} className="animate-spin text-indigo-400" />
    ) : tc.status === 'done' ? (
      <CheckCircle2 size={12} className="text-green-400" />
    ) : (
      <AlertCircle size={12} className="text-red-400" />
    );

  return (
    <div className="inline-flex items-center gap-2 bg-gray-900 border border-gray-800 rounded-md px-3 py-1.5 text-xs">
      {icon}
      <span className="text-gray-400 font-mono">{tc.tool}</span>
      {tc.status === 'running' && (
        <span className="text-gray-600">running...</span>
      )}
    </div>
  );
}
