import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  BookOpenCheck,
  BarChart3,
  AlertTriangle,
  PanelLeftClose,
  PanelLeftOpen,
  Moon,
  Sun,
  X,
} from 'lucide-react';
import { cn } from '@/lib/utils';

export type NavTab = 'home' | 'desempenho' | 'problemas';

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  darkMode: boolean;
  onToggleDarkMode: () => void;
  totalBanco: number;
  erradasCount: number;
  problemasCount: number;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  onSelectTab,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  darkMode,
  onToggleDarkMode,
  totalBanco,
  erradasCount,
  problemasCount,
}) => {
  const navItems: Array<{
    id: NavTab;
    label: string;
    subtitle: string;
    icon: React.ElementType;
    badge?: number;
    badgeTone?: 'neutral' | 'amber' | 'rose';
  }> = [
    {
      id: 'home',
      label: 'Home',
      subtitle: 'Caderno & Resolução',
      icon: BookOpenCheck,
      badge: totalBanco > 0 ? totalBanco : undefined,
      badgeTone: 'neutral',
    },
    {
      id: 'desempenho',
      label: 'Desempenho',
      subtitle: 'Métricas & Evolução',
      icon: BarChart3,
      badge: erradasCount > 0 ? erradasCount : undefined,
      badgeTone: 'rose',
    },
    {
      id: 'problemas',
      label: 'Problemas',
      subtitle: 'Fila de Curadoria',
      icon: AlertTriangle,
      badge: problemasCount > 0 ? problemasCount : undefined,
      badgeTone: 'amber',
    },
  ];

  const renderContent = (isMobile = false) => {
    const isCompact = !isMobile && collapsed;

    return (
      <div className="flex h-full flex-col justify-between bg-surface/95 backdrop-blur-md">
        {/* Top Brand + Collapse Control */}
        <div>
          <div
            className={cn(
              'flex h-16 items-center border-b border-line px-4',
              isCompact ? 'justify-center' : 'justify-between',
            )}
          >
            {!isCompact && (
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full bg-black ring-1 ring-white/30 shadow-[0_0_8px_rgba(255,255,255,0.28)]">
                  <img
                    src="/brand-wheel.png?v=2"
                    alt="Logo"
                    className="h-full w-full rounded-full object-contain p-0.5 brand-wheel-spin select-none"
                    draggable={false}
                  />
                </div>
                <div
                  className="flex items-center gap-1"
                  aria-label="GeNiUS"
                  title="GeNiUS"
                >
                  {[
                    { number: '32', symbol: 'Ge' },
                    { number: '28', symbol: 'Ni' },
                    { number: '92', symbol: 'U' },
                    { number: '16', symbol: 'S' },
                  ].map((el) => (
                    <div
                      key={el.symbol}
                      className="periodic-tile flex h-8 w-8 flex-col items-center justify-center rounded-[4px] leading-none select-none"
                    >
                      <span className="periodic-glow-text font-mono text-[7px] font-medium text-white/85">
                        {el.number}
                      </span>
                      <span className="periodic-glow-text mt-0.5 font-sans text-[12px] font-bold tracking-tight text-white">
                        {el.symbol}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {isMobile ? (
              <button
                type="button"
                onClick={onCloseMobile}
                className="rounded-lg p-1.5 text-ink-muted hover:bg-surface-muted hover:text-ink transition-colors"
                aria-label="Fechar menu"
              >
                <X className="h-5 w-5" />
              </button>
            ) : (
              <button
                type="button"
                onClick={onToggleCollapse}
                className="rounded-lg p-1.5 text-ink-muted hover:bg-surface-muted hover:text-ink transition-colors"
                title={isCompact ? 'Expandir navegação' : 'Recolher navegação'}
                aria-label={isCompact ? 'Expandir navegação' : 'Recolher navegação'}
              >
                {isCompact ? (
                  <PanelLeftOpen className="h-4 w-4" />
                ) : (
                  <PanelLeftClose className="h-4 w-4" />
                )}
              </button>
            )}
          </div>

          {/* Navigation Items */}
          <nav className="mt-4 space-y-1.5 px-3" aria-label="Navegação principal">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;

              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    onSelectTab(item.id);
                    if (isMobile) onCloseMobile();
                  }}
                  title={isCompact ? `${item.label} — ${item.subtitle}` : undefined}
                  className={cn(
                    'group relative flex w-full items-center rounded-xl px-3 py-2.5 text-left transition-colors',
                    isCompact ? 'justify-center px-0' : 'justify-between',
                    isActive
                      ? 'text-ink font-medium'
                      : 'text-ink-muted hover:bg-surface-muted/70 hover:text-ink',
                  )}
                >
                  {isActive && (
                    <motion.div
                      layoutId={isMobile ? 'sidebar-active-mobile' : 'sidebar-active-desktop'}
                      transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                      className="absolute inset-0 rounded-xl bg-accent-soft border border-accent/20"
                    />
                  )}

                  <div className={cn('relative z-10 flex items-center gap-3', isCompact && 'gap-0')}>
                    <Icon
                      className={cn(
                        'h-[18px] w-[18px] shrink-0 transition-colors',
                        isActive ? 'text-accent' : 'text-ink-subtle group-hover:text-ink',
                      )}
                    />
                    {!isCompact && (
                      <div>
                        <div className="text-sm leading-tight">{item.label}</div>
                        <div className="text-[11px] text-ink-subtle leading-tight mt-0.5">
                          {item.subtitle}
                        </div>
                      </div>
                    )}
                  </div>

                  {item.badge !== undefined && !isCompact && (
                    <span
                      className={cn(
                        'relative z-10 ml-2 inline-flex min-w-[22px] items-center justify-center rounded-full px-1.5 py-0.5 font-mono text-[11px] font-semibold',
                        item.badgeTone === 'amber' &&
                          'bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/25',
                        item.badgeTone === 'rose' &&
                          'bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/25',
                        item.badgeTone === 'neutral' &&
                          'bg-surface-muted text-ink-muted border border-line',
                      )}
                    >
                      {item.badge}
                    </span>
                  )}

                  {item.badge !== undefined && isCompact && item.badgeTone !== 'neutral' && (
                    <span
                      className={cn(
                        'absolute right-2 top-2 h-2 w-2 rounded-full',
                        item.badgeTone === 'amber' ? 'bg-amber-500' : 'bg-rose-500',
                      )}
                    />
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Footer: Theme Toggle */}
        <div className={cn('border-t border-line p-3 flex', isCompact ? 'justify-center' : 'justify-start')}>
          <button
            type="button"
            onClick={onToggleDarkMode}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-line bg-canvas/60 text-ink-muted hover:bg-surface-muted hover:text-ink transition-colors"
            title={darkMode ? 'Alternar para Modo Claro (Papel)' : 'Alternar para Modo Escuro (Obsidiana)'}
            aria-label={darkMode ? 'Alternar para Modo Claro' : 'Alternar para Modo Escuro'}
          >
            {darkMode ? (
              <Sun className="h-4 w-4 text-amber-400" />
            ) : (
              <Moon className="h-4 w-4 text-ink-muted" />
            )}
          </button>
        </div>
      </div>
    );
  };

  return (
    <>
      {/* Desktop Fixed Sidebar */}
      <motion.aside
        initial={false}
        animate={{ width: collapsed ? 72 : 256 }}
        transition={{ type: 'spring', stiffness: 340, damping: 34 }}
        className="hidden md:block shrink-0 border-r border-line h-screen sticky top-0 z-30 select-none"
      >
        {renderContent(false)}
      </motion.aside>

      {/* Mobile Slide-Over Sidebar */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={onCloseMobile}
              className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm md:hidden"
            />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: 'spring', stiffness: 360, damping: 34 }}
              className="fixed inset-y-0 left-0 z-50 w-72 border-r border-line md:hidden"
            >
              {renderContent(true)}
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </>
  );
};
