import type { Metadata } from "next";
import "./globals.css";
import { AppNavigation } from "@/components/AppNavigation";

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
      <head>
        <link
          rel="stylesheet"
          href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css"
          crossOrigin="anonymous"
        />
      </head>
      <body className="app-shell">
        <AppNavigation />
        <main className="app-content">
          {children}
        </main>
      </body>
    </html>
  );
}
