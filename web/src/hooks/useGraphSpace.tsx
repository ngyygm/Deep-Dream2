import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode } from 'react';
import { graphSpaces, setGraphSpaceId, getGraphSpaceId } from '../api/client';

interface GraphSpaceCtx {
  spaceId: string;
  spaces: any[];
  loading: boolean;
  selectSpace: (id: string) => void;
  refreshSpaces: () => Promise<void>;
}

const Ctx = createContext<GraphSpaceCtx>({
  spaceId: '',
  spaces: [],
  loading: false,
  selectSpace: () => {},
  refreshSpaces: async () => {},
});

export function GraphSpaceProvider({ children }: { children: ReactNode }) {
  const [spaceId, setLocalSpaceId] = useState(() => {
    const stored = localStorage.getItem('dd2_gs') || '';
    if (stored) setGraphSpaceId(stored);
    return stored;
  });
  const [spaces, setSpaces] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  const refreshSpaces = useCallback(async () => {
    setLoading(true);
    try {
      const list = await graphSpaces.list();
      setSpaces(Array.isArray(list) ? list : []);
      if (!spaceId && list.length > 0) {
        selectSpace(list[0].id);
      }
    } catch (e) {
      console.error('Failed to fetch graph spaces', e);
      setSpaces([]);
    } finally {
      setLoading(false);
    }
  }, [spaceId]);

  const selectSpace = useCallback((id: string) => {
    setLocalSpaceId(id);
    setGraphSpaceId(id);
    localStorage.setItem('dd2_gs', id);
  }, []);

  useEffect(() => { refreshSpaces(); }, []);

  return (
    <Ctx.Provider value={{ spaceId, spaces, loading, selectSpace, refreshSpaces }}>
      {children}
    </Ctx.Provider>
  );
}

export const useGraphSpace = () => useContext(Ctx);
