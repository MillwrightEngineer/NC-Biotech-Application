"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_ITEMS = [
  { href: "/", label: "Upload", icon: "fa-solid fa-cloud-arrow-up" },
  { href: "/overview", label: "Overview", icon: "fa-solid fa-house" },
  { href: "/conflicts", label: "Conflicts", icon: "fa-solid fa-triangle-exclamation" },
  { href: "/missing-data", label: "Missing Data", icon: "fa-solid fa-database" },
  { href: "/explorer", label: "Explorer", icon: "fa-solid fa-magnifying-glass" },
  { href: "/visualizations", label: "Visualizations", icon: "fa-solid fa-chart-bar" },
];

export function AppNavigation() {
  const pathname = usePathname();

  return (
    <aside className="app-sidebar">
      <div className="sidebar-brand">
        <Image
          src="/ncbiotechcenter.jpg"
          alt="NC Biotech Center"
          width={36}
          height={36}
          className="sidebar-logo"
        />
        <div>
          <div className="sidebar-title">Merged Dataset</div>
          <div className="sidebar-subtitle">Workspace</div>
        </div>
      </div>

      <nav className="sidebar-nav" aria-label="Primary navigation">
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname === item.href || pathname.startsWith(item.href + "/");
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`sidebar-link ${isActive ? "is-active" : ""}`}
            >
              <i className={`${item.icon} sidebar-link-icon`} aria-hidden="true" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <div className="sidebar-version">Version 2.1.0</div>
        <div className="sidebar-copyright">© 2026 591 Applied AI - Team 1</div>
      </div>
    </aside>
  );
}
