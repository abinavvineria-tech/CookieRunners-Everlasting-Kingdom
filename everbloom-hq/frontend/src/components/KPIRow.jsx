import { Bot, Clock, CheckCircle, AlertTriangle } from "lucide-react";

export default function KPIRow({ stats }) {
  const cards = [
    { label: "Agents", value: stats.agents ?? 0, icon: Bot, color: "royal-blue" },
    { label: "Online", value: stats.online ?? 0, icon: CheckCircle, color: "botanical" },
    { label: "Tasks", value: stats.tasks ?? 0, icon: Clock, color: "gold" },
    { label: "Pending Approvals", value: stats.pendingApprovals ?? 0, icon: AlertTriangle, color: "gold" },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {cards.map((card) => (
        <div key={card.label} className="card eb-shadow relative overflow-hidden group">
          <div className="absolute right-4 top-4 opacity-10 group-hover:opacity-20 transition-opacity text-4xl">
            {card.icon && React.createElement(card.icon)}
          </div>
          <div className="relative z-10">
            <p className="text-xs text-white/50 uppercase tracking-wider mb-1">{card.label}</p>
            <div className="flex items-baseline gap-1">
              <span className="text-2xl font-bold text-white">{card.value}</span>
              <span className="text-xs text-white/40">units</span>
            </div>
          </div>
          <div className={`w-3 h-3 rounded-full absolute bottom-4 left-4 ${
            card.color === "royal-blue" ? "bg-royal-blue" :
            card.color === "botanical" ? "bg-botanical" :
            "bg-gold"
          }`} />
        </div>
      ))}
    </div>
  );
}
