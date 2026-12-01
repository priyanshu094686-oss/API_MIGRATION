import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  Wand2,
  FolderTree,
  FileText,
  GitFork,
  History,
  FileBarChart2,
  Settings,
  ShieldCheck,
} from 'lucide-react'

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/migrate', label: 'New Migration', icon: Wand2 },
  { to: '/explorer', label: 'Repository Explorer', icon: FolderTree },
  { to: '/changelog', label: 'Changelog Analyser', icon: FileText },
  { to: '/impact', label: 'Dependency Impact', icon: GitFork },
  { to: '/history', label: 'Migration History', icon: History },
  { to: '/reports', label: 'Reports', icon: FileBarChart2 },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export default function Sidebar() {
  return (
    <aside className="w-64 shrink-0 bg-surface-900 border-r border-surface-700/80 flex flex-col min-h-screen">
      <div className="px-5 py-5 border-b border-surface-700/80 flex items-center gap-3">
        <div className="h-9 w-9 rounded-lg bg-sage-500/15 border border-sage-500/30 flex items-center justify-center text-sage-400">
          <ShieldCheck className="w-5 h-5" />
        </div>
        <div>
          <div className="font-semibold text-ivory-100 tracking-tight">MigrationIQ</div>
          <div className="text-[11px] text-ivory-400">Self-Healing API Agent</div>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-sage-500/15 text-sage-400 border border-sage-500/30'
                  : 'text-ivory-400 hover:text-ivory-100 hover:bg-surface-800'
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="p-4 border-t border-surface-700/80 text-xs text-ivory-500">
        <div className="flex items-center justify-between">
          <span>Engine</span>
          <span className="text-ivory-300 font-mono">AST + LibCST</span>
        </div>
      </div>
    </aside>
  )
}
