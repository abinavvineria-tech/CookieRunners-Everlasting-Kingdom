import { LayoutDashboard, ShieldCheck, Users, Bot, Activity } from "lucide-react";

export default function Header() {
  const nav = [
    { label: "Dashboard", icon: LayoutDashboard, href: "#dashboard" },
    { label: "Organization", icon: Users, href: "#organization" },
    { label: "Agents", icon: Bot, href: "#agents" },
    { label: "Tasks & Approvals", icon: Activity, href: "#tasks" },
    { label: "Activity Log", icon: ShieldCheck, href: "#logs" },
  ];

  return (
    <header className="sticky top-0 z-20 eb-glass border-b border-white/5 backdrop-blur-md">
      <div className="flex items-center justify-between px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-gold flex items-center justify-center text-ink font-bold shadow-lg gold-glow">
            EB
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight">Everbloom HQ</h1>
            <p className="text-xs text-white/60">AI Agent Management Platform</p>
          </div>
        </div>
        <nav className="hidden md:flex items-center gap-6">
          {nav.map((item) => (
            <a
              key={item.label}
              href={item.href}
              className="text-xs font-medium text-white/60 hover:text-white transition-colors"
            >
              <item.icon className="w-3 h-3 mr-1.5" />
              {item.label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-3">
          <span className="text-xs text-white/60 hidden md:inline">
            CEO: Captain Abinav
          </span>
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-dark-soft border border-white/10 text-xs">
            <span className="w-2 h-2 rounded-full bg-botanical animate-pulse" />
            <span className="text-white/80">Gateway online</span>
          </span>
        </div>
      </div>
    </header>
  );
}
