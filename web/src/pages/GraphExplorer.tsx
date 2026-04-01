import React, { useState, useCallback, useRef, useEffect, useMemo } from 'react';
import { Search, ZoomIn, ZoomOut, Maximize2, ChevronRight } from 'lucide-react';
import { concepts, search as searchApi } from '../api/client';
import { useGraphSpace } from '../hooks/useGraphSpace';

interface GraphNode {
  id: string;
  name: string;
  content: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  connections: number;
}

interface GraphEdge {
  source: string;
  target: string;
  content: string;
}

export function GraphExplorer() {
  const { spaceId } = useGraphSpace();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [edges, setEdges] = useState<GraphEdge[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [zoom, setZoom] = useState(1);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState<string | null>(null);
  const [panning, setPanning] = useState(false);
  const lastMouse = useRef({ x: 0, y: 0 });

  // Load entities
  useEffect(() => {
    if (!spaceId) return;
    concepts.list().then((data) => {
      const loaded: GraphNode[] = (data || []).map((e: any, i: number) => ({
        id: e.family_id || e.id,
        name: e.name,
        content: e.content || '',
        x: Math.cos((2 * Math.PI * i) / Math.max(data.length, 1)) * 250 + 400,
        y: Math.sin((2 * Math.PI * i) / Math.max(data.length, 1)) * 250 + 300,
        vx: 0,
        vy: 0,
        connections: 0,
      }));
      setNodes(loaded);
    }).catch(() => {});
  }, [spaceId]);

  // Simple force simulation on canvas
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const w = canvas.width = canvas.offsetWidth;
    const h = canvas.height = canvas.offsetHeight;

    let animId: number;
    const simulate = () => {
      // Simple force-directed layout
      const newNodes = [...nodes];
      for (let i = 0; i < newNodes.length; i++) {
        for (let j = i + 1; j < newNodes.length; j++) {
          const dx = newNodes[j].x - newNodes[i].x;
          const dy = newNodes[j].y - newNodes[i].y;
          const dist = Math.sqrt(dx * dx + dy * dy) || 1;
          const force = 500 / (dist * dist);
          const fx = (dx / dist) * force;
          const fy = (dy / dist) * force;
          newNodes[i].vx -= fx;
          newNodes[i].vy -= fy;
          newNodes[j].vx += fx;
          newNodes[j].vy += fy;
        }
      }

      // Attract edges
      for (const edge of edges) {
        const src = newNodes.find((n) => n.id === edge.source);
        const tgt = newNodes.find((n) => n.id === edge.target);
        if (src && tgt) {
          const dx = tgt.x - src.x;
          const dy = tgt.y - src.y;
          src.vx += dx * 0.001;
          src.vy += dy * 0.001;
          tgt.vx -= dx * 0.001;
          tgt.vy -= dy * 0.001;
        }
      }

      // Center gravity + damping
      for (const n of newNodes) {
        n.vx += (w / 2 - n.x) * 0.0005;
        n.vy += (h / 2 - n.y) * 0.0005;
        n.vx *= 0.9;
        n.vy *= 0.9;
        n.x += n.vx;
        n.y += n.vy;
      }

      // Render
      ctx.clearRect(0, 0, w, h);
      ctx.save();
      ctx.translate(offset.x, offset.y);
      ctx.scale(zoom, zoom);

      // Draw edges
      ctx.strokeStyle = 'rgba(100, 116, 139, 0.3)';
      ctx.lineWidth = 1;
      for (const edge of edges) {
        const src = newNodes.find((n) => n.id === edge.source);
        const tgt = newNodes.find((n) => n.id === edge.target);
        if (src && tgt) {
          ctx.beginPath();
          ctx.moveTo(src.x, src.y);
          ctx.lineTo(tgt.x, tgt.y);
          ctx.stroke();
        }
      }

      // Draw nodes
      for (const n of newNodes) {
        const isSelected = selectedNode?.id === n.id;
        const radius = isSelected ? 20 : 12;

        // Glow
        if (isSelected) {
          ctx.fillStyle = 'rgba(99, 102, 241, 0.15)';
          ctx.beginPath();
          ctx.arc(n.x, n.y, 30, 0, Math.PI * 2);
          ctx.fill();
        }

        ctx.fillStyle = isSelected ? '#6366f1' : '#334155';
        ctx.beginPath();
        ctx.arc(n.x, n.y, radius, 0, Math.PI * 2);
        ctx.fill();

        ctx.strokeStyle = isSelected ? '#818cf8' : '#475569';
        ctx.lineWidth = isSelected ? 2 : 1;
        ctx.stroke();

        // Label
        ctx.fillStyle = isSelected ? '#e2e8f0' : '#94a3b8';
        ctx.font = isSelected ? 'bold 12px sans-serif' : '11px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(n.name.length > 15 ? n.name.slice(0, 15) + '...' : n.name, n.x, n.y + radius + 14);
      }

      ctx.restore();

      setNodes(newNodes);
      animId = requestAnimationFrame(simulate);
    };

    animId = requestAnimationFrame(simulate);
    return () => cancelAnimationFrame(animId);
  }, [nodes, edges, zoom, offset, selectedNode]);

  // Search
  const handleSearch = useCallback(async () => {
    if (!searchQuery.trim() || !spaceId) return;
    try {
      const results = await searchApi.hybrid(searchQuery);
      // Highlight matching nodes
    } catch (e) {
      console.error(e);
    }
  }, [searchQuery, spaceId]);

  // Canvas click
  const handleCanvasClick = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      const canvas = canvasRef.current;
      if (!canvas) return;
      const rect = canvas.getBoundingClientRect();
      const mx = (e.clientX - rect.left - offset.x) / zoom;
      const my = (e.clientY - rect.top - offset.y) / zoom;

      const clicked = nodes.find((n) => {
        const dx = n.x - mx;
        const dy = n.y - my;
        return Math.sqrt(dx * dx + dy * dy) < 20;
      });
      setSelectedNode(clicked || null);
    },
    [nodes, zoom, offset],
  );

  return (
    <div className="h-full flex">
      {/* Canvas */}
      <div className="flex-1 relative">
        {/* Toolbar */}
        <div className="absolute top-3 left-3 right-3 flex items-center gap-2 z-10">
          <div className="flex-1 flex items-center bg-gray-900/90 backdrop-blur border border-gray-700 rounded-lg px-3 py-2">
            <Search size={14} className="text-gray-500 mr-2" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              placeholder="Search entities..."
              className="flex-1 bg-transparent text-sm text-gray-300 placeholder-gray-600 outline-none"
            />
          </div>
          <button onClick={() => setZoom((z) => Math.min(z * 1.2, 5))} className="p-2 bg-gray-900/90 border border-gray-700 rounded-lg text-gray-400 hover:text-white">
            <ZoomIn size={16} />
          </button>
          <button onClick={() => setZoom((z) => Math.max(z / 1.2, 0.2))} className="p-2 bg-gray-900/90 border border-gray-700 rounded-lg text-gray-400 hover:text-white">
            <ZoomOut size={16} />
          </button>
          <button onClick={() => { setZoom(1); setOffset({ x: 0, y: 0 }); }} className="p-2 bg-gray-900/90 border border-gray-700 rounded-lg text-gray-400 hover:text-white">
            <Maximize2 size={16} />
          </button>
        </div>

        <canvas ref={canvasRef} onClick={handleCanvasClick} className="w-full h-full cursor-crosshair" />
      </div>

      {/* Inspector panel */}
      <div className="w-72 border-l border-gray-800 bg-gray-950 overflow-y-auto">
        {selectedNode ? (
          <div className="p-4 space-y-4">
            <h3 className="text-sm font-semibold text-gray-200">{selectedNode.name}</h3>
            <p className="text-xs text-gray-400 leading-relaxed">{selectedNode.content}</p>
            <div className="text-xs text-gray-600">
              <p>ID: {selectedNode.id.slice(0, 8)}...</p>
              <p>Connections: {selectedNode.connections}</p>
            </div>
          </div>
        ) : (
          <div className="p-4 text-center text-gray-600 text-sm">
            Click a node to inspect
          </div>
        )}
      </div>
    </div>
  );
}
