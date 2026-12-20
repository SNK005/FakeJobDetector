import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono, Space_Grotesk } from "next/font/google";
import type { ReactNode } from "react";

import { AmbientBackground } from "@/components/decor/AmbientBackground";
import { Footer } from "@/components/Footer";
import { Navbar } from "@/components/Navbar";
import { AuthProvider } from "@/hooks/useAuth";

import "./globals.css";

// Self-hosted at build time by next/font (no requests to Google from the browser).
const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });
const spaceGrotesk = Space_Grotesk({ subsets: ["latin"], variable: "--font-space-grotesk", display: "swap" });
const jetbrainsMono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-jetbrains-mono", display: "swap" });

export const metadata: Metadata = {
  title: { default: "FakeJob Detector: spot fraudulent job postings", template: "%s · FakeJob Detector" },
  description: "Machine-learning tool that estimates whether a job posting is fraudulent. Built with Next.js, FastAPI, MongoDB and scikit-learn.",
};

export const viewport: Viewport = { themeColor: "#090d0b", colorScheme: "dark" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${spaceGrotesk.variable} ${jetbrainsMono.variable}`}>
      <body className="relative flex min-h-screen flex-col bg-background text-foreground antialiased">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground focus:shadow">
          Skip to content
        </a>
        <AmbientBackground />
        <AuthProvider>
          <Navbar />
          <main id="main" className="relative flex-1">{children}</main>
          <Footer />
        </AuthProvider>
      </body>
    </html>
  );
}
