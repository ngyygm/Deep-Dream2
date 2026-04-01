import React, { useEffect, useState } from 'react';
import { Activity, CheckCircle2, XCircle, Clock, Loader2, Ban } from 'lucide-react';
import { jobs } from '../api/client';
import { useGraphSpace } from '../hooks/useGraphSpace';

const statusIcon: Record<string, React.ReactNode> = {
  queued: <Clock size={14} className="text-gray-500" />,
  running: <Loader2 size={14} className="animate-spin text-indigo-400" />,
  completed: <CheckCircle2 size={14} className="text-green-400" />,
  failed: <XCircle size={14} className="text-red-400" />,
  cancelled: <Ban size={14} className="text-gray-600" />,
  awaiting_review: <Clock size={14} className="text-yellow-400" />,
};

export function JobCenter() {
  const { spaceId } = useGraphSpace();
  const [jobList, setJobList] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!spaceId) return;
    setLoading(true);
    jobs.list(statusFilter || undefined)
      .then(setJobList)
      .catch(() => setJobList([]))
      .finally(() => setLoading(false));
  }, [spaceId, statusFilter]);

  const refresh = () => {
    if (!spaceId) return;
    setLoading(true);
    jobs.list(statusFilter || undefined)
      .then(setJobList)
      .catch(() => setJobList([]))
      .finally(() => setLoading(false));
  };

  return (
    <div className="h-full flex flex-col">
      <header className="h-12 border-b border-gray-800 flex items-center px-4 gap-3 shrink-0">
        <Activity size={16} className="text-indigo-400" />
        <span className="text-sm font-medium text-gray-300">Job Center</span>
        <button
          onClick={refresh}
          className="ml-auto text-xs text-gray-600 hover:text-gray-400"
        >
          Refresh
        </button>
      </header>

      {/* Filters */}
      <div className="px-4 py-2 flex items-center gap-2 border-b border-gray-800">
        {['all', 'queued', 'running', 'completed', 'failed'].map((s) => (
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

      {/* Job list */}
      <div className="flex-1 overflow-y-auto p-4 space-y-2">
        {loading && <div className="text-gray-600 text-sm text-center">Loading...</div>}
        {!loading && jobList.length === 0 && (
          <div className="text-gray-600 text-sm text-center py-20">No jobs</div>
        )}
        {jobList.map((job) => (
          <JobCard key={job.id} job={job} />
        ))}
      </div>
    </div>
  );
}

function JobCard({ job }: { job: any }) {
  const [expanded, setExpanded] = React.useState(false);

  const overallProgress = (() => {
    if (!job.steps?.length) return 0;
    const tw = job.steps.reduce((s: number, st: any) => s + (st.weight || 1), 0);
    if (tw === 0) return 0;
    return job.steps.reduce((s: number, st: any) => s + (st.weight || 1) * (st.progress || 0), 0) / tw;
  })();

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-lg overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full px-4 py-3 flex items-center gap-3 text-left"
      >
        {statusIcon[job.status] || <Clock size={14} className="text-gray-600" />}
        <span className="font-mono text-xs text-gray-500">{job.id?.slice(0, 8)}</span>
        <span className="text-xs bg-gray-800 px-1.5 py-0.5 rounded text-gray-400">
          {job.job_type}
        </span>
        <span className="text-xs text-gray-600">{job.status}</span>

        {/* Progress bar */}
        {job.status === 'running' && (
          <div className="ml-auto w-24 h-1.5 bg-gray-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-indigo-500 rounded-full transition-all duration-300"
              style={{ width: `${overallProgress * 100}%` }}
            />
          </div>
        )}
      </button>

      {expanded && job.steps?.length > 0 && (
        <div className="border-t border-gray-800 px-4 py-2 space-y-1">
          {job.steps.map((step: any, i: number) => (
            <div key={i} className="flex items-center gap-2 text-xs py-1">
              {statusIcon[step.status] || <span className="w-3.5" />}
              <span className="text-gray-400 font-mono">{step.name}</span>
              {step.status === 'running' && (
                <span className="text-gray-600">{(step.progress * 100).toFixed(0)}%</span>
              )}
              {step.error_message && (
                <span className="text-red-400 text-xs ml-auto">{step.error_message}</span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
