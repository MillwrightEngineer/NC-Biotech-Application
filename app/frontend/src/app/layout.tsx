import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NC Biotech Unified Dataset",
  description: "Upload, merge, review, and visualize unified biotech dataset outputs.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
