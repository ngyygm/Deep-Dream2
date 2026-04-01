import React, { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  MessageSquare,
  GitBranch,
  Sparkles,
  FileCheck,
  Activity,
  ChevronDown,
} from 'lucide-react';
import { useGraphSpace } from '../hooks/useGraphSpace';

const navItems = [
  { to: '/', icon: MessageSquare, label: 'Chat' },
  { to: '/graph', icon: GitBranch, label: 'Graph' },
  { to: '/dream', icon: Sparkles, label: 'Dream' },
  { to: '/patches', icon: FileCheck, label: 'Patches' },
  { to: '/jobs', icon: Activity, label: 'Jobs' },
];

export function AppLayout() {
  const { spaceId, spaces, selectSpace } = useGraphSpace();
  const [showSpacePicker, setShowSpacePicker] = useState(false);
  const currentSpace = spaces.find((s) => s.id === spaceId);

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <nav className="w-14 bg-gray-950 border-r border-gray-800 flex flex-col items-center py-3 gap-1">
        {/* Logo */}
        <div className="w-9 h-9 rounded-lg bg-indigo-600 flex items-center justify-center mb-3">
          <span className="text-white font-bold text-sm">DD</span>
        </div>

        {/* Nav items */}
        {navItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `w-10 h-10 rounded-lg flex items-center justify-center transition-colors ` +
              (isActive
                ? 'bg-indigo-600/20 text-indigo-400'
                : 'text-gray-500 hover:text-gray-300 hover:bg-gray-800')
            }
            title={label}
          >
            <Icon size={18} />
          </NavLink>
        ))}

        <div className="flex-1" />

        {/* Space picker */}
        <div className="relative">
          <button
            onClick={() => setShowSpacePicker(!showSpacePicker)}
            className="w-10 h-10 rounded-lg flex items-center justify-center text-gray-500 hover:text-gray-300 hover:bg-gray-800"
            title="Graph Space"
          >
            <ChevronDown size={18} />
          </button>
          {showSpacePicker && (
            <div className="absolute bottom-12 left-12 w-56 bg-gray-900 border border-gray-700 rounded-lg shadow-xl z-50 py-1">
              <div className="px-3 py-2 text-xs text-gray-500 uppercase tracking-wider">
                Graph Spaces
              </div>
              {spaces.map((s) => (
                <button
                  key={s.id}
                  onClick={() => { selectSpace(s.id); setShowSpacePicker(false); }}
                  className={`w-full text-left px-3 py-2 text-sm hover:bg-gray-800 transition-colors ${
                    s.id === spaceId ? 'text-indigo-400' : 'text-gray-300'
                  }`}
                >
                  {s.name}
                </button>
              ))}
            </div>
          )}
        </div>
      </nav>

      {/* Main content */}
      <main className="flex-1 overflow-hidden">
        <Outlet />
      </main>
    </div>
  );
}
