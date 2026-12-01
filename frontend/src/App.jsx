import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { SidebarProvider } from './context/SidebarContext'
import Sidebar from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import NewMigration from './pages/NewMigration'
import RepositoryExplorer from './pages/RepositoryExplorer'
import ChangelogAnalyser from './pages/ChangelogAnalyser'
import DependencyImpact from './pages/DependencyImpact'
import MigrationHistory from './pages/MigrationHistory'
import Reports from './pages/Reports'
import Settings from './pages/Settings'
import Assistant from './pages/Assistant'

export default function App() {
  return (
    <BrowserRouter>
      <SidebarProvider>
        <div className="min-h-screen flex bg-surface-950 text-ivory-100">
          <Sidebar />
          <div className="flex-1 flex flex-col min-w-0">
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/migrate" element={<NewMigration />} />
              <Route path="/assistant" element={<Assistant />} />
              <Route path="/explorer" element={<RepositoryExplorer />} />
              <Route path="/changelog" element={<ChangelogAnalyser />} />
              <Route path="/impact" element={<DependencyImpact />} />
              <Route path="/history" element={<MigrationHistory />} />
              <Route path="/reports" element={<Reports />} />
              <Route path="/settings" element={<Settings />} />
            </Routes>
          </div>
        </div>
      </SidebarProvider>
    </BrowserRouter>
  )
}
