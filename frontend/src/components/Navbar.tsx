"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import React, { useEffect, useState } from "react";
import { ChartBar, Database, House, Scales, TerminalWindow } from "@phosphor-icons/react";
import { apiFetch } from "@/lib/api";
import { HealthStatus } from "@/types";

interface NavbarProps {
  onOpenBenchmark?: () => void;
}

export function Navbar({ onOpenBenchmark }: NavbarProps) {
  const pathname = usePathname();
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    apiFetch<HealthStatus>("/api/health")
      .then(setHealth)
      .catch(() => setHealth({ status: "offline" }));
  }, []);

  const links = [
    { label: "Trang chủ", href: "/", icon: House },
    { label: "Research Workbench", href: "/workbench", icon: TerminalWindow },
    { label: "Admin & Graph Ops", href: "/admin", icon: Database },
  ];

  return (
    <nav className="sticky top-0 z-40 border-b border-[#dce5e9] bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-[68px] max-w-7xl items-center justify-between gap-4 px-5 sm:px-8">
        <Link href="/" className="flex shrink-0 items-center gap-2.5 text-[#10222e]">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#dceef3] text-[#075572]"><Scales size={20} weight="bold" /></span>
          <span className="text-base font-semibold tracking-[-0.03em]">THEMIS</span>
        </Link>

        <div className="hidden items-center gap-1 md:flex">
          {links.map(({ label, href, icon: Icon }) => {
            const active = pathname === href;
            return (
              <Link key={href} href={href} className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm transition ${active ? "bg-[#eaf5f8] font-semibold text-[#075572]" : "text-[#61747c] hover:bg-[#f2f6f7] hover:text-[#25404d]"}`}>
                <Icon size={15} weight={active ? "bold" : "regular"} />
                {label}
              </Link>
            );
          })}
        </div>

        <div className="flex items-center gap-2">
          {health && <span className="hidden text-xs text-[#64757d] lg:inline"><span className={`mr-1.5 inline-block h-1.5 w-1.5 rounded-full ${health.status === "healthy" ? "bg-[#1c856a]" : "bg-[#9baab0]"}`} />{health.status === "healthy" ? "Knowledge graph sẵn sàng" : "Đang kiểm tra dịch vụ"}</span>}
          {onOpenBenchmark && <button onClick={onOpenBenchmark} className="hidden items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium text-[#52636d] transition hover:bg-[#f2f6f7] hover:text-[#25404d] sm:inline-flex"><ChartBar size={16} /> Đánh giá</button>}
          {pathname === "/" && <Link href="/workbench" className="rounded-lg bg-[#0a5f7a] px-3.5 py-2 text-sm font-semibold text-white transition hover:bg-[#084f66] active:translate-y-px">Vào workbench</Link>}
        </div>
      </div>
    </nav>
  );
}