import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { ArrowLeft, Clock, Tag, GitBranch } from 'lucide-react';
import { concepts } from '../api/client';

export function EntityTimeline() {
  const { familyId } = useParams<{ familyId: string }>();
  const [entity, setEntity] = useState<any>(null);
  const [versions, setVersions] = useState<any[]>([]);
  const [relations, setRelations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!familyId) return;
    setLoading(true);
    Promise.all([
      concepts.get(familyId).catch(() => null),
      concepts.versions(familyId).catch(() => []),
    ]).then(([e, v]) => {
      setEntity(e);
      setVersions(v);
      setLoading(false);
    });
  }, [familyId]);

  if (loading) {
    return <div className="flex items-center justify-center h-full text-gray-600">Loading...</div>;
  }

  if (!entity) {
    return <div className="flex items-center justify-center h-full text-gray-600">Entity not found</div>;
  }

  return (
    <div className="h-full overflow-y-auto">
      <header className="sticky top-0 z-10 bg-gray-950/95 backdrop-blur border-b border-gray-800 px-6 py-4">
        <Link to="/graph" className="text-gray-600 hover:text-gray-400 text-sm flex items-center gap-1 mb-2">
          <ArrowLeft size={14} /> Back to Graph
        </Link>
        <h2 className="text-lg font-semibold text-gray-200">{entity.name}</h2>
        {entity.canonical_name && entity.canonical_name !== entity.name && (
          <p className="text-xs text-gray-600 mt-1">aka: {entity.canonical_name}</p>
        )}
      </header>

      <div className="max-w-3xl mx-auto p-6 space-y-6">
        {/* Current content */}
        <section>
          <h3 className="text-sm font-medium text-gray-400 mb-2">Current Description</h3>
          <div className="bg-gray-900 border border-gray-800 rounded-lg p-4 text-sm text-gray-300 leading-relaxed whitespace-pre-wrap">
            {entity.content || '(empty)'}
          </div>
          {entity.summary && (
            <p className="mt-2 text-xs text-gray-500 italic">Summary: {entity.summary}</p>
          )}
        </section>

        {/* Version timeline */}
        <section>
          <h3 className="text-sm font-medium text-gray-400 mb-3 flex items-center gap-2">
            <Clock size={14} /> Version History ({versions.length})
          </h3>
          <div className="space-y-3">
            {versions.map((v: any, i: number) => (
              <div
                key={v.id || i}
                className="border-l-2 border-gray-700 pl-4 py-2 relative"
              >
                <div className="absolute -left-[5px] top-3 w-2 h-2 rounded-full bg-gray-600" />
                <div className="flex items-center gap-2 text-xs text-gray-500 mb-1">
                  <span className="bg-gray-800 px-1.5 py-0.5 rounded">v{v.version_no}</span>
                  <span>{v.created_at ? new Date(v.created_at).toLocaleString() : ''}</span>
                  {v.confidence !== undefined && (
                    <span className="ml-auto">{(v.confidence * 100).toFixed(0)}%</span>
                  )}
                </div>
                <p className="text-sm text-gray-400 line-clamp-3">{v.content}</p>
                {v.source_document && (
                  <p className="text-xs text-gray-600 mt-1">Source: {v.source_document}</p>
                )}
              </div>
            ))}
          </div>
        </section>

        {/* Relations */}
        <section>
          <h3 className="text-sm font-medium text-gray-400 mb-3 flex items-center gap-2">
            <GitBranch size={14} /> Relations
          </h3>
          {relations.length === 0 ? (
            <p className="text-xs text-gray-600">No relations found</p>
          ) : (
            <div className="space-y-2">
              {relations.map((r: any, i: number) => (
                <div key={r.id || i} className="bg-gray-900 border border-gray-800 rounded px-3 py-2 text-sm">
                  <div className="text-gray-500 text-xs mb-1">
                    {r.entity1_name} ↔ {r.entity2_name}
                  </div>
                  <p className="text-gray-400">{r.content}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
