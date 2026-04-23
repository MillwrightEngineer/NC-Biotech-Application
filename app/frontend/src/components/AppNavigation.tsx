"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_ITEMS = [
  { href: "/", label: "Main App" },
  { href: "/dashboard", label: "Visualizations" },
];

export function AppNavigation() {
  const pathname = usePathname();

  return (
    <div className="app-nav">
      <div>
        <p className="eyebrow">NC Biotech</p>
        <h1 className="app-title">Merged Dataset Workspace</h1>
        <p className="subtitle">
          Upload, review, and explore the unified dataset in one place.
        </p>
      </div>

      <nav className="nav-links" aria-label="Primary">
        {NAV_ITEMS.map((item) => {
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`nav-link ${isActive ? "is-active" : ""}`}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
