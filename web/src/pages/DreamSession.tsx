import React, { useState, useRef, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Play, Pause, Brain, ChevronRight, Clock, Zap } from 'lucide-react';
import { dream, SSEEvent, streamDreamCode } from '../api/client';
import { useGraphSpace } from '../hooks/useGraphSpace';

export function DreamSessionPage() {
  const { sessionId } = useParams();
  const { spaceId } = useGraphSpace();
  const navigate = useNavigate();
  const [status, setStatus] = useState<'idle' | 'running' | 'completed' | 'failed'>('idle');
  const [currentCycle, setCurrentCycle] = useState(0);
  const [proposals, setProposals] = useState<any[]>([]);
  const [events, setEvents] = useState<any[]>([]);
  const [strategies, setStrategies] = useState<string[]>([
    'free_association', 'cross_domain', 'leap',
  ]);
  const [maxCycles, setMaxCycles] = useState(5);
  const eventsEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    eventsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [events]);

  const startSession = async () => {
    if (!spaceId) return;
    setStatus('running');
    setEvents([]);
    setProposals([]);

    try {
      const result = await dream.start(strategies, maxCycles);
      const sid = result.session_id;

      // Stream dream events via dream-code
      for await (const event of streamDreamCode('做个梦境巩固', spaceId)) {
        setEvents((prev) => [...prev, event]);

        if (event.event === 'tool_call_result' && event.data?.result) {
          const r = event.data.result;
          if (r.proposal_id) {
            setProposals((prev) => [...prev, r]);
          }
        }
        if (event.event === 'thought' && event.data?.cycle !== undefined) {
          setCurrentCycle(event.data.cycle + 1);
        }
        if (event.event === 'done') {
          setStatus('completed');
        }
        if (event.event === 'error') {
          setStatus('failed');
        }
      }
    } catch (e: any) {
      setEvents((prev) => [...prev, { event: 'error', data: { error: e.message } }]);
      setStatus('failed');
    }
  };

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <header className="h-12 border-b border-gray-800 flex items-center px-4 gap-3 shrink-0">
        <Brain size={16} className="text-purple-400" />
        <span className="text-sm font-medium text-gray-300">Dream Session</span>
        {status === 'running' && (
          <span className="ml-auto text-xs text-gray-500 flex items-center gap-1">
            <Zap size={12} className="animate-pulse text-purple-400" />
            Cycle {currentCycle}/{maxCycles}
          </span>
        )}
        {status !== 'running' && (
          <button
            onClick={startSession}
            disabled={!spaceId}
            className="ml-auto px-3 py-1.5 text-xs bg-purple-600/20 text-purple-300 rounded-md
                       hover:bg-purple-600/30 disabled:opacity-50 transition-colors flex items-center gap-1"
          >
            <Play size={12} /> Start Dream
          </button>
        )}
      </header>

      {/* Config panel */}
      {status === 'idle' && (
        <div className="p-4 border-b border-gray-800 bg-gray-900/50">
          <div className="max-w-xl space-y-3">
            <div>
              <label className="text-xs text-gray-500 block mb-1">Max Cycles</label>
              <input
                type="number"
                value={maxCycles}
                onChange={(e) => setMaxCycles(Number(e.target.value))}
                className="w-24 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-gray-300"
                min={1}
                max={50}
              />
            </div>
            <div>
              <label className="text-xs text-gray-500 block mb-1">Strategies</label>
              <div className="flex flex-wrap gap-1">
                {['free_association', 'contrastive', 'temporal_bridge', 'cross_domain',
                  'orphan_adoption', 'hub_remix', 'leap', 'narrative'].map((s) => (
                  <button
                    key={s}
                    onClick={() =>
                      setStrategies((prev) =>
                        prev.includes(s) ? prev.filter((x) => x !== s) : [...prev, s],
                      )
                    }
                    className={`px-2 py-1 text-xs rounded ${
                      strategies.includes(s)
                        ? 'bg-purple-600/20 text-purple-300 border border-purple-500/30'
                        : 'bg-gray-800 text-gray-500 border border-gray-700'
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Event stream */}
      <div className="flex-1 overflow-y-auto p-4 space-y-2">
        {events.length === 0 && status === 'idle' && (
          <div className="flex items-center justify-center h-full text-gray-600 text-sm">
            Configure strategies and click Start Dream
          </div>
        )}

        {events.map((ev, i) => (
          <DreamEventCard key={i} event={ev} />
        ))}
        <div ref={eventsEndRef} />
      </div>

      {/* Proposals panel */}
      {proposals.length > 0 && (
        <div className="border-t border-gray-800 max-h-48 overflow-y-auto">
          <div className="p-3 text-xs text-gray-500 uppercase tracking-wider">
            Proposals ({proposals.length})
          </div>
          {proposals.map((p, i) => (
            <div key={i} className="px-3 py-2 border-t border-gray-800/50 flex items-center gap-2 text-sm">
              <ChevronRight size={12} className="text-purple-400" />
              <span className="text-gray-400 font-mono text-xs">{p.entity1_id?.slice(0, 8)}</span>
              <span className="text-gray-600">↔</span>
              <span className="text-gray-400 font-mono text-xs">{p.entity2_id?.slice(0, 8)}</span>
              <span className="flex-1 text-gray-500 truncate">{p.content}</span>
              <span className="text-xs text-gray-600">{(p.confidence * 100).toFixed(0)}%</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function DreamEventCard({ event }: { event: any }) {
  const { event: type, data } = event;

  if (type === 'thought') {
    return (
      <div className="bg-gray-900/50 rounded px-3 py-2 text-xs">
        <span className="text-purple-400">💭 </span>
        <span className="text-gray-500">
          {typeof data === 'string' ? data : JSON.stringify(data).slice(0, 200)}
        </span>
      </div>
    );
  }

  if (type === 'tool_call_started') {
    return (
      <div className="flex items-center gap-2 text-xs text-gray-500">
        <span className="text-indigo-400">⚡</span>
        <span className="font-mono">{data.tool}</span>
        <span className="text-gray-700">started</span>
      </div>
    );
  }

  if (type === 'tool_call_result') {
    return (
      <div className="flex items-center gap-2 text-xs">
        <span className="text-green-400">✓</span>
        <span className="font-mono text-gray-500">{data.tool}</span>
      </div>
    );
  }

  if (type === 'patch_proposed') {
    return (
      <div className="bg-purple-500/10 border border-purple-500/20 rounded px-3 py-2 text-xs">
        <span className="text-purple-400">📋 Proposal: </span>
        <span className="text-gray-400">{JSON.stringify(data).slice(0, 150)}</span>
      </div>
    );
  }

  if (type === 'error') {
    return (
      <div className="bg-red-500/10 border border-red-500/20 rounded px-3 py-2 text-xs text-red-400">
        Error: {data.error}
      </div>
    );
  }

  return null;
}
