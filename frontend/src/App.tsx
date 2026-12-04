import React, { useState, useEffect, useCallback } from 'react';
import { Menu } from 'lucide-react';
import { api, AreaCount, StatusFiltro } from '@/api/client';
import { NavTab, Sidebar } from '@/components/Sidebar';
import { HomePage } from '@/pages/HomePage';
import { DesempenhoPage } from '@/pages/DesempenhoPage';
import { ProblemasPage } from '@/pages/ProblemasPage';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>('home');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const [darkMode, setDarkMode] = useState<boolean>(() => {
    const saved = window.localStorage.getItem('fapec_theme');
    if (saved === 'dark') return true;
    if (saved === 'light') return false;
    return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
  });

  const [areas, setAreas] = useState<AreaCount[]>([]);
  const [selectedArea, setSelectedArea] = useState<string>('aleatoria');
  const [selectedStatus, setSelectedStatus] = useState<StatusFiltro>('todas');

  const [totalBanco, setTotalBanco] = useState(0);
  const [erradasCount, setErradasCount] = useState(0);
  const [problemasCount, setProblemasCount] = useState(0);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      window.localStorage.setItem('fapec_theme', 'dark');
    } else {
      root.classList.remove('dark');
      window.localStorage.setItem('fapec_theme', 'light');
    }
  }, [darkMode]);

  const refreshGlobalMetadata = useCallback(() => {
    api
      .getAreas()
      .then((areaList) => {
        setAreas(areaList);
        setTotalBanco(areaList.reduce((acc, item) => acc + item.total_questoes, 0));
      })
      .catch(() => {});

    api
      .getDesempenho()
      .then((d) => {
        setErradasCount(d.fila_erradas);
        setProblemasCount(d.problemas_pendentes);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshGlobalMetadata();
  }, [refreshGlobalMetadata]);

  const handlePracticeErradas = () => {
    setSelectedArea('aleatoria');
    setSelectedStatus('erradas');
    setActiveTab('home');
  };

  const handlePracticeArea = (area: string) => {
    setSelectedArea(area);
    setSelectedStatus('todas');
    setActiveTab('home');
  };

  return (
    <div className="flex min-h-screen bg-canvas bg-atelier-grain text-ink">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        darkMode={darkMode}
        onToggleDarkMode={() => setDarkMode((d) => !d)}
        totalBanco={totalBanco}
        erradasCount={erradasCount}
        problemasCount={problemasCount}
      />

      <div className="flex flex-1 flex-col min-w-0">
        {/* Mobile Top Bar */}
        <header className="flex h-14 items-center justify-between border-b border-line bg-surface/90 px-4 backdrop-blur-md md:hidden sticky top-0 z-20">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-lg p-1.5 text-ink-muted hover:bg-surface-muted hover:text-ink"
            aria-label="Abrir navegação"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="font-serif text-base font-semibold text-ink">FAPEC Questões</span>
          <span className="font-mono text-xs text-ink-subtle">{totalBanco}q</span>
        </header>

        {/* Main Content Container */}
        <main className="flex-1 px-4 pt-6 sm:px-8 sm:pt-8">
          {activeTab === 'home' && (
            <HomePage
              areas={areas}
              selectedArea={selectedArea}
              onChangeArea={setSelectedArea}
              selectedStatus={selectedStatus}
              onChangeStatus={setSelectedStatus}
              erradasCount={erradasCount}
              onStatsChanged={refreshGlobalMetadata}
            />
          )}

          {activeTab === 'desempenho' && (
            <DesempenhoPage
              onPracticeErradas={handlePracticeErradas}
              onPracticeArea={handlePracticeArea}
            />
          )}

          {activeTab === 'problemas' && (
            <ProblemasPage
              areas={areas}
              onResolved={refreshGlobalMetadata}
            />
          )}
        </main>
      </div>
    </div>
  );
};

export default App;
