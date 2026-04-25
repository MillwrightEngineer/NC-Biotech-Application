"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_ITEMS = [
  { href: "/", label: "Upload & Review", icon: "fa-solid fa-upload" },
  { href: "/dashboard", label: "Visualizations", icon: "fa-solid fa-chart-bar" },
];

export function AppNavigation() {
  const pathname = usePathname();

  return (
    <div className="app-nav">
      <div className="app-nav-brand">
        <Image
          src="/ncbiotechcenter.jpg"
          alt="NC Biotech Center"
          width={48}
          height={48}
          className="nav-logo"
        />
        <div>
          <p className="eyebrow">NC Biotech Center</p>
          <h1 className="app-title">Merged Dataset Workspace</h1>
        </div>
      </div>

      <nav className="nav-links" aria-label="Primary navigation">
        {NAV_ITEMS.map((item) => {
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`nav-link ${isActive ? "is-active" : ""}`}
            >
              <i className={item.icon} aria-hidden="true" />
              {item.label}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
