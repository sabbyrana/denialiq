
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DenialIQ | AI-Powered Denial Management",
  description:
    "Intelligent healthcare insurance denial management, investigation and appeals workflow.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
