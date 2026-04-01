import React, { useEffect, useState } from 'react';
import { FileCheck, CheckCircle2, XCircle, Clock, ChevronDown, ChevronRight } from 'lucide-react';
import { patches } from '../api/client';
import { useGraphSpace } from '../hooks/useGraphSpace';

export function PatchReviewPage() {
  const { spaceId } = useGraphSpace();
  const [patchList, setPatchList] = useState<any[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('pending');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!spaceId) return;
    setLoading(true);
    patches.list(statusFilter || undefined)
      .then(setPatchList)
      .catch(() => setPatchList([]))
      .finally(() => setLoading(false));
  }, [spaceId, statusFilter]);

  const handleApprove = async (id: string) => {
    try {
      await patches.approve(id);
      setPatchList((prev) => prev.map((p) => (p.id === id ? { ...p, status: 'approved' } : p)));
    } catch (e: any) {
      alert(e.response?.data?.detail || e.message);
    }
  };

  const handleReject = async (id: string) => {
    try {
      await patches.reject(id);
      setPatchList((prev) => prev.map((p) => (p.id === id ? { ...p, status: 'rejected' } : p)));
    } catch (e: any) {
      alert(e.response?.data?.detail || e.message);
    }
  };

  return (
    <div className="h-full flex flex-col">
      <header className="h-12 border-b border-gray-800 flex items-center px-4 gap-3 shrink-0">
        <FileCheck size={16} className="text-indigo-400" />
        <span className="text-sm font-medium text-gray-300">Patch Review</span>
        <div className="ml-auto flex items-center gap-2">
          {['all', 'pending', 'approved', 'applied', 'rejected'].map((s) => (
            <button
              key={s}
              onClick={() => setStatusFilter(s === 'all' ? '' : s)}
              className={`px-2 py-1 text-xs rounded ${
                statusFilter === (s === 'all' ? '' : s)
                  ? 'bg-indigo-600/20 text-indigo-400'
                  : 'text-gray-600 hover:text-gray-400'
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </header>

      <div className="flex-1 overflow-y-auto p-4 space-y-2">
        {loading && <div className="text-gray-600 text-sm text-center">Loading...</div>}
        {!loading && patchList.length === 0 && (
          <div className="text-gray-600 text-sm text-center py-20">No patches</div>
        )}
        {patchList.map((patch) => (
          <PatchCard
            key={patch.id}
            patch={patch}
            expanded={expanded === patch.id}
            onToggle={() => setExpanded(expanded === patch.id ? null : patch.id)}
            onApprove={() => handleApprove(patch.id)}
            onReject={() => handleReject(patch.id)}
          />
        ))}
      </div>
    </div>
  );
}

function PatchCard({ patch, expanded, onToggle, onApprove, onReject }: any) {
  const statusColors: Record<string, string> = {
    pending: 'text-yellow-400',
    approved: 'text-blue-400',
    applied: 'text-green-400',
    rejected: 'text-red-400',
  };

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-lg overflow-hidden">
      <button onClick={onToggle} className="w-full px-4 py-3 flex items-center gap-3 text-left">
        {expanded ? <ChevronDown size={14} className="text-gray-600" /> : <ChevronRight size={14} className="text-gray-600" />}
        <span className="font-mono text-xs text-gray-500">{patch.id?.slice(0, 8)}</span>
        <span className={`text-xs ${statusColors[patch.status] || 'text-gray-500'}`}>
          {patch.status}
        </span>
        <span className="text-xs text-gray-600 ml-auto">
          {patch.items?.length || 0} items
        </span>
      </button>

      {expanded && (
        <div className="border-t border-gray-800 px-4 py-3 space-y-3">
          {/* Items */}
          <div className="space-y-2">
            {(patch.items || []).map((item: any, i: number) => (
              <div key={i} className="bg-gray-950 rounded px-3 py-2 text-xs">
                <div className="flex items-center gap-2 mb-1">
                  <span className="bg-gray-800 px-1.5 py-0.5 rounded text-gray-400 font-mono">
                    {item.action}
                  </span>
                  {item.target_family_id && (
                    <span className="text-gray-600 font-mono">{item.target_family_id?.slice(0, 8)}</span>
                  )}
                </div>
                <p className="text-gray-500">{JSON.stringify(item.payload || {}).slice(0, 200)}</p>
                {item.reasoning && (
                  <p className="text-gray-600 mt-1 italic">{item.reasoning}</p>
                )}
              </div>
            ))}
          </div>

          {/* Actions */}
          {patch.status === 'pending' && (
            <div className="flex items-center gap-2 pt-2">
              <button
                onClick={onApprove}
                className="px-3 py-1.5 text-xs bg-green-600/20 text-green-400 rounded hover:bg-green-600/30 flex items-center gap-1"
              >
                <CheckCircle2 size={12} /> Approve
              </button>
              <button
                onClick={onReject}
                className="px-3 py-1.5 text-xs bg-red-600/20 text-red-400 rounded hover:bg-red-600/30 flex items-center gap-1"
              >
                <XCircle size={12} /> Reject
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
