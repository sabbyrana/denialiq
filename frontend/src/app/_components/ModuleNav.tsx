"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  ["/", "Overview"],
  ["/claims", "Claims"],
  ["/denials", "Denial Management"],
  ["/appeals", "Appeals"],
  ["/documents", "Documents"],
  ["/analytics", "Analytics"],
  ["/settings", "Settings"],
];

export default function ModuleNav() {
  const pathname = usePathname();

  return (
    <nav className="mb-7 flex flex-wrap gap-2 border-b border-slate-200 pb-4">
      {links.map(([href, label]) => (
        <Link
          key={href}
          href={href}
          className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${
            pathname === href
              ? "bg-teal-600 text-white"
              : "bg-white text-slate-600 hover:bg-teal-50 hover:text-teal-800"
          }`}
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
